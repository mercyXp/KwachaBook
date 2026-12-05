from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts import MWILA_PHONE, TRADERS
from app.models import LoanOffer, User
from app.money import format_kwacha
from app.providers import lender_desk, transcribe_audio
from app.services import clock
from app.services.audit import audit
from app.services.books import rebuild_books
from app.services.collections import ensure_primary_wallet, simulate_collection
from app.services.ledger import daily_summary_body, ingest_text
from app.services.messages import send_sms
from app.services.reporting import admin_overview
from app.services.scoring import latest_score, recompute, score_payload
from app.services.tax import fast_forward, pay_period, period_payload, unpaid_period
from app.services.tips import generate_tip, tip_payload

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "mwila-soweto.wav"
MWILA_SPEC = next(item for item in TRADERS if item["key"] == "mwila")


def get_mwila(db: Session) -> User:
    user = db.scalar(select(User).where(User.phone == MWILA_PHONE))
    if user is None:
        raise HTTPException(status_code=404, detail="Mwila is not seeded. Run python -m app.seed.")
    return user


def assert_demo_actor(user: User) -> None:
    if user.role == "admin" or (user.role == "trader" and user.phone == MWILA_PHONE):
        return
    raise HTTPException(status_code=403, detail="Only Mwila or an admin can run the guided demo.")


def reset_demo(db: Session, actor: User) -> dict:
    mwila = get_mwila(db)
    rebuild_books(db, mwila, MWILA_SPEC, include_sms=True)
    audit(db, actor_id=actor.id, action="demo.reset", entity_type="user", entity_id=str(mwila.id), details={"persona": "mwila"})
    score = latest_score(db, mwila)
    return {"step": "reset", "trader": mwila.full_name, "score": score_payload(score)}


def voice_step(db: Session) -> dict:
    mwila = get_mwila(db)
    if not SAMPLE.exists():
        raise HTTPException(status_code=500, detail="Bundled voice sample is missing.")
    audio = SAMPLE.read_bytes()
    transcript = transcribe_audio(audio, "mwila-soweto.wav")
    ingested = ingest_text(
        db,
        mwila,
        transcript.text,
        source="voice",
        replace_prefix=f"demo-voice-{clock.today().isoformat()}",
        notify=True,
    )
    return {
        "step": "voice",
        "transcript": transcript.text,
        "speech_provider": transcript.provider,
        "speech_simulated": transcript.simulated,
        "speech_note": transcript.note,
        "parser": ingested["parser"],
        "parser_note": ingested["note"],
        "entries": ingested["entries"],
        "reply": ingested["reply"],
    }


def customer_payment_step(db: Session) -> dict:
    """A customer pays Mwila's Zamtel till. She does not type the sale."""
    mwila = get_mwila(db)
    ensure_primary_wallet(db, mwila, "zamtel")
    result = simulate_collection(
        db,
        mwila,
        amount=Decimal("180.00"),
        provider="zamtel",
        payer_msisdn="0971555001",
        narrative="tomatoes",
        provider_txn_id=f"SIM-{clock.today().isoformat()}-MWILA",
    )
    return {
        "step": "customer_payment",
        "simulated": result.get("simulated"),
        "provider": result.get("provider_name"),
        "network": result.get("provider"),
        "amount": result.get("amount"),
        "payer_reference": result.get("payer_reference"),
        "status": result.get("status"),
        "note": result.get("note"),
        "entry": result.get("ledger_entry"),
        "score": result.get("score"),
    }


def daily_sms_step(db: Session) -> dict:
    mwila = get_mwila(db)
    day = clock.today()
    from app.services.ledger import totals

    sums = totals(db, mwila.id, day, day)
    body = daily_summary_body(db, mwila, day)
    message = send_sms(db, mwila.phone, body, mwila)
    return {"step": "daily_sms", "sms": message.body, "today": {key: str(value) for key, value in sums.items()}}


def fast_forward_step(db: Session, actor: User) -> dict:
    mwila = get_mwila(db)
    period = fast_forward(db, mwila, actor_id=actor.id, notify=True)
    return {"step": "fast_forward", "period": period_payload(period), "note": "Prototype fast-forward closes the previous calendar month, or the current month if that bill is already paid."}


def pay_step(db: Session, actor: User) -> dict:
    mwila = get_mwila(db)
    period = unpaid_period(db, mwila)
    if period is None:
        period = fast_forward(db, mwila, actor_id=actor.id, notify=False)
    payment = pay_period(db, mwila, period, actor_id=actor.id, notify=True)
    return {
        "step": "pay",
        "reference": payment.reference,
        "amount": str(payment.amount),
        "provider": payment.provider,
        "simulated": payment.simulated,
        "period": period_payload(period),
    }


def score_step(db: Session) -> dict:
    mwila = get_mwila(db)
    before = score_payload(latest_score(db, mwila))
    after_row = recompute(db, mwila)
    tip = generate_tip(db, mwila, send=True)
    return {"step": "score", "before": before, "after": score_payload(after_row), "tip": tip_payload(tip)}


def offer_step(db: Session) -> dict:
    mwila = get_mwila(db)
    mwila.score_share_consent = True
    mwila.consent_at = clock.now()
    audit(db, actor_id=mwila.id, action="score.consent", entity_type="user", entity_id=str(mwila.id), details={"share": True, "via": "demo"})
    row = latest_score(db, mwila) or recompute(db, mwila)
    from app.services.books import _ensure_offer

    offer = _ensure_offer(db, mwila, float(row.score))
    if offer is None:
        return {
            "step": "offer",
            "created": False,
            "score": float(row.score),
            "message": f"Score {row.score} is under the simulated lender threshold of {lender_desk.minimum_score:.0f}, so no offer was created.",
        }
    send_sms(
        db,
        mwila.phone,
        (
            f"KwachaBook: a simulated lender offer is ready for {format_kwacha(offer.amount)} "
            f"over {offer.term_days} days. Sample interest, not a real loan."
        ),
        mwila,
    )
    from app.services.reporting import offer_payload

    return {"step": "offer", "created": True, "offer": offer_payload(offer), "score": float(row.score)}


def run_all(db: Session, actor: User) -> dict:
    steps = [
        reset_demo(db, actor),
        customer_payment_step(db),
        voice_step(db),
        daily_sms_step(db),
        fast_forward_step(db, actor),
        pay_step(db, actor),
        score_step(db),
        offer_step(db),
    ]
    return {"persona": "Mwila Phiri", "market": "Soweto Market", "steps": steps, "zra": admin_overview(db)}
