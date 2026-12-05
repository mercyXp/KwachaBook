"""Idempotent fictional seed. Re-running does not wipe books that already have entries."""

from sqlalchemy import func, select

from app.accounts import ADMIN, ADMIN_PASSWORD, LENDER, LENDER_PASSWORD, TRADERS, TRADER_PASSWORD
from app.core.db import SessionLocal
from app.models import LedgerEntry, User
from app.services.audit import audit
from app.services.books import rebuild_books, upsert_user
from app.services.collections import ensure_primary_wallet
from app.services.scoring import ensure_model
from app.services.tax import ensure_default_rate


def seed() -> None:
    ensure_model()
    db = SessionLocal()
    try:
        ensure_default_rate(db)
        upsert_user(db, role="lender", password=LENDER_PASSWORD, tpin=None, **{k: v for k, v in LENDER.items()})
        upsert_user(db, role="admin", password=ADMIN_PASSWORD, tpin=None, **{k: v for k, v in ADMIN.items()})
        for spec in TRADERS:
            fields = {
                "full_name": spec["full_name"],
                "phone": spec["phone"],
                "email": spec["email"],
                "tpin": spec["tpin"],
                "business_name": spec["business_name"],
                "business_type": spec["business_type"],
                "area": spec["area"],
                "district": spec["district"],
                "tax_regime": spec.get("tax_regime", "turnover"),
            }
            user = upsert_user(db, role="trader", password=TRADER_PASSWORD, **fields)
            ensure_primary_wallet(db, user, "zamtel")
            existing = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == user.id))
            if not existing:
                rebuild_books(db, user, spec, include_sms=False)
        if db.scalar(select(func.count()).select_from(User).where(User.role == "admin")):
            admin = db.scalar(select(User).where(User.email == ADMIN["email"]))
            already = db.scalar(
                select(func.count()).select_from(__import__("app.models", fromlist=["AuditLog"]).AuditLog).where(
                    __import__("app.models", fromlist=["AuditLog"]).AuditLog.action == "seed.completed"
                )
            )
            if not already:
                audit(db, actor_id=admin.id, action="seed.completed", entity_type="system", entity_id=None, details={"traders": len(TRADERS)})
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    print("Seed complete.")
