"""Mobile-money statement import for Airtel Money, MTN MoMo, and Zamtel."""

from __future__ import annotations

import csv
import io
import logging
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LedgerEntry, StatementImport, StatementLine, User
from app.money import money_str, q2
from app.services.ledger import add_entry

log = logging.getLogger("kwachabook.statements")
SAMPLE_DIR = Path(__file__).resolve().parent.parent / "samples" / "statements"

INFLOW = {"received", "receive", "credit", "cashin", "cash in", "deposit", "incoming", "customer"}
OUTFLOW = {"sent", "send", "debit", "cashout", "cash out", "withdraw", "withdrawal", "airtime", "fee", "bill", "payment sent"}
STOP = {
    "customer",
    "payment",
    "purchase",
    "from",
    "the",
    "and",
    "for",
    "cash",
    "received",
    "sent",
    "money",
    "mobile",
    "transfer",
}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def detect_provider(headers: list[str]) -> str:
    blob = " | ".join(_norm(header) for header in headers)
    scores = {
        "airtel": sum(phrase in blob for phrase in ("transaction id", "narrative", "amount zmw")),
        "mtn": sum(phrase in blob for phrase in ("money in", "money out", "fees")),
        "zamtel": sum(phrase in blob for phrase in ("credit zmw", "debit zmw", "service")),
    }
    provider = max(scores, key=scores.get)
    if scores[provider] < 2:
        raise ValueError(
            "Could not tell whether this is an Airtel Money, MTN MoMo, or Zamtel statement. "
            "Use one of the sample CSV files as a guide."
        )
    return provider


def _parse_date(raw: str):
    text = (raw or "").strip()
    if not text:
        return None
    if re.match(r"\d{4}-\d{2}-\d{2}", text):
        text = text[:10]
        return datetime.strptime(text, "%Y-%m-%d").date()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y"):
        try:
            return datetime.strptime(text[:11].strip(), fmt).date()
        except ValueError:
            continue
    return None


def _decimal(raw: str) -> Decimal:
    text = (raw or "").strip().replace(",", "")
    if not text or text in {"-", "—"}:
        return Decimal("0.00")
    try:
        return q2(text)
    except Exception:
        return Decimal("0.00")


def _item(narrative: str, category: str) -> str:
    tokens = [token for token in re.findall(r"[a-z]+", narrative.lower()) if token not in STOP and len(token) > 2]
    if tokens:
        return " ".join(tokens[:3])[:160]
    return "customer receipt" if category == "sale" else "mobile money cost"


def _categorise_rules(direction: str, narrative: str) -> tuple[str, str, Decimal]:
    blob = _norm(narrative)
    if any(word in blob for word in ("airtime", "fee", "charges", "withdraw")):
        return "expense", _item(narrative, "expense"), Decimal("0.8000")
    if direction == "in":
        return "sale", _item(narrative, "sale"), Decimal("0.8600")
    return "expense", _item(narrative, "expense"), Decimal("0.8600")


def _maybe_llm(rows: list[dict]) -> dict[int, dict] | None:
    if not settings.llm_uses_openai or not rows:
        return None
    import json

    import httpx

    preview = [
        {"i": index, "direction": row["direction"], "narrative": row["narrative"], "amount": str(row["amount"])}
        for index, row in enumerate(rows[:40])
    ]
    try:
        response = httpx.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.openai_key}"},
            json={
                "model": settings.openai_chat_model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": "Categorise mobile-money lines for a Zambian informal trader. "
                        "Return JSON {\"rows\":[{\"i\":number,\"category\":\"sale\"|\"expense\",\"item\":string}]}. "
                        "Customer receipts are sales. Airtime, fees, stock, rent, and withdrawals are expenses.",
                    },
                    {"role": "user", "content": json.dumps(preview)},
                ],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        data = json.loads(response.json()["choices"][0]["message"]["content"])
        found = {}
        for item in data.get("rows") or []:
            if item.get("category") in {"sale", "expense"}:
                found[int(item["i"])] = {"category": item["category"], "item": str(item.get("item") or "general")[:160]}
        return found or None
    except Exception as exc:  # noqa: BLE001
        log.warning("statement llm failed (%s)", type(exc).__name__)
        return None


def _rows_from_csv(text: str) -> tuple[str, list[dict]]:
    sample = text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(sample))
    if not reader.fieldnames:
        raise ValueError("The CSV has no header row.")
    provider = detect_provider(list(reader.fieldnames))
    parsed: list[dict] = []
    for index, raw in enumerate(reader, start=1):
        lowered = {_norm(key): (value or "").strip() for key, value in raw.items() if key}
        occurred = _parse_date(
            lowered.get("date")
            or lowered.get("transaction date")
            or lowered.get("datetime")
            or lowered.get("date time")
            or ""
        )
        narrative = (
            lowered.get("narrative")
            or lowered.get("details")
            or lowered.get("description")
            or lowered.get("service")
            or ""
        )
        external = (
            lowered.get("transaction id")
            or lowered.get("reference")
            or lowered.get("txn ref")
            or f"{provider}-{index}"
        )[:80]
        if provider == "mtn":
            money_in = _decimal(lowered.get("money in", ""))
            money_out = _decimal(lowered.get("money out", ""))
            if money_in <= 0 and money_out <= 0:
                continue
            direction = "in" if money_in > money_out else "out"
            amount = money_in if direction == "in" else money_out
        elif provider == "zamtel":
            credit = _decimal(lowered.get("credit zmw", ""))
            debit = _decimal(lowered.get("debit zmw", ""))
            if credit <= 0 and debit <= 0:
                continue
            direction = "in" if credit > debit else "out"
            amount = credit if direction == "in" else debit
        else:
            amount = _decimal(lowered.get("amount zmw") or lowered.get("amount") or "")
            if amount <= 0:
                continue
            kind = _norm(lowered.get("type", ""))
            direction = "in" if any(word in kind for word in INFLOW) or "receiv" in kind else "out"
            if any(word in kind for word in ("sent", "debit", "out", "withdraw")):
                direction = "out"
        if occurred is None or amount <= 0:
            continue
        parsed.append(
            {
                "occurred_on": occurred,
                "amount": amount,
                "direction": direction,
                "narrative": narrative[:500],
                "external_ref": external,
            }
        )
    return provider, parsed


def _find_external(db: Session, trader: User, provider: str, external_ref: str) -> LedgerEntry | None:
    """A provider transaction already booked by the collection webhook."""
    refs = [external_ref, f"{provider}:{external_ref}", f"stmt-{provider}-{external_ref}"]
    return db.scalar(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.external_ref.in_([ref[:80] for ref in refs]),
        )
    )


def _find_match(db: Session, trader: User, row: dict, category: str, used: set) -> LedgerEntry | None:
    candidates = db.scalars(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.occurred_on == row["occurred_on"],
            LedgerEntry.entry_type == category,
            LedgerEntry.source != "statement",
        )
    ).all()
    best = None
    best_gap = None
    for entry in candidates:
        if entry.id in used:
            continue
        gap = abs(q2(entry.amount) - row["amount"])
        if gap <= Decimal("1.00") and (best_gap is None or gap < best_gap):
            best = entry
            best_gap = gap
    return best


def import_statement_text(db: Session, trader: User, text: str, filename: str) -> dict:
    provider, rows = _rows_from_csv(text)
    llm = _maybe_llm(rows)
    batch = StatementImport(trader_id=trader.id, provider=provider, filename=filename[:200], row_count=len(rows))
    db.add(batch)
    db.flush()
    used: set = set()
    imported = 0
    duplicates = 0
    for index, row in enumerate(rows):
        if db.scalar(
            select(StatementLine.id).where(
                StatementLine.trader_id == trader.id,
                StatementLine.external_ref == row["external_ref"],
                StatementLine.provider == provider,
            )
        ):
            duplicates += 1
            continue
        category, item, confidence = _categorise_rules(row["direction"], row["narrative"])
        parser_name = "rules"
        if llm and index in llm:
            category = llm[index]["category"]
            item = llm[index]["item"] or item
            confidence = Decimal("0.9300")
            parser_name = "llm"
        match = _find_external(db, trader, provider, row["external_ref"]) or _find_match(db, trader, row, category, used)
        ledger_id = None
        matched_id = None
        status = "imported"
        if match is not None:
            used.add(match.id)
            matched_id = match.id
            status = "duplicate"
            duplicates += 1
        else:
            entry = add_entry(
                db,
                trader,
                entry_type=category,
                item=item,
                amount=row["amount"],
                occurred_on=row["occurred_on"],
                source="statement",
                raw_text=f"{provider}: {row['narrative']}",
                confidence=confidence,
                parser=parser_name,
                external_ref=f"stmt-{provider}-{row['external_ref']}"[:80],
            )
            ledger_id = entry.id
            imported += 1
        db.add(
            StatementLine(
                import_id=batch.id,
                trader_id=trader.id,
                provider=provider,
                external_ref=row["external_ref"],
                occurred_on=row["occurred_on"],
                amount=row["amount"],
                direction=row["direction"],
                narrative=row["narrative"],
                category=category,
                item=item,
                confidence=confidence,
                parser=parser_name,
                status=status,
                ledger_entry_id=ledger_id,
                matched_entry_id=matched_id,
            )
        )
    batch.imported_count = imported
    batch.duplicate_count = duplicates
    db.flush()
    report = public_comparison(db, trader)
    return {
        "provider": provider,
        "filename": filename,
        "rows": len(rows),
        "imported": imported,
        "duplicates": duplicates,
        "parser": "llm" if llm else "rules",
        "comparison": report,
        "note": "Imported lines join the ledger. A line that matches a sale or cost you already typed is linked, not counted twice.",
    }


def comparison(db: Session, trader: User, today=None) -> dict:
    from datetime import timedelta

    from app.services import clock

    today = today or clock.today()
    start = today - timedelta(days=29)
    declared = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.trader_id == trader.id,
                LedgerEntry.entry_type == "sale",
                LedgerEntry.source != "statement",
                LedgerEntry.occurred_on >= start,
                LedgerEntry.occurred_on <= today,
            )
        )
        or 0
    )
    evidence = q2(
        db.scalar(
            select(func.coalesce(func.sum(StatementLine.amount), 0)).where(
                StatementLine.trader_id == trader.id,
                StatementLine.category == "sale",
                StatementLine.direction == "in",
                StatementLine.occurred_on >= start,
                StatementLine.occurred_on <= today,
            )
        )
        or 0
    )
    matched_ids = [
        row
        for row in db.scalars(
            select(StatementLine.matched_entry_id).where(
                StatementLine.trader_id == trader.id,
                StatementLine.status == "duplicate",
                StatementLine.category == "sale",
                StatementLine.matched_entry_id.is_not(None),
                StatementLine.occurred_on >= start,
                StatementLine.occurred_on <= today,
            )
        ).all()
        if row is not None
    ]
    if matched_ids:
        matched = q2(
            db.scalar(
                select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.id.in_(matched_ids))
            )
            or 0
        )
    else:
        matched = Decimal("0.00")
    if declared > 0:
        rate = float(min(Decimal("1"), matched / declared))
    else:
        rate = 0.0
    return {
        "window_days": 30,
        "declared_sales": money_str(declared),
        "mobile_money_evidence": money_str(evidence),
        "matched_sales": money_str(matched),
        "match_rate": round(rate, 4),
        "declared_decimal": declared,
        "evidence_decimal": evidence,
        "note": "Declared sales are what you recorded yourself. Mobile-money evidence is customer receipts on imported statements. Match rate is the share of declared sales that line up with a statement.",
    }


def match_rate_for(db: Session, trader: User, today=None) -> float:
    return float(comparison(db, trader, today)["match_rate"])


def public_comparison(db: Session, trader: User) -> dict:
    data = comparison(db, trader)
    data.pop("declared_decimal", None)
    data.pop("evidence_decimal", None)
    return data
