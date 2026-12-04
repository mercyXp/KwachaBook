from decimal import Decimal

from sqlalchemy import func, select

from app.accounts import MWILA_PHONE
from app.core.config import Settings
from app.models import LedgerEntry, User
from app.seed import seed


def test_database_url_keeps_neon_ssl_parameters():
    neon = Settings(
        database_url="postgres://user:pass@ep-example.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    normalized = neon.database_url_normalized
    assert normalized.startswith("postgresql+psycopg://user:pass@ep-example.eu-central-1.aws.neon.tech/neondb?")
    assert "sslmode=require" in normalized
    assert "channel_binding=require" in normalized

    plain = Settings(database_url="postgresql://user:pass@localhost:5432/kwachabook?sslmode=require")
    assert plain.database_url_normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in plain.database_url_normalized

    already = Settings(database_url="postgresql+psycopg://user:pass@localhost/kwachabook")
    assert already.database_url_normalized == "postgresql+psycopg://user:pass@localhost/kwachabook"


def test_seed_is_idempotent(db):
    seed()
    db.expire_all()
    mwila = db.scalar(select(User).where(User.phone == MWILA_PHONE))
    assert mwila is not None
    users_before = db.scalar(select(func.count()).select_from(User))
    rows_before = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == mwila.id))
    assert users_before >= 7
    assert rows_before > 10

    sample = db.scalar(select(LedgerEntry).where(LedgerEntry.trader_id == mwila.id))
    sample.amount = Decimal("1.23")
    db.commit()

    seed()
    db.expire_all()
    users_after = db.scalar(select(func.count()).select_from(User))
    rows_after = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.trader_id == mwila.id))
    kept = db.get(LedgerEntry, sample.id)
    assert users_after == users_before
    assert rows_after == rows_before
    assert kept.amount == Decimal("1.23")
