#!/bin/sh
# Render free instances have no pre-deploy command. Migrate and seed on boot.
# The seed upserts demo people and skips books that already have entries.
set -e
alembic upgrade head
python -m app.seed
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
