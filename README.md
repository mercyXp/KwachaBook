# KwachaBook

AI bookkeeping on any phone. **Speak • Track • Grow.**

KwachaBook is a working prototype for Zambia’s informal traders — market stalls, kantemba shops, salons, tailors, and youth side-businesses. A trader records the day on a basic phone. The book turns that into ledger lines, a sample tax estimate, and an explainable score a lender can read if the trader agrees.

This repository is an **independent student prototype** for the ZRA × Zamtel Innovation Challenge 2026 (theme: Innovating Zambia’s Digital Future, especially inclusive digital finance). It is **not** an official ZRA or Zamtel product. It does **not** claim a partnership, endorsement, or live integration. USSD delivery, SMS, mobile money, tax filing, and lender offers in the default build are **simulated**.

The sample tax rate is an admin setting, seeded at 4% and labelled in the product as a sample. It is **not** the official current ZRA rate and must not be used for a real return.

## What you can click through

1. **Record.** When a customer pays the stall by Zamtel Money, MTN MoMo, or Airtel Money, the receipt is posted to the book on its own: sale, amount, date, payer, and channel. The trader does nothing. USSD (`*384*65#` is a fictional short code), SMS (`nagulisha tomato 450, bought stock 200`), and the bundled Soweto voice note are the path for **cash** sales and costs.
2. **Organise.** A rules parser (or an optional language model) writes sale/expense, item, kwacha amount, date, and confidence. A daily SMS sums the day and splits auto-captured mobile money from cash. Every outbound SMS is stored.
3. **Comply.** Fast-forward closes the previous month, texts a sample tax estimate, and pays it with simulated Zamtel mobile money. The receipt says it is simulated. A simulated filing acknowledgement is stored and is not sent to ZRA.
4. **Grow.** A logistic regression (`kb-logit-v3`), trained on labelled synthetic traders and temperature-scaled, scores the book from 0 to 100 and explains the move (“up because you recorded 26 of 30 days”, “up because 72% of recent sales were confirmed by a mobile-money provider”). Provider-confirmed receipts count as stronger evidence than a self-declared line. Consent lets a simulated lender see the score and offer a sample facility.
5. **Review.** Isolation Forest plus duplicate rules flag a sudden drop in declared sales or a double entry. Imported Airtel Money, MTN MoMo, and Zamtel statements are categorised, deduplicated against typed sales, and compared with what was declared. The match rate is one input to the score.
6. **Look ahead.** A 30-day cashflow projection uses recent trend and weekday pattern, with a band that widens over the horizon. The screen, the daily SMS, and USSD all say it is not a guarantee.
7. **Tax regime.** Most seeded traders are on a sample turnover tax. One salon is marked VAT-registered, sees a sample VAT net of costs, and can request a simulated Smart Invoice / VSDC preview. A sample annual threshold is configurable. None of these rates are the official ZRA rates.

Guided path: **Mwila sells vegetables at Soweto Market.** One button resets her books and replays the loop. You do not edit the database by hand. If the hall Wi-Fi or the API fails, turn on **Offline backup** on the demo page. That path replays the same story in the browser from a fixed seed (stage clock 5 Dec 2026) and has its own **Reset demo** button. `NEXT_PUBLIC_OFFLINE_DEMO=true` starts in that mode.

## Folder structure

```
backend/                 FastAPI, SQLAlchemy 2, Alembic, PostgreSQL
  app/api/               HTTP routes and RBAC dependencies
  app/services/          Ledger, parser, USSD state machine, tax, score, anomalies, tips, demo
  app/providers.py       USSD is the callback; SMS, mobile money, collections, ZRA, speech, and LLM are swappable
  app/samples/           Mwila's voice note and the transcript the fallback returns
  alembic/               Migrations, including merchant wallets and inbound collections
  tests/                 Parser, money, tax, score, USSD, RBAC, full demo
frontend/                Next.js App Router, TypeScript, Tailwind, shadcn-style UI, Recharts. Colours are CSS tokens in `app/globals.css` (black, white, flag red, green). The K mark is `logo-dark.png` (white strokes, for black) and `logo-light.png` (near-black strokes, for white). Paths live in `lib/logo.ts`.
  app/                   Landing, login, trader PWA, USSD phone, SMS, voice, demo, lender, ZRA desk
  public/logo.png        Brand lockup
render.yaml              Render web service + Postgres
docker-compose.yml       Optional local stack
```

## Run it locally

Requirements: Python 3.12, Node 22, PostgreSQL 16.

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install && cd ..

# Database (adjust if you already have a role)
sudo -u postgres psql -c "CREATE USER kwachabook WITH PASSWORD 'kwachabook' SUPERUSER;"
sudo -u postgres createdb -O kwachabook kwachabook

cd backend
../.venv/bin/alembic upgrade head
../.venv/bin/python -m app.seed
../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

In another terminal:

```bash
cd frontend
# optional: echo 'NEXT_PUBLIC_API_URL=http://127.0.0.1:8000' > .env.local
npm run dev
```

Open http://127.0.0.1:3000.

Copy `.env.example` if you want to point at another database or add an OpenAI key. Money is `NUMERIC` in Postgres and `Decimal` in Python.

Collections environment:

| Variable | Default | Meaning |
| --- | --- | --- |
| `COLLECTIONS_PROVIDER` | `simulated` | `simulated` accepts the inbound webhook and labels every receipt simulated. `http` is the real-adapter shape: a signature-checked webhook is stored with `simulated=false`. Neither value places an outbound call to Zamtel, MTN, or Airtel. |
| `COLLECTIONS_WEBHOOK_SECRET` | empty, then `USSD_GATEWAY_TOKEN` | Shared secret for `X-Gateway-Token`, `X-Collections-Token`, or the HMAC header. |
| `USSD_GATEWAY_TOKEN` | `kwachabook-demo-gateway` | Demo gateway token. Also the collections secret when the one above is empty. |

Docker Compose is optional and starts Postgres, the API, and the web app:

```bash
docker compose up --build
```

### Tests

```bash
# needs a second empty database: kwachabook_test, same user
cd backend && ../.venv/bin/pytest
```

With both servers running:

```bash
cd frontend && npx playwright install chromium && npm run test:e2e
```

## Demo accounts

All people, phones, and TPINs are fictional.

| Role | Email | Phone | Password |
| --- | --- | --- | --- |
| Trader · Mwila Phiri, Soweto vegetables | mwila@kwachabook.test | 0977001001 | `DemoTrader!2026` |
| Trader · Chanda Banda, Kamwala salon | chanda@kwachabook.test | 0967001002 | `DemoTrader!2026` |
| Trader · Bwalya Mulenga, City Market tailor (anomaly case) | bwalya@kwachabook.test | 0957001003 | `DemoTrader!2026` |
| Trader · Taonga Zulu, Chisokone kantemba | taonga@kwachabook.test | 0977001004 | `DemoTrader!2026` |
| Trader · Lweendo Mwape, Garden phone accessories | lweendo@kwachabook.test | 0967001005 | `DemoTrader!2026` |
| Lender · Grace Nkonde, Lusaka Micro Loans (simulated) | lender@kwachabook.test | 0977002001 | `DemoLender!2026` |
| Admin · ZRA demo officer | admin@kwachabook.test | 0950009001 | `DemoAdmin!2026` |

The login screen can enter these for you. `POST /api/auth/demo` does the same while `DEMO_MODE=true`. Turn that off before any public deployment.

USSD registration sets a 4–6 digit PIN. That PIN is the web password for that new phone. The simulator trusts the phone number the way a telco gateway would pass an MSISDN. The demo gateway token is `kwachabook-demo-gateway` unless you change `USSD_GATEWAY_TOKEN`. It is a sandbox secret, not a production control.

## Mwila, in order

1. Sign in as Mwila, or open **Mwila’s demo** and press **Run Mwila’s day**. The run posts a simulated customer payment to her Zamtel till before the cash voice note, then the daily SMS names both.
2. Or open **Pay** and press **Customer pays Mwila**. The sale appears on the dashboard as auto-captured, labelled simulated, and the score reasons update. She does not type it.
3. Cash, by hand: USSD → Dial → 1 Sale → amount → item → 1 Yes. SMS the mixed line. Voice → **Use Mwila’s sample**.
4. The dashboard charts, the auto/cash split, and the tax card read those rows back from Postgres.
5. After the guided run, the score reasons include how many of the last 30 days were recorded and whether a mobile-money provider confirmed part of the sales, the lender desk lists Mwila because she consented, and the ZRA desk lists her sample payment.

## What is real and what is simulated

| Piece | Default | Real adapter |
| --- | --- | --- |
| Ledger, tax maths, sessions, audit | Real Postgres | — |
| USSD menus | Real state machine behind `POST /api/ussd` | A Zamtel or aggregator callback (Africa’s Talking form is accepted at `/api/ussd/africastalking`) |
| SMS | Simulated gateway, messages stored | `SMS_PROVIDER=http` and `SMS_WEBHOOK_URL` |
| Mobile money (tax payment out) | `zamtel_momo_simulated`, always succeeds | `MOMO_PROVIDER=http` and `MOMO_WEBHOOK_URL` |
| Customer collections in | `zamtel_collections_simulated`, `mtn_collections_simulated`, or `airtel_collections_simulated` on `POST /api/collections/webhook`. Shared secret or HMAC. Idempotent on the provider transaction id. A repeat of a cash sale or an imported statement is linked, not booked twice. The UI says simulated. | `COLLECTIONS_PROVIDER=http` and `COLLECTIONS_WEBHOOK_SECRET`. The network POSTs here. Payload shapes for Zamtel, MTN, and Airtel are documented on `MerchantCollections` in `app/providers.py`. This mode does not call those APIs. |
| ZRA filing | `zra_simulated` acknowledgement | `ZRA_PROVIDER=http` and `ZRA_WEBHOOK_URL` |
| Smart Invoice / VSDC | Simulated preview for VAT-registered traders only | `ZRA_VSDC_PROVIDER=http` and `ZRA_VSDC_WEBHOOK_URL` |
| Statement import | CSV parser for Airtel, MTN, and Zamtel layouts, rules categoriser | Same parser; optional LLM categorisation when `OPENAI_API_KEY` is set |
| Speech-to-text | Bundled Mwila transcript when the audio hash matches | `OPENAI_API_KEY` uses `OPENAI_TRANSCRIBE_MODEL` (default `gpt-4o-mini-transcribe`) |
| Parsing and tips | Deterministic rules, including Bemba/Nyanja market words | Same key uses `OPENAI_CHAT_MODEL` (default `gpt-4o-mini`); rules remain the fallback |
| Score | Logistic regression (`kb-logit-v3`) fit on synthetic labels, temperature-scaled, reasons from feature contributions. Verified share is provider-confirmed sale volume over all sales in 30 days. Verified consistency is the share of recorded days that had one of those inflows. | Retrain on consented real books only with a lawful basis |
| Anomalies | Isolation Forest on daily sales, plus a duplicate rule | Same code, real history |
| Lender offers | Threshold and a sample 4.5% / 30-day illustration | A licensed lender’s own decisioning |

Provider names are returned by `GET /api/health` and shown on the landing page. The UI never calls a simulated rail a live Zamtel or ZRA service.

Off-the-shelf speech models are weak in Bemba and Nyanja. **Local-language voice is a roadmap item. Local-language text parsing is supported now** (`nagulisha` / `ndagulitsa` sold, `ndagula` / `nagula` / `nashita` bought, `lelo` today, `dzulo` yesterday). In this prototype `mailo` is treated as the previous day.

## What a real rollout needs

- A Zamtel USSD short code (or an aggregator agreement), a signed callback, and session billing.
- Merchant collection agreements with **Zamtel Money, MTN MoMo, and Airtel Money**: a till or merchant wallet for each trader, a sandbox, and a signed payment-received webhook aimed at `POST /api/collections/webhook` (`X-Gateway-Token` / `X-Collections-Token`, or `X-Kwachabook-Signature: sha256=<HMAC-SHA256 of the raw body>`). Set `COLLECTIONS_PROVIDER=http` only after that agreement. The simulated provider never calls a live rail and never labels a simulated receipt as live. Traders link the till in the app so the payment maps to the right book, whichever phone either person is using.
- A Zamtel Mobile Money contract for the separate tax-payment leg. That simulator does not move value either.
- ZRA’s own interface for the tax product you are actually filing (the prototype does not guess Smart Invoice or turnover-tax rules beyond a labelled sample rate).
- TPIN verification against ZRA, not the fake 10-digit numbers in the seed.
- A Data Protection Act basis for storing trader data and for sharing a score. Consent in the prototype is a boolean, not a legal consent record.
- A licensed lender, a credit-information agreement if a bureau is involved, and a model trained on real repayment data. This score is not a bureau score.
- An OpenAI (or compatible) key if you want live speech and phrasing. Without it, the demo still runs.
- Someone to own the sample rate so it is never confused with the rate in force.

## Deploy

This blueprint fits a **Render Hobby (free) account**: one free web service and one free Postgres, both in Frankfurt. There is no pre-deploy command. On every boot, `backend/start.sh` runs `alembic upgrade head`, then `python -m app.seed`, then uvicorn on `0.0.0.0:$PORT`. The seed upserts the demo people and **does not rebuild a trader’s book if they already have ledger rows**, so a cold start does not duplicate or wipe data. `GET /health` does not touch the database, so Render’s health check stays cheap.

Render’s **free Postgres expires after a limited period** (30 days on the current free plan). Check the expiry date in the Render dashboard before a judging session and create a fresh database if it has lapsed. The free web service **sleeps after about 15 minutes** without traffic. The first request shows “Waking up the server…” and retries. **Use offline demo** on that card opens the stage demo in the browser with no API.

1. **Render.** In the dashboard, New → Blueprint, and point it at this repo (`render.yaml`). Apply it on the Hobby workspace. The blueprint creates `kwachabook-db` (`plan: free`) and `kwachabook-api` (`plan: free`) and wires `DATABASE_URL` from the database. After the first deploy, copy the service URL (for example `https://kwachabook-api.onrender.com`).
2. **Vercel.** Import the same repo. Set the root directory to `frontend`. Set `NEXT_PUBLIC_API_URL` to the Render URL with no trailing slash. Set `NEXT_PUBLIC_GATEWAY_TOKEN` to the **same value** as the API’s `USSD_GATEWAY_TOKEN` (the blueprint generates that secret; copy it from the Render service environment). Deploy.
3. **CORS.** On the Render service, set `CORS_ORIGINS` to the Vercel URL (for example `https://kwachabook.vercel.app`). Redeploy or let the next restart pick it up. `https://*.vercel.app` is already allowed by the API, so a preview URL works before you set the exact origin.

`DATABASE_URL` may be a Render `postgres://` string or an external `postgresql://…?sslmode=require` URL (including `channel_binding=require`). The app rewrites the scheme for SQLAlchemy and psycopg and leaves the SSL parameters in place. A real `OPENAI_API_KEY` is optional.

## Limits

- The tax figure is a sample on turnover, not a prepared return.
- The score is trained on synthetic labels so the demo is explainable and repeatable. It is not a credit decision.
- The anomaly copy is a bookkeeping check, not an allegation.
- Bemba/Nyanja coverage is a word list, not a full grammar, and voice in those languages is not solved here.
- The USSD and SMS simulators trust a demo gateway token. Replace that before any untrusted network.
- Render’s disk is unnecessary; the ledger lives in Postgres. Do not store uploads on the instance disk.
- A free Render web service sleeps, and the free database expires. See Deploy.
