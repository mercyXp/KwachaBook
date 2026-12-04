from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import SmsMessage, User
from app.providers import sms_gateway


def send_sms(db: Session, phone: str, body: str, trader: User | None = None) -> SmsMessage:
    result = sms_gateway.send(phone, body)
    row = SmsMessage(
        trader_id=trader.id if trader else None,
        phone=phone,
        direction="outbound",
        body=body,
        sender_name=settings.sms_sender_name,
        provider=result.provider,
        provider_message_id=result.provider_message_id,
        simulated=result.simulated,
    )
    db.add(row)
    db.flush()
    return row


def record_inbound(db: Session, phone: str, body: str, trader: User | None) -> SmsMessage:
    row = SmsMessage(
        trader_id=trader.id if trader else None,
        phone=phone,
        direction="inbound",
        body=body,
        sender_name=phone,
        provider="simulated_handset",
        provider_message_id=None,
        simulated=True,
    )
    db.add(row)
    db.flush()
    return row


def thread_for(db: Session, phone: str, limit: int = 80) -> list[SmsMessage]:
    rows = db.scalars(
        select(SmsMessage).where(SmsMessage.phone == phone).order_by(SmsMessage.created_at.desc()).limit(limit)
    ).all()
    return list(reversed(rows))


def sms_payload(row: SmsMessage) -> dict:
    return {
        "id": str(row.id),
        "phone": row.phone,
        "direction": row.direction,
        "body": row.body,
        "sender_name": row.sender_name,
        "provider": row.provider,
        "simulated": row.simulated,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
