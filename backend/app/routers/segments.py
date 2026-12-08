"""Segments & Forecast: line-of-business contribution weights, a Holt's
trend forecast for five operational KPIs, and optional target planning.
See `app.services.segments_engine`."""

from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import SegmentsResponse
from app.services.segments_engine import compute_segments, has_segment_data
from app.services.universe import get_company

router = APIRouter(prefix="/api", tags=["segments"])

_FY = re.compile(r"^FY\d{2}$")


@router.get("/segments/{symbol}", response_model=SegmentsResponse)
async def get_segments(
    symbol: str,
    metric: Literal["revenue", "ebitda"] | None = Query(None, description="Target metric for the planner"),
    target: float | None = Query(None, gt=0, description="Target value in ₹ crore"),
    target_fy: str | None = Query(None, description="Target fiscal year, e.g. FY30"),
) -> SegmentsResponse:
    company = get_company(symbol)
    if company is None:
        raise HTTPException(status_code=404, detail=f"Unknown symbol: {symbol}")
    if not has_segment_data(company.symbol):
        raise HTTPException(status_code=404, detail=f"No segment data on file for {company.symbol}")
    if target_fy is not None and not _FY.match(target_fy):
        raise HTTPException(status_code=422, detail="target_fy must look like FY30")
    try:
        result = compute_segments(company.symbol, metric, target, target_fy)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SegmentsResponse(**result)
