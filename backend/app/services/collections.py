"""Link a trader's till and turn a provider 'payment received' notice into one ledger line."""

from __future__ import annotations

import re
import uuid
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import InboundPayment, LedgerEntry, MerchantWallet, StatementLine, User
from app.money import q2
from app.providers import NETWORKS, NETWORK_LABELS, CollectionNotice, merchant_collections
from app.services import clock
from app.services.audit import audit
from app.services.ledger import CASH_SOURCES, entry_payload
from app.services.phones import normalize_phone
from app.services.scoring import latest_score, recompute, score_payload

MATCH_TOLERANCE = Decimal("1.00")


def wallet_payload(row: MerchantWallet) -> dict:
    return {
        "id": str(row.id),
        "provider": row.provider,
        "network_label": NETWORK_LABELS.get(row.provider, row.provider),
        "wallet_number": row.wallet_number,
        "label": row.label,
        "active": row.active,
    }


def list_wallets(db: Session, trader: User) -> list[MerchantWallet]:
    return list(
        db.scalars(
            select(MerchantWallet)
            .where(MerchantWallet.trader_id == trader.id, MerchantWallet.active.is_(True))
            .order_by(MerchantWallet.provider, MerchantWallet.created_at)
        ).all()
    )


def link_wallet(db: Session, trader: User, provider: str, wallet_number: str, label: str | None = None) -> MerchantWallet:
    network = (provider or "").strip().lower()
    if network not in NETWORKS:
        raise HTTPException(status_code=422, detail="Provider must be zamtel, mtn, or airtel.")
    number = normalize_phone(wallet_number)
    existing = db.scalar(
        select(MerchantWallet).where(MerchantWallet.provider == network, MerchantWallet.wallet_number == number)
    )
    if existing is not None and existing.trader_id != trader.id and existing.active:
        raise HTTPException(status_code=409, detail="That merchant number is already linked to another trader.")
    if existing is not None and existing.trader_id != trader.id and not existing.active:
        existing.trader_id = trader.id
        existing.active = True
        existing.label = (label or existing.label or "").strip()[:80] or None
        db.flush()
        audit(
            db,
            actor_id=trader.id,
            action="wallet.linked",
            entity_type="merchant_wallet",
            entity_id=str(existing.id),
            details={"provider": network, "wallet_number": number},
        )
        return existing
    if existing is not None:
        existing.active = True
        if label:
            existing.label = label.strip()[:80]
        db.flush()
        return existing
    row = MerchantWallet(
        trader_id=trader.id,
        provider=network,
        wallet_number=number,
        label=(label or f"{NETWORK_LABELS[network]} till").strip()[:80],
        active=True,
    )
    db.add(row)
    db.flush()
    audit(
        db,
        actor_id=trader.id,
        action="wallet.linked",
        entity_type="merchant_wallet",
        entity_id=str(row.id),
        details={"provider": network, "wallet_number": number},
    )
    return row


def unlink_wallet(db: Session, trader: User, wallet_id: uuid.UUID) -> None:
    row = db.get(MerchantWallet, wallet_id)
    if row is None or row.trader_id != trader.id:
        raise HTTPException(status_code=404, detail="Wallet not found.")
    row.active = False
    db.flush()
    audit(
        db,
        actor_id=trader.id,
        action="wallet.unlinked",
        entity_type="merchant_wallet",
        entity_id=str(row.id),
        details={"provider": row.provider, "wallet_number": row.wallet_number},
    )


def ensure_primary_wallet(db: Session, trader: User, provider: str = "zamtel") -> MerchantWallet:
    network = provider if provider in NETWORKS else "zamtel"
    current = db.scalar(
        select(MerchantWallet).where(
            MerchantWallet.trader_id == trader.id,
            MerchantWallet.provider == network,
            MerchantWallet.active.is_(True),
        )
    )
    if current is not None:
        return current
    return link_wallet(db, trader, network, trader.phone, label=f"{NETWORK_LABELS[network]} till")


def _item(narrative: str) -> str:
    text = re.sub(r"[^a-z0-9 ]+", " ", (narrative or "").lower())
    text = re.sub(r"\s+", " ", text).strip()
    if not text or text.isdigit():
        return "customer payment"
    return text[:160]


def _linked_ids(db: Session, trader: User) -> set:
    linked: set = set()
    rows = db.execute(
        select(InboundPayment.ledger_entry_id, InboundPayment.matched_entry_id).where(InboundPayment.trader_id == trader.id)
    ).all()
    for ledger_id, matched_id in rows:
        if ledger_id is not None:
            linked.add(ledger_id)
        if matched_id is not None:
            linked.add(matched_id)
    return linked


def _confirm(entry: LedgerEntry, notice: CollectionNotice) -> None:
    entry.verified = True
    entry.channel = notice.provider
    entry.payer_ref = notice.payer_reference[:80]
    entry.payment_simulated = notice.simulated
    if not entry.external_ref:
        entry.external_ref = f"{notice.provider}:{notice.provider_txn_id}"[:80]


def _find_statement_entry(db: Session, trader: User, notice: CollectionNotice) -> LedgerEntry | None:
    line = db.scalar(
        select(StatementLine).where(
            StatementLine.trader_id == trader.id,
            StatementLine.provider == notice.provider,
            StatementLine.external_ref == notice.provider_txn_id,
        )
    )
    if line is None:
        return None
    target_id = line.ledger_entry_id or line.matched_entry_id
    if target_id is None:
        return None
    return db.get(LedgerEntry, target_id)


def _find_cash_entry(db: Session, trader: User, notice: CollectionNotice) -> LedgerEntry | None:
    linked = _linked_ids(db, trader)
    candidates = db.scalars(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.occurred_on == notice.occurred_on,
            LedgerEntry.entry_type == "sale",
            LedgerEntry.source.in_(tuple(CASH_SOURCES)),
        )
    ).all()
    best: LedgerEntry | None = None
    best_gap: Decimal | None = None
    for entry in candidates:
        if entry.id in linked or entry.verified:
            continue
        gap = abs(q2(entry.amount) - notice.amount)
        if gap <= MATCH_TOLERANCE and (best_gap is None or gap < best_gap):
            best = entry
            best_gap = gap
    return best


def _find_existing_ref(db: Session, trader: User, notice: CollectionNotice) -> LedgerEntry | None:
    return db.scalar(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.external_ref == f"{notice.provider}:{notice.provider_txn_id}"[:80],
        )
    )


def _payment_payload(row: InboundPayment, entry: LedgerEntry | None, *, idempotent: bool, note: str, score_before, score_after) -> dict:
    return {
        "id": str(row.id),
        "status": row.status,
        "idempotent": idempotent,
        "simulated": row.simulated,
        "provider": row.provider,
        "provider_name": row.provider_name,
        "provider_txn_id": row.provider_txn_id,
        "amount": f"{q2(row.amount):.2f}",
        "currency": row.currency,
        "occurred_on": row.occurred_on.isoformat(),
        "payer_reference": row.payer_reference,
        "payer_msisdn": row.payer_msisdn,
        "merchant_wallet": row.merchant_wallet,
        "channel": row.channel,
        "network_label": NETWORK_LABELS.get(row.provider, row.provider),
        "narrative": row.narrative,
        "dedupe_against": row.dedupe_against,
        "note": note,
        "ledger_entry": entry_payload(entry) if entry is not None else None,
        "score_before": score_payload(score_before),
        "score": score_payload(score_after),
    }


def ingest_collection(db: Session, notice: CollectionNotice) -> dict:
    if not notice.successful:
        return {
            "status": "ignored",
            "idempotent": False,
            "simulated": notice.simulated,
            "provider": notice.provider,
            "provider_name": notice.provider_name,
            "provider_txn_id": notice.provider_txn_id,
            "note": f"{notice.note} The provider did not mark this collection successful, so nothing was booked.",
            "ledger_entry": None,
        }
    wallet = db.scalar(
        select(MerchantWallet).where(
            MerchantWallet.provider == notice.provider,
            MerchantWallet.wallet_number == notice.merchant_wallet,
            MerchantWallet.active.is_(True),
        )
    )
    if wallet is None:
        raise HTTPException(
            status_code=422,
            detail=(
                f"No trader is linked to this {NETWORK_LABELS.get(notice.provider, notice.provider)} "
                f"number {notice.merchant_wallet}. Link the merchant wallet before payments can post."
            ),
        )
    trader = db.get(User, wallet.trader_id)
    if trader is None:
        raise HTTPException(status_code=422, detail="The linked trader no longer exists.")
    existing = db.scalar(
        select(InboundPayment).where(
            InboundPayment.provider == notice.provider,
            InboundPayment.provider_txn_id == notice.provider_txn_id,
        )
    )
    if existing is not None:
        entry = db.get(LedgerEntry, existing.ledger_entry_id) if existing.ledger_entry_id else None
        current = latest_score(db, trader)
        return _payment_payload(existing, entry, idempotent=True, note=notice.note, score_before=current, score_after=current)

    before = latest_score(db, trader)
    dedupe_against = None
    entry = _find_existing_ref(db, trader, notice)
    if entry is not None:
        dedupe_against = "provider_txn"
        _confirm(entry, notice)
    else:
        entry = _find_statement_entry(db, trader, notice)
        if entry is not None:
            dedupe_against = "statement"
            _confirm(entry, notice)
        else:
            entry = _find_cash_entry(db, trader, notice)
            if entry is not None:
                dedupe_against = "manual"
                _confirm(entry, notice)
            else:
                from app.services.ledger import add_entry

                entry = add_entry(
                    db,
                    trader,
                    entry_type="sale",
                    item=_item(notice.narrative),
                    amount=notice.amount,
                    occurred_on=notice.occurred_on,
                    source="momo",
                    raw_text=f"{notice.provider} {notice.provider_txn_id} from {notice.payer_reference}",
                    confidence=Decimal("1.0000"),
                    parser="provider",
                    external_ref=f"{notice.provider}:{notice.provider_txn_id}"[:80],
                )
                _confirm(entry, notice)
    status = "duplicate" if dedupe_against else "recorded"
    payment = InboundPayment(
        trader_id=trader.id,
        provider=notice.provider,
        provider_name=notice.provider_name,
        provider_txn_id=notice.provider_txn_id,
        amount=notice.amount,
        currency=notice.currency,
        occurred_on=notice.occurred_on,
        payer_reference=notice.payer_reference[:80],
        payer_msisdn=notice.payer_msisdn,
        merchant_wallet=notice.merchant_wallet,
        narrative=_item(notice.narrative),
        channel=notice.provider,
        simulated=notice.simulated,
        status=status,
        dedupe_against=dedupe_against,
        ledger_entry_id=entry.id,
        matched_entry_id=entry.id if dedupe_against else None,
    )
    db.add(payment)
    db.flush()
    after = recompute(db, trader)
    audit(
        db,
        actor_id=None,
        action="collection.ingested",
        entity_type="inbound_payment",
        entity_id=str(payment.id),
        details={
            "provider": notice.provider,
            "provider_name": notice.provider_name,
            "provider_txn_id": notice.provider_txn_id,
            "simulated": notice.simulated,
            "status": status,
            "dedupe_against": dedupe_against,
            "trader_id": str(trader.id),
        },
    )
    return _payment_payload(payment, entry, idempotent=False, note=notice.note, score_before=before, score_after=after)


def simulate_collection(
    db: Session,
    trader: User,
    *,
    amount: Decimal,
    provider: str = "zamtel",
    payer_msisdn: str = "0971555001",
    narrative: str = "tomatoes",
    wallet_number: str | None = None,
    provider_txn_id: str | None = None,
) -> dict:
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="The payment simulator is off.")
    network = (provider or "zamtel").strip().lower()
    if network not in NETWORKS:
        raise HTTPException(status_code=422, detail="Provider must be zamtel, mtn, or airtel.")
    if wallet_number:
        number = normalize_phone(wallet_number)
        wallet = db.scalar(
            select(MerchantWallet).where(
                MerchantWallet.trader_id == trader.id,
                MerchantWallet.provider == network,
                MerchantWallet.wallet_number == number,
                MerchantWallet.active.is_(True),
            )
        )
        if wallet is None:
            raise HTTPException(status_code=422, detail="Link that merchant number to this trader first.")
    else:
        wallet = ensure_primary_wallet(db, trader, network)
    payer = normalize_phone(payer_msisdn)
    notice = merchant_collections.parse(
        {
            "provider": network,
            "provider_txn_id": provider_txn_id or f"SIM-{uuid.uuid4().hex[:10].upper()}",
            "amount": str(q2(amount)),
            "currency": "ZMW",
            "merchant_wallet": wallet.wallet_number,
            "payer_msisdn": payer,
            "payer_reference": payer,
            "narrative": narrative,
            "occurred_on": clock.today().isoformat(),
            "status": "SUCCESS",
            "simulated": True,
        },
        force_simulated=True,
    )
    return ingest_collection(db, notice)
