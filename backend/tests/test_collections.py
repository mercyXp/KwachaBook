import hashlib
import hmac
import json
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.core.config import settings
from app.models import LedgerEntry
from app.services import clock
from app.services.collections import link_wallet
from app.services.ledger import add_entry
from app.services.scoring import CANONICAL, FEATURE_NAMES, ensure_model, explain
from app.services.statements import import_statement_text
from tests.conftest import auth, make_user


def _payload(phone: str, txn: str, amount: str = "180.00", **extra) -> dict:
    body = {
        "provider": "zamtel",
        "provider_txn_id": txn,
        "amount": amount,
        "currency": "ZMW",
        "merchant_wallet": phone,
        "payer_msisdn": "0971555001",
        "payer_reference": "0971555001",
        "narrative": "tomatoes",
        "occurred_on": clock.today().isoformat(),
        "status": "SUCCESS",
        "simulated": False,
    }
    body.update(extra)
    return body


def _post(client, payload: dict, headers: dict | None = None):
    raw = json.dumps(payload).encode()
    sent = {"Content-Type": "application/json"}
    if headers:
        sent.update(headers)
    return client.post("/api/collections/webhook", content=raw, headers=sent)


def test_webhook_rejects_bad_signatures_and_accepts_token_or_hmac(client, db):
    user = make_user(db)
    link_wallet(db, user, "zamtel", user.phone)
    db.commit()
    payload = _payload(user.phone, "ZM-AUTH-1")
    assert _post(client, payload).status_code == 401
    assert _post(client, payload, {"X-Gateway-Token": "wrong"}).status_code == 401
    assert _post(client, payload, {"X-Collections-Token": "also-wrong"}).status_code == 401
    raw = json.dumps(payload).encode()
    bad_sig = hmac.new(b"wrong-secret", raw, hashlib.sha256).hexdigest()
    assert _post(client, payload, {"X-Kwachabook-Signature": f"sha256={bad_sig}"}).status_code == 401

    good_sig = hmac.new(settings.collections_secret.encode(), raw, hashlib.sha256).hexdigest()
    signed = _post(client, payload, {"X-Kwachabook-Signature": f"sha256={good_sig}"})
    assert signed.status_code == 200, signed.text
    body = signed.json()
    assert body["status"] == "recorded"
    assert body["simulated"] is True
    assert body["provider_name"] == "zamtel_collections_simulated"
    assert body["ledger_entry"]["source"] == "momo"
    assert body["ledger_entry"]["verified"] is True
    assert body["ledger_entry"]["payer_ref"] == "0971555001"
    assert "Simulated Zamtel Money" in body["note"]
    assert "live Zamtel" in body["note"]

    replay = _post(client, payload, {"X-Gateway-Token": settings.collections_secret})
    assert replay.status_code == 200, replay.text
    assert replay.json()["idempotent"] is True
    assert replay.json()["provider_txn_id"] == "ZM-AUTH-1"
    sales = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale"))
    assert sales == 1


def test_http_mode_labels_a_signed_webhook_as_the_real_adapter(client, db, monkeypatch):
    user = make_user(db, phone="0977001444", email="http-rail@kwachabook.test")
    link_wallet(db, user, "zamtel", user.phone)
    db.commit()

    def boom(*args, **kwargs):
        raise AssertionError("collections must not call out to a rail")

    monkeypatch.setattr("httpx.post", boom)
    settings.collections_provider = "http"
    try:
        payload = _payload(user.phone, "ZM-HTTP-1")
        response = _post(client, payload, {"X-Gateway-Token": settings.collections_secret})
    finally:
        settings.collections_provider = "simulated"
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["simulated"] is False
    assert body["provider_name"] == "zamtel_collections_http"
    assert "HTTP adapter" in body["note"]


def test_idempotent_on_provider_transaction_id(client, db, gateway):
    user = make_user(db, phone="0977001555", email="idem@kwachabook.test")
    link_wallet(db, user, "mtn", user.phone)
    db.commit()
    payload = {
        "provider": "mtn",
        "financialTransactionId": "MTN-IDEMP-1",
        "amount": "95.50",
        "currency": "ZMW",
        "status": "SUCCESSFUL",
        "payee": {"partyId": user.phone},
        "payer": {"partyId": "0961112223"},
        "payerMessage": "cabbage",
    }
    first = _post(client, payload, gateway)
    second = _post(client, payload, gateway)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["idempotent"] is False
    assert second.json()["idempotent"] is True
    assert second.json()["id"] == first.json()["id"]
    assert first.json()["ledger_entry"]["item"] == "cabbage"
    assert first.json()["provider_name"] == "mtn_collections_simulated"
    count = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id))
    assert count == 1


def test_airtel_shape_and_failed_status_is_not_booked(client, db, gateway):
    user = make_user(db, phone="0957001666", email="airtel@kwachabook.test")
    link_wallet(db, user, "airtel", user.phone)
    db.commit()
    failed = {
        "provider": "airtel",
        "transaction": {"id": "AM-FAIL", "status": "TF", "amount": "40.00", "currency": "ZMW"},
        "merchant": {"msisdn": user.phone},
        "customer": {"msisdn": "0951112223"},
        "reference": "onions",
    }
    ignored = _post(client, failed, gateway)
    assert ignored.status_code == 200, ignored.text
    assert ignored.json()["status"] == "ignored"
    success = {
        "provider": "airtel",
        "transaction": {"id": "AM-OK", "status": "TS", "amount": "40.00", "currency": "ZMW"},
        "merchant": {"msisdn": "260" + user.phone[1:]},
        "customer": {"msisdn": "0951112223"},
        "reference": "onions",
    }
    booked = _post(client, success, gateway)
    assert booked.status_code == 200, booked.text
    assert booked.json()["status"] == "recorded"
    assert booked.json()["ledger_entry"]["channel"] == "airtel"
    assert booked.json()["ledger_entry"]["item"] == "onions"
    count = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id))
    assert count == 1


def test_unknown_wallet_is_rejected(client, db, gateway):
    response = _post(client, _payload("0977001999", "ZM-NOWHERE"), gateway)
    assert response.status_code == 422
    assert "linked" in response.json()["detail"].lower()


def test_dedupes_a_cash_sale_and_a_statement(client, db, gateway):
    user = make_user(db, phone="0977001777", email="dedupe@kwachabook.test")
    link_wallet(db, user, "zamtel", user.phone)
    today = clock.today()
    add_entry(db, user, entry_type="sale", item="tomatoes", amount=Decimal("180.00"), occurred_on=today, source="ussd")
    db.commit()
    cash = _post(client, _payload(user.phone, "ZM-CASH-1", amount="180.40"), gateway)
    assert cash.status_code == 200, cash.text
    assert cash.json()["status"] == "duplicate"
    assert cash.json()["dedupe_against"] == "manual"
    entry = db.scalar(select(LedgerEntry).where(LedgerEntry.trader_id == user.id))
    assert entry.source == "ussd"
    assert entry.verified is True
    assert entry.channel == "zamtel"
    assert "confirmed by Zamtel Money" in cash.json()["ledger_entry"]["capture_label"]
    sales = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale"))
    assert sales == 1

    second = _post(client, _payload(user.phone, "ZM-CASH-2", amount="180.00"), gateway)
    assert second.json()["status"] == "recorded"
    assert second.json()["ledger_entry"]["source"] == "momo"
    sales = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale"))
    assert sales == 2

    statement = """Date/Time,Txn Ref,Service,Credit ZMW,Debit ZMW
2026-12-05,ZM-CASH-2,Customer payment,75.00,0
"""
    # The auto line is K180, so this different amount still dedupes on the provider id.
    imported = import_statement_text(db, user, statement.replace("2026-12-05", today.isoformat()), "zamtel.csv")
    db.commit()
    assert imported["duplicates"] == 1
    assert imported["imported"] == 0
    sales = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale"))
    assert sales == 2


def test_webhook_confirms_an_imported_statement_instead_of_booking_twice(client, db, gateway):
    user = make_user(db, phone="0967001888", email="stmt-first@kwachabook.test")
    link_wallet(db, user, "airtel", user.phone)
    day = date(2026, 12, 1)
    csv = f"""Date,Transaction ID,Type,Sender,Receiver,Amount (ZMW),Balance,Narrative
{day.isoformat()},ATX-CONFIRM,Received,0961110001,{user.phone},250.00,1000.00,Customer payment rape
"""
    imported = import_statement_text(db, user, csv, "airtel.csv")
    db.commit()
    assert imported["imported"] == 1
    payload = {
        "provider": "airtel",
        "transaction": {"id": "ATX-CONFIRM", "status": "TS", "amount": "250.00", "currency": "ZMW"},
        "merchant": {"msisdn": user.phone},
        "customer": {"msisdn": "0961110001"},
        "reference": "rape",
        "occurred_on": day.isoformat(),
    }
    booked = _post(client, payload, gateway)
    assert booked.status_code == 200, booked.text
    assert booked.json()["status"] == "duplicate"
    assert booked.json()["dedupe_against"] == "statement"
    assert booked.json()["ledger_entry"]["verified"] is True
    sales = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id, LedgerEntry.entry_type == "sale"))
    assert sales == 1


def test_verified_volume_lifts_the_score_and_is_explained(db, client, gateway):
    bundle = ensure_model()
    coef = bundle["pipeline"].named_steps["clf"].coef_[0]
    assert coef[FEATURE_NAMES.index("verified_share")] > 0
    assert coef[FEATURE_NAMES.index("verified_consistency")] > 0
    plain = dict(CANONICAL["recorded"])
    verified = dict(plain)
    verified["verified_share"] = 0.8
    verified["verified_consistency"] = 0.75
    low = explain(plain)
    high = explain(verified)
    assert high.score > low.score
    assert any("confirmed by a mobile-money provider" in reason["text"] for reason in high.reasons)
    assert any("verified mobile-money inflows" in reason["text"] for reason in high.reasons)

    user = make_user(db, phone="0977001222", email="score-momo@kwachabook.test")
    user.created_at = clock.now()
    link_wallet(db, user, "zamtel", user.phone)
    add_entry(db, user, entry_type="sale", item="rape", amount=Decimal("100.00"), occurred_on=clock.today(), source="voice")
    db.commit()
    paid = _post(client, _payload(user.phone, "ZM-SCORE", amount="300.00"), gateway)
    assert paid.status_code == 200, paid.text
    features = paid.json()["score"]["features"]
    assert features["verified_share"] == 0.75
    assert features["verified_consistency"] == 1.0
    assert any("confirmed by a mobile-money provider" in reason["text"] for reason in paid.json()["score"]["reasons"])
    assert any("verified mobile-money inflows" in reason["text"] for reason in paid.json()["score"]["reasons"])


def test_trader_links_a_wallet_and_simulates_a_customer_payment(client, db):
    from app.core.security import hash_password

    user = make_user(db, phone="0977001333", email="till@kwachabook.test", password_hash=hash_password("secret123"))
    db.commit()
    headers = auth(client, user.email, "secret123")
    created = client.post("/api/wallets", json={"provider": "mtn", "wallet_number": "0967001333", "label": "Shop till"}, headers=headers)
    assert created.status_code == 200, created.text
    assert created.json()["wallet_number"] == "0967001333"
    listed = client.get("/api/wallets", headers=headers)
    assert len(listed.json()["wallets"]) == 1
    paid = client.post(
        "/api/collections/simulate",
        json={"amount": "60.00", "provider": "mtn", "payer_msisdn": "0961555099", "narrative": "cabbage", "wallet_number": "0967001333"},
        headers=headers,
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["simulated"] is True
    assert paid.json()["ledger_entry"]["capture"] == "auto"
    assert "Simulated MTN MoMo" in paid.json()["note"]
    removed = client.delete(f"/api/wallets/{created.json()['id']}", headers=headers)
    assert removed.status_code == 200
    assert client.get("/api/wallets", headers=headers).json()["wallets"] == []
