"""Segment contribution weights and target planning (mid-semester review
item 8): how much each line of business contributes to the top line
(segment revenue) and bottom line (segment EBITDA -- the deepest profit
line Reliance reports per segment), and, for a target set for a future
fiscal year, what growth each segment would need to reach it.

Pure functions, unit-tested; values are ₹ crore."""

from __future__ import annotations


def shares(values: dict[str, float]) -> dict[str, float | None]:
    """Each item's percentage share of the total. Negative totals or a
    zero total make shares meaningless, so all come back None."""
    total = sum(values.values())
    if total <= 0:
        return {k: None for k in values}
    return {k: v / total * 100 for k, v in values.items()}


def cagr(start: float, end: float, years: float) -> float | None:
    """Compound annual growth rate in percent, or None when it isn't
    meaningful (non-positive endpoints, non-positive span)."""
    if years <= 0 or start <= 0 or end <= 0:
        return None
    return ((end / start) ** (1 / years) - 1) * 100


def project(value: float, growth_pct: float, years: float) -> float:
    return value * (1 + growth_pct / 100) ** years


def _solve_uniform_uplift(base: dict[str, float], growth: dict[str, float], target: float, years: float) -> float:
    """Percentage points `u` such that sum(base_s * (1 + (g_s + u)/100)^years)
    == target. Monotone increasing in u, so bisection always converges."""
    def total(u: float) -> float:
        return sum(project(base[s], growth[s] + u, years) for s in base)

    lo, hi = -99.0, 500.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if total(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def target_plan(
    base: dict[str, float],
    growth: dict[str, float],
    target: float,
    years: float,
) -> dict:
    """For each segment: its projected value at its own historical growth
    rate, the growth it would need if every segment stepped up by the same
    number of percentage points ("shared effort"), and the growth it would
    need if it alone closed the whole gap ("single lever", None when even
    infinite growth there can't -- i.e. the others already overshoot or
    the segment's base is not positive)."""
    if years <= 0:
        raise ValueError("Target year must be after the base year")
    projected = {s: project(base[s], growth[s], years) for s in base}
    projected_total = sum(projected.values())
    uplift = _solve_uniform_uplift(base, growth, target, years)
    segments = []
    for s in base:
        others = projected_total - projected[s]
        needed_here = target - others
        single = None
        if base[s] > 0 and needed_here > 0:
            single = cagr(base[s], needed_here, years)
        segments.append(
            {
                "segment": s,
                "base": base[s],
                "historical_cagr": growth[s],
                "projected_value": projected[s],
                "required_cagr_shared": growth[s] + uplift,
                "required_cagr_single": single,
            }
        )
    base_total = sum(base.values())
    return {
        "base_total": base_total,
        "projected_total": projected_total,
        "gap": target - projected_total,
        "required_cagr_total": cagr(base_total, target, years),
        "projected_cagr_total": cagr(base_total, projected_total, years),
        "uniform_uplift_pp": uplift,
        "segments": segments,
    }
