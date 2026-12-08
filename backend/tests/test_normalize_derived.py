"""Revenue/EBITDA fallback when Yahoo omits the reported lines (see
backend/docs/data-notes.md, "RELIANCE: TotalRevenue and EBITDA dropped")."""

from __future__ import annotations

from app.services.normalize import CRORE, normalize_income_statement


def _record(**fields):
    return {"index": "2026-03-31", **{k: v * CRORE for k, v in fields.items()}}


def test_missing_revenue_and_ebitda_rebuilt_from_components():
    [period] = normalize_income_statement(
        [_record(GrossProfit=300.0, CostOfRevenue=700.0, EBIT=150.0, ReconciledDepreciation=50.0)]
    )
    items = period["line_items"]
    assert items["revenue"] == 1000.0
    assert items["ebitda"] == 200.0


def test_reported_values_are_never_overwritten():
    [period] = normalize_income_statement(
        [_record(TotalRevenue=999.0, GrossProfit=300.0, CostOfRevenue=700.0,
                 EBITDA=210.0, EBIT=150.0, ReconciledDepreciation=50.0)]
    )
    assert period["line_items"]["revenue"] == 999.0
    assert period["line_items"]["ebitda"] == 210.0


def test_no_fill_without_both_components():
    [period] = normalize_income_statement([_record(GrossProfit=300.0, EBIT=150.0)])
    assert period["line_items"]["revenue"] is None
    assert period["line_items"]["ebitda"] is None
