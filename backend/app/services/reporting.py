from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounts import MWILA_PHONE
from app.models import AnomalyFlag, AuditLog, LoanOffer, Payment, TaxPeriod, TaxRate, Tip, User, UssdSession
from app.money import money_str, q2
from app.services import clock
from app.services.anomalies import flag_payload
from app.services.ledger import entry_payload, totals
from app.services.scoring import latest_score, recompute, score_payload
from app.services.tax import ensure_tax_policy, period_payload, running_preview
from app.models import LedgerEntry


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def user_public(user: User) -> dict:
    return {
        "id": str(user.id),
        "role": user.role,
        "full_name": user.full_name,
        "phone": user.phone,
        "email": user.email,
        "tpin": user.tpin,
        "business_name": user.business_name,
        "business_type": user.business_type,
        "area": user.area,
        "district": user.district,
        "score_share_consent": user.score_share_consent,
        "tax_regime": user.tax_regime,
    }


def offer_payload(row: LoanOffer) -> dict:
    return {
        "id": str(row.id),
        "lender_id": str(row.lender_id),
        "trader_id": str(row.trader_id),
        "amount": money_str(row.amount),
        "interest_rate": money_str(row.interest_rate),
        "interest_percent": f"{q2(Decimal(row.interest_rate) * Decimal('100')):.2f}",
        "term_days": row.term_days,
        "status": row.status,
        "message": row.message,
        "simulated": row.simulated,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def trader_overview(db: Session, user: User) -> dict:
    today = clock.today()
    day = totals(db, user.id, today, today)
    score = latest_score(db, user) or recompute(db, user, today)
    daily = []
    for offset in range(13, -1, -1):
        cursor = today.fromordinal(today.toordinal() - offset)
        sums = totals(db, user.id, cursor, cursor)
        daily.append(
            {
                "date": cursor.isoformat(),
                "sales": float(sums["sales"]),
                "expenses": float(sums["expenses"]),
            }
        )
    monthly = []
    year, month = today.year, today.month
    for _ in range(6):
        start = date(year, month, 1)
        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)
        end = next_month.fromordinal(next_month.toordinal() - 1)
        if end > today and (year, month) == (today.year, today.month):
            end = today
        sums = totals(db, user.id, start, end)
        monthly.append({"year": year, "month": month, "sales": float(sums["sales"]), "expenses": float(sums["expenses"])})
        year, month = _shift_month(year, month, -1)
    monthly.reverse()
    entries = db.scalars(
        select(LedgerEntry).where(LedgerEntry.trader_id == user.id).order_by(LedgerEntry.occurred_on.desc(), LedgerEntry.created_at.desc()).limit(8)
    ).all()
    tips = db.scalars(select(Tip).where(Tip.trader_id == user.id).order_by(Tip.created_at.desc()).limit(3)).all()
    flags = db.scalars(
        select(AnomalyFlag).where(AnomalyFlag.trader_id == user.id, AnomalyFlag.status == "open").order_by(AnomalyFlag.created_at.desc())
    ).all()
    offers = db.scalars(select(LoanOffer).where(LoanOffer.trader_id == user.id).order_by(LoanOffer.created_at.desc())).all()
    periods = db.scalars(
        select(TaxPeriod).where(TaxPeriod.trader_id == user.id).order_by(TaxPeriod.year.desc(), TaxPeriod.month.desc())
    ).all()
    payments = db.scalars(select(Payment).where(Payment.trader_id == user.id).order_by(Payment.created_at.desc()).limit(12)).all()
    month_start = date(today.year, today.month, 1)
    month_totals = totals(db, user.id, month_start, today)
    from app.services.collections import list_wallets, wallet_payload
    from app.services.ledger import sales_by_capture

    today_split = sales_by_capture(db, user.id, today, today)
    month_split = sales_by_capture(db, user.id, month_start, today)
    return {
        "trader": user_public(user),
        "today": {key: money_str(value) for key, value in day.items()},
        "month": {key: money_str(value) for key, value in month_totals.items()},
        "tax_preview": running_preview(db, user),
        "tax_periods": [period_payload(row) for row in periods],
        "score": score_payload(score),
        "daily": daily,
        "monthly": monthly,
        "recent_entries": [entry_payload(row) for row in entries],
        "tips": [
            {"id": str(tip.id), "body": tip.body, "source": tip.source, "created_at": tip.created_at.isoformat() if tip.created_at else None}
            for tip in tips
        ],
        "anomalies": [flag_payload(row) for row in flags],
        "offers": [offer_payload(row) for row in offers],
        "payments": [
            {
                "id": str(row.id),
                "amount": money_str(row.amount),
                "reference": row.reference,
                "provider": row.provider,
                "status": row.status,
                "simulated": row.simulated,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in payments
        ],
        "capture": {
            "today": {key: money_str(value) for key, value in today_split.items()},
            "month": {key: money_str(value) for key, value in month_split.items()},
        },
        "wallets": [wallet_payload(row) for row in list_wallets(db, user)],
        "is_demo_trader": user.phone == MWILA_PHONE,
        "forecast": __import__("app.services.forecast", fromlist=["forecast_for"]).forecast_for(db, user, 30),
        "mobile_money": __import__("app.services.statements", fromlist=["public_comparison"]).public_comparison(db, user),
    }


def area_stats(db: Session) -> list[dict]:
    today = clock.today()
    start = date(today.year, today.month, 1)
    traders = db.scalars(select(User).where(User.role == "trader")).all()
    buckets: dict[str, dict] = {}
    for trader in traders:
        area = trader.area or "Unspecified"
        bucket = buckets.setdefault(
            area,
            {"area": area, "traders": 0, "turnover": Decimal("0.00"), "scores": [], "tax_paid": 0},
        )
        bucket["traders"] += 1
        sums = totals(db, trader.id, start, today)
        bucket["turnover"] += sums["sales"]
        score = latest_score(db, trader)
        if score:
            bucket["scores"].append(float(score.score))
        paid = db.scalar(
            select(func.count()).select_from(TaxPeriod).where(TaxPeriod.trader_id == trader.id, TaxPeriod.status == "paid")
        )
        if paid:
            bucket["tax_paid"] += 1
    rows = []
    for bucket in buckets.values():
        scores = bucket.pop("scores")
        rows.append(
            {
                "area": bucket["area"],
                "traders": bucket["traders"],
                "turnover": money_str(bucket["turnover"]),
                "average_score": round(sum(scores) / len(scores), 1) if scores else None,
                "traders_with_sample_tax_paid": bucket["tax_paid"],
            }
        )
    rows.sort(key=lambda item: item["area"])
    return rows


def admin_overview(db: Session) -> dict:
    today = clock.today()
    policy = ensure_tax_policy(db)
    rate = policy["turnover"]
    vat = policy["vat"]
    setting = policy["setting"]
    paid = db.scalars(select(TaxPeriod).where(TaxPeriod.status == "paid").order_by(TaxPeriod.paid_at.desc())).all()
    compliant = []
    for period in paid:
        trader = db.get(User, period.trader_id)
        if trader is None:
            continue
        compliant.append(
            {
                "trader_id": str(trader.id),
                "name": trader.full_name,
                "area": trader.area,
                "business_type": trader.business_type,
                "year": period.year,
                "month": period.month,
                "turnover": money_str(period.turnover),
                "estimated_tax": money_str(period.estimated_tax),
                "payment_ref": period.payment_ref,
                "paid_at": period.paid_at.isoformat() if period.paid_at else None,
                "simulated": True,
            }
        )
    flags = db.scalars(select(AnomalyFlag).where(AnomalyFlag.status == "open").order_by(AnomalyFlag.created_at.desc())).all()
    flag_rows = []
    for flag in flags:
        trader = db.get(User, flag.trader_id)
        flag_rows.append(flag_payload(flag, trader))
    audits = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(40)).all()
    sessions = db.scalar(select(func.count()).select_from(UssdSession).where(UssdSession.status == "active")) or 0
    traders = db.scalar(select(func.count()).select_from(User).where(User.role == "trader")) or 0
    return {
        "as_of": today.isoformat(),
        "trader_count": int(traders),
        "active_ussd_sessions": int(sessions),
        "tax_rate": {
            "rate_percent": f"{q2(Decimal(rate.rate) * Decimal('100')):.2f}",
            "label": rate.label,
            "name": rate.name,
            "vat_rate_percent": f"{q2(Decimal(vat.rate) * Decimal('100')):.2f}",
            "vat_label": vat.label,
            "vat_threshold_annual": money_str(setting.vat_threshold_annual),
            "threshold_label": setting.threshold_label,
        },
        "compliant_traders": compliant,
        "areas": area_stats(db),
        "anomalies": flag_rows,
        "audit": [
            {
                "id": str(row.id),
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "details": row.details,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in audits
        ],
        "note": "Area figures are aggregated. Names appear only on the compliant list and open review flags.",
    }
