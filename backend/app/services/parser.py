from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.money import q2
from app.providers import llm_parse_entries

SALE_WORDS = {
    "sold",
    "sale",
    "sell",
    "selling",
    "nagulisha",
    "ndagulisha",
    "nashitisha",
    "nalishitisha",
    "ndagulitsa",
    "nagulitsa",
    "tagulitsa",
    "wagulitsa",
    "kugulitsa",
    "ukushitisha",
    "ukugulisha",
    "gulisha",
    "gulitsa",
}
EXPENSE_WORDS = {
    "bought",
    "buy",
    "buying",
    "expense",
    "expenses",
    "spent",
    "paid",
    "pay",
    "stock",
    "rent",
    "purchase",
    "purchased",
    "transport",
    "airtime",
    "nashita",
    "nalishita",
    "ndagula",
    "nagula",
    "tagula",
    "wagula",
    "kugula",
    "ukushita",
    "ukugula",
    "gula",
}
FILLER = {
    "a",
    "an",
    "the",
    "for",
    "of",
    "some",
    "my",
    "me",
    "i",
    "on",
    "to",
    "from",
    "today",
    "lelo",
    "lero",
    "yesterday",
    "mailo",
    "dzulo",
    "kwacha",
    "zmw",
}
YESTERDAY = {"yesterday", "dzulo", "mailo"}
TODAY_WORDS = {"today", "lelo", "lero"}
VERBS = SALE_WORDS | EXPENSE_WORDS
SPLIT = re.compile(r",|;|\n|\band\b|\bna\b|\belyo\b|\bndipo\b", re.IGNORECASE)
AMOUNT_RE = re.compile(
    r"(?<!\d)(?:(?<![a-z])k\s*)?(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)(?!\d)",
    re.IGNORECASE,
)
VERB_SPLIT = re.compile(
    r"(?=(?:sold|sale|sell|selling|bought|buy|buying|spent|paid|nagulisha|ndagulisha|"
    r"nashitisha|ndagulitsa|nagulitsa|ndagula|nagula|nashita|gulisha|gulitsa)\b)",
    re.IGNORECASE,
)


@dataclass
class ParsedEntry:
    entry_type: str
    item: str
    amount: Decimal
    occurred_on: date
    confidence: Decimal


@dataclass
class ParseResult:
    entries: list[ParsedEntry]
    parser: str
    note: str


def _protect_thousands(text: str) -> str:
    previous = None
    current = text
    while previous != current:
        previous = current
        current = re.sub(r"(\d),(\d{3})\b", r"\1\2", current)
    return current


def _clauses(text: str) -> list[str]:
    protected = _protect_thousands(text)
    parts: list[str] = []
    for chunk in SPLIT.split(protected):
        bits = [bit.strip() for bit in VERB_SPLIT.split(chunk) if bit and bit.strip()]
        parts.extend(bits or [])
    return parts


def _amount_from(clause: str) -> tuple[Decimal | None, str]:
    match = AMOUNT_RE.search(clause)
    if not match:
        return None, clause
    token = match.group(1).replace(",", "")
    try:
        amount = q2(token)
    except Exception:
        return None, clause
    if amount <= 0 or amount > Decimal("1000000"):
        return None, clause
    rest = (clause[: match.start()] + " " + clause[match.end() :]).strip()
    return amount, rest


def _parse_clause(clause: str, default_day: date) -> ParsedEntry | None:
    raw = clause.strip().lower()
    if not raw:
        return None
    occurred = default_day
    tokens_for_date = re.findall(r"[a-z]+", raw)
    if any(token in YESTERDAY for token in tokens_for_date):
        occurred = default_day - timedelta(days=1)
    amount, rest = _amount_from(raw)
    if amount is None:
        return None
    tokens = re.findall(r"[a-z]+", rest)
    kind = None
    for token in tokens:
        if token in SALE_WORDS:
            kind = "sale"
        elif token in EXPENSE_WORDS:
            kind = "expense"
    confidence = Decimal("0.9000") if kind else Decimal("0.5500")
    if kind is None:
        kind = "sale"
    item_tokens = [
        token
        for token in tokens
        if token not in VERBS and token not in FILLER and token not in YESTERDAY and token not in TODAY_WORDS
    ]
    item = " ".join(item_tokens).strip()
    if not item and "stock" in tokens:
        item = "stock"
    if not item:
        item = "stock" if kind == "expense" else "general"
        confidence = min(confidence, Decimal("0.5000"))
    return ParsedEntry(kind, item[:160], amount, occurred, confidence)


def rules_parse(text: str, today: date) -> ParseResult:
    entries = []
    for clause in _clauses(text or ""):
        parsed = _parse_clause(clause, today)
        if parsed:
            entries.append(parsed)
    return ParseResult(entries=entries, parser="rules", note="Deterministic rules parser. No external model was called.")


def _from_llm(raw_entries: list[dict], today: date) -> list[ParsedEntry]:
    parsed: list[ParsedEntry] = []
    for item in raw_entries:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type") or "").lower()
        if kind not in {"sale", "expense"}:
            continue
        try:
            amount = q2(item.get("amount"))
        except Exception:
            continue
        if amount <= 0 or amount > Decimal("1000000"):
            continue
        name = str(item.get("item") or "general").strip().lower()[:160] or "general"
        occurred = today
        raw_date = str(item.get("date") or "")
        try:
            year, month, day = [int(part) for part in raw_date[:10].split("-")]
            occurred = date(year, month, day)
        except Exception:
            occurred = today
        try:
            confidence = q2(item.get("confidence") or "0.80")
        except Exception:
            confidence = Decimal("0.8000")
        if confidence > 1:
            confidence = Decimal("1.0000")
        if confidence < 0:
            confidence = Decimal("0.0000")
        parsed.append(ParsedEntry(kind, name, amount, occurred, confidence.quantize(Decimal("0.0001"))))
    return parsed


def parse_message(text: str, today: date) -> ParseResult:
    llm_raw = llm_parse_entries(text, today.isoformat())
    if llm_raw:
        entries = _from_llm(llm_raw, today)
        if entries:
            return ParseResult(entries=entries, parser="llm", note="Parsed by the configured language model.")
    return rules_parse(text, today)
