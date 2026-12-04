from __future__ import annotations

import calendar
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copy import SAMPLE_TAX_LABEL, SAMPLE_THRESHOLD_LABEL, SAMPLE_VAT_LABEL, SIMULATED_FILING, SIMULATED_MONEY, SMART_INVOICE_NOTE
from app.models import Filing, Payment, TaxPeriod, TaxRate, TaxSetting, User
from app.money import format_kwacha, money_str, q2
from app.providers import mobile_money, zra_filing
from app.services import clock
from app.services.audit import audit
from app.services.ledger import totals
from app.services.messages import send_sms


def previous_month(day: date) -> tuple[int, int]:
    if day.month == 1:
        return day.year - 1, 12
    return day.year, day.month - 1


def month_bounds(year: int, month: int) -> tuple[date, date]:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def ensure_tax_policy(db: Session) -> dict:
    turnover = db.scalar(
        select(TaxRate).where(TaxRate.is_active.is_(True), TaxRate.regime == "turnover").order_by(TaxRate.created_at.desc())
    )
    if turnover is None:
        turnover = TaxRate(
            name="sample_turnover_tax",
            regime="turnover",
            rate=Decimal("0.040000"),
            label=SAMPLE_TAX_LABEL,
            is_active=True,
        )
        db.add(turnover)
    vat = db.scalar(
        select(TaxRate).where(TaxRate.is_active.is_(True), TaxRate.regime == "vat").order_by(TaxRate.created_at.desc())
    )
    if vat is None:
        vat = TaxRate(name="sample_vat", regime="vat", rate=Decimal("0.160000"), label=SAMPLE_VAT_LABEL, is_active=True)
        db.add(vat)
    setting = db.scalar(select(TaxSetting).limit(1))
    if setting is None:
        setting = TaxSetting(vat_threshold_annual=Decimal("800000.00"), threshold_label=SAMPLE_THRESHOLD_LABEL)
        db.add(setting)
    db.flush()
    return {"turnover": turnover, "vat": vat, "setting": setting}


def ensure_default_rate(db: Session) -> TaxRate:
    return ensure_tax_policy(db)["turnover"]


def rate_for_regime(db: Session, regime: str) -> TaxRate:
    policy = ensure_tax_policy(db)
    return policy["vat"] if regime == "vat" else policy["turnover"]


def set_rate(db: Session, percent: Decimal, actor: User, regime: str = "turnover") -> TaxRate:
    from fastapi import HTTPException

    if regime not in {"turnover", "vat"}:
        raise HTTPException(status_code=422, detail="Regime must be turnover or vat.")
    if percent <= 0 or percent > Decimal("30"):
        raise HTTPException(status_code=422, detail="Sample rate percent must be between 0 and 30.")
    ensure_tax_policy(db)
    current = db.scalars(select(TaxRate).where(TaxRate.is_active.is_(True), TaxRate.regime == regime)).all()
    for row in current:
        row.is_active = False
    label = SAMPLE_VAT_LABEL if regime == "vat" else SAMPLE_TAX_LABEL
    rate = TaxRate(
        name="sample_vat" if regime == "vat" else "sample_turnover_tax",
        regime=regime,
        rate=(percent / Decimal("100")).quantize(Decimal("0.000001")),
        label=label,
        is_active=True,
        updated_by=actor.id,
        updated_at=clock.now(),
    )
    db.add(rate)
    audit(
        db,
        actor_id=actor.id,
        action="tax_rate.updated",
        entity_type="tax_rate",
        entity_id=str(rate.id),
        details={"rate_percent": str(percent), "regime": regime, "label": label},
    )
    db.flush()
    return rate


def set_threshold(db: Session, annual: Decimal, actor: User) -> TaxSetting:
    from fastapi import HTTPException

    if annual <= 0 or annual > Decimal("100000000"):
        raise HTTPException(status_code=422, detail="Sample threshold must be a positive amount.")
    setting = ensure_tax_policy(db)["setting"]
    setting.vat_threshold_annual = q2(annual)
    setting.threshold_label = SAMPLE_THRESHOLD_LABEL
    setting.updated_at = clock.now()
    audit(
        db,
        actor_id=actor.id,
        action="tax_threshold.updated",
        entity_type="tax_setting",
        entity_id=str(setting.id),
        details={"vat_threshold_annual": money_str(setting.vat_threshold_annual)},
    )
    db.flush()
    return setting


def estimate(turnover: Decimal, rate: Decimal) -> Decimal:
    return q2(q2(turnover) * Decimal(rate))


def estimate_for_regime(sales: Decimal, expenses: Decimal, rate: Decimal, regime: str) -> Decimal:
    if regime == "vat":
        output_vat = estimate(sales, rate)
        input_vat = estimate(expenses, rate)
        net = q2(output_vat - input_vat)
        return net if net > 0 else Decimal("0.00")
    return estimate(sales, rate)


def trader_regime(trader: User) -> str:
    return trader.tax_regime if getattr(trader, "tax_regime", None) in {"turnover", "vat"} else "turnover"


def period_payload(row: TaxPeriod) -> dict:
    percent = q2(Decimal(row.rate) * Decimal("100"))
    return {
        "id": str(row.id),
        "year": row.year,
        "month": row.month,
        "turnover": money_str(row.turnover),
        "expenses": money_str(row.expenses),
        "rate": money_str(row.rate),
        "rate_percent": f"{percent:.2f}",
        "rate_label": row.rate_label,
        "estimated_tax": money_str(row.estimated_tax),
        "status": row.status,
        "origin": row.origin,
        "closed_early": row.closed_early,
        "payment_ref": row.payment_ref,
        "paid_at": row.paid_at.isoformat() if row.paid_at else None,
        "regime": row.regime,
        "disclaimer": row.rate_label,
        "smart_invoice": row.regime == "vat",
        "smart_invoice_note": SMART_INVOICE_NOTE if row.regime == "vat" else None,
    }


def get_period(db: Session, trader_id, year: int, month: int) -> TaxPeriod | None:
    return db.scalar(
        select(TaxPeriod).where(TaxPeriod.trader_id == trader_id, TaxPeriod.year == year, TaxPeriod.month == month)
    )


def unpaid_period(db: Session, trader: User) -> TaxPeriod | None:
    return db.scalar(
        select(TaxPeriod)
        .where(TaxPeriod.trader_id == trader.id, TaxPeriod.status.in_(["sms_sent", "estimated", "confirmed"]))
        .order_by(TaxPeriod.year.desc(), TaxPeriod.month.desc())
    )


def prepare_period(
    db: Session,
    trader: User,
    year: int,
    month: int,
    *,
    origin: str,
    closed_early: bool = False,
    notify: bool = True,
    actor_id=None,
) -> TaxPeriod:
    existing = get_period(db, trader.id, year, month)
    if existing and existing.status == "paid":
        return existing
    start, end = month_bounds(year, month)
    sums = totals(db, trader.id, start, end)
    regime = trader_regime(trader)
    rate_row = rate_for_regime(db, regime)
    tax = estimate_for_regime(sums["sales"], sums["expenses"], rate_row.rate, regime)
    if existing:
        period = existing
        period.turnover = sums["sales"]
        period.expenses = sums["expenses"]
        period.rate = rate_row.rate
        period.rate_label = rate_row.label
        period.regime = regime
        period.estimated_tax = tax
        period.origin = origin
        period.closed_early = closed_early
        if period.status not in {"paid"}:
            period.status = "sms_sent"
    else:
        period = TaxPeriod(
            trader_id=trader.id,
            year=year,
            month=month,
            turnover=sums["sales"],
            expenses=sums["expenses"],
            rate=rate_row.rate,
            rate_label=rate_row.label,
            estimated_tax=tax,
            regime=regime,
            status="sms_sent",
            origin=origin,
            closed_early=closed_early,
        )
        db.add(period)
        db.flush()
    if notify and period.status != "paid":
        percent = q2(Decimal(period.rate) * Decimal("100"))
        month_name = date(year, month, 1).strftime("%B %Y")
        send_sms(
            db,
            trader.phone,
            (
                f"KwachaBook SAMPLE {regime.replace('vat', 'VAT')} estimate for {month_name}. "
                f"Turnover {format_kwacha(period.turnover)}. "
                f"Estimated tax {format_kwacha(period.estimated_tax)} at {percent:.2f}%. "
                "This is not an official ZRA assessment. "
                f"Dial {__import__('app.core.config', fromlist=['settings']).settings.ussd_service_code} option 5 to pay with simulated Zamtel mobile money."
            ),
            trader,
        )
    audit(
        db,
        actor_id=actor_id or trader.id,
        action="tax.estimated",
        entity_type="tax_period",
        entity_id=str(period.id),
        details={"year": year, "month": month, "estimated_tax": money_str(period.estimated_tax), "origin": origin},
    )
    db.flush()
    return period


def fast_forward(db: Session, trader: User, *, actor_id=None, notify: bool = True) -> TaxPeriod:
    day = clock.today()
    year, month = previous_month(day)
    existing = get_period(db, trader.id, year, month)
    closed_early = False
    if existing and existing.status == "paid":
        year, month = day.year, day.month
        closed_early = True
    return prepare_period(
        db,
        trader,
        year,
        month,
        origin="fast_forward",
        closed_early=closed_early,
        notify=notify,
        actor_id=actor_id,
    )


def pay_period(db: Session, trader: User, period: TaxPeriod, *, actor_id=None, notify: bool = True) -> Payment:
    from fastapi import HTTPException

    if period.trader_id != trader.id:
        raise HTTPException(status_code=403, detail="That tax period belongs to another trader.")
    if period.status == "paid":
        raise HTTPException(status_code=409, detail="This sample tax estimate is already marked paid.")
    result = mobile_money.collect(trader.phone, period.estimated_tax, f"Sample tax {period.year}-{period.month:02d}")
    if result.status != "success":
        raise HTTPException(status_code=402, detail="Simulated mobile-money collection did not succeed.")
    payment = Payment(
        trader_id=trader.id,
        tax_period_id=period.id,
        amount=period.estimated_tax,
        provider=result.provider,
        status=result.status,
        reference=result.reference,
        simulated=result.simulated,
    )
    period.status = "paid"
    period.payment_ref = result.reference
    period.paid_at = datetime.now(clock.LUSAKA)
    db.add(payment)
    filing_result = zra_filing.submit(
        {
            "trader_phone": trader.phone,
            "tpin": trader.tpin,
            "year": period.year,
            "month": period.month,
            "turnover": money_str(period.turnover),
            "estimated_tax": money_str(period.estimated_tax),
            "rate": money_str(period.rate),
            "disclaimer": period.rate_label,
            "simulated": True,
        }
    )
    db.add(
        Filing(
            trader_id=trader.id,
            tax_period_id=period.id,
            reference=filing_result.reference,
            provider=filing_result.provider,
            payload={
                "acknowledgement": filing_result.acknowledgement,
                "disclaimer": SIMULATED_FILING,
                "money_note": SIMULATED_MONEY,
            },
            simulated=filing_result.simulated,
        )
    )
    if notify:
        month_name = date(period.year, period.month, 1).strftime("%B %Y")
        send_sms(
            db,
            trader.phone,
            (
                f"KwachaBook simulated receipt {result.reference}. "
                f"Paid {format_kwacha(period.estimated_tax)} sample tax for {month_name}. "
                "This is not a ZRA receipt and no real wallet was debited."
            ),
            trader,
        )
    audit(
        db,
        actor_id=actor_id or trader.id,
        action="tax.paid",
        entity_type="payment",
        entity_id=str(payment.id),
        details={"reference": result.reference, "amount": money_str(period.estimated_tax), "simulated": result.simulated},
    )
    db.flush()
    return payment


def running_preview(db: Session, trader: User) -> dict:
    day = clock.today()
    start, end = month_bounds(day.year, day.month)
    end = min(end, day)
    sums = totals(db, trader.id, start, end)
    regime = trader_regime(trader)
    policy = ensure_tax_policy(db)
    rate_row = policy["vat"] if regime == "vat" else policy["turnover"]
    tax = estimate_for_regime(sums["sales"], sums["expenses"], rate_row.rate, regime)
    percent = q2(Decimal(rate_row.rate) * Decimal("100"))
    threshold = policy["setting"].vat_threshold_annual
    return {
        "year": day.year,
        "month": day.month,
        "turnover": money_str(sums["sales"]),
        "expenses": money_str(sums["expenses"]),
        "estimated_tax": money_str(tax),
        "rate_percent": f"{percent:.2f}",
        "rate_label": rate_row.label,
        "regime": regime,
        "status": "open",
        "smart_invoice": regime == "vat",
        "smart_invoice_note": SMART_INVOICE_NOTE if regime == "vat" else None,
        "vat_threshold_annual": money_str(threshold),
        "threshold_label": policy["setting"].threshold_label,
        "note": "Running estimate for the current month. The month is still open. This uses the trader's sample regime, not an official assessment.",
    }
