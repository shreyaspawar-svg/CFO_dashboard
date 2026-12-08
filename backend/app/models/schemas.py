from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Template = Literal["bank", "nbfc", "insurance", "exchange", "general"]


class CompanyRef(BaseModel):
    symbol: str
    yf_ticker: str
    name: str
    template: Template


class SectorGroup(BaseModel):
    name: str
    companies: list[CompanyRef]


class UniverseResponse(BaseModel):
    sectors: list[SectorGroup]
    source: str = "backend/data/nifty50.json"
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class QuoteResponse(BaseModel):
    symbol: str
    yf_ticker: str
    last_price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    open: float | None = None
    day_high: float | None = None
    day_low: float | None = None
    prev_close: float | None = None
    volume: int | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    market_cap: float | None = None
    market_status: Literal["open", "closed", "pre_open"] = "closed"
    # True only when this is a last-known-good quote served because the
    # live upstream fetch failed just now (PLAN.md Phase 5 §B.4) -- the
    # frontend's own "older than 5 min during market hours" badge is a
    # separate, always-on staleness check based on `as_of` alone.
    stale: bool = False
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class OHLCVBar(BaseModel):
    date: str
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    volume: int | None = None


class HistoryResponse(BaseModel):
    symbol: str
    range: str
    interval: str
    bars: list[OHLCVBar]
    benchmark_bars: list[OHLCVBar] = Field(default_factory=list)
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class FinancialPeriod(BaseModel):
    fiscal_year: str
    period_end: str
    line_items: dict[str, float | None]


class BalanceSheetPeriodDetail(BaseModel):
    fiscal_year: str
    period_end: str
    assets: dict[str, float | None]
    liabilities_equity: dict[str, float | None]
    balance_check_pct: float | None
    net_debt: float | None
    bvps: float | None


class CashFlowPeriodDetail(BaseModel):
    fiscal_year: str
    period_end: str
    cfo_to_ebitda: float | None
    cfo_to_pat: float | None
    fcf_margin_pct: float | None


class CashFlowSankeyLink(BaseModel):
    source: str
    target: str
    value: float


class CashFlowSankey(BaseModel):
    links: list[CashFlowSankeyLink]
    computed_change_in_cash: float | None
    reported_change_in_cash: float | None
    gap: float | None


class FinancialsResponse(BaseModel):
    symbol: str
    period: Literal["annual", "quarterly"]
    income_statement: list[FinancialPeriod]
    balance_sheet: list[FinancialPeriod]
    cash_flow: list[FinancialPeriod]
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)
    # Interpretation notes (e.g. "this ticker's older history predates a
    # demerger") -- distinct from `warnings`, which flags missing/absent
    # data. Never empty-vs-populated based on data completeness.
    notes: list[str] = Field(default_factory=list)
    # Structured form of the same corporate-action break (PLAN.md "Phase
    # 4.1 review" item 3): a chart needs an actual date and a short label,
    # not just a free-text note to parse. Both null when the symbol has no
    # recorded corporate action.
    comparable_from: str | None = None
    comparable_from_label: str | None = None
    # Server-computed detail for the Balance Sheet / Cash Flow tabs (PLAN.md
    # §4.4/§4.5) -- empty when there are no periods to compute from (e.g. a
    # fetch failure already reflected in `warnings`).
    balance_sheet_detail: list[BalanceSheetPeriodDetail] = Field(default_factory=list)
    cash_flow_detail: list[CashFlowPeriodDetail] = Field(default_factory=list)
    cash_flow_sankey: CashFlowSankey | None = None


PeerBasis = Literal["sector", "template", "none"]


class RatioValue(BaseModel):
    value: float | None
    peer_median: float | None
    peer_min: float | None = None
    peer_max: float | None = None
    percentile: float | None
    # "computed" (our own calculation), "yahoo_fallback" (ours was None, a
    # crumb-gated Yahoo figure filled in -- a snapshot, not something a
    # history chart can replicate), or "unavailable". See PLAN.md "Phase 3
    # review" / Phase 2.2 item 3.
    method: Literal["computed", "yahoo_fallback", "unavailable"] = "unavailable"
    # Set when the value is real (non-None) but built on source data we've
    # positively detected as unreliable (e.g. HDFCBANK's equity-basis
    # oscillation, PLAN.md "Phase 4.1 review" item 1) -- the UI renders this
    # as an amber "source data inconsistent" badge with `data_quality_reason`
    # in a tooltip, rather than presenting the number as clean. `"ok"` (the
    # common case) means no such issue was detected.
    data_quality: Literal["ok", "inconsistent"] = "ok"
    data_quality_reason: str | None = None
    # Why `value` is None, when it is (PLAN.md "Phase 4.2 review"): "missing"
    # (an input was genuinely absent) vs "not_meaningful" (the inputs were
    # present but the computation isn't meaningful, e.g. growth from a
    # non-positive base) -- the UI shows "—" for the former, "n.m." for the
    # latter. `None` when `value` itself is real.
    reason: Literal["missing", "not_meaningful"] | None = None
    # Whether a higher or lower value is favourable (PLAN.md §4.3 item 2) --
    # the UI colours the percentile/direction badge accordingly, so a low
    # D/E renders as good, not bad. "neutral" for a figure with no inherent
    # good/bad direction (e.g. a DuPont structural component).
    direction: Literal["higher_better", "lower_better", "neutral"] = "higher_better"


class RatioHistoryPoint(BaseModel):
    fiscal_year: str
    period_end: str
    value: float | None


class Signal(BaseModel):
    type: Literal["strength", "watch"]
    rule: str
    message: str
    values: dict[str, float | None]


class AltmanZComponentOut(BaseModel):
    label: str
    value: float | None


class AltmanZDetailOut(BaseModel):
    score: float | None
    zone: Literal["safe", "grey", "distress"] | None
    components: list[AltmanZComponentOut]


class PiotroskiTestOut(BaseModel):
    label: str
    passed: bool | None


class PiotroskiDetailOut(BaseModel):
    earned: int
    possible: int
    tests: list[PiotroskiTestOut]


class QualityScores(BaseModel):
    altman: AltmanZDetailOut
    piotroski: PiotroskiDetailOut | None = None


class AxisComponent(BaseModel):
    metric: str
    value: float | None
    weight: float
    higher_is_better: bool
    percentile: float | None


class AxisResult(BaseModel):
    score: float | None
    components: list[AxisComponent]


class RatiosResponse(BaseModel):
    symbol: str
    template: Template
    peer_basis: PeerBasis
    peer_count: int
    comparable_annual_years: int
    growth_note: str | None = None
    ratios: dict[str, RatioValue]
    health_radar: dict[str, AxisResult]
    # Per-fiscal-year values for a ratio-card sparkline / the ratio-history
    # heatmap (PLAN.md §4.3 items 2/4). Spans every fetched period,
    # including any pre-comparable_from ones -- the UI marks the break
    # rather than excluding them, same convention as the price chart.
    history: dict[str, list[RatioHistoryPoint]] = Field(default_factory=dict)
    # "general" (3-step: margin x turnover x leverage) or "bank" (2-step:
    # ROA x leverage) -- PLAN.md §4.3 item 3. `None` only when no comparable
    # period was available to compute anything from.
    dupont_kind: Literal["general", "bank"] | None = None
    dupont_reconciliation_gap_pp: float | None = None
    signals: list[Signal] = Field(default_factory=list)
    # `None` for bank/NBFC/insurance templates -- Altman Z / Piotroski F
    # aren't meaningful without a current_assets/liabilities concept
    # (PLAN.md §4.3 item 6).
    quality_scores: QualityScores | None = None
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class PeerRow(BaseModel):
    symbol: str
    name: str
    template: Template
    last_price: float | None
    market_cap: float | None
    metrics: dict[str, float | None]
    percentiles: dict[str, float | None] = Field(default_factory=dict)


class PeersResponse(BaseModel):
    symbol: str
    peer_basis: PeerBasis
    peers: list[PeerRow]
    peer_medians: dict[str, float | None] = Field(default_factory=dict)
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class MultipleDetail(BaseModel):
    value: float | None
    peer_median: float | None
    percentile: float | None


class ValuationBandPoint(BaseModel):
    date: str
    pe: float | None
    pb: float | None


class BandSummary(BaseModel):
    min: float | None
    median: float | None
    max: float | None
    current: float | None


class SensitivityTable(BaseModel):
    wacc_values_pct: list[float]
    terminal_growth_values_pct: list[float]
    values: list[list[float | None]]


class ValuationResponse(BaseModel):
    symbol: str
    template: Template
    multiples: dict[str, float | None]
    multiples_detail: dict[str, MultipleDetail]
    dcf: dict[str, float | None]
    dcf_inputs: dict[str, float | None]
    dcf_applicable: bool
    sensitivity_table: SensitivityTable | None = None
    reverse_dcf_implied_growth_pct: float | None
    pe_band: list[ValuationBandPoint] = Field(default_factory=list)
    pb_band: list[ValuationBandPoint] = Field(default_factory=list)
    pe_band_summary: BandSummary | None = None
    pb_band_summary: BandSummary | None = None
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class DividendEvent(BaseModel):
    date: str
    amount: float
    # Approximate: dividend amount / CURRENT price, not the price on `date`
    # (a true point-in-time yield needs the daily-price join the Valuation
    # tab's P/E-P/B band already does; this is a simpler, clearly-labelled
    # approximation for a bar+line chart, not a precise historical figure).
    yield_pct: float | None = None


class SplitEvent(BaseModel):
    date: str
    numerator: float
    denominator: float


class OverviewResponse(BaseModel):
    symbol: str
    beta: float | None = None
    analyst_target_mean: float | None = None
    analyst_target_high: float | None = None
    analyst_target_low: float | None = None
    analyst_count: float | None = None
    analyst_recommendation: str | None = None
    # 1-year total return, symbol minus benchmark/sector-peer-average, in
    # percentage points -- positive means the symbol outperformed.
    relative_performance_vs_nifty50_pp: float | None = None
    relative_performance_vs_sector_pp: float | None = None
    sector_peer_count: int = 0
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class EventsResponse(BaseModel):
    symbol: str
    dividends: list[DividendEvent]
    splits: list[SplitEvent]
    news: list[dict]
    shareholding: list[dict] | None = None
    next_earnings_date: str | None = None
    source: str
    as_of: datetime
    warnings: list[str] = Field(default_factory=list)


class GlossaryEntry(BaseModel):
    label: str
    formula: str
    meaning: str
    good_looks_like: str


class GlossaryResponse(BaseModel):
    entries: dict[str, GlossaryEntry]


class KpiScorecardEntry(BaseModel):
    key: str
    label: str
    unit: Literal["pct", "pp", "inr_cr", "inr", "days", "x", "count", "text"]
    value: float | None
    prior_value: float | None
    # Absolute change (same unit as `value`; percentage POINTS for a
    # pct/pp-unit KPI) and, for level metrics only (never a margin/rate),
    # the relative percentage change -- see KpiScorecardEntry's producer,
    # `app.services.kpi_scorecard_engine`.
    qoq_delta: float | None
    qoq_delta_pct: float | None
    method: Literal["computed", "unavailable"] = "unavailable"
    reason: str | None = None
    driver_note: str | None = None
    # Comparison basis when it isn't simply quarter-on-quarter (BRSR
    # disclosures are annual, so their KPIs compare YoY).
    comparison: Literal["QoQ", "YoY"] | None = None
    # A fall is the good direction (emissions, waste, injury rates...).
    lower_is_better: bool = False
    # Display hints for "count"-unit metrics that carry their own unit
    # (e.g. tCO2e, GJ/t), which the fixed `unit` enum can't express.
    decimals: int | None = None
    suffix: str | None = None


class KpiScorecardGroup(BaseModel):
    name: str
    entries: list[KpiScorecardEntry]
    # Citation for groups sourced outside the financial statements (BRSR).
    source_note: str | None = None
    source_url: str | None = None


class KpiScorecardResponse(BaseModel):
    symbol: str
    source: str
    as_of: datetime
    quarter_label: str | None = None
    prior_quarter_label: str | None = None
    warnings: list[str] = Field(default_factory=list)
    groups: list[KpiScorecardGroup]


# --- Segments & Forecast (mid-semester review items 8 & 9) ---


class SegmentFigure(BaseModel):
    segment: str
    label: str
    revenue: float
    ebitda: float
    revenue_share: float | None
    ebitda_share: float | None
    ebitda_margin: float | None


class SegmentYear(BaseModel):
    fiscal_year: str
    period_end: str
    segments: list[SegmentFigure]
    gross_revenue: float
    revenue_from_operations: float
    total_ebitda: float


class QuarterlySegmentSeries(BaseModel):
    labels: list[str]
    revenue: dict[str, list[float]]
    ebitda: dict[str, list[float]]
    revenue_from_operations: list[float]
    total_ebitda: list[float]


class ForecastPoint(BaseModel):
    label: str
    value: float
    lower: float
    upper: float


class KpiForecast(BaseModel):
    key: str
    label: str
    unit: Literal["inr_cr", "pct"]
    history_labels: list[str]
    history: list[float]
    forecast: list[ForecastPoint]
    alpha: float
    beta: float
    phi: float
    backtest_quarters: int
    backtest_mape: float | None
    naive_mape: float | None
    linear_mape: float | None
    beats_naive: bool | None
    insight: str


class SegmentPlanRow(BaseModel):
    segment: str
    label: str
    base: float
    historical_cagr: float | None
    projected_value: float
    required_cagr_shared: float | None
    required_cagr_single: float | None


class TargetPlan(BaseModel):
    metric: Literal["revenue", "ebitda"]
    target_value: float
    base_fy: str
    target_fy: str
    years: int
    base_total: float
    projected_total: float
    gap: float
    required_cagr_total: float | None
    projected_cagr_total: float | None
    uniform_uplift_pp: float
    segments: list[SegmentPlanRow]
    insight: str


class SegmentsResponse(BaseModel):
    symbol: str
    source: str
    as_of: datetime
    basis: str
    notes: list[str] = Field(default_factory=list)
    sources: list[dict[str, str]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    annual: list[SegmentYear]
    quarterly: QuarterlySegmentSeries
    forecasts: list[KpiForecast]
    model_description: str
    plan: TargetPlan | None = None
