"""Predictive forecasting for quarterly operational KPIs (mid-semester
review item 9: "application of 1 ML model ... using historical QoQ/YoY
data to forecast").

The model is Holt's damped-trend method (double exponential smoothing
with trend damping): a level and a trend are updated each quarter with
smoothing weights alpha and beta, and the trend's contribution to future
quarters fades by a factor phi per step, so the h-step forecast is
`level + (phi + phi^2 + ... + phi^h) * trend`. Damping matters here: an
undamped trend extrapolates a single unusual quarter (e.g. a refining-
margin spike) straight-line for a year, which the back-test punishes.

All three parameters are *learned from the data*: every (alpha, beta,
phi) combination on a grid is scored by its one-step-ahead squared error
over the history, and the best is kept -- the same fit-by-minimising-loss
loop as any supervised model, sized for a series of ~10 points where a
heavier model (ARIMA, gradient boosting, an LSTM) would simply overfit.

It is then judged honestly by a walk-forward back-test: for each of the
last few quarters, the model is re-fitted on only the quarters before it
and asked to predict that quarter, and the mean absolute percentage error
(MAPE) is compared with two baselines -- "next quarter = this quarter"
(naive) and an ordinary least-squares straight line. A model that can't
beat the naive baseline is reported as such, not hidden.

Seasonality is deliberately not modelled: 11 quarters is fewer than three
full seasonal cycles, too few to estimate four seasonal factors reliably.

Pure functions only (stdlib, no numpy) so they are unit-tested in
isolation, per the project's "all financial maths in app/metrics" rule.
"""

from __future__ import annotations

import math

_ALPHA_BETA_GRID = [round(0.05 * i, 2) for i in range(1, 20)]  # 0.05 .. 0.95
_PHI_GRID = [0.8, 0.85, 0.9, 0.95, 0.98, 1.0]
_Z80 = 1.2816  # two-sided 80% normal interval


def holt_one_step(
    series: list[float], alpha: float, beta: float, phi: float = 1.0
) -> tuple[list[float], float, float]:
    """Run the damped Holt recursion over `series`. Returns the one-step-
    ahead predictions for points 2..n-1 (index-aligned with series[2:]),
    and the final level and trend. Initialised from the first two points
    (level = y0, trend = y1 - y0), so needs at least 2 points. phi=1 is
    the classic undamped Holt method."""
    if len(series) < 2:
        raise ValueError("Holt's method needs at least 2 observations")
    level = series[0]
    trend = series[1] - series[0]
    preds: list[float] = []
    for t in range(1, len(series)):
        if t >= 2:
            preds.append(level + phi * trend)
        y = series[t]
        prev_level = level
        level = alpha * y + (1 - alpha) * (level + phi * trend)
        trend = beta * (level - prev_level) + (1 - beta) * phi * trend
    return preds, level, trend


def fit_holt(series: list[float]) -> dict:
    """Learn (alpha, beta, phi) by grid search minimising one-step-ahead
    SSE. Returns the parameters, final state, and in-sample RMSE."""
    if len(series) < 3:
        raise ValueError("Need at least 3 observations to fit Holt's method")
    best: dict | None = None
    for phi in _PHI_GRID:
        for a in _ALPHA_BETA_GRID:
            for b in _ALPHA_BETA_GRID:
                preds, level, trend = holt_one_step(series, a, b, phi)
                sse = sum((y - p) ** 2 for y, p in zip(series[2:], preds))
                if best is None or sse < best["sse"] - 1e-9:
                    best = {"alpha": a, "beta": b, "phi": phi, "sse": sse, "level": level, "trend": trend}
    assert best is not None
    best["rmse"] = math.sqrt(best["sse"] / (len(series) - 2))
    return best


def holt_forecast(level: float, trend: float, horizon: int, phi: float = 1.0) -> list[float]:
    out, damp = [], 0.0
    for h in range(1, horizon + 1):
        damp += phi**h
        out.append(level + damp * trend)
    return out


def linear_fit(series: list[float]) -> tuple[float, float]:
    """Ordinary least squares y = a + b*t over t = 0..n-1."""
    n = len(series)
    if n < 2:
        raise ValueError("Need at least 2 observations for a linear fit")
    t_mean = (n - 1) / 2
    y_mean = sum(series) / n
    sxx = sum((t - t_mean) ** 2 for t in range(n))
    sxy = sum((t - t_mean) * (y - y_mean) for t, y in enumerate(series))
    slope = sxy / sxx
    return y_mean - slope * t_mean, slope


def mape(actuals: list[float], preds: list[float]) -> float | None:
    pairs = [(a, p) for a, p in zip(actuals, preds) if a != 0]
    if not pairs:
        return None
    return sum(abs(a - p) / abs(a) for a, p in pairs) / len(pairs) * 100


def walk_forward_backtest(series: list[float], test_points: int) -> dict:
    """Predict each of the last `test_points` observations from only the
    data before it, for Holt (re-fitted each step), naive and linear."""
    start = len(series) - test_points
    if start < 3:
        raise ValueError("Not enough history before the test window to fit")
    actual, holt, naive, linear = [], [], [], []
    for t in range(start, len(series)):
        train = series[:t]
        fit = fit_holt(train)
        holt.append(holt_forecast(fit["level"], fit["trend"], 1, fit["phi"])[0])
        naive.append(train[-1])
        a, b = linear_fit(train)
        linear.append(a + b * t)
        actual.append(series[t])
    return {
        "actual": actual,
        "holt": holt,
        "holt_mape": mape(actual, holt),
        "naive_mape": mape(actual, naive),
        "linear_mape": mape(actual, linear),
        "holt_rmse": math.sqrt(sum((a - p) ** 2 for a, p in zip(actual, holt)) / len(actual)),
    }


def forecast_kpi(series: list[float], horizon: int = 4, test_points: int = 4) -> dict:
    """Fit on the full history, forecast `horizon` quarters ahead with an
    80% interval. The interval width uses the larger of the back-test RMSE
    and the in-sample RMSE (so it is never optimistic), widened by sqrt(h)
    for each step further out."""
    fit = fit_holt(series)
    bt = walk_forward_backtest(series, test_points)
    sigma = max(bt["holt_rmse"], fit["rmse"])
    points = holt_forecast(fit["level"], fit["trend"], horizon, fit["phi"])
    forecast = [
        {"value": v, "lower": v - _Z80 * sigma * math.sqrt(h), "upper": v + _Z80 * sigma * math.sqrt(h)}
        for h, v in enumerate(points, start=1)
    ]
    return {"alpha": fit["alpha"], "beta": fit["beta"], "phi": fit["phi"], "forecast": forecast, "backtest": bt}
