"""Cashflow projection from recent daily nets. A projection, not a promise."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
from sqlalchemy.orm import Session

from app.models import User
from app.money import format_kwacha, q2
from app.services import clock
from app.services.ledger import totals

PROJECTION_LABEL = (
    "Projection from recent sales and costs, using a trend and weekday pattern, "
    "with a wider band further out. Not a guarantee."
)


def project(daily_nets: list[float], start_weekday: int, days: int) -> dict:
    if days < 1:
        days = 1
    if days > 60:
        days = 60
    series = [float(value) for value in daily_nets] or [0.0]
    xs = np.arange(len(series), dtype=float)
    if len(series) >= 2:
        slope, intercept = np.polyfit(xs, series, 1)
    else:
        slope, intercept = 0.0, series[-1]
    fitted = intercept + slope * xs
    resid = float(np.std(series - fitted))
    if resid < 1:
        resid = 1.0
    last_wd = (start_weekday - 1) % 7
    buckets: list[list[float]] = [[] for _ in range(7)]
    for index, value in enumerate(series):
        weekday = (last_wd - (len(series) - 1 - index)) % 7
        buckets[weekday].append(value)
    global_mean = float(np.mean(series))
    means = [float(np.mean(bucket)) if bucket else global_mean for bucket in buckets]
    points = []
    for horizon in range(1, days + 1):
        trend = float(intercept + slope * (len(series) - 1 + horizon))
        weekday = (start_weekday + horizon - 1) % 7
        point = trend + (means[weekday] - global_mean)
        band = resid * (horizon ** 0.5)
        points.append(
            {
                "day": horizon,
                "point": round(point, 2),
                "low": round(point - band, 2),
                "high": round(point + band, 2),
            }
        )
    total = round(sum(point["point"] for point in points), 2)
    return {
        "days": days,
        "points": points,
        "total": total,
        "label": PROJECTION_LABEL,
    }


def forecast_for(db: Session, user: User, days: int = 30, today=None) -> dict:
    today = today or clock.today()
    start = today - timedelta(days=55)
    series = []
    cursor = start
    while cursor <= today:
        sums = totals(db, user.id, cursor, cursor)
        series.append(float(sums["net"]))
        cursor += timedelta(days=1)
    start_weekday = (today + timedelta(days=1)).weekday()
    projected = project(series, start_weekday, days)
    projected["total_display"] = format_kwacha(q2(projected["total"]))
    projected["as_of"] = today.isoformat()
    return projected


def projection_line(db: Session, user: User) -> str:
    data = forecast_for(db, user, 30)
    return f"30d proj {data['total_display']}. Not a guarantee."
