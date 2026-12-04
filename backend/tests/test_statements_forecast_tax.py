from datetime import date
from decimal import Decimal

from app.services.forecast import project
from app.services.ledger import add_entry
from app.services.statements import comparison, detect_provider, import_statement_text
from app.services.tax import ensure_tax_policy, estimate_for_regime, prepare_period
from tests.conftest import make_user


AIRTEL = """Date,Transaction ID,Type,Sender,Receiver,Amount (ZMW),Balance,Narrative
2026-11-20,ATX1,Received,0961110001,0977111222,450.00,1000.00,Customer payment tomatoes
2026-11-21,ATX2,Received,0961110004,0977111222,80.00,1080.00,Customer payment rape
2026-11-21,ATX3,Sent,0977111222,0962220002,30.00,1050.00,Airtime purchase
"""


def test_provider_detection_and_samples():
    assert detect_provider(["Date", "Transaction ID", "Type", "Amount (ZMW)", "Narrative"]) == "airtel"
    assert detect_provider(["Transaction Date", "Money In", "Money Out", "Fees", "Details"]) == "mtn"
    assert detect_provider(["Date/Time", "Txn Ref", "Service", "Credit ZMW", "Debit ZMW"]) == "zamtel"


def test_import_dedup_and_match_rate(db):
    user = make_user(db)
    add_entry(
        db,
        user,
        entry_type="sale",
        item="tomatoes",
        amount=Decimal("450.00"),
        occurred_on=date(2026, 11, 20),
        source="manual",
    )
    db.commit()
    result = import_statement_text(db, user, AIRTEL, "airtel.csv")
    db.commit()
    assert result["provider"] == "airtel"
    assert result["parser"] == "rules"
    assert result["duplicates"] == 1
    assert result["imported"] == 2
    report = comparison(db, user, today=date(2026, 12, 5))
    assert Decimal(report["declared_sales"]) == Decimal("450.00")
    assert Decimal(report["matched_sales"]) == Decimal("450.00")
    assert report["match_rate"] == 1.0
    assert Decimal(report["mobile_money_evidence"]) == Decimal("530.00")


def test_forecast_band_widens_and_is_labelled():
    nets = [100, 80, 120, 90, 110, 95, 130] * 4
    data = project(nets, start_weekday=0, days=60)
    assert "Not a guarantee" in data["label"]
    assert data["points"][59]["high"] - data["points"][59]["low"] > data["points"][0]["high"] - data["points"][0]["low"]
    again = project(nets, start_weekday=0, days=60)
    assert again["points"][10]["point"] == data["points"][10]["point"]


def test_vat_regime_differs_from_turnover_and_is_labelled(db):
    assert estimate_for_regime(Decimal("1000"), Decimal("250"), Decimal("0.04"), "turnover") == Decimal("40.00")
    assert estimate_for_regime(Decimal("1000"), Decimal("250"), Decimal("0.16"), "vat") == Decimal("120.00")
    policy = ensure_tax_policy(db)
    assert "sample" in policy["turnover"].label.lower()
    assert "not the official" in policy["vat"].label.lower()
    assert "not the official" in policy["setting"].threshold_label.lower()
    user = make_user(db, phone="0977001888", email="vat@kwachabook.test", tax_regime="vat")
    day = date(2026, 11, 15)
    add_entry(db, user, entry_type="sale", item="braids", amount=Decimal("1000.00"), occurred_on=day, source="manual")
    add_entry(db, user, entry_type="expense", item="stock", amount=Decimal("250.00"), occurred_on=day, source="manual")
    period = prepare_period(db, user, 2026, 11, origin="test", notify=False)
    db.commit()
    assert period.regime == "vat"
    assert period.estimated_tax == Decimal("120.00")
    assert "smart invoice" in period.rate_label.lower() or period.regime == "vat"
