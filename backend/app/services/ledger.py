from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LedgerEntry, User
from app.money import format_kwacha, money_str, q2
from app.services.messages import send_sms
from app.services.parser import parse_message


def add_entry(
    db: Session,
    trader: User,
    *,
    entry_type: str,
    item: str,
    amount: Decimal,
    occurred_on: date,
    source: str,
    raw_text: str | None = None,
    confidence: Decimal | None = None,
    parser: str | None = None,
    external_ref: str | None = None,
) -> LedgerEntry:
    row = LedgerEntry(
        trader_id=trader.id,
        entry_type=entry_type,
        item=item.strip().lower()[:160] or "general",
        amount=q2(amount),
        occurred_on=occurred_on,
        source=source,
        raw_text=raw_text,
        confidence=confidence,
        parser=parser,
        external_ref=external_ref,
    )
    db.add(row)
    db.flush()
    return row


CASH_SOURCES = {"ussd", "sms", "voice", "manual", "seed"}
CHANNEL_LABELS = {"zamtel": "Zamtel Money", "mtn": "MTN MoMo", "airtel": "Airtel Money"}
CASH_LABELS = {"ussd": "USSD", "sms": "SMS", "voice": "Voice", "manual": "Typed", "seed": "Opening book"}


def capture_kind(source: str) -> str:
    if source == "momo":
        return "auto"
    if source == "statement":
        return "statement"
    if source == "seed":
        return "seed"
    return "cash"


def capture_label(row: LedgerEntry) -> str:
    kind = capture_kind(row.source)
    channel = CHANNEL_LABELS.get(row.channel or "", "")
    simulated = " · simulated" if row.payment_simulated else ""
    if kind == "auto":
        return f"Auto-captured · {channel or 'mobile money'}{simulated}"
    if kind == "cash":
        base = f"Cash · {CASH_LABELS.get(row.source, row.source.upper())}"
        if row.verified and channel:
            return f"{base} · confirmed by {channel}{simulated}"
        return base
    if kind == "statement":
        if row.verified and channel:
            return f"Statement import · confirmed by {channel}{simulated}"
        return "Statement import"
    return "Opening book"


def entry_payload(row: LedgerEntry) -> dict:
    return {
        "id": str(row.id),
        "entry_type": row.entry_type,
        "item": row.item,
        "amount": money_str(row.amount),
        "currency": row.currency,
        "occurred_on": row.occurred_on.isoformat(),
        "source": row.source,
        "raw_text": row.raw_text,
        "confidence": money_str(row.confidence) if row.confidence is not None else None,
        "parser": row.parser,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "channel": row.channel,
        "payer_ref": row.payer_ref,
        "verified": bool(row.verified),
        "payment_simulated": bool(row.payment_simulated),
        "capture": capture_kind(row.source),
        "capture_label": capture_label(row),
    }


def sales_by_capture(db: Session, trader_id, start: date, end: date) -> dict:
    rows = db.scalars(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader_id,
            LedgerEntry.entry_type == "sale",
            LedgerEntry.occurred_on >= start,
            LedgerEntry.occurred_on <= end,
        )
    ).all()
    auto = Decimal("0.00")
    cash = Decimal("0.00")
    statement = Decimal("0.00")
    for row in rows:
        amount = q2(row.amount)
        if row.source == "momo":
            auto += amount
        elif row.source == "statement":
            statement += amount
        else:
            cash += amount
    return {"auto": q2(auto), "cash": q2(cash), "statement": q2(statement)}


def daily_summary_body(db: Session, trader: User, day: date) -> str:
    from app.services.forecast import projection_line

    sums = totals(db, trader.id, day, day)
    split = sales_by_capture(db, trader.id, day, day)
    count = db.scalar(
        select(func.count()).select_from(LedgerEntry).where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.occurred_on == day,
        )
    ) or 0
    return (
        f"KwachaBook {day:%d %b}: Sales {format_kwacha(sums['sales'])} "
        f"(auto {format_kwacha(split['auto'])}, cash {format_kwacha(split['cash'])}). "
        f"Costs {format_kwacha(sums['expenses'])}. Net {format_kwacha(sums['net'])}. "
        f"{count} entries today. {projection_line(db, trader)}"
    )


def totals(db: Session, trader_id, start: date, end: date) -> dict:
    def one(kind: str) -> Decimal:
        value = db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.trader_id == trader_id,
                LedgerEntry.entry_type == kind,
                LedgerEntry.occurred_on >= start,
                LedgerEntry.occurred_on <= end,
            )
        )
        return q2(value or 0)

    sales = one("sale")
    expenses = one("expense")
    return {"sales": sales, "expenses": expenses, "net": q2(sales - expenses)}


def ingest_text(
    db: Session,
    trader: User,
    text: str,
    *,
    source: str,
    today: date | None = None,
    replace_prefix: str | None = None,
    notify: bool = True,
) -> dict:
    from app.services import clock

    day = today or clock.today()
    if replace_prefix:
        db.query(LedgerEntry).filter(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.external_ref.like(f"{replace_prefix}%"),
        ).delete(synchronize_session=False)
        db.flush()
    parsed = parse_message(text, day)
    rows: list[LedgerEntry] = []
    for index, entry in enumerate(parsed.entries):
        rows.append(
            add_entry(
                db,
                trader,
                entry_type=entry.entry_type,
                item=entry.item,
                amount=entry.amount,
                occurred_on=entry.occurred_on,
                source=source,
                raw_text=text,
                confidence=entry.confidence,
                parser=parsed.parser,
                external_ref=f"{replace_prefix}-{index}" if replace_prefix else None,
            )
        )
    reply = None
    if notify:
        if rows:
            bits = [f"{row.entry_type} {row.item} {format_kwacha(row.amount)}" for row in rows[:4]]
            reply = send_sms(
                db,
                trader.phone,
                f"KwachaBook recorded {'; '.join(bits)}. Parser: {parsed.parser}.",
                trader,
            )
        else:
            reply = send_sms(
                db,
                trader.phone,
                "KwachaBook: no amount found. Try: sold tomatoes 450 or nagulisha tomato 450.",
                trader,
            )
    return {
        "parser": parsed.parser,
        "note": parsed.note,
        "entries": [entry_payload(row) for row in rows],
        "reply": reply.body if reply else None,
    }
