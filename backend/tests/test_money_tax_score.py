from datetime import timedelta
from decimal import Decimal

from app.services import clock
from app.services.anomalies import sales_drop
from app.services.ledger import add_entry, totals
from app.services.scoring import CANONICAL, explain, recompute
from app.services.tax import ensure_default_rate, estimate, prepare_period, set_rate
from tests.conftest import make_user


def test_decimal_ledger_totals(db):
    user = make_user(db)
    day = clock.today()
    add_entry(db, user, entry_type="sale", item="tomatoes", amount=Decimal("10.10"), occurred_on=day, source="manual")
    add_entry(db, user, entry_type="sale", item="cabbage", amount=Decimal("20.20"), occurred_on=day, source="manual")
    add_entry(db, user, entry_type="expense", item="stock", amount=Decimal("5.05"), occurred_on=day, source="manual")
    db.commit()
    sums = totals(db, user.id, day, day)
    assert sums["sales"] == Decimal("30.30")
    assert sums["expenses"] == Decimal("5.05")
    assert sums["net"] == Decimal("25.25")
    assert isinstance(sums["sales"], Decimal)


def test_tax_estimate_uses_decimal_and_locks_rate(db, client):
    assert estimate(Decimal("1000"), Decimal("0.04")) == Decimal("40.00")
    assert estimate(Decimal("10.25"), Decimal("0.04")) == Decimal("0.41")
    user = make_user(db, email="tax@kwachabook.test", phone="0977001777")
    admin = make_user(
        db,
        role="admin",
        full_name="Admin",
        phone="0950009111",
        email="admin-tax@kwachabook.test",
        password_hash=__import__("app.core.security", fromlist=["hash_password"]).hash_password("AdminPass1"),
    )
    day = clock.today()
    add_entry(db, user, entry_type="sale", item="tomatoes", amount=Decimal("1000.00"), occurred_on=day, source="manual")
    rate = ensure_default_rate(db)
    assert rate.label.lower().startswith("sample")
    period = prepare_period(db, user, day.year, day.month, origin="test", notify=False)
    assert period.estimated_tax == Decimal("40.00")
    db.commit()
    from tests.conftest import auth

    headers = auth(client, admin.email, "AdminPass1")
    changed = client.put("/api/admin/tax-rate", json={"rate_percent": "10"}, headers=headers)
    assert changed.status_code == 200, changed.text
    db.refresh(period)
    assert period.estimated_tax == Decimal("40.00")
    assert "not the official" in period.rate_label.lower() or "sample" in period.rate_label.lower()


def test_score_reasons_and_separation():
    strong = explain(CANONICAL["strong"])
    steady = explain(CANONICAL["steady"])
    building = explain(CANONICAL["building"])
    assert strong.score > steady.score
    assert steady.score > building.score
    assert any(reason["text"] == "up because you recorded 26 of 30 days" for reason in strong.reasons)
    assert any("sample tax" in reason["text"] for reason in strong.reasons)
    assert strong.model_version == "kb-logit-v3"
    assert any("mobile-money provider" in reason["text"] for reason in strong.reasons)


def test_recompute_uses_recorded_days(db):
    user = make_user(db)
    user.created_at = clock.now() - timedelta(days=120)
    today = clock.today()
    for offset in range(1, 26):
        add_entry(
            db,
            user,
            entry_type="sale",
            item="tomatoes",
            amount=Decimal("150.00"),
            occurred_on=today - timedelta(days=offset),
            source="manual",
        )
    add_entry(db, user, entry_type="sale", item="tomato", amount=Decimal("450.00"), occurred_on=today, source="voice")
    db.commit()
    row = recompute(db, user, today)
    db.commit()
    assert float(row.features["days_recorded_30"]) == 26
    assert any("26 of 30" in reason["text"] for reason in row.reasons)


def test_sales_drop_detector():
    daily = [(index, Decimal("200")) for index in range(12)] + [(12, Decimal("15")), (13, Decimal("15")), (14, Decimal("15"))]
    found = sales_drop(daily)
    assert found is not None
    assert found["isolation_forest"] is True
    assert found["ratio"] < 0.2
