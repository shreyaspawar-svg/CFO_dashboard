"""Forecast model, segment-planning maths, the cited data files, and the
/api/segments endpoint (mid-semester review items 7-9)."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.metrics import forecast as fc
from app.metrics import segments as seg
from app.services.brsr import brsr_group
from app.services.segments_engine import _load as load_segments
from app.services.segments_engine import _next_quarter_labels

client = TestClient(app)


# --- forecast model -----------------------------------------------------------


def test_holt_recovers_a_perfect_linear_trend():
    series = [100 + 10 * t for t in range(10)]
    fit = fc.fit_holt(series)
    assert fit["sse"] == pytest.approx(0, abs=1e-6)
    nxt = fc.holt_forecast(fit["level"], fit["trend"], 3, fit["phi"])
    assert nxt == pytest.approx([200, 210, 220], rel=1e-6)


def test_damped_forecast_flattens_relative_to_undamped():
    undamped = fc.holt_forecast(100, 10, 4, 1.0)
    damped = fc.holt_forecast(100, 10, 4, 0.8)
    assert undamped[-1] == pytest.approx(140)
    assert damped[-1] < undamped[-1]
    assert all(b > a for a, b in zip(damped, damped[1:]))  # still rising, just slower


def test_backtest_uses_only_past_data():
    # A series that jumps at the last point: no model trained on the past can
    # predict the jump, so every method's error must be large on that point.
    series = [100.0] * 9 + [200.0]
    bt = fc.walk_forward_backtest(series, test_points=1)
    assert bt["actual"] == [200.0]
    assert bt["holt"][0] == pytest.approx(100, abs=1e-6)
    assert bt["naive_mape"] == pytest.approx(50)


def test_forecast_interval_widens_with_horizon():
    series = [100, 108, 103, 115, 112, 121, 118, 130, 126, 137, 133]
    out = fc.forecast_kpi(series, horizon=4, test_points=4)
    widths = [p["upper"] - p["lower"] for p in out["forecast"]]
    assert all(b > a for a, b in zip(widths, widths[1:]))
    assert 0 < out["alpha"] < 1 and 0 < out["beta"] < 1 and 0 < out["phi"] <= 1


def test_mape_skips_zero_actuals_and_handles_empty():
    assert fc.mape([0, 100], [5, 110]) == pytest.approx(10)
    assert fc.mape([0], [1]) is None


# --- segment planning maths -----------------------------------------------------


def test_shares_and_cagr():
    s = seg.shares({"a": 75, "b": 25})
    assert s == {"a": 75, "b": 25}
    assert seg.shares({"a": 0, "b": 0}) == {"a": None, "b": None}
    assert seg.cagr(100, 121, 2) == pytest.approx(10)
    assert seg.cagr(0, 121, 2) is None
    assert seg.cagr(100, -5, 2) is None


def test_target_plan_uniform_uplift_hits_target_exactly():
    base = {"a": 100.0, "b": 50.0}
    growth = {"a": 5.0, "b": 10.0}
    plan = seg.target_plan(base, growth, target=300.0, years=4)
    reached = sum(
        seg.project(base[r["segment"]], r["required_cagr_shared"], 4) for r in plan["segments"]
    )
    assert reached == pytest.approx(300.0, rel=1e-6)
    assert plan["gap"] > 0
    # The single-lever growth for "a" must close the gap on its own.
    row_a = next(r for r in plan["segments"] if r["segment"] == "a")
    projected_b = seg.project(50, 10, 4)
    assert seg.project(100, row_a["required_cagr_single"], 4) + projected_b == pytest.approx(300.0, rel=1e-6)


def test_target_plan_already_met_has_negative_gap():
    plan = seg.target_plan({"a": 100.0}, {"a": 10.0}, target=110.0, years=2)
    assert plan["gap"] < 0


def test_target_plan_rejects_non_future_year():
    with pytest.raises(ValueError):
        seg.target_plan({"a": 1.0}, {"a": 1.0}, target=2.0, years=0)


# --- cited data files -----------------------------------------------------------


def test_segment_data_sums_match_reported_totals():
    data = load_segments()
    reported_gross = {"FY24": 1109490, "FY25": 1193053, "FY26": 1314033}
    reported_ebitda = {"FY24": 170829, "FY25": 174797, "FY26": 194047}
    for y in data["annual"]:
        assert sum(y["revenue"].values()) == reported_gross[y["fiscal_year"]]
        assert sum(y["ebitda"].values()) == reported_ebitda[y["fiscal_year"]]
    # Consecutive quarters, no gaps -- the forecast assumes an even spacing.
    labels = [q["label"] for q in data["quarterly"]]
    assert labels[1:] == _next_quarter_labels(labels[0], len(labels) - 1)


def test_next_quarter_labels_roll_over_fiscal_year():
    assert _next_quarter_labels("Q3 FY27", 3) == ["Q4 FY27", "Q1 FY28", "Q2 FY28"]


def test_brsr_group_for_reliance():
    group = brsr_group("RELIANCE")
    assert group is not None and group["name"] == "Sustainability (BRSR)"
    by_key = {e["key"]: e for e in group["entries"]}
    assert all(e["comparison"] == "YoY" for e in group["entries"])
    # Renewable share is derived from the two printed totals (5,344,930 / 481,641,954 GJ).
    assert by_key["brsr_renewable_share"]["value"] == pytest.approx(1.1097, abs=1e-3)
    assert by_key["brsr_renewable_share"]["unit"] == "pct"
    assert by_key["brsr_ghg_emissions"]["lower_is_better"] is True
    assert brsr_group("TCS") is None


# --- endpoint -------------------------------------------------------------------


def test_segments_endpoint_shape_and_plan():
    resp = client.get("/api/segments/RELIANCE", params={"metric": "ebitda", "target": 300000, "target_fy": "FY30"})
    assert resp.status_code == 200
    body = resp.json()
    assert [f["key"] for f in body["forecasts"]] == [
        "revenue_from_operations", "total_ebitda", "ebitda_margin", "retail_revenue", "digital_ebitda",
    ]
    for f in body["forecasts"]:
        assert len(f["forecast"]) == 4
        assert all(math.isfinite(p["value"]) for p in f["forecast"])
    latest = body["annual"][-1]
    assert sum(s["revenue_share"] for s in latest["segments"]) == pytest.approx(100)
    assert body["plan"]["target_fy"] == "FY30" and body["plan"]["years"] == 4


def test_segments_endpoint_errors():
    assert client.get("/api/segments/NOTASYMBOL").status_code == 404
    assert client.get("/api/segments/TCS").status_code == 404
    bad = client.get("/api/segments/RELIANCE", params={"metric": "ebitda", "target": 1, "target_fy": "2030"})
    assert bad.status_code == 422
    past = client.get("/api/segments/RELIANCE", params={"metric": "ebitda", "target": 1, "target_fy": "FY25"})
    assert past.status_code == 422
