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
    }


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
