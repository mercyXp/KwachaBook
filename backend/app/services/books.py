from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.accounts import ITEMS, LENDER
from app.core.security import hash_password
from app.models import (
    AnomalyFlag,
    CreditScore,
    Filing,
    InboundPayment,
    LedgerEntry,
    LoanOffer,
    Payment,
    SmsMessage,
    StatementImport,
    StatementLine,
    TaxPeriod,
    Tip,
    User,
)
from app.services import clock
from app.services.anomalies import scan_trader
from app.services.messages import send_sms
from app.services.scoring import recompute
from app.services.tax import fast_forward, pay_period
from app.providers import lender_desk


def clear_activity(db: Session, trader: User, *, include_sms: bool = False) -> None:
    period_ids = list(db.scalars(select(TaxPeriod.id).where(TaxPeriod.trader_id == trader.id)).all())
    if period_ids:
        db.execute(delete(Filing).where(Filing.tax_period_id.in_(period_ids)))
        db.execute(delete(Payment).where(Payment.tax_period_id.in_(period_ids)))
    db.execute(delete(TaxPeriod).where(TaxPeriod.trader_id == trader.id))
    db.execute(delete(InboundPayment).where(InboundPayment.trader_id == trader.id))
    db.execute(delete(LedgerEntry).where(LedgerEntry.trader_id == trader.id))
    db.execute(delete(CreditScore).where(CreditScore.trader_id == trader.id))
    db.execute(delete(LoanOffer).where(LoanOffer.trader_id == trader.id))
    db.execute(delete(AnomalyFlag).where(AnomalyFlag.trader_id == trader.id))
    db.execute(delete(Tip).where(Tip.trader_id == trader.id))
    db.execute(delete(StatementLine).where(StatementLine.trader_id == trader.id))
    db.execute(delete(StatementImport).where(StatementImport.trader_id == trader.id))
    if include_sms:
        db.execute(delete(SmsMessage).where(SmsMessage.phone == trader.phone))
    db.flush()


def recording_dates(today: date, profile: str) -> list[date]:
    start = today - timedelta(days=25)
    recent: list[date] = []
    cursor = start
    while cursor < today:
        recent.append(cursor)
        cursor += timedelta(days=1)
    if profile == "sparse":
        return recent[::4]
    window_start = today - timedelta(days=29)
    year, month = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
    older: list[date] = []
    cursor = date(year, month, 1)
    while cursor.month == month:
        if cursor < window_start:
            older.append(cursor)
        cursor += timedelta(days=1)
    return sorted(set(recent + older))


def _amount(day: date, salt: int, low: int, span: int) -> Decimal:
    value = low + ((day.toordinal() * 17 + salt) % span)
    return Decimal(value)


def rebuild_books(db: Session, user: User, spec: dict, *, include_sms: bool = False) -> None:
    today = clock.today()
    clear_activity(db, user, include_sms=include_sms)
    user.score_share_consent = bool(spec.get("consent"))
    user.consent_at = clock.now() if user.score_share_consent else None
    user.created_at = datetime.combine(today - timedelta(days=120), datetime.min.time(), tzinfo=clock.LUSAKA)
    items = ITEMS.get(user.business_type or "", ["goods"])
    dates = recording_dates(today, spec.get("profile") or "steady")
    for day in dates:
        item = items[day.toordinal() % len(items)]
        sale = _amount(day, salt=3, low=140, span=220)
        db.add(
            LedgerEntry(
                trader_id=user.id,
                entry_type="sale",
                item=item,
                amount=sale,
                occurred_on=day,
                source="seed",
                raw_text=f"seed {item} {sale}",
                confidence=Decimal("1.0000"),
                parser="seed",
                external_ref=f"seed-{day.isoformat()}-sale",
            )
        )
        if day.toordinal() % 2 == 0:
            cost = _amount(day, salt=11, low=30, span=70)
            db.add(
                LedgerEntry(
                    trader_id=user.id,
                    entry_type="expense",
                    item="stock",
                    amount=cost,
                    occurred_on=day,
                    source="seed",
                    raw_text=f"seed stock {cost}",
                    confidence=Decimal("1.0000"),
                    parser="seed",
                    external_ref=f"seed-{day.isoformat()}-expense",
                )
            )
    db.flush()
    if spec.get("anomaly"):
        sale_rows = db.scalars(
            select(LedgerEntry)
            .where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale")
            .order_by(LedgerEntry.occurred_on.desc())
        ).all()
        seen: list[date] = []
        for row in sale_rows:
            if row.occurred_on not in seen:
                seen.append(row.occurred_on)
            if len(seen) <= 3:
                row.amount = Decimal("15.00")
                row.item = "repair"
        if seen:
            day = seen[0]
            db.add(
                LedgerEntry(
                    trader_id=user.id,
                    entry_type="sale",
                    item="repair",
                    amount=Decimal("15.00"),
                    occurred_on=day,
                    source="seed",
                    raw_text="seed duplicate",
                    confidence=Decimal("1.0000"),
                    parser="seed",
                    external_ref=f"seed-{day.isoformat()}-dup",
                )
            )
        db.flush()
    if spec.get("pay_previous_tax"):
        period = fast_forward(db, user, notify=False)
        if period.status != "paid" and period.estimated_tax >= 0:
            pay_period(db, user, period, notify=False)
    scan_trader(db, user, today)
    score = recompute(db, user, today)
    if spec.get("offer") and user.score_share_consent:
        _ensure_offer(db, user, float(score.score))
    send_sms(
        db,
        user.phone,
        "KwachaBook: welcome. Dial *384*65# to record a sale. SMS on this prototype is simulated.",
        user,
    )
    db.flush()


def _ensure_offer(db: Session, trader: User, score: float) -> LoanOffer | None:
    existing = db.scalar(select(LoanOffer).where(LoanOffer.trader_id == trader.id, LoanOffer.status == "offered"))
    if existing:
        return existing
    lender = db.scalar(select(User).where(User.email == LENDER["email"]))
    if lender is None:
        return None
    from app.services.scoring import compute_features
    import math

    features = compute_features(db, trader)
    turnover = Decimal(str(round(math.expm1(features["log_turnover_30"]), 2)))
    draft = lender_desk.propose(score, turnover)
    if draft is None:
        return None
    offer = LoanOffer(
        lender_id=lender.id,
        trader_id=trader.id,
        amount=draft.amount,
        interest_rate=draft.interest_rate,
        term_days=draft.term_days,
        status="offered",
        message=draft.message,
        simulated=True,
    )
    db.add(offer)
    db.flush()
    return offer


def upsert_user(db: Session, *, role: str, password: str, **fields) -> User:
    phone = fields["phone"]
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None and fields.get("email"):
        user = db.scalar(select(User).where(User.email == fields["email"]))
    if user is None:
        user = User(role=role, password_hash=hash_password(password), language="en", **fields)
        db.add(user)
        db.flush()
        return user
    user.role = role
    user.full_name = fields["full_name"]
    user.email = fields.get("email")
    user.business_name = fields.get("business_name")
    user.business_type = fields.get("business_type")
    user.area = fields.get("area")
    user.district = fields.get("district")
    user.tpin = fields.get("tpin")
    if fields.get("tax_regime"):
        user.tax_regime = fields["tax_regime"]
    db.flush()
    return user
