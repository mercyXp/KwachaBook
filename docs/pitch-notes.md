# KwachaBook pitch notes

Independent prototype for the ZRA × Zamtel Innovation Challenge 2026. Not an official ZRA or Zamtel service. No partnership is claimed. Rates, mobile money, USSD delivery, and Smart Invoice calls in this build are simulated and labelled as such.

## The problem

Most of Zambia’s traders sell from a table, a kantemba, a salon chair, or a tailor’s stool. The day’s takings are in their head, on a scrap of paper, or in a single mobile-money alert they will not open again. A basic phone is normal. A smartphone app, a laptop, and a bookkeeper are not.

Without a daily record it is hard to see whether the stall made money, hard to estimate tax, and hard for a lender to tell a steady trader from a guess. The people who most need a book are the ones least able to start one.

## The solution

KwachaBook is bookkeeping that starts on the phone people already have. The tagline is Speak • Track • Grow.

A trader records a sale or a cost with a USSD menu, a free-text SMS (including market Bemba and Nyanja mixed with English), or a voice note. The book turns that into ledger lines in kwacha. At month end it shows turnover and a **sample** tax estimate for the trader’s regime, and can collect that estimate with simulated Zamtel mobile money. Keep the habit and the book becomes something a lender can read, with the trader’s consent.

Traders who already receive Airtel Money, MTN MoMo, or Zamtel statements can import the CSV. The book categorises the lines, skips ones that match a sale they already typed, and shows declared sales next to the statement evidence.

## How it works

1. **Record.** USSD `*384*65#` (a fictional short code in this prototype), SMS, or a voice note. The USSD session is a real state machine: back, cancel, invalid input, and timeout.
2. **Organise.** Speech-to-text, then a parser. With no API key the speech step uses the bundled Soweto sample and the parser is a deterministic rules engine. With a key, both steps call the configured provider and fall back to the rules if the call fails.
3. **Cross-check.** Statement CSVs are detected by their columns. New lines join the ledger. A line within K1 of a same-day sale or cost you already entered is linked, not added again.
4. **Comply.** Turnover-tax traders get a sample rate on turnover. VAT-registered traders get sample output VAT minus sample input VAT, plus a note that Smart Invoice would apply and a simulated VSDC preview. The ZRA desk can change the sample rates and the sample annual threshold. Prepared bills keep the rate they were calculated with.
5. **Look ahead.** A 30-day (up to 60-day) projection combines a trend with weekday pattern. The band widens as the days go out. Dashboard, daily SMS, and USSD all say it is not a guarantee.
6. **Grow.** A logistic regression trained on labelled synthetic traders scores the book from 0 to 100. Reasons are feature contributions, including how many of the last 30 days were recorded, whether the sample tax was paid, and what share of declared sales match a statement.
7. **Review.** Isolation Forest flags a sudden drop in daily sales. A second rule flags duplicate lines and a wide gap between declared sales and statement receipts. The language is a bookkeeping check, not an accusation.

If the network or the API fails during a live demonstration, **Offline backup** on the demo page replays Mwila’s story in the browser from a fixed seed. Reset demo puts that copy back to the start. The normal mode remains FastAPI and Postgres.

## AI in the product

- **Rules parser** for messy English, Bemba, and Nyanja text (`nagulisha` / `ndagulitsa` sold, `ndagula` / `nagula` bought). This works with no key.
- **Optional language model** for the same extraction, and to rewrite a tip that was first built from the trader’s own totals. Numbers are not invented.
- **Optional speech API.** Off-the-shelf speech models are weak in Bemba and Nyanja. Local-language voice is a roadmap item. Local-language text is supported now.
- **Logistic regression** (`kb-logit-v2`), temperature-scaled so scores spread across 0–100 instead of saturating. Trained on synthetic labels so the demo is repeatable. It is not a bureau score.
- **Isolation Forest** on the trader’s own daily sales, plus the statement gap rule.
- **Cashflow projection** from the trader’s recent nets. Statistical, labelled as a projection.

## Who gets value

**Traders.** A record that fits a basic phone, a daily SMS, a sample tax figure they can see before anyone asks, and a plain-language explanation of why a lender might trust the book.

**ZRA.** A path from “no books” to a monthly turnover figure and a payment reference, plus anonymised area totals and review flags. Nothing in this prototype is filed to ZRA. The sample rates are not the rates in force.

**Zamtel.** USSD and SMS are the front door, and Zamtel mobile money is the collection rail in the design. In this build both are simulated. A real short code and a real wallet API are the live step.

**Lenders.** They see only traders who consented, and they see a score and reasons, not the whole ledger. Offers in the prototype are simulated, with a sample interest figure.

## Revenue model

The prototype does not take fees. A live service can charge in layers that stay small for the trader:

- A low monthly bookkeeping fee, or a few ngwee on the USSD session, collected on the same mobile-money rail.
- A fee only when a sample tax payment is completed, shared with the payment aggregator under a BoZ-licensed arrangement.
- A referral or success fee from a lender when a consented introduction becomes a loan, disclosed to the trader before the score is shared.
- Later, a paid tier for VAT-registered traders who want the Smart Invoice / VSDC connection once ZRA approves it.

The free habit — one SMS a day — is what makes the paid steps possible. The book has to be useful before it is a bill.

## Demo script

Accounts are fictional. Passwords are in the README.

1. Open the landing page. Point at the prototype banner: not an official ZRA or Zamtel product.
2. Sign in as Mwila Phiri (Soweto vegetables) or press **Run Mwila’s day**.
3. Show the voice line `nagulisha tomato 450, sold cabbage 320, bought stock 200` landing as three ledger rows, then the daily SMS.
4. Fast-forward closes the previous month. Read the sample-rate warning out loud. Pay with simulated Zamtel mobile money. The receipt says it is simulated.
5. The score rises. Read “up because you recorded 26 of 30 days”.
6. Sign in as the lender. Mwila appears only after she consents. The offer is marked simulated.
7. Sign in as the ZRA demo officer. Mwila is on the compliant list. Area totals have no names. Bwalya’s stall shows a drop flag. Chanda is the VAT-registered example: open her tax page for the Smart Invoice note and the simulated VSDC preview.
8. As Mwila, import the Airtel sample CSV. Show new lines, a duplicate that was not double-counted, and the declared-versus-statement card. Mention the 30-day projection and the words “not a guarantee”.
9. If the network drops, switch on **Offline backup**, run the day again, and hit **Reset demo**. The numbers stay the same across a reload.

## From this demo to a live service

This repository is the prototype. Going live needs approvals this team does not have yet:

- **PACRA and a TPIN.** The business that operates KwachaBook needs its own registration, and each trader’s TPIN has to be checked with ZRA. The 10-digit numbers in the seed are fake.
- **A BoZ-licensed payment aggregator.** Collecting the sample tax, or any fee, means a licensed partner. The Zamtel mobile-money calls here always succeed and move no value.
- **A Zamtel USSD short code** (or an aggregator session) with a signed callback. The code `*384*65#` is fictional. The demo gateway token must be replaced.
- **ZRA VSDC / Smart Invoice approval** before a VAT-registered trader’s invoice is anything other than the simulated preview in this build.
- A Data Protection Act basis for storing the books and for sharing a score. Consent in the prototype is a switch, not a legal record.
- A lender licence and, if a bureau is involved, the bureau’s own agreement. Retrain the score only on real repayment data collected lawfully.

Until those exist, every screen should keep saying what this one says: prototype, sample rate, simulated rail.
