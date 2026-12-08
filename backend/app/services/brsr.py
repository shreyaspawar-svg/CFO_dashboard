"""Sustainability KPIs from Reliance's Business Responsibility and
Sustainability Report (BRSR), mid-semester review item 7.

BRSR is SEBI's mandated ESG disclosure format; no free market-data API
carries it, so the figures live in a hand-transcribed, cited data file
(backend/data/brsr_reliance.json) -- every value there is copied from the
named PDF page, never estimated. BRSR is published annually, so these
KPIs compare the current fiscal year with the prior one (YoY)."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from app.config import DATA_DIR
from app.metrics import ratios as r

BRSR_PATH = DATA_DIR / "brsr_reliance.json"


@lru_cache(maxsize=1)
def _load() -> dict[str, Any]:
    with open(BRSR_PATH, encoding="utf-8") as f:
        return json.load(f)


def brsr_group(symbol: str) -> dict[str, Any] | None:
    """The scorecard group for `symbol`, or None when no BRSR data is on file."""
    data = _load()
    if data.get("symbol") != symbol:
        return None
    entries = []
    for m in data["metrics"]:
        value, prior = m["value"], m["prior_value"]
        if m.get("derive") == "renewable_share":
            value = r.margin(m["renewable_gj"], m["total_gj"])
            prior = r.margin(m["prior_renewable_gj"], m["prior_total_gj"])
        is_rate = m.get("derive") == "renewable_share"
        delta = value - prior if value is not None and prior is not None else None
        delta_pct = (
            (value - prior) / abs(prior) * 100
            if delta is not None and not is_rate and prior != 0
            else None
        )
        entries.append(
            {
                "key": m["key"],
                "label": m["label"],
                "unit": "pct" if is_rate else "count",
                "value": value,
                "prior_value": prior,
                "qoq_delta": delta,
                "qoq_delta_pct": delta_pct,
                "method": "computed" if value is not None else "unavailable",
                "reason": None,
                "driver_note": f"{m['note']} (BRSR p.{m['pdf_page']})",
                "comparison": "YoY",
                "lower_is_better": m["lower_is_better"],
                "decimals": m.get("decimals"),
                "suffix": m.get("suffix"),
            }
        )
    return {
        "name": "Sustainability (BRSR)",
        "entries": entries,
        "source_note": (
            f"{data['report']}, {data['current_fy']} vs {data['prior_fy']}. {data['basis']}. {data['assurance']}."
        ),
        "source_url": data["source_url"],
    }
