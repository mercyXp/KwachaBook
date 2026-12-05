from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnomalyFlag, CreditScore, LedgerEntry, TaxPeriod, User
from app.money import q2
from app.services import clock

FEATURE_NAMES = [
    "days_recorded_30",
    "tax_paid_rate",
    "net_margin",
    "log_turnover_30",
    "anomaly_count",
    "tenure_days",
    "mm_match_rate",
    "verified_share",
    "verified_consistency",
]
MODEL_VERSION = "kb-logit-v3"
ARTIFACT = Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "score_model.joblib"
_CACHE: dict | None = None

CANONICAL = {
    "strong": {"days_recorded_30": 26, "tax_paid_rate": 1, "net_margin": 0.45, "log_turnover_30": float(np.log1p(9000)), "anomaly_count": 0, "tenure_days": 120, "mm_match_rate": 0.8, "verified_share": 0.72, "verified_consistency": 0.7},
    "recorded": {"days_recorded_30": 26, "tax_paid_rate": 1, "net_margin": 0.8, "log_turnover_30": float(np.log1p(8000)), "anomaly_count": 0, "tenure_days": 120, "mm_match_rate": 0.0, "verified_share": 0.0, "verified_consistency": 0.0},
    "steady": {"days_recorded_30": 25, "tax_paid_rate": 0, "net_margin": 0.45, "log_turnover_30": float(np.log1p(8000)), "anomaly_count": 0, "tenure_days": 100, "mm_match_rate": 0.1, "verified_share": 0.05, "verified_consistency": 0.05},
    "building": {"days_recorded_30": 8, "tax_paid_rate": 0, "net_margin": 0.2, "log_turnover_30": float(np.log1p(1200)), "anomaly_count": 1, "tenure_days": 30, "mm_match_rate": 0.0, "verified_share": 0.0, "verified_consistency": 0.0},
}


@dataclass
class ScoreResult:
    score: float
    band: str
    reasons: list[dict]
    features: dict
    model_version: str


def band_for(score: float) -> str:
    if score >= 75:
        return "Strong"
    if score >= 60:
        return "Steady"
    if score >= 40:
        return "Emerging"
    return "Building"


def _train() -> dict:
    rng = np.random.default_rng(2026)
    n = 6000
    days = rng.integers(0, 31, n).astype(float)
    tax = rng.integers(0, 2, n).astype(float)
    margin = np.clip(rng.normal(0.3, 0.3, n), -0.5, 0.9)
    log_turnover = np.log1p(rng.uniform(0, 15000, n))
    anomalies = rng.choice([0, 0, 0, 1, 1, 2, 3], n).astype(float)
    tenure = rng.integers(1, 300, n).astype(float)
    match = rng.random(n)
    match[rng.random(n) < 0.35] = 0
    verified_share = rng.random(n)
    verified_share[rng.random(n) < 0.4] = 0
    verified_consistency = rng.random(n)
    verified_consistency[rng.random(n) < 0.4] = 0
    verified_consistency[verified_share == 0] *= 0.15
    latent = (
        0.08 * (days - 15)
        + 0.9 * tax
        + 0.5 * margin
        + 0.05 * log_turnover
        - 0.7 * anomalies
        + 0.001 * tenure
        + 0.35 * match
        + 0.85 * verified_share
        + 0.45 * verified_consistency
    )
    labels = (latent + rng.normal(0, 1.1, n) > 0.4).astype(int)
    matrix = np.column_stack(
        [days, tax, margin, log_turnover, anomalies, tenure, match, verified_share, verified_consistency]
    )
    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=800, random_state=2026, C=0.3)),
        ]
    )
    pipeline.fit(matrix, labels)
    temperature = _choose_temperature(pipeline)
    return {"pipeline": pipeline, "temperature": temperature, "features": FEATURE_NAMES, "version": MODEL_VERSION}


def _vector(pipeline: Pipeline, features: dict) -> np.ndarray:
    return np.array([[float(features[name]) for name in FEATURE_NAMES]], dtype=float)


def _decision(pipeline: Pipeline, features: dict) -> float:
    return float(pipeline.decision_function(_vector(pipeline, features))[0])


def _score_from_decision(decision: float, temperature: float) -> float:
    probability = 1.0 / (1.0 + np.exp(-decision / temperature))
    return round(float(probability * 100), 1)


def _choose_temperature(pipeline: Pipeline) -> float:
    best = 2.0
    best_gap = -1.0
    for temperature in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0):
        strong = _score_from_decision(_decision(pipeline, CANONICAL["strong"]), temperature)
        recorded = _score_from_decision(_decision(pipeline, CANONICAL["recorded"]), temperature)
        steady = _score_from_decision(_decision(pipeline, CANONICAL["steady"]), temperature)
        building = _score_from_decision(_decision(pipeline, CANONICAL["building"]), temperature)
        gap = recorded - steady
        fits = recorded >= 78 and steady < 75 and building < 45 and gap >= 8 and strong >= recorded
        if fits:
            return temperature
        if gap > best_gap:
            best_gap = gap
            best = temperature
    return best


def ensure_model() -> dict:
    global _CACHE
    if _CACHE and _CACHE.get("version") == MODEL_VERSION:
        return _CACHE
    if ARTIFACT.exists():
        loaded = joblib.load(ARTIFACT)
        if loaded.get("version") == MODEL_VERSION and loaded.get("features") == FEATURE_NAMES:
            _CACHE = loaded
            return loaded
    trained = _train()
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(trained, ARTIFACT)
    _CACHE = trained
    return trained


def _reason(name: str, value: float, contribution: float) -> dict:
    up = contribution >= 0
    if name == "days_recorded_30":
        recorded = int(round(value))
        text = (
            f"up because you recorded {recorded} of 30 days"
            if up
            else f"down because only {recorded} of 30 days were recorded"
        )
    elif name == "tax_paid_rate":
        text = (
            "up because you paid your sample tax estimate"
            if up and value >= 0.5
            else "down because no sample tax payment is on record yet"
            if value < 0.5
            else "up because sample tax payments are on record"
        )
    elif name == "net_margin":
        text = "up because costs are a modest share of sales" if up else "down because costs are high relative to sales"
    elif name == "log_turnover_30":
        text = "up because recent turnover is enough to read a pattern" if up else "down because recent turnover is very small"
    elif name == "mm_match_rate":
        percent = int(round(value * 100))
        if value <= 0:
            text = "down because no mobile-money statement matches declared sales yet" if not up else "up because the statement check is clear"
        elif up:
            text = f"up because {percent}% of declared sales match mobile-money records"
        else:
            text = f"down because only {percent}% of declared sales match mobile-money records"
    elif name == "verified_share":
        percent = int(round(value * 100))
        if value <= 0:
            text = (
                "down because none of the recent sales were confirmed by a mobile-money provider"
                if not up
                else "up because the provider check on sales is clear"
            )
        elif up:
            text = f"up because {percent}% of recent sales were confirmed by a mobile-money provider"
        else:
            text = f"down because only {percent}% of recent sales were confirmed by a mobile-money provider"
    elif name == "verified_consistency":
        percent = int(round(value * 100))
        if value <= 0:
            text = (
                "down because verified mobile-money inflows are not a regular pattern yet"
                if not up
                else "up because verified mobile-money inflows are steady"
            )
        elif up:
            text = f"up because verified mobile-money inflows landed on {percent}% of the days you recorded"
        else:
            text = f"down because verified inflows covered only {percent}% of the days you recorded"
    elif name == "anomaly_count":
        count = int(round(value))
        text = (
            f"down because {count} unusual pattern(s) were flagged"
            if count
            else "up because no unusual sales patterns are open"
        )
    else:
        days = int(round(value))
        text = f"up because the record goes back {days} days" if up else "down because the record is still new"
    return {
        "feature": name,
        "direction": "up" if up else "down",
        "text": text,
        "contribution": round(float(contribution), 4),
    }


def explain(features: dict, bundle: dict | None = None) -> ScoreResult:
    bundle = bundle or ensure_model()
    pipeline: Pipeline = bundle["pipeline"]
    temperature = float(bundle["temperature"])
    vector = _vector(pipeline, features)
    scaler = pipeline.named_steps["scaler"]
    clf = pipeline.named_steps["clf"]
    scaled = scaler.transform(vector)[0]
    contributions = clf.coef_[0] * scaled
    decision = float(clf.decision_function(scaled.reshape(1, -1))[0])
    score = _score_from_decision(decision, temperature)
    reasons = [_reason(FEATURE_NAMES[i], float(vector[0][i]), float(contributions[i])) for i in range(len(FEATURE_NAMES))]
    reasons.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    # Always keep the recording and tax reasons visible; they are real contributions.
    pinned_names = ["days_recorded_30", "tax_paid_rate", "verified_share", "verified_consistency"]
    pinned = [next(item for item in reasons if item["feature"] == name) for name in pinned_names]
    rest = [item for item in reasons if item["feature"] not in set(pinned_names)]
    ordered = pinned + rest[:1]
    clean_features = {key: round(float(features[key]), 4) for key in FEATURE_NAMES}
    return ScoreResult(score=score, band=band_for(score), reasons=ordered, features=clean_features, model_version=MODEL_VERSION)


def _sum(db: Session, trader_id, start, end, entry_type: str | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
        LedgerEntry.trader_id == trader_id,
        LedgerEntry.occurred_on >= start,
        LedgerEntry.occurred_on <= end,
    )
    if entry_type:
        stmt = stmt.where(LedgerEntry.entry_type == entry_type)
    return q2(db.scalar(stmt) or 0)


def compute_features(db: Session, user: User, today=None) -> dict:
    today = today or clock.today()
    start = today - timedelta(days=29)
    sales = _sum(db, user.id, start, today, "sale")
    expenses = _sum(db, user.id, start, today, "expense")
    days = db.scalar(
        select(func.count(func.distinct(LedgerEntry.occurred_on))).where(
            LedgerEntry.trader_id == user.id,
            LedgerEntry.occurred_on >= start,
            LedgerEntry.occurred_on <= today,
        )
    ) or 0
    periods = db.scalars(select(TaxPeriod).where(TaxPeriod.trader_id == user.id)).all()
    closed = [period for period in periods if period.status in {"sms_sent", "confirmed", "paid", "estimated"}]
    if not closed:
        tax_rate = 0.0
    else:
        paid = sum(1 for period in closed if period.status == "paid")
        tax_rate = paid / len(closed)
    if sales > 0:
        margin = float((sales - expenses) / sales)
    else:
        margin = 0.0
    margin = max(-1.0, min(1.0, margin))
    anomalies = db.scalar(
        select(func.count()).select_from(AnomalyFlag).where(AnomalyFlag.trader_id == user.id, AnomalyFlag.status == "open")
    ) or 0
    created = user.created_at.date() if user.created_at else today
    tenure = max(0, (today - created).days)
    from app.services.statements import match_rate_for

    verified_share, verified_consistency = _verified_signals(db, user.id, start, today)
    return {
        "days_recorded_30": float(days),
        "tax_paid_rate": float(tax_rate),
        "net_margin": float(margin),
        "log_turnover_30": float(np.log1p(float(sales))),
        "anomaly_count": float(anomalies),
        "tenure_days": float(tenure),
        "mm_match_rate": float(match_rate_for(db, user, today)),
        "verified_share": verified_share,
        "verified_consistency": verified_consistency,
    }


def _verified_signals(db: Session, trader_id, start, today) -> tuple[float, float]:
    rows = db.scalars(
        select(LedgerEntry).where(
            LedgerEntry.trader_id == trader_id,
            LedgerEntry.entry_type == "sale",
            LedgerEntry.occurred_on >= start,
            LedgerEntry.occurred_on <= today,
        )
    ).all()
    if not rows:
        return 0.0, 0.0
    total = sum((q2(row.amount) for row in rows), Decimal("0"))
    verified_amount = sum((q2(row.amount) for row in rows if row.verified), Decimal("0"))
    share = float(verified_amount / total) if total > 0 else 0.0
    recorded_days = {row.occurred_on for row in rows}
    verified_days = {row.occurred_on for row in rows if row.verified}
    consistency = (len(verified_days) / len(recorded_days)) if recorded_days else 0.0
    return max(0.0, min(1.0, share)), max(0.0, min(1.0, consistency))


def recompute(db: Session, user: User, today=None) -> CreditScore:
    features = compute_features(db, user, today=today)
    result = explain(features)
    row = CreditScore(
        trader_id=user.id,
        score=Decimal(str(result.score)),
        band=result.band,
        model_version=result.model_version,
        reasons=result.reasons,
        features=result.features,
        created_at=clock.now(),
    )
    db.add(row)
    db.flush()
    return row


def latest_score(db: Session, user: User) -> CreditScore | None:
    return db.scalar(select(CreditScore).where(CreditScore.trader_id == user.id).order_by(CreditScore.created_at.desc()))


def score_payload(row: CreditScore | None) -> dict | None:
    if row is None:
        return None
    return {
        "score": float(row.score),
        "band": row.band,
        "model_version": row.model_version,
        "reasons": row.reasons,
        "features": row.features,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "note": "Logistic regression trained on labelled synthetic traders, then temperature-scaled. Reasons are feature contributions, not a bureau score.",
    }
