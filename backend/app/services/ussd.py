from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.core.security import hash_password
from app.models import UssdSession, User
from app.money import format_kwacha, parse_amount
from app.services import clock
from app.services.audit import audit
from app.services.ledger import add_entry, totals
from app.services.messages import send_sms
from app.services.scoring import latest_score, recompute, score_payload
from app.services.tax import fast_forward, pay_period, period_payload, running_preview, unpaid_period

AREAS = {
    "1": ("Soweto Market", "Lusaka"),
    "2": ("City Market", "Lusaka"),
    "3": ("Chisokone Market", "Kitwe"),
    "4": ("Kamwala", "Lusaka"),
    "5": ("Garden Compound", "Lusaka"),
}


def menu(user: User | None) -> str:
    if user is None:
        return "KwachaBook\nSpeak. Track. Grow\n1 Register\n00 Exit"
    return "\n".join(
        [
            "KwachaBook",
            "Speak. Track. Grow",
            "Cash sales. MoMo posts itself.",
            "1 Sale",
            "2 Expense",
            "3 Today",
            "4 Month",
            "5 Pay tax",
            "6 Score",
            "7 Share score",
            "00 Exit",
        ]
    )


def _end(session: UssdSession, message: str, status: str) -> dict:
    session.status = status
    session.updated_at = clock.now()
    return {"response_type": "END", "message": message, "session_status": status, "state": session.state}


def _con(session: UssdSession, message: str) -> dict:
    session.status = "active"
    session.expires_at = clock.now() + timedelta(seconds=settings.ussd_session_timeout_seconds)
    session.updated_at = clock.now()
    return {"response_type": "CON", "message": message, "session_status": "active", "state": session.state}


def _push(session: UssdSession, new_state: str, *, reset_draft: bool = False) -> None:
    stack = list(session.stack or [])
    stack.append(session.state)
    session.stack = stack
    session.state = new_state
    flag_modified(session, "stack")
    if reset_draft:
        session.draft = {}
        flag_modified(session, "draft")


def _home(session: UssdSession) -> None:
    session.state = "home"
    session.stack = []
    session.draft = {}
    flag_modified(session, "stack")
    flag_modified(session, "draft")


def _draft(session: UssdSession, key: str, value) -> None:
    data = dict(session.draft or {})
    data[key] = value
    session.draft = data
    flag_modified(session, "draft")


def _invalid(session: UssdSession, prompt: str) -> dict:
    return _con(session, "Invalid option.\n" + prompt)


def _load_user(db: Session, phone: str) -> User | None:
    return db.scalar(select(User).where(User.phone == phone, User.is_active.is_(True)))


def render(db: Session, session: UssdSession, user: User | None) -> str:
    state = session.state
    if state == "home":
        return menu(user)
    if state == "reg_name":
        return "Your name:"
    if state == "reg_business":
        return "Business name:"
    if state == "reg_area":
        return "Area:\n1 Soweto\n2 City Market\n3 Chisokone\n4 Kamwala\n5 Garden"
    if state == "reg_pin":
        return "Set a 4-6 digit PIN:"
    if state == "reg_confirm":
        draft = session.draft or {}
        return f"Save {str(draft.get('name',''))[:18]}\n{str(draft.get('business',''))[:18]}\n{draft.get('area','')}\n1 Confirm\n2 Cancel"
    if state == "sale_amount":
        return "Amount in kwacha:\nCash sale. MoMo posts itself."
    if state == "exp_amount":
        return "Amount in kwacha:\nCash expense."
    if state == "sale_item":
        return "Item name:\nCash sale."
    if state == "exp_item":
        return "Item name:"
    if state in {"sale_confirm", "exp_confirm"}:
        kind = "cash sale" if state.startswith("sale") else "expense"
        draft = session.draft or {}
        return f"Save {kind}\n{str(draft.get('item',''))[:24]}\n{format_kwacha(draft.get('amount'))}\n1 Yes\n2 No"
    if state == "today":
        assert user
        sums = totals(db, user.id, clock.today(), clock.today())
        from app.services.forecast import projection_line
        from app.services.ledger import sales_by_capture

        split = sales_by_capture(db, user.id, clock.today(), clock.today())
        return (
            f"Today {clock.today():%d %b}\n"
            f"Sales {format_kwacha(sums['sales'])}\n"
            f"Auto {format_kwacha(split['auto'])}\n"
            f"Cash {format_kwacha(split['cash'])}\n"
            f"Costs {format_kwacha(sums['expenses'])}\n"
            f"Net {format_kwacha(sums['net'])}\n"
            f"{projection_line(db, user)}\n0 Back"
        )
    if state == "month":
        assert user
        preview = running_preview(db, user)
        return (
            f"This month sales {format_kwacha(preview['turnover'])}\n"
            f"Running est. {format_kwacha(preview['estimated_tax'])}\n"
            f"Sample rate {preview['rate_percent']}%\n"
            "Not a ZRA bill\n0 Back"
        )
    if state == "pay_menu":
        assert user
        period = unpaid_period(db, user)
        if period is None:
            return "No bill waiting.\n1 Prepare sample tax\n0 Back"
        body = period_payload(period)
        return (
            f"{period.year}-{period.month:02d} tax {format_kwacha(body['estimated_tax'])}\n"
            f"Sample rate {body['rate_percent']}%\n"
            "Not a ZRA bill\n1 Continue\n0 Back"
        )
    if state == "pay_confirm":
        return "Pay with simulated\nZamtel mobile money?\n1 Pay now\n2 Cancel"
    if state == "score":
        assert user
        row = latest_score(db, user) or recompute(db, user)
        payload = score_payload(row) or {}
        reason = ""
        if payload.get("reasons"):
            reason = str(payload["reasons"][0]["text"])[:78]
        return f"Score {payload.get('score')} {payload.get('band')}\n{reason}\n0 Back"
    if state == "share":
        assert user
        if user.score_share_consent:
            return "Score sharing is ON.\n1 Turn off\n0 Back"
        return "Share score with lenders?\n1 Yes\n2 No\n0 Back"
    return menu(user)


def _save_entry(db: Session, session: UssdSession, user: User, kind: str) -> dict:
    draft = session.draft or {}
    amount = Decimal(str(draft["amount"]))
    item = str(draft["item"])
    add_entry(
        db,
        user,
        entry_type=kind,
        item=item,
        amount=amount,
        occurred_on=clock.today(),
        source="ussd",
        raw_text=f"{kind} {item} {amount}",
        confidence=Decimal("1.0000"),
        parser="ussd",
    )
    label = "cash sale" if kind == "sale" else "expense"
    send_sms(db, user.phone, f"KwachaBook recorded {label} {item} {format_kwacha(amount)}. Mobile-money sales post on their own.", user)
    _home(session)
    return _con(session, f"Saved {label} {format_kwacha(amount)} {item[:18]}.\n" + menu(user))


def handle(db: Session, session: UssdSession, text: str) -> dict:
    user = _load_user(db, session.phone)
    raw = (text or "").strip()
    low = raw.lower()
    if low in {"00", "exit", "cancel"} or raw == "#":
        return _end(session, "Cancelled. Dial *384*65# to start.", "cancelled")
    if raw == "0" and session.state != "home":
        stack = list(session.stack or [])
        session.state = stack.pop() if stack else "home"
        session.stack = stack
        flag_modified(session, "stack")
        user = _load_user(db, session.phone)
        return _con(session, render(db, session, user))
    if raw == "0" and session.state == "home":
        return _con(session, "Main menu.\n" + menu(user))

    state = session.state
    if state == "home":
        if raw == "":
            return _con(session, menu(user))
        if user is None:
            if raw == "1":
                _push(session, "reg_name", reset_draft=True)
                return _con(session, render(db, session, user))
            return _invalid(session, menu(user))
        mapping = {
            "1": "sale_amount",
            "2": "exp_amount",
            "3": "today",
            "4": "month",
            "5": "pay_menu",
            "6": "score",
            "7": "share",
        }
        if raw not in mapping:
            return _invalid(session, menu(user))
        _push(session, mapping[raw], reset_draft=raw in {"1", "2"})
        return _con(session, render(db, session, user))

    if state == "reg_name":
        if len(raw) < 2:
            return _invalid(session, "Your name:")
        _draft(session, "name", raw[:80])
        _push(session, "reg_business")
        return _con(session, "Business name:")
    if state == "reg_business":
        if len(raw) < 2:
            return _invalid(session, "Business name:")
        _draft(session, "business", raw[:80])
        _push(session, "reg_area")
        return _con(session, render(db, session, user))
    if state == "reg_area":
        if raw not in AREAS:
            return _invalid(session, render(db, session, user))
        area, district = AREAS[raw]
        _draft(session, "area", area)
        _draft(session, "district", district)
        _push(session, "reg_pin")
        return _con(session, "Set a 4-6 digit PIN:")
    if state == "reg_pin":
        if not raw.isdigit() or not 4 <= len(raw) <= 6:
            return _invalid(session, "Set a 4-6 digit PIN:")
        _draft(session, "password_hash", hash_password(raw))
        _push(session, "reg_confirm")
        return _con(session, render(db, session, user))
    if state == "reg_confirm":
        if raw == "2":
            _home(session)
            return _con(session, "Not registered.\n" + menu(None))
        if raw != "1":
            return _invalid(session, render(db, session, user))
        draft = session.draft or {}
        created = User(
            role="trader",
            full_name=draft["name"],
            phone=session.phone,
            password_hash=draft["password_hash"],
            business_name=draft["business"],
            business_type="Informal trade",
            area=draft["area"],
            district=draft["district"],
            language="en",
        )
        db.add(created)
        db.flush()
        audit(db, actor_id=created.id, action="trader.registered", entity_type="user", entity_id=str(created.id), details={"via": "ussd"})
        send_sms(db, created.phone, "KwachaBook: you are registered. Web login uses this phone and the PIN you just set.", created)
        _home(session)
        return _con(session, "Registered.\nWeb login uses this PIN.\n" + menu(created))

    if state in {"sale_amount", "exp_amount"}:
        amount = parse_amount(raw)
        if amount is None:
            return _invalid(session, "Amount in kwacha:")
        _draft(session, "amount", str(amount))
        _push(session, "sale_item" if state == "sale_amount" else "exp_item")
        return _con(session, "Item name:")
    if state in {"sale_item", "exp_item"}:
        item = " ".join(raw.lower().split())
        if len(item) < 2 or not any(ch.isalpha() for ch in item):
            return _invalid(session, "Item name:")
        _draft(session, "item", item[:80])
        _push(session, "sale_confirm" if state == "sale_item" else "exp_confirm")
        return _con(session, render(db, session, user))
    if state in {"sale_confirm", "exp_confirm"}:
        assert user
        if raw == "2":
            _home(session)
            return _con(session, "Not saved.\n" + menu(user))
        if raw != "1":
            return _invalid(session, render(db, session, user))
        kind = "sale" if state.startswith("sale") else "expense"
        return _save_entry(db, session, user, kind)

    if state == "pay_menu":
        assert user
        period = unpaid_period(db, user)
        if raw != "1":
            return _invalid(session, render(db, session, user))
        if period is None:
            period = fast_forward(db, user)
        _draft(session, "period_id", str(period.id))
        _push(session, "pay_confirm")
        body = period_payload(period)
        return _con(
            session,
            f"Bill {format_kwacha(body['estimated_tax'])} for {period.year}-{period.month:02d}.\nSample rate only.\n1 Pay now\n2 Cancel",
        )
    if state == "pay_confirm":
        assert user
        if raw == "2":
            _home(session)
            return _con(session, "Not paid.\n" + menu(user))
        if raw != "1":
            return _invalid(session, "1 Pay now\n2 Cancel")
        period_id = (session.draft or {}).get("period_id")
        period = unpaid_period(db, user)
        if period is None or str(period.id) != period_id:
            period = unpaid_period(db, user)
        if period is None:
            _home(session)
            return _con(session, "No bill waiting.\n" + menu(user))
        payment = pay_period(db, user, period)
        _home(session)
        return _con(
            session,
            f"Paid {format_kwacha(payment.amount)}\nRef {payment.reference}\nSimulated. Not a ZRA receipt.\n" + menu(user),
        )

    if state == "share":
        assert user
        if user.score_share_consent:
            if raw != "1":
                return _invalid(session, render(db, session, user))
            user.score_share_consent = False
            user.consent_at = None
            audit(db, actor_id=user.id, action="score.consent", entity_type="user", entity_id=str(user.id), details={"share": False})
            _home(session)
            return _con(session, "Sharing is off.\n" + menu(user))
        if raw == "2":
            _home(session)
            return _con(session, "Not shared.\n" + menu(user))
        if raw != "1":
            return _invalid(session, render(db, session, user))
        user.score_share_consent = True
        user.consent_at = clock.now()
        audit(db, actor_id=user.id, action="score.consent", entity_type="user", entity_id=str(user.id), details={"share": True})
        send_sms(db, user.phone, "KwachaBook: you allowed simulated lenders to see your score. Turn this off with USSD option 7.", user)
        _home(session)
        return _con(session, "Sharing is on.\n" + menu(user))

    if state in {"today", "month", "score"}:
        return _invalid(session, render(db, session, user))
    return _invalid(session, menu(user))


def new_session(db: Session, session_id: str, phone: str, service_code: str) -> UssdSession:
    row = UssdSession(
        session_id=session_id,
        phone=phone,
        service_code=service_code or settings.ussd_service_code,
        state="home",
        stack=[],
        draft={},
        status="active",
        last_full_text="",
        expires_at=clock.now() + timedelta(seconds=settings.ussd_session_timeout_seconds),
    )
    db.add(row)
    db.flush()
    return row


def get_session(db: Session, session_id: str) -> UssdSession | None:
    return db.scalar(select(UssdSession).where(UssdSession.session_id == session_id))
