from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LedgerEntry, Tip, User
from app.money import format_kwacha, q2
from app.services import clock
from app.services.messages import send_sms
from app.services.scoring import compute_features

log = logging.getLogger("kwachabook.tips")


def _rules_tip(db: Session, user: User) -> str:
    today = clock.today()
    start = today - timedelta(days=29)
    features = compute_features(db, user, today)
    sales = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.trader_id == user.id,
                LedgerEntry.entry_type == "sale",
                LedgerEntry.occurred_on >= start,
                LedgerEntry.occurred_on <= today,
            )
        )
        or 0
    )
    expenses = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.trader_id == user.id,
                LedgerEntry.entry_type == "expense",
                LedgerEntry.occurred_on >= start,
                LedgerEntry.occurred_on <= today,
            )
        )
        or 0
    )
    top = db.execute(
        select(LedgerEntry.item, func.sum(LedgerEntry.amount).label("total"))
        .where(
            LedgerEntry.trader_id == user.id,
            LedgerEntry.entry_type == "sale",
            LedgerEntry.occurred_on >= start,
        )
        .group_by(LedgerEntry.item)
        .order_by(func.sum(LedgerEntry.amount).desc())
        .limit(1)
    ).first()
    days = int(features["days_recorded_30"])
    parts: list[str] = []
    if sales <= 0:
        parts.append("No sales are on the books for the last 30 days. A short USSD entry each evening keeps the record alive.")
    else:
        ratio = expenses / sales if sales else 0
        if ratio > Decimal("0.75"):
            parts.append(
                f"Costs are {format_kwacha(expenses)} against sales of {format_kwacha(sales)}. A smaller restock tomorrow may protect cash."
            )
        elif ratio < Decimal("0.15"):
            parts.append(
                f"Costs are only {format_kwacha(expenses)} next to sales of {format_kwacha(sales)}. Add stock and transport so profit is real."
            )
        if top:
            parts.append(f"{str(top[0]).capitalize()} led recent sales at {format_kwacha(top[1])}. Keep it where customers see it first.")
        if days >= 20:
            parts.append(f"You recorded {days} of the last 30 days. That steady habit is what a lender can read.")
        else:
            parts.append(f"Only {days} of the last 30 days have entries. Recording quiet days helps the score.")
    return " ".join(parts[:3])


def _maybe_llm(text: str) -> str | None:
    if not settings.llm_uses_openai:
        return None
    try:
        response = httpx.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.openai_key}"},
            json={
                "model": settings.openai_chat_model,
                "temperature": 0.3,
                "messages": [
                    {
                        "role": "system",
                        "content": "Rewrite the tip in warm, plain English for a Zambian market trader. Keep every number unchanged. Two short sentences. Do not invent figures.",
                    },
                    {"role": "user", "content": text},
                ],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        rewritten = response.json()["choices"][0]["message"]["content"].strip()
        return rewritten or None
    except Exception as exc:  # noqa: BLE001
        log.warning("tip llm failed (%s)", type(exc).__name__)
        return None


def generate_tip(db: Session, user: User, *, send: bool = True) -> Tip:
    rules = _rules_tip(db, user)
    rewritten = _maybe_llm(rules)
    source = "llm" if rewritten else "rules"
    body = rewritten or rules
    if source == "rules":
        body = body  # already grounded in the ledger
    tip = Tip(trader_id=user.id, body=body, source=source, sent_sms=send)
    db.add(tip)
    if send:
        prefix = "KwachaBook tip"
        engine = "rules assistant" if source == "rules" else "language model"
        send_sms(db, user.phone, f"{prefix} ({engine}): {body}", user)
    db.flush()
    return tip


def tip_payload(row: Tip) -> dict:
    return {
        "id": str(row.id),
        "body": row.body,
        "source": row.source,
        "sent_sms": row.sent_sms,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "note": "Built from this trader's own ledger. A language model rewrites it only when an API key is set.",
    }
