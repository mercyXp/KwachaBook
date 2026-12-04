from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnomalyFlag, LedgerEntry, User
from app.money import format_kwacha, q2
from app.services import clock


def sales_drop(daily: list[tuple], ) -> dict | None:
    if len(daily) < 10:
        return None
    values = [float(amount) for _, amount in daily]
    recent = values[-3:]
    prior = values[:-3]
    if len(prior) < 7:
        return None
    median = float(np.median(prior))
    if median < 30:
        return None
    recent_avg = sum(recent) / len(recent)
    ratio = recent_avg / median
    prior_arr = np.array(prior, dtype=float)
    # A perfectly flat history has no scale, so the forest cannot separate a drop.
    # A fixed one-kwacha ripple gives it a scale without changing the median story.
    if float(np.std(prior_arr)) < 1:
        prior_arr = prior_arr + np.linspace(-2, 2, len(prior_arr))
    model = IsolationForest(random_state=2026, contamination=0.12, n_estimators=120)
    model.fit(prior_arr.reshape(-1, 1))
    prediction = int(model.predict(np.array([[recent_avg]], dtype=float))[0])
    if ratio < 0.45 and (prediction == -1 or ratio < 0.35):
        return {
            "ratio": round(ratio, 4),
            "median": round(median, 2),
            "recent_average": round(recent_avg, 2),
            "isolation_forest": prediction == -1,
        }
    return None


def _upsert(db: Session, trader: User, kind: str, severity: str, title: str, detail: str, metric: dict) -> AnomalyFlag:
    existing = db.scalar(
        select(AnomalyFlag).where(
            AnomalyFlag.trader_id == trader.id,
            AnomalyFlag.kind == kind,
            AnomalyFlag.status == "open",
        )
    )
    if existing:
        existing.severity = severity
        existing.title = title
        existing.detail = detail
        existing.metric = metric
        db.flush()
        return existing
    row = AnomalyFlag(
        trader_id=trader.id,
        kind=kind,
        severity=severity,
        title=title,
        detail=detail,
        metric=metric,
        status="open",
    )
    db.add(row)
    db.flush()
    return row


def scan_trader(db: Session, trader: User, today=None) -> list[AnomalyFlag]:
    today = today or clock.today()
    start = today - timedelta(days=45)
    rows = db.execute(
        select(LedgerEntry.occurred_on, func.coalesce(func.sum(LedgerEntry.amount), 0))
        .where(
            LedgerEntry.trader_id == trader.id,
            LedgerEntry.entry_type == "sale",
            LedgerEntry.occurred_on >= start,
            LedgerEntry.occurred_on <= today,
        )
        .group_by(LedgerEntry.occurred_on)
        .order_by(LedgerEntry.occurred_on)
    ).all()
    daily = [(day, q2(amount)) for day, amount in rows]
    flags: list[AnomalyFlag] = []
    drop = sales_drop(daily)
    if drop:
        flags.append(
            _upsert(
                db,
                trader,
                "sales_drop",
                "high" if drop["ratio"] < 0.25 else "medium",
                "Sudden drop in declared sales",
                (
                    f"Recent daily sales average {format_kwacha(drop['recent_average'])}, "
                    f"against a usual {format_kwacha(drop['median'])}. "
                    "This can be a slow patch or missing entries. It is a review flag, not a finding of wrongdoing."
                ),
                drop,
            )
        )
    duplicates = db.execute(
        select(
            LedgerEntry.occurred_on,
            LedgerEntry.entry_type,
            func.lower(LedgerEntry.item),
            LedgerEntry.amount,
            func.count(),
        )
        .where(LedgerEntry.trader_id == trader.id)
        .group_by(LedgerEntry.occurred_on, LedgerEntry.entry_type, func.lower(LedgerEntry.item), LedgerEntry.amount)
        .having(func.count() > 1)
    ).all()
    if duplicates:
        day, kind, item, amount, count = duplicates[0]
        flags.append(
            _upsert(
                db,
                trader,
                "duplicate",
                "medium",
                "Possible double entry",
                (
                    f"{count} identical {kind} lines for {item} {format_kwacha(amount)} on {day.isoformat()}. "
                    "Check this is not the same sale recorded twice."
                ),
                {"count": int(count), "item": item, "amount": str(q2(amount)), "day": day.isoformat()},
            )
        )
    from app.services.statements import comparison

    report = comparison(db, trader, today)
    declared = report["declared_decimal"]
    evidence = report["evidence_decimal"]
    if evidence > 0 and declared >= Decimal("400") and declared > evidence * Decimal("1.8"):
        flags.append(
            _upsert(
                db,
                trader,
                "sales_gap",
                "medium",
                "Declared sales sit above mobile-money receipts",
                (
                    f"Self-declared sales are {format_kwacha(declared)} against {format_kwacha(evidence)} "
                    "of customer receipts on imported statements. This is a review flag, not a finding."
                ),
                {"declared": str(declared), "evidence": str(evidence), "direction": "declared_higher"},
            )
        )
    elif declared > 0 and evidence >= Decimal("400") and evidence > declared * Decimal("1.8"):
        flags.append(
            _upsert(
                db,
                trader,
                "sales_gap",
                "medium",
                "Mobile-money receipts sit above declared sales",
                (
                    f"Imported customer receipts are {format_kwacha(evidence)} against {format_kwacha(declared)} "
                    "declared. Some cash sales may be missing from the book. This is a review flag, not a finding."
                ),
                {"declared": str(declared), "evidence": str(evidence), "direction": "evidence_higher"},
            )
        )
    return flags


def scan_all(db: Session) -> int:
    traders = db.scalars(select(User).where(User.role == "trader")).all()
    count = 0
    for trader in traders:
        count += len(scan_trader(db, trader))
    return count


def flag_payload(row: AnomalyFlag, trader: User | None = None) -> dict:
    payload = {
        "id": str(row.id),
        "trader_id": str(row.trader_id),
        "kind": row.kind,
        "severity": row.severity,
        "title": row.title,
        "detail": row.detail,
        "metric": row.metric,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
    if trader is not None:
        payload["trader_name"] = trader.full_name
        payload["area"] = trader.area
        payload["business_type"] = trader.business_type
    return payload
