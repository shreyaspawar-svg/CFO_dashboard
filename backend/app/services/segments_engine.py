"""Segments & Forecast (mid-semester review items 8 and 9).

Reliance's segment figures are not in any free market-data API, so they
come from a hand-transcribed, cited data file
(backend/data/reliance_segments.json) copied from the company's own
quarterly results releases -- every figure there is as printed, never
estimated. This module turns that into:

* contribution weights of each line of business to the top line (segment
  revenue) and bottom line (segment EBITDA),
* a Holt's-trend forecast, with a walk-forward back-test, for five
  operational KPIs (`app.metrics.forecast`), and
* an optional target plan: for a revenue or EBITDA target in a future
  fiscal year, what growth each segment would need (`app.metrics.segments`).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from app.config import DATA_DIR
from app.metrics import forecast as fc
from app.metrics import ratios as r
from app.metrics import segments as seg

SEGMENTS_PATH = DATA_DIR / "reliance_segments.json"
_HORIZON = 4
_BACKTEST_QUARTERS = 4

MODEL_DESCRIPTION = (
    "Holt's damped-trend model (double exponential smoothing). Three parameters -- alpha (how fast the level "
    "adapts), beta (how fast the trend adapts) and phi (how quickly the trend fades into the future) -- are "
    "learned from the quarterly history by grid search, minimising one-step-ahead squared error. Accuracy is measured by a walk-forward back-test: the model is re-fitted on only the quarters "
    "before each of the last 4 quarters and asked to predict it, and its mean absolute percentage error "
    "(MAPE) is compared with a naive 'next quarter = this quarter' baseline and a straight-line trend. "
    "Shaded bands are 80% intervals. Seasonality is not modelled: 11 quarters is too short a history to "
    "estimate seasonal factors reliably."
)


@lru_cache(maxsize=1)
def _load() -> dict[str, Any]:
    with open(SEGMENTS_PATH, encoding="utf-8") as f:
        return json.load(f)


def has_segment_data(symbol: str) -> bool:
    return _load().get("symbol") == symbol


def quarterly_reported_ebitda(symbol: str) -> dict[str, float]:
    """Total segment EBITDA per quarter-end date (₹ crore), as printed in the
    company's results releases. Used by the KPI scorecard as the quarterly
    EBITDA source when Yahoo's feed omits it (see backend/docs/data-notes.md,
    "TotalRevenue and EBITDA dropped"). Empty for symbols without segment data."""
    if not has_segment_data(symbol):
        return {}
    return {q["period_end"]: float(sum(q["ebitda"].values())) for q in _load()["quarterly"]}


def _next_quarter_labels(last_label: str, n: int) -> list[str]:
    """'Q2 FY27' -> ['Q3 FY27', 'Q4 FY27', 'Q1 FY28', ...]."""
    q, fy = last_label.split()
    qn, year = int(q[1]), int(fy[2:])
    labels = []
    for _ in range(n):
        qn += 1
        if qn == 5:
            qn, year = 1, year + 1
        labels.append(f"Q{qn} FY{year:02d}")
    return labels


def _fmt_cr(v: float) -> str:
    return f"₹{v:,.0f} Cr"


def _forecast_insight(label: str, unit: str, history: list[float], result: dict, future: list[str]) -> str:
    last = history[-1]
    nxt = result["forecast"][0]
    end = result["forecast"][-1]
    if unit == "pct":
        move = f"{nxt['value']:.1f}% next quarter (latest {last:.1f}%) and {end['value']:.1f}% by {future[-1]}"
    else:
        change = (end["value"] / last - 1) * 100 if last else 0
        move = f"{_fmt_cr(nxt['value'])} next quarter, and {change:+.1f}% vs the latest quarter by {future[-1]}"
    bt = result["backtest"]
    if bt["holt_mape"] is not None and bt["naive_mape"] is not None:
        quality = (
            f"Back-test error {bt['holt_mape']:.1f}% vs {bt['naive_mape']:.1f}% for a naive guess"
            + (" -- the model adds value." if bt["holt_mape"] < bt["naive_mape"] else " -- treat this forecast with caution; it does not beat the naive baseline.")
        )
    else:
        quality = ""
    return f"{label} is projected at {move}. {quality}".strip()


def _forecasts(data: dict[str, Any]) -> list[dict[str, Any]]:
    quarters = data["quarterly"]
    labels = [q["label"] for q in quarters]
    rev_ops = [q["revenue_from_operations"] for q in quarters]
    total_ebitda = [sum(q["ebitda"].values()) for q in quarters]
    margin = [r.margin(e, rv) for e, rv in zip(total_ebitda, rev_ops)]
    series = [
        ("revenue_from_operations", "Revenue from Operations", "inr_cr", rev_ops),
        ("total_ebitda", "Segment EBITDA (total)", "inr_cr", total_ebitda),
        ("ebitda_margin", "EBITDA Margin", "pct", margin),
        ("retail_revenue", "Retail Revenue", "inr_cr", [q["revenue"]["Retail"] for q in quarters]),
        ("digital_ebitda", "Digital Services EBITDA", "inr_cr", [q["ebitda"]["Digital Services"] for q in quarters]),
    ]
    future = _next_quarter_labels(labels[-1], _HORIZON)
    out = []
    for key, label, unit, values in series:
        result = fc.forecast_kpi(values, horizon=_HORIZON, test_points=_BACKTEST_QUARTERS)
        bt = result["backtest"]
        out.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "history_labels": labels,
                "history": values,
                "forecast": [{"label": lb, **pt} for lb, pt in zip(future, result["forecast"])],
                "alpha": result["alpha"],
                "beta": result["beta"],
                "phi": result["phi"],
                "backtest_quarters": _BACKTEST_QUARTERS,
                "backtest_mape": bt["holt_mape"],
                "naive_mape": bt["naive_mape"],
                "linear_mape": bt["linear_mape"],
                "beats_naive": (
                    bt["holt_mape"] < bt["naive_mape"]
                    if bt["holt_mape"] is not None and bt["naive_mape"] is not None
                    else None
                ),
                "insight": _forecast_insight(label, unit, values, result, future),
            }
        )
    return out


def _annual(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for y in data["annual"]:
        rev_shares = seg.shares(y["revenue"])
        ebitda_shares = seg.shares(y["ebitda"])
        out.append(
            {
                "fiscal_year": y["fiscal_year"],
                "period_end": y["period_end"],
                "segments": [
                    {
                        "segment": s,
                        "label": data["segment_labels"][s],
                        "revenue": y["revenue"][s],
                        "ebitda": y["ebitda"][s],
                        "revenue_share": rev_shares[s],
                        "ebitda_share": ebitda_shares[s],
                        "ebitda_margin": r.margin(y["ebitda"][s], y["revenue"][s]),
                    }
                    for s in data["segments"]
                ],
                "gross_revenue": y["gross_revenue"],
                "revenue_from_operations": y["revenue_from_operations"],
                "total_ebitda": sum(y["ebitda"].values()),
            }
        )
    return out


def _plan(data: dict[str, Any], metric: str, target: float, target_fy: str) -> dict[str, Any]:
    annual = data["annual"]
    first, last = annual[0], annual[-1]
    base_fy = last["fiscal_year"]
    years = int(target_fy[2:]) - int(base_fy[2:])
    if years <= 0:
        raise ValueError(f"Target year must be after {base_fy}")
    span = int(base_fy[2:]) - int(first["fiscal_year"][2:])
    base = last[metric]
    growth = {}
    for s in data["segments"]:
        g = seg.cagr(first[metric][s], last[metric][s], span)
        growth[s] = g if g is not None else 0.0
    plan = seg.target_plan(base, growth, target, years)
    label_of = data["segment_labels"]
    rows = [{**row, "label": label_of[row["segment"]]} for row in plan["segments"]]
    metric_name = "revenue" if metric == "revenue" else "EBITDA"
    if plan["gap"] <= 0:
        insight = (
            f"At each segment's {first['fiscal_year']}-{base_fy} growth rate, total segment {metric_name} reaches "
            f"{_fmt_cr(plan['projected_total'])} by {target_fy}, already above the {_fmt_cr(target)} target."
        )
    else:
        # The most realistic single lever: the segment that would need the
        # lowest growth rate to close the whole gap on its own.
        lever = min(
            (row for row in rows if row["required_cagr_single"] is not None),
            key=lambda row: row["required_cagr_single"],
            default=None,
        )
        insight = (
            f"Current trajectory reaches {_fmt_cr(plan['projected_total'])} by {target_fy}, "
            f"{_fmt_cr(plan['gap'])} short of target. Closing it needs total {metric_name} growth of "
            f"{plan['required_cagr_total']:.1f}% a year (vs {plan['projected_cagr_total']:.1f}% on trend): every "
            f"segment growing {plan['uniform_uplift_pp']:.1f} percentage points a year faster than its recent rate"
            + (
                f", or {lever['label']} alone growing {lever['required_cagr_single']:.1f}% a year."
                if lever
                else "."
            )
        )
    return {
        "metric": metric,
        "target_value": target,
        "base_fy": base_fy,
        "target_fy": target_fy,
        "years": years,
        **{k: plan[k] for k in ("base_total", "projected_total", "gap", "required_cagr_total", "projected_cagr_total", "uniform_uplift_pp")},
        "segments": rows,
        "insight": insight,
    }


def compute_segments(
    symbol: str, metric: str | None = None, target: float | None = None, target_fy: str | None = None
) -> dict[str, Any]:
    data = _load()
    quarters = data["quarterly"]
    result = {
        "symbol": symbol,
        "source": "ril.com quarterly results releases",
        "as_of": datetime.now(timezone.utc),
        "basis": data["basis"],
        "notes": data["notes"],
        "sources": data["sources"],
        "warnings": [],
        "annual": _annual(data),
        "quarterly": {
            "labels": [q["label"] for q in quarters],
            "revenue": {s: [q["revenue"][s] for q in quarters] for s in data["segments"]},
            "ebitda": {s: [q["ebitda"][s] for q in quarters] for s in data["segments"]},
            "revenue_from_operations": [q["revenue_from_operations"] for q in quarters],
            "total_ebitda": [sum(q["ebitda"].values()) for q in quarters],
        },
        "forecasts": _forecasts(data),
        "model_description": MODEL_DESCRIPTION,
        "plan": None,
    }
    if metric and target is not None and target_fy:
        result["plan"] = _plan(data, metric, target, target_fy)
    return result
