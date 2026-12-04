from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditLog


def _safe(value):
    if isinstance(value, Decimal):
        return f"{value:.6f}".rstrip("0").rstrip(".") if "." in f"{value:.6f}" else str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {k: _safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_safe(v) for v in value]
    return value


def audit(db: Session, *, actor_id, action: str, entity_type: str, entity_id: str | None = None, details: dict | None = None) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=_safe(details or {}),
        )
    )
    db.flush()
