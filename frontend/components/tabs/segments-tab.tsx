"use client";

import { useEffect, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { useTheme } from "next-themes";
import { ChartCard } from "@/components/charts/chart-card";
import { chartThemeFor } from "@/lib/chart-theme";
import { useSegments } from "@/lib/queries";
import { useSelectionStore } from "@/lib/store";
import { formatCrore, formatPercent, type Unit } from "@/lib/format";
import type { KpiForecast, SegmentPlanParams, SegmentsResponse, TargetPlan } from "@/lib/api";
import { cn } from "@/lib/utils";

const TARGET_YEARS = ["FY27", "FY28", "FY29", "FY30", "FY31"];

function Card({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("rounded-lg border border-border bg-surface p-4", className)}>{children}</div>;
}

function SectionTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-3">
      <h3 className="text-sm font-medium">{title}</h3>
      {subtitle && <p className="mt-0.5 text-[11px] leading-snug text-muted">{subtitle}</p>}
    </div>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: "up" | "down" }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-3">
      <div className="text-xs text-muted">{label}</div>
      <div className={cn("mt-1 tabular-nums-fixed text-lg font-semibold", tone === "up" && "text-up", tone === "down" && "text-down")}>
        {value}
      </div>
    </div>
  );
}

// --- Contribution weights -------------------------------------------------------

function ContributionSection({ data, unit, theme }: { data: SegmentsResponse; unit: Unit; theme: ReturnType<typeof chartThemeFor> }) {
  const [fy, setFy] = useState(data.annual[data.annual.length - 1].fiscal_year);
  const year = data.annual.find((y) => y.fiscal_year === fy) ?? data.annual[data.annual.length - 1];
  const labels = year.segments.map((s) => s.label);

  const option: EChartsOption = {
    grid: { left: 140, right: 48, top: 36, bottom: 24 },
    legend: { top: 0, left: "center", data: ["Revenue share", "EBITDA share"] },
    tooltip: { trigger: "axis", valueFormatter: (v) => `${Number(v).toFixed(1)}%` },
    xAxis: { type: "value", axisLabel: { color: theme.muted, formatter: "{value}%" } },
    yAxis: { type: "category", data: labels, inverse: true, axisLabel: { color: theme.muted } },
    series: [
      {
        name: "Revenue share",
        type: "bar",
        data: year.segments.map((s) => s.revenue_share),
        label: { show: true, position: "right", color: theme.foreground, formatter: (p) => `${Number(p.value).toFixed(1)}%` },
      },
      {
        name: "EBITDA share",
        type: "bar",
        data: year.segments.map((s) => s.ebitda_share),
        label: { show: true, position: "right", color: theme.foreground, formatter: (p) => `${Number(p.value).toFixed(1)}%` },
      },
    ],
  };

  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <SectionTitle
          title="Contribution by line of business"
          subtitle="Each segment's weight in the top line (segment revenue) and bottom line (segment EBITDA, the deepest profit line reported per segment)."
        />
        <div className="flex gap-1" role="tablist" aria-label="Fiscal year">
          {data.annual.map((y) => (
            <button
              key={y.fiscal_year}
              role="tab"
              aria-selected={y.fiscal_year === fy}
              onClick={() => setFy(y.fiscal_year)}
              className={cn(
                "rounded-md border px-2.5 py-1 text-xs",
                y.fiscal_year === fy ? "border-accent text-accent" : "border-border text-muted hover:text-foreground"
              )}
            >
              {y.fiscal_year}
            </button>
          ))}
        </div>
      </div>
      <ChartCard
        title={`Contribution weights, ${year.fiscal_year}`}
        option={option}
        height={300}
        csv={{
          filename: `RELIANCE_segment_weights_${year.fiscal_year}.csv`,
          headers: ["Segment", "Revenue (Cr)", "Revenue share %", "EBITDA (Cr)", "EBITDA share %", "EBITDA margin %"],
          rows: year.segments.map((s) => [s.label, s.revenue, s.revenue_share, s.ebitda, s.ebitda_share, s.ebitda_margin]),
        }}
      />
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border text-left text-muted">
              <th className="py-1.5 pr-3 font-normal">Segment</th>
              <th className="py-1.5 pr-3 text-right font-normal">Revenue</th>
              <th className="py-1.5 pr-3 text-right font-normal">Top-line weight</th>
              <th className="py-1.5 pr-3 text-right font-normal">EBITDA</th>
              <th className="py-1.5 pr-3 text-right font-normal">Bottom-line weight</th>
              <th className="py-1.5 text-right font-normal">EBITDA margin</th>
            </tr>
          </thead>
          <tbody>
            {year.segments.map((s) => (
              <tr key={s.segment} className="border-b border-border/50">
                <td className="py-1.5 pr-3">{s.label}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(s.revenue, unit, 0)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatPercent(s.revenue_share, 1)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(s.ebitda, unit, 0)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatPercent(s.ebitda_share, 1)}</td>
                <td className="py-1.5 text-right tabular-nums-fixed">{formatPercent(s.ebitda_margin, 1)}</td>
              </tr>
            ))}
            <tr className="font-medium">
              <td className="py-1.5 pr-3">Total (before eliminations)</td>
              <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(year.gross_revenue, unit, 0)}</td>
              <td className="py-1.5 pr-3 text-right">100%</td>
              <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(year.total_ebitda, unit, 0)}</td>
              <td className="py-1.5 pr-3 text-right">100%</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>
    </Card>
  );
}

// --- Quarterly segment trend ------------------------------------------------------

function QuarterlyTrend({ data, theme }: { data: SegmentsResponse; theme: ReturnType<typeof chartThemeFor> }) {
  const q = data.quarterly;
  // Short names keep the stacked-chart legend on one line.
  const segmentLabels: Record<string, string> = { "Oil and Gas": "Oil & Gas", "Digital Services": "Digital" };
  const stacked = (field: "revenue" | "ebitda"): EChartsOption => ({
    grid: { left: 72, right: 16, top: 48, bottom: 40 },
    legend: { top: 0, left: "center", data: Object.keys(q[field]).map((k) => segmentLabels[k] ?? k) },
    xAxis: { type: "category", data: q.labels, axisLabel: { color: theme.muted } },
    yAxis: { type: "value", name: "₹ Cr", axisLabel: { color: theme.muted } },
    series: Object.entries(q[field]).map(([k, values]) => ({
      name: segmentLabels[k] ?? k,
      type: "bar" as const,
      stack: "total",
      data: values,
    })),
  });
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <ChartCard
        title="Segment revenue by quarter"
        subtitle="Before inter-segment eliminations"
        option={stacked("revenue")}
        height={300}
        csv={{
          filename: "RELIANCE_segment_revenue_quarterly.csv",
          headers: ["Quarter", ...Object.keys(q.revenue)],
          rows: q.labels.map((lb, i) => [lb, ...Object.values(q.revenue).map((v) => v[i])]),
        }}
      />
      <ChartCard
        title="Segment EBITDA by quarter"
        option={stacked("ebitda")}
        height={300}
        csv={{
          filename: "RELIANCE_segment_ebitda_quarterly.csv",
          headers: ["Quarter", ...Object.keys(q.ebitda)],
          rows: q.labels.map((lb, i) => [lb, ...Object.values(q.ebitda).map((v) => v[i])]),
        }}
      />
    </div>
  );
}

// --- Target planner ---------------------------------------------------------------

function PlanResult({ plan, unit, theme }: { plan: TargetPlan; unit: Unit; theme: ReturnType<typeof chartThemeFor> }) {
  const option: EChartsOption = {
    grid: { left: 140, right: 24, top: 36, bottom: 24 },
    legend: { top: 0, left: "center", data: ["Historical", "Needed"] },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "—" : `${Number(v).toFixed(1)}%`) },
    xAxis: { type: "value", axisLabel: { color: theme.muted, formatter: "{value}%" } },
    yAxis: { type: "category", data: plan.segments.map((s) => s.label), inverse: true, axisLabel: { color: theme.muted } },
    series: [
      { name: "Historical", type: "bar", data: plan.segments.map((s) => s.historical_cagr) },
      { name: "Needed", type: "bar", data: plan.segments.map((s) => s.required_cagr_shared) },
    ],
  };
  const short = plan.gap > 0;
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={`${plan.base_fy} base`} value={formatCrore(plan.base_total, unit, 0)} />
        <Stat label={`On current trend by ${plan.target_fy}`} value={formatCrore(plan.projected_total, unit, 0)} />
        <Stat
          label={short ? "Gap to target" : "Ahead of target by"}
          value={formatCrore(Math.abs(plan.gap), unit, 0)}
          tone={short ? "down" : "up"}
        />
        <Stat
          label="Growth needed vs trend (a year)"
          value={`${formatPercent(plan.required_cagr_total, 1)} vs ${formatPercent(plan.projected_cagr_total, 1)}`}
        />
      </div>
      <p className="text-sm leading-relaxed">{plan.insight}</p>
      <ChartCard title="Growth each segment would need" subtitle="Compound annual growth rate" option={option} height={280} />
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border text-left text-muted">
              <th className="py-1.5 pr-3 font-normal">Segment</th>
              <th className="py-1.5 pr-3 text-right font-normal">{plan.base_fy}</th>
              <th className="py-1.5 pr-3 text-right font-normal">Historical CAGR</th>
              <th className="py-1.5 pr-3 text-right font-normal">On trend by {plan.target_fy}</th>
              <th className="py-1.5 pr-3 text-right font-normal">Needed, shared effort</th>
              <th className="py-1.5 text-right font-normal">Needed if it alone closes the gap</th>
            </tr>
          </thead>
          <tbody>
            {plan.segments.map((s) => (
              <tr key={s.segment} className="border-b border-border/50">
                <td className="py-1.5 pr-3">{s.label}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(s.base, unit, 0)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatPercent(s.historical_cagr, 1)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatCrore(s.projected_value, unit, 0)}</td>
                <td className="py-1.5 pr-3 text-right tabular-nums-fixed">{formatPercent(s.required_cagr_shared, 1)}</td>
                <td className="py-1.5 text-right tabular-nums-fixed">
                  {short ? formatPercent(s.required_cagr_single, 1) : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function TargetPlanner({ symbol, data, unit, theme }: { symbol: string; data: SegmentsResponse; unit: Unit; theme: ReturnType<typeof chartThemeFor> }) {
  const latest = data.annual[data.annual.length - 1];
  const [metric, setMetric] = useState<"revenue" | "ebitda">("ebitda");
  const defaultTarget = (m: "revenue" | "ebitda") =>
    Math.round(((m === "ebitda" ? latest.total_ebitda : latest.gross_revenue) * 1.5) / 1000) * 1000;
  const [targetText, setTargetText] = useState(String(defaultTarget("ebitda")));
  const [targetFy, setTargetFy] = useState("FY30");
  const [params, setParams] = useState<SegmentPlanParams>({ metric: "ebitda", target: defaultTarget("ebitda"), targetFy: "FY30" });

  // Debounce typing so each keystroke doesn't fire a request.
  useEffect(() => {
    const target = Number(targetText.replace(/,/g, ""));
    if (!Number.isFinite(target) || target <= 0) return;
    const t = setTimeout(() => setParams({ metric, target, targetFy }), 400);
    return () => clearTimeout(t);
  }, [metric, targetText, targetFy]);

  const { data: planned, isFetching, error } = useSegments(symbol, params);
  const plan = planned?.plan;

  return (
    <Card>
      <SectionTitle
        title="Target planner"
        subtitle={`Set a ${metric === "ebitda" ? "segment EBITDA" : "segment revenue"} target for a future year. Each segment is projected at its ${data.annual[0].fiscal_year}–${latest.fiscal_year} growth rate, and the planner shows what extra growth would close the gap.`}
      />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <label className="text-xs text-muted">
          Metric
          <select
            value={metric}
            onChange={(e) => {
              const m = e.target.value as "revenue" | "ebitda";
              setMetric(m);
              setTargetText(String(defaultTarget(m)));
            }}
            className="mt-1 block rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground"
          >
            <option value="ebitda">Segment EBITDA</option>
            <option value="revenue">Segment revenue</option>
          </select>
        </label>
        <label className="text-xs text-muted">
          Target (₹ crore)
          <input
            inputMode="numeric"
            value={targetText}
            onChange={(e) => setTargetText(e.target.value)}
            className="mt-1 block w-40 rounded-md border border-border bg-background px-2 py-1.5 text-sm tabular-nums-fixed text-foreground"
          />
        </label>
        <label className="text-xs text-muted">
          By
          <select
            value={targetFy}
            onChange={(e) => setTargetFy(e.target.value)}
            className="mt-1 block rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground"
          >
            {TARGET_YEARS.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </label>
        <span className="pb-2 text-[11px] text-muted">
          {latest.fiscal_year} actual: {formatCrore(metric === "ebitda" ? latest.total_ebitda : latest.gross_revenue, unit, 0)}
          {isFetching ? " · updating…" : ""}
        </span>
      </div>
      {error ? (
        <p className="text-sm text-down">Could not compute this plan.</p>
      ) : plan ? (
        <PlanResult plan={plan} unit={unit} theme={theme} />
      ) : (
        <div className="h-40 animate-pulse rounded-lg border border-border bg-surface" />
      )}
    </Card>
  );
}

// --- ML forecast ------------------------------------------------------------------

function ForecastChart({ f, unit, theme }: { f: KpiForecast; unit: Unit; theme: ReturnType<typeof chartThemeFor> }) {
  const labels = [...f.history_labels, ...f.forecast.map((p) => p.label)];
  const pad = (n: number) => Array<null>(n).fill(null);
  const last = f.history[f.history.length - 1];
  const fmt = (v: number) => (f.unit === "pct" ? formatPercent(v, 1) : formatCrore(v, unit, 0));
  // The 80% band is drawn as an invisible "lower" area with the band width
  // stacked on top of it -- the standard ECharts confidence-band pattern.
  const option: EChartsOption = {
    grid: { left: 80, right: 16, top: 40, bottom: 40 },
    legend: { top: 0, left: "center", data: ["Actual", "Forecast", "80% range"] },
    tooltip: {
      trigger: "axis",
      formatter: (params) => {
        const ps = (Array.isArray(params) ? params : [params]) as { seriesName?: string; value?: unknown; axisValue?: string }[];
        const lines = ps
          .filter((p) => p.value != null && p.seriesName !== "band-base" && p.seriesName !== "80% range")
          .map((p) => `${p.seriesName}: ${fmt(Number(p.value))}`);
        const idx = labels.indexOf(String(ps[0]?.axisValue));
        const fp = idx >= f.history.length ? f.forecast[idx - f.history.length] : null;
        if (fp) lines.push(`80% range: ${fmt(fp.lower)} – ${fmt(fp.upper)}`);
        return [ps[0]?.axisValue, ...lines].join("<br/>");
      },
    },
    xAxis: { type: "category", data: labels, axisLabel: { color: theme.muted } },
    yAxis: {
      type: "value",
      scale: true,
      name: f.unit === "pct" ? "%" : "₹ Cr",
      axisLabel: { color: theme.muted },
    },
    series: [
      {
        name: "band-base",
        type: "line",
        stack: "band",
        symbol: "none",
        lineStyle: { opacity: 0 },
        data: [...pad(f.history.length - 1), last, ...f.forecast.map((p) => p.lower)],
      },
      {
        name: "80% range",
        type: "line",
        stack: "band",
        symbol: "none",
        lineStyle: { opacity: 0 },
        areaStyle: { color: theme.accent, opacity: 0.15 },
        data: [...pad(f.history.length - 1), 0, ...f.forecast.map((p) => p.upper - p.lower)],
      },
      { name: "Actual", type: "line", data: [...f.history, ...pad(f.forecast.length)], color: theme.series[2] },
      {
        name: "Forecast",
        type: "line",
        lineStyle: { type: "dashed" },
        color: theme.accent,
        data: [...pad(f.history.length - 1), last, ...f.forecast.map((p) => p.value)],
      },
    ],
  };
  const subtitle =
    f.backtest_mape != null && f.naive_mape != null
      ? `Back-test error (MAPE, last ${f.backtest_quarters} quarters): ${f.backtest_mape.toFixed(1)}% vs naive ${f.naive_mape.toFixed(1)}%` +
        (f.linear_mape != null ? `, straight line ${f.linear_mape.toFixed(1)}%` : "")
      : undefined;
  return (
    <div>
      <ChartCard
        title={f.label}
        subtitle={subtitle}
        option={option}
        height={260}
        csv={{
          filename: `RELIANCE_forecast_${f.key}.csv`,
          headers: ["Quarter", "Actual", "Forecast", "Lower 80%", "Upper 80%"],
          rows: [
            ...f.history_labels.map((lb, i) => [lb, f.history[i], null, null, null]),
            ...f.forecast.map((p) => [p.label, null, p.value, p.lower, p.upper]),
          ],
        }}
      />
      <p className="mt-2 text-[11px] leading-snug text-muted">
        <span
          className={cn(
            "mr-1 rounded px-1.5 py-0.5 text-[10px] uppercase tracking-wide",
            f.beats_naive ? "bg-up/15 text-up" : "bg-down/15 text-down"
          )}
        >
          {f.beats_naive ? "Beats naive baseline" : "Use with caution"}
        </span>
        {f.insight} Learned parameters: α={f.alpha}, β={f.beta}, φ={f.phi}.
      </p>
    </div>
  );
}

function ForecastSection({ data, unit, theme }: { data: SegmentsResponse; unit: Unit; theme: ReturnType<typeof chartThemeFor> }) {
  return (
    <Card>
      <SectionTitle title="Predictive forecast: 5 operational KPIs (ML)" subtitle={data.model_description} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {data.forecasts.map((f, i) => (
          // An odd last chart spans both columns rather than leaving a gap.
          <div key={f.key} className={i === data.forecasts.length - 1 && data.forecasts.length % 2 === 1 ? "lg:col-span-2" : undefined}>
            <ForecastChart f={f} unit={unit} theme={theme} />
          </div>
        ))}
      </div>
    </Card>
  );
}

export function SegmentsTab({ symbol }: { symbol: string; template: string }) {
  const { data, isLoading, error } = useSegments(symbol);
  const unit = useSelectionStore((s) => s.unit);
  const { resolvedTheme } = useTheme();
  const theme = useMemo(() => chartThemeFor(resolvedTheme), [resolvedTheme]);

  if (isLoading) return <div className="h-80 animate-pulse rounded-lg border border-border bg-surface" />;
  if (error || !data) return <div className="text-sm text-down">Could not load segment data.</div>;

  return (
    <div className="space-y-4">
      <Card className="text-xs text-muted">
        <span className="font-medium text-foreground">Source: </span>
        {data.basis}, from Reliance&apos;s quarterly results releases (
        {(data.sources ?? []).map((s, i) => (
          <span key={s.url}>
            {i > 0 && ", "}
            <a href={s.url} target="_blank" rel="noreferrer" className="text-accent underline">
              {s.period}
            </a>
          </span>
        ))}
        ). {(data.notes ?? []).join(" ")}
      </Card>
      <ContributionSection data={data} unit={unit} theme={theme} />
      <QuarterlyTrend data={data} theme={theme} />
      <TargetPlanner symbol={symbol} data={data} unit={unit} theme={theme} />
      <ForecastSection data={data} unit={unit} theme={theme} />
    </div>
  );
}
