PY ?= .venv/bin/python

.PHONY: install migrate seed test api web

install:
	python3 -m venv .venv
	$(PY) -m pip install -r backend/requirements.txt
	cd frontend && npm install

migrate:
	cd backend && ../$(PY) -m alembic upgrade head

seed:
	cd backend && ../$(PY) -m app.seed

test:
	cd backend && ../$(PY) -m pytest

api:
	cd backend && ../$(PY) -m uvicorn app.main:app --host 0.0.0.0 --port 8000

web:
	cd frontend && npm run dev
