from __future__ import annotations

import json
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounts import ADMIN, ADMIN_PASSWORD, LENDER, LENDER_PASSWORD, MWILA_PHONE, TRADER_PASSWORD
from app.api.deps import authorize_channel, get_current_user, require_roles
from app.core.config import settings
from app.core.db import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import AnomalyFlag, LoanOffer, TaxPeriod, User, UssdSession
from app.services import clock
from app.services.anomalies import flag_payload, scan_all, scan_trader
from app.services.audit import audit
from app.services.demo import (
    assert_demo_actor,
    daily_sms_step,
    fast_forward_step,
    offer_step,
    pay_step,
    reset_demo,
    run_all,
    score_step,
    voice_step,
)
from app.services.ledger import entry_payload, ingest_text
from app.services.messages import record_inbound, send_sms, sms_payload, thread_for
from app.services.phones import normalize_phone
from app.services.reporting import admin_overview, offer_payload, trader_overview, user_public
from app.services.scoring import latest_score, recompute, score_payload
from app.services.tax import ensure_tax_policy, pay_period, period_payload, running_preview, set_rate, set_threshold, unpaid_period
from app.services.tips import generate_tip, tip_payload
from app.services.ussd import get_session, handle, new_session
from app.models import LedgerEntry

router = APIRouter()


class LoginIn(BaseModel):
    identifier: str
    password: str


class DemoLoginIn(BaseModel):
    persona: str


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str
    password: str = Field(min_length=4, max_length=80)
    business_name: str = Field(min_length=2, max_length=160)
    business_type: str = "Informal trade"
    area: str = "Soweto Market"
    district: str = "Lusaka"
    tpin: str | None = None


class UssdIn(BaseModel):
    session_id: str
    phone_number: str
    service_code: str = "*384*65#"
    input: str | None = None
    text: str | None = None


class SmsIn(BaseModel):
    phone: str | None = None
    body: str = Field(min_length=1, max_length=1000)


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    channel: str = "manual"


class ConsentIn(BaseModel):
    share: bool


class RateIn(BaseModel):
    rate_percent: Decimal
    regime: str = "turnover"


class ThresholdIn(BaseModel):
    annual_turnover: Decimal


class OfferIn(BaseModel):
    trader_id: uuid.UUID
    amount: Decimal | None = None
    term_days: int = 30


class RespondIn(BaseModel):
    decision: str


class WalletIn(BaseModel):
    provider: str
    wallet_number: str
    label: str | None = None


class SimulatePayIn(BaseModel):
    amount: Decimal
    provider: str = "zamtel"
    payer_msisdn: str = "0971555001"
    narrative: str = "tomatoes"
    wallet_number: str | None = None


def _token(user: User) -> dict:
    return {
        "access_token": create_access_token(str(user.id), user.role),
        "token_type": "bearer",
        "user": user_public(user),
    }


def _find_login(db: Session, identifier: str) -> User | None:
    ident = identifier.strip()
    if "@" in ident:
        return db.scalar(select(User).where(func.lower(User.email) == ident.lower()))
    try:
        phone = normalize_phone(ident)
    except HTTPException:
        return None
    return db.scalar(select(User).where(User.phone == phone))


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.scalar(select(func.count()).select_from(User))
    except Exception:
        db_ok = False
    llm = "openai" if settings.llm_uses_openai else "rules"
    stt = "openai" if settings.stt_uses_openai else "simulated_sample"
    return {
        "status": "ok",
        "database": "ok" if db_ok else "error",
        "demo_mode": settings.demo_mode,
        "service_code": settings.ussd_service_code,
        "providers": {
            "llm": llm,
            "speech_to_text": stt,
            "sms": settings.sms_provider,
            "mobile_money": settings.momo_provider,
            "collections": "simulated" if settings.collections_are_simulated else "http",
            "zra_filing": settings.zra_provider,
            "zra_vsdc": settings.vsdc_provider,
            "ussd": "simulated_gateway",
            "lender": "simulated",
        },
        "disclaimer": "Prototype. Simulated Zamtel and ZRA rails are not live services.",
    }


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = _find_login(db, body.identifier)
    if user is None or not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(status_code=401, detail="Incorrect phone, email, or password.")
    audit(db, actor_id=user.id, action="auth.login", entity_type="user", entity_id=str(user.id), details={"role": user.role})
    db.commit()
    return _token(user)


@router.post("/auth/demo")
def demo_login(body: DemoLoginIn, db: Session = Depends(get_db)):
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="Demo login is disabled.")
    persona = body.persona.lower()
    if persona in {"trader", "mwila"}:
        user = db.scalar(select(User).where(User.phone == MWILA_PHONE))
    elif persona == "lender":
        user = db.scalar(select(User).where(User.email == LENDER["email"]))
    elif persona == "admin":
        user = db.scalar(select(User).where(User.email == ADMIN["email"]))
    else:
        raise HTTPException(status_code=422, detail="Persona must be trader, lender, or admin.")
    if user is None:
        raise HTTPException(status_code=404, detail="Seed data is missing. Run python -m app.seed.")
    audit(db, actor_id=user.id, action="auth.demo_login", entity_type="user", entity_id=str(user.id), details={"persona": persona})
    db.commit()
    return _token(user)


@router.post("/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(status_code=409, detail="That phone is already registered.")
    if body.tpin and (not body.tpin.isdigit() or len(body.tpin) != 10):
        raise HTTPException(status_code=422, detail="A TPIN, when provided, is 10 digits. Use a fictional number in this prototype.")
    user = User(
        role="trader",
        full_name=body.full_name.strip(),
        phone=phone,
        password_hash=hash_password(body.password),
        business_name=body.business_name.strip(),
        business_type=body.business_type.strip(),
        area=body.area.strip(),
        district=body.district.strip(),
        tpin=body.tpin,
        language="en",
    )
    db.add(user)
    db.flush()
    audit(db, actor_id=user.id, action="trader.registered", entity_type="user", entity_id=str(user.id), details={"via": "web"})
    db.commit()
    return _token(user)


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return user_public(user)


def _ussd_response(result: dict, session: UssdSession) -> dict:
    result = dict(result)
    result["session_id"] = session.session_id
    result["expires_at"] = session.expires_at.isoformat() if session.expires_at else None
    return result


def _run_ussd(db: Session, session: UssdSession, text: str) -> dict:
    if session.status == "active" and session.expires_at <= clock.now():
        session.status = "timed_out"
        result = {
            "response_type": "END",
            "message": "Session timed out. Dial *384*65# to start.",
            "session_status": "timed_out",
            "state": session.state,
        }
        return _ussd_response(result, session)
    if session.status != "active":
        message = {
            "timed_out": "Session timed out. Dial *384*65# to start.",
            "cancelled": "Cancelled. Dial *384*65# to start.",
            "completed": "Session ended. Dial *384*65# to start.",
        }.get(session.status, "Session ended. Dial *384*65# to start.")
        return _ussd_response(
            {"response_type": "END", "message": message, "session_status": session.status, "state": session.state},
            session,
        )
    return _ussd_response(handle(db, session, text), session)


@router.post("/ussd")
def ussd_json(body: UssdIn, request: Request, db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone_number)
    authorize_channel(request, db, phone)
    session = get_session(db, body.session_id)
    if session is not None and session.status != "active":
        message = {
            "timed_out": "Session timed out. Dial *384*65# to start.",
            "cancelled": "Cancelled. Dial *384*65# to start.",
        }.get(session.status, "Session ended. Dial *384*65# to start.")
        db.commit()
        return {
            "response_type": "END",
            "message": message,
            "session_status": session.status,
            "state": session.state,
            "session_id": session.session_id,
        }
    if session is None:
        session = new_session(db, body.session_id, phone, body.service_code)
        created = True
    else:
        created = False
        if session.phone != phone:
            raise HTTPException(status_code=409, detail="Session phone does not match.")
    if body.input is not None:
        result = _run_ussd(db, session, body.input if not created else body.input)
        db.commit()
        return result
    full = body.text or ""
    if created:
        session.last_full_text = ""
    previous = session.last_full_text or ""
    if full == previous:
        segments: list[str] = []
    elif previous and full.startswith(previous + "*"):
        segments = full[len(previous) + 1 :].split("*")
    elif previous == "":
        segments = full.split("*") if full else []
    else:
        segments = [full.split("*")[-1]]
    session.last_full_text = full
    if not segments:
        result = _run_ussd(db, session, "" if created else "")
        if not created and full == previous:
            result = _run_ussd(db, session, "")
        db.commit()
        return result
    result = None
    for segment in segments:
        result = _run_ussd(db, session, segment)
        if result["response_type"] == "END":
            break
    db.commit()
    return result


@router.post("/ussd/africastalking")
async def ussd_at(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    phone = normalize_phone(str(form.get("phoneNumber") or ""))
    authorize_channel(request, db, phone)
    payload = UssdIn(
        session_id=str(form.get("sessionId") or uuid.uuid4()),
        phone_number=phone,
        service_code=str(form.get("serviceCode") or settings.ussd_service_code),
        text=str(form.get("text") or ""),
    )
    # text mode: pass text, leave input None
    result = ussd_json(payload, request, db)
    return PlainTextResponse(f"{result['response_type']} {result['message']}")


@router.post("/ussd/sessions/{session_id}/timeout")
def ussd_timeout(session_id: str, request: Request, db: Session = Depends(get_db)):
    session = get_session(db, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="No such USSD session.")
    authorize_channel(request, db, session.phone)
    session.expires_at = clock.now() - timedelta_seconds()
    session.status = "timed_out"
    db.commit()
    return {
        "response_type": "END",
        "message": "Session timed out. Dial *384*65# to start.",
        "session_status": "timed_out",
        "state": session.state,
        "session_id": session.session_id,
    }


def timedelta_seconds():
    from datetime import timedelta

    return timedelta(seconds=1)


@router.get("/ussd/sessions/{session_id}")
def ussd_session(session_id: str, request: Request, db: Session = Depends(get_db)):
    session = get_session(db, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="No such USSD session.")
    authorize_channel(request, db, session.phone)
    return {
        "session_id": session.session_id,
        "phone": session.phone,
        "state": session.state,
        "status": session.status,
        "expires_at": session.expires_at.isoformat(),
    }


@router.post("/sms/inbound")
def sms_inbound(
    body: SmsIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    phone = normalize_phone(body.phone or user.phone)
    if user.role != "admin" and phone != user.phone:
        raise HTTPException(status_code=403, detail="You can only text as your own number.")
    authorize_channel(request, db, phone)
    trader = db.scalar(select(User).where(User.phone == phone, User.role == "trader"))
    record_inbound(db, phone, body.body.strip(), trader)
    if trader is None:
        reply = send_sms(db, phone, "KwachaBook: this number is not registered. Dial *384*65# and choose Register.", None)
        db.commit()
        return {"entries": [], "reply": reply.body, "registered": False}
    ingested = ingest_text(db, trader, body.body.strip(), source="sms", notify=True)
    db.commit()
    return {"registered": True, **ingested}


@router.get("/sms/thread")
def sms_thread(phone: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = normalize_phone(phone or user.phone)
    if user.role != "admin" and target != user.phone:
        raise HTTPException(status_code=403, detail="You can only read your own messages.")
    return {"phone": target, "sender_name": settings.sms_sender_name, "messages": [sms_payload(row) for row in thread_for(db, target)]}


@router.post("/voice/transcribe")
async def voice(
    file: UploadFile = File(...),
    user: User = Depends(require_roles("trader", "admin")),
    db: Session = Depends(get_db),
):
    if user.role != "trader":
        raise HTTPException(status_code=403, detail="Open the voice page as the trader whose book should update.")
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=422, detail="The audio file was empty.")
    if len(audio) > 8_000_000:
        raise HTTPException(status_code=413, detail="Audio file is too large.")
    from app.providers import ProviderNotConfigured, transcribe_audio

    try:
        transcript = transcribe_audio(audio, file.filename or "note.webm")
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    ingested = ingest_text(db, user, transcript.text, source="voice", notify=True)
    audit(db, actor_id=user.id, action="voice.ingested", entity_type="user", entity_id=str(user.id), details={"provider": transcript.provider})
    db.commit()
    return {
        "transcript": transcript.text,
        "speech_provider": transcript.provider,
        "speech_simulated": transcript.simulated,
        "speech_note": transcript.note,
        **ingested,
    }


@router.post("/ledger/text")
def ledger_text(body: TextIn, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    channel = body.channel if body.channel in {"manual", "sms", "voice"} else "manual"
    ingested = ingest_text(db, user, body.text.strip(), source=channel, notify=True)
    db.commit()
    return ingested


@router.get("/wallets")
def wallets(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.services.collections import list_wallets, wallet_payload

    return {"wallets": [wallet_payload(row) for row in list_wallets(db, user)]}


@router.post("/wallets")
def wallets_link(body: WalletIn, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.services.collections import link_wallet, wallet_payload

    row = link_wallet(db, user, body.provider, body.wallet_number, body.label)
    db.commit()
    return wallet_payload(row)


@router.delete("/wallets/{wallet_id}")
def wallets_unlink(wallet_id: uuid.UUID, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.services.collections import unlink_wallet

    unlink_wallet(db, user, wallet_id)
    db.commit()
    return {"ok": True}


@router.post("/collections/webhook")
async def collections_webhook(request: Request, db: Session = Depends(get_db)):
    from app.providers import merchant_collections
    from app.services.collections import ingest_collection

    raw = await request.body()
    if not merchant_collections.authentic(raw, request.headers):
        raise HTTPException(status_code=401, detail="Collection webhook signature was rejected.")
    try:
        payload = json.loads(raw.decode() or "{}")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Webhook body must be JSON.") from exc
    try:
        notice = merchant_collections.parse(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result = ingest_collection(db, notice)
    db.commit()
    return result


@router.post("/collections/simulate")
def collections_simulate(body: SimulatePayIn, user: User = Depends(require_roles("trader", "admin")), db: Session = Depends(get_db)):
    from app.services.collections import simulate_collection
    from app.services.demo import get_mwila

    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="The payment simulator is off.")
    trader = user if user.role == "trader" else get_mwila(db)
    result = simulate_collection(
        db,
        trader,
        amount=body.amount,
        provider=body.provider,
        payer_msisdn=body.payer_msisdn,
        narrative=body.narrative,
        wallet_number=body.wallet_number,
    )
    db.commit()
    return result


@router.get("/overview")
def overview(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    payload = trader_overview(db, user)
    db.commit()
    return payload


@router.get("/ledger")
def ledger(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(LedgerEntry).where(LedgerEntry.trader_id == user.id).order_by(LedgerEntry.occurred_on.desc(), LedgerEntry.created_at.desc()).limit(200)
    ).all()
    return {"entries": [entry_payload(row) for row in rows]}


@router.get("/tax")
def tax_view(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    periods = db.scalars(
        select(TaxPeriod).where(TaxPeriod.trader_id == user.id).order_by(TaxPeriod.year.desc(), TaxPeriod.month.desc())
    ).all()
    db.commit()
    return {"preview": running_preview(db, user), "periods": [period_payload(row) for row in periods]}


@router.post("/tax/pay")
def tax_pay(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    period = unpaid_period(db, user)
    if period is None:
        raise HTTPException(status_code=404, detail="No sample tax bill is waiting. Prepare one from USSD or the demo fast-forward.")
    payment = pay_period(db, user, period, actor_id=user.id)
    db.commit()
    return {"reference": payment.reference, "amount": str(payment.amount), "simulated": payment.simulated, "provider": payment.provider, "period": period_payload(period)}


@router.post("/tax/vsdc-preview")
def vsdc_preview(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    if user.tax_regime != "vat":
        raise HTTPException(status_code=422, detail="Smart Invoice preview is for traders marked VAT-registered in this prototype.")
    preview = running_preview(db, user)
    from app.providers import vsdc_client

    result = vsdc_client.preview(
        {
            "tpin": user.tpin,
            "taxpayer": user.business_name,
            "currency": "ZMW",
            "lines": [{"description": "Taxable supplies", "amount": preview["turnover"], "sample_vat": preview["estimated_tax"]}],
            "disclaimer": preview["smart_invoice_note"],
        }
    )
    audit(db, actor_id=user.id, action="vsdc.preview", entity_type="user", entity_id=str(user.id), details={"simulated": result["simulated"]})
    db.commit()
    return result


@router.get("/forecast")
def forecast_view(days: int = 30, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.services.forecast import forecast_for

    return forecast_for(db, user, days)


@router.get("/statements/comparison")
def statement_comparison(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.services.statements import public_comparison

    return public_comparison(db, user)


@router.post("/statements/import")
async def statement_import(
    file: UploadFile = File(...),
    user: User = Depends(require_roles("trader")),
    db: Session = Depends(get_db),
):
    from app.services.statements import import_statement_text

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=422, detail="The CSV file was empty.")
    if len(raw) > 2_000_000:
        raise HTTPException(status_code=413, detail="CSV file is too large.")
    try:
        result = import_statement_text(db, user, raw.decode("utf-8-sig", errors="replace"), file.filename or "statement.csv")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit(db, actor_id=user.id, action="statement.imported", entity_type="statement", entity_id=None, details={"provider": result["provider"], "imported": result["imported"]})
    db.commit()
    return result


@router.get("/score")
def score_view(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    row = latest_score(db, user) or recompute(db, user)
    db.commit()
    return score_payload(row)


@router.post("/score/recompute")
def score_recompute(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    row = recompute(db, user)
    db.commit()
    return score_payload(row)


@router.post("/score/consent")
def score_consent(body: ConsentIn, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    user.score_share_consent = body.share
    user.consent_at = clock.now() if body.share else None
    audit(db, actor_id=user.id, action="score.consent", entity_type="user", entity_id=str(user.id), details={"share": body.share})
    if body.share:
        send_sms(db, user.phone, "KwachaBook: you allowed simulated lenders to see your score. No credit bureau was contacted.", user)
    db.commit()
    return {"score_share_consent": user.score_share_consent}


@router.get("/tips")
def tips(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    from app.models import Tip

    rows = db.scalars(select(Tip).where(Tip.trader_id == user.id).order_by(Tip.created_at.desc()).limit(10)).all()
    return {"tips": [tip_payload(row) for row in rows]}


@router.post("/tips/generate")
def tips_generate(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    tip = generate_tip(db, user, send=True)
    db.commit()
    return tip_payload(tip)


@router.get("/offers")
def offers(user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    rows = db.scalars(select(LoanOffer).where(LoanOffer.trader_id == user.id).order_by(LoanOffer.created_at.desc())).all()
    return {"offers": [offer_payload(row) for row in rows]}


@router.post("/offers/{offer_id}/respond")
def respond(offer_id: uuid.UUID, body: RespondIn, user: User = Depends(require_roles("trader")), db: Session = Depends(get_db)):
    offer = db.get(LoanOffer, offer_id)
    if offer is None or offer.trader_id != user.id:
        raise HTTPException(status_code=404, detail="Offer not found.")
    decision = body.decision.lower()
    if decision not in {"accept", "decline"}:
        raise HTTPException(status_code=422, detail="Decision must be accept or decline.")
    offer.status = "accepted" if decision == "accept" else "declined"
    audit(db, actor_id=user.id, action="offer.responded", entity_type="loan_offer", entity_id=str(offer.id), details={"status": offer.status})
    db.commit()
    return offer_payload(offer)


@router.get("/lender/portfolio")
def portfolio(user: User = Depends(require_roles("lender")), db: Session = Depends(get_db)):
    traders = db.scalars(select(User).where(User.role == "trader", User.score_share_consent.is_(True))).all()
    people = []
    for trader in traders:
        score = latest_score(db, trader)
        people.append(
            {
                "trader": {
                    "id": str(trader.id),
                    "full_name": trader.full_name,
                    "business_name": trader.business_name,
                    "business_type": trader.business_type,
                    "area": trader.area,
                    "district": trader.district,
                },
                "score": score_payload(score),
            }
        )
    mine = db.scalars(select(LoanOffer).where(LoanOffer.lender_id == user.id).order_by(LoanOffer.created_at.desc())).all()
    return {
        "lender": user.business_name,
        "disclaimer": "Only traders who consented are listed. You do not see their ledger. Offers are simulated.",
        "traders": people,
        "offers": [offer_payload(row) for row in mine],
    }


@router.post("/lender/offers")
def make_offer(body: OfferIn, user: User = Depends(require_roles("lender")), db: Session = Depends(get_db)):
    trader = db.get(User, body.trader_id)
    if trader is None or trader.role != "trader" or not trader.score_share_consent:
        raise HTTPException(status_code=404, detail="That trader has not consented to share a score.")
    score = latest_score(db, trader)
    if score is None or float(score.score) < 60:
        raise HTTPException(status_code=422, detail="Simulated desk only offers when a consented score is at least 60.")
    from app.services.scoring import compute_features
    import math

    features = compute_features(db, trader)
    turnover = Decimal(str(round(math.expm1(features["log_turnover_30"]), 2)))
    from app.providers import lender_desk

    draft = lender_desk.propose(float(score.score), turnover)
    amount = body.amount or (draft.amount if draft else Decimal("500"))
    if amount <= 0 or amount > Decimal("20000"):
        raise HTTPException(status_code=422, detail="Amount is out of the prototype range.")
    offer = LoanOffer(
        lender_id=user.id,
        trader_id=trader.id,
        amount=amount,
        interest_rate=Decimal("0.045000"),
        term_days=body.term_days,
        status="offered",
        message="Simulated lender offer. This is not a real loan and the interest figure is a sample.",
        simulated=True,
    )
    db.add(offer)
    send_sms(
        db,
        trader.phone,
        f"KwachaBook: a simulated lender offer is ready for K{amount}. Not a real loan.",
        trader,
    )
    audit(db, actor_id=user.id, action="offer.created", entity_type="loan_offer", entity_id=str(offer.id), details={"trader_id": str(trader.id)})
    db.commit()
    return offer_payload(offer)


@router.get("/admin/overview")
def admin_view(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    payload = admin_overview(db)
    db.commit()
    return payload


@router.put("/admin/tax-rate")
def admin_rate(body: RateIn, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rate = set_rate(db, body.rate_percent, user, regime=body.regime)
    db.commit()
    return {"regime": rate.regime, "rate_percent": f"{(Decimal(rate.rate) * Decimal('100')):.2f}", "label": rate.label}


@router.put("/admin/tax-threshold")
def admin_threshold(body: ThresholdIn, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    setting = set_threshold(db, body.annual_turnover, user)
    db.commit()
    return {"vat_threshold_annual": str(setting.vat_threshold_annual), "label": setting.threshold_label}


@router.post("/admin/anomalies/scan")
def admin_scan(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    count = scan_all(db)
    audit(db, actor_id=user.id, action="anomalies.scanned", entity_type="anomaly", entity_id=None, details={"flags_touched": count})
    db.commit()
    return {"flags_touched": count}


@router.post("/admin/anomalies/{flag_id}/dismiss")
def admin_dismiss(flag_id: uuid.UUID, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    flag = db.get(AnomalyFlag, flag_id)
    if flag is None:
        raise HTTPException(status_code=404, detail="Flag not found.")
    flag.status = "dismissed"
    audit(db, actor_id=user.id, action="anomaly.dismissed", entity_type="anomaly", entity_id=str(flag.id), details={})
    db.commit()
    trader = db.get(User, flag.trader_id)
    return flag_payload(flag, trader)


@router.get("/admin/audit")
def admin_audit(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return {"audit": admin_overview(db)["audit"]}


@router.get("/admin/sessions")
def admin_sessions(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(UssdSession).order_by(UssdSession.updated_at.desc()).limit(30)).all()
    return {
        "sessions": [
            {
                "session_id": row.session_id,
                "phone": row.phone,
                "state": row.state,
                "status": row.status,
                "expires_at": row.expires_at.isoformat() if row.expires_at else None,
            }
            for row in rows
        ]
    }


def _demo(user: User = Depends(get_current_user)):
    assert_demo_actor(user)
    return user


@router.post("/demo/reset")
def demo_reset(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = reset_demo(db, user)
    db.commit()
    return payload


@router.post("/demo/voice")
def demo_voice(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = voice_step(db)
    db.commit()
    return payload


@router.post("/demo/daily-sms")
def demo_daily(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = daily_sms_step(db)
    db.commit()
    return payload


@router.post("/demo/fast-forward")
def demo_ff(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = fast_forward_step(db, user)
    db.commit()
    return payload


@router.post("/demo/pay")
def demo_pay(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = pay_step(db, user)
    db.commit()
    return payload


@router.post("/demo/score")
def demo_score(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = score_step(db)
    db.commit()
    return payload


@router.post("/demo/offer")
def demo_offer(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = offer_step(db)
    db.commit()
    return payload


@router.post("/demo/run")
def demo_run(user: User = Depends(_demo), db: Session = Depends(get_db)):
    payload = run_all(db, user)
    db.commit()
    return payload
