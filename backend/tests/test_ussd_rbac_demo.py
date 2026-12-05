import uuid
from decimal import Decimal

from app.accounts import ADMIN, ADMIN_PASSWORD, LENDER, LENDER_PASSWORD, MWILA_PHONE, TRADER_PASSWORD
from app.services.books import rebuild_books, upsert_user
from app.services.tax import ensure_default_rate
from tests.conftest import auth, make_user


def _dial(client, headers, session, phone, text):
    return client.post(
        "/api/ussd",
        json={"session_id": session, "phone_number": phone, "input": text, "service_code": "*384*65#"},
        headers=headers,
    )


def test_ussd_sale_back_invalid_cancel_timeout(client, gateway):
    phone = "0977555001"
    session = "sess-" + uuid.uuid4().hex
    opened = _dial(client, gateway, session, phone, "")
    assert opened.status_code == 200, opened.text
    assert "1 Register" in opened.json()["message"]
    assert opened.json()["response_type"] == "CON"

    steps = ["1", "Mwila Test", "Veg stand", "1", "4321", "1"]
    last = None
    for step in steps:
        last = _dial(client, gateway, session, phone, step)
        assert last.status_code == 200, last.text
    assert "Registered" in last.json()["message"]

    sale = "sess-" + uuid.uuid4().hex
    assert "1 Sale" in _dial(client, gateway, sale, phone, "").json()["message"]
    assert "Amount" in _dial(client, gateway, sale, phone, "1").json()["message"]
    back = _dial(client, gateway, sale, phone, "0")
    assert "1 Sale" in back.json()["message"]
    invalid = _dial(client, gateway, sale, phone, "9")
    assert "Invalid option" in invalid.json()["message"]
    assert _dial(client, gateway, sale, phone, "1").json()["message"].startswith("Amount")
    assert "Item" in _dial(client, gateway, sale, phone, "450").json()["message"]
    assert "1 Yes" in _dial(client, gateway, sale, phone, "tomatoes").json()["message"]
    saved = _dial(client, gateway, sale, phone, "1")
    assert "Saved" in saved.json()["message"]
    assert "K450.00" in saved.json()["message"]

    cancelled = _dial(client, gateway, sale, phone, "00")
    assert cancelled.json()["response_type"] == "END"
    assert "Cancelled" in cancelled.json()["message"]

    timed = "sess-" + uuid.uuid4().hex
    _dial(client, gateway, timed, phone, "")
    timeout = client.post(f"/api/ussd/sessions/{timed}/timeout", headers=gateway)
    assert timeout.status_code == 200
    assert "timed out" in timeout.json()["message"].lower()
    again = _dial(client, gateway, timed, phone, "1")
    assert again.json()["response_type"] == "END"
    assert "timed out" in again.json()["message"].lower()

    login = client.post("/api/auth/login", json={"identifier": phone, "password": "4321"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    ledger = client.get("/api/ledger", headers=headers)
    assert ledger.status_code == 200
    assert ledger.json()["entries"][0]["item"] == "tomatoes"
    assert ledger.json()["entries"][0]["amount"] == "450.00"


def test_cumulative_ussd_text(client, gateway):
    phone = "0977555002"
    session = "at-" + uuid.uuid4().hex
    headers = gateway

    def send(text):
        return client.post(
            "/api/ussd",
            json={"session_id": session, "phone_number": phone, "text": text},
            headers=headers,
        )

    for step in ["", "1", "1*Amina Banda", "1*Amina Banda*Salon", "1*Amina Banda*Salon*2", "1*Amina Banda*Salon*2*2468", "1*Amina Banda*Salon*2*2468*1"]:
        response = send(step)
        assert response.status_code == 200, response.text
    assert "Registered" in response.json()["message"]


def test_rbac_and_consent(client, db):
    trader = make_user(db, phone="0977001008", email="rbac-trader@kwachabook.test")
    other = make_user(db, phone="0977001009", email="rbac-other@kwachabook.test", full_name="Other", score_share_consent=False)
    other.score_share_consent = False
    lender = make_user(
        db,
        role="lender",
        phone="0977002888",
        email="rbac-lender@kwachabook.test",
        full_name="Lender",
        business_name="Sim Lender",
    )
    from app.core.security import hash_password

    lender.password_hash = hash_password("LenderPass1")
    trader.password_hash = hash_password("TraderPass1")
    consented = make_user(
        db,
        phone="0977001010",
        email="consented@kwachabook.test",
        full_name="Consented Trader",
        score_share_consent=True,
    )
    db.commit()
    from app.services.scoring import recompute

    recompute(db, consented)
    db.commit()

    trader_headers = auth(client, trader.email, "TraderPass1")
    lender_headers = auth(client, lender.email, "LenderPass1")
    assert client.get("/api/admin/overview", headers=trader_headers).status_code == 403
    assert client.get("/api/admin/overview", headers={"X-Gateway-Token": "test-gateway"}).status_code == 401
    assert client.get("/api/overview", headers=lender_headers).status_code == 403
    portfolio = client.get("/api/lender/portfolio", headers=lender_headers)
    assert portfolio.status_code == 200
    names = [row["trader"]["full_name"] for row in portfolio.json()["traders"]]
    assert "Consented Trader" in names
    assert "Other" not in names
    assert other.phone not in portfolio.text
    blocked = client.post(
        "/api/ussd",
        json={"session_id": "x", "phone_number": other.phone, "input": ""},
        headers=trader_headers,
    )
    assert blocked.status_code == 403


def test_mwila_demo_flow(client, db):
    from app.accounts import TRADERS

    ensure_default_rate(db)
    upsert_user(
        db,
        role="lender",
        password=LENDER_PASSWORD,
        tpin=None,
        **LENDER,
    )
    spec = next(item for item in TRADERS if item["key"] == "mwila")
    mwila = upsert_user(
        db,
        role="trader",
        password=TRADER_PASSWORD,
        full_name=spec["full_name"],
        phone=spec["phone"],
        email=spec["email"],
        tpin=spec["tpin"],
        business_name=spec["business_name"],
        business_type=spec["business_type"],
        area=spec["area"],
        district=spec["district"],
    )
    admin = upsert_user(db, role="admin", password=ADMIN_PASSWORD, tpin=None, **ADMIN)
    db.commit()
    login = client.post("/api/auth/demo", json={"persona": "trader"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    run = client.post("/api/demo/run", headers=headers)
    assert run.status_code == 200, run.text
    body = run.json()
    steps = {step["step"]: step for step in body["steps"]}
    assert steps["voice"]["speech_provider"] == "simulated_sample"
    assert steps["voice"]["parser"] == "rules"
    items = {(entry["entry_type"], entry["item"], entry["amount"]) for entry in steps["voice"]["entries"]}
    assert ("sale", "tomato", "450.00") in items
    assert ("expense", "stock", "200.00") in items
    assert "Sales" in steps["daily_sms"]["sms"]
    assert "auto" in steps["daily_sms"]["sms"]
    assert "cash" in steps["daily_sms"]["sms"]
    payment = steps["customer_payment"]
    assert payment["simulated"] is True
    assert payment["entry"]["source"] == "momo"
    assert payment["entry"]["capture"] == "auto"
    assert "Simulated" in payment["note"]
    assert payment["payer_reference"] == "0971555001"
    assert steps["fast_forward"]["period"]["status"] == "sms_sent"
    assert "SAMPLE" in steps["fast_forward"]["period"]["rate_label"]
    assert steps["pay"]["simulated"] is True
    assert steps["pay"]["provider"] == "zamtel_momo_simulated"
    before = steps["score"]["before"]["score"]
    after = steps["score"]["after"]["score"]
    assert after > before
    assert any("26 of 30" in reason["text"] for reason in steps["score"]["after"]["reasons"])
    assert steps["offer"]["created"] is True
    assert steps["offer"]["offer"]["simulated"] is True
    lender_login = client.post("/api/auth/demo", json={"persona": "lender"})
    lender_headers = {"Authorization": f"Bearer {lender_login.json()['access_token']}"}
    portfolio = client.get("/api/lender/portfolio", headers=lender_headers)
    assert portfolio.status_code == 200
    assert any(row["trader"]["full_name"] == "Mwila Phiri" for row in portfolio.json()["traders"])
    admin_login = client.post("/api/auth/demo", json={"persona": "admin"})
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200, overview.text
    compliant = overview.json()["compliant_traders"]
    assert any(row["name"] == "Mwila Phiri" for row in compliant)
    areas = overview.json()["areas"]
    assert all("full_name" not in area for area in areas)
    assert client.get("/api/admin/overview", headers=headers).status_code == 403
    # trader still sees the ledger from the voice step
    ledger = client.get("/api/ledger", headers=headers)
    assert any(entry["amount"] == "450.00" and entry["source"] == "voice" for entry in ledger.json()["entries"])
    assert admin.role == "admin"
    assert mwila.phone == MWILA_PHONE
