"""The analyses Flint's language model can run. Each returns plain figures and records a chart and table."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from flint import charts, visuals
from flint.charts import CHART_TYPES
from flint.scope import Scope, View
from flint.metrics import (
    ADDITIVE,
    DIMENSIONS,
    FIXED,
    MAIN_METRICS,
    METRICS,
    MIN_CELL,
    PROFILE,
    SMALL_SAMPLE,
    Filters,
    by_segment,
    cancel_reasons,
    change,
    check,
    completion_by_version,
    contributions,
    dimension_values,
    drivers,
    feature_use,
    kpis,
    latest_month,
    measure,
    months,
    opportunities,
    period_name,
    previous_month,
    releases_in,
    retention_curves,
    select,
    short_name,
    show,
    show_change,
    strength,
    upgrade_funnel,
    value_of,
    verdict,
)

PEOPLE = PROFILE.people
FREE, PAID = PROFILE.plans["free"], PROFILE.plans["paid"]
ACTIVE = METRICS["active"].label
LAST_STEP = len(PROFILE.funnel["steps"]) - 1


@dataclass
class Artifact:
    title: str
    call: str
    table: pd.DataFrame | None = None
    chart: go.Figure | None = None
    visual: str | None = None  # A drawing from visuals.py.


@dataclass
class ToolStep:
    tool: str
    args: dict[str, Any]
    duration_ms: int
    summary: str


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _part(share: float) -> str:
    """A share of a change in words that make sense when segments moved in opposite directions."""
    if share > 1.005:
        return "all of it, partly offset by other segments"
    return "none, it moved the other way" if share < -0.005 else f"{share:.0%}"


def step_label(tool: str, args: dict[str, Any] | None = None) -> str:
    a = args or {}
    metric = METRICS[a["metric"]].label if a.get("metric") in METRICS else "the figures"
    dim = DIMENSIONS[a["dimension"]][0] if a.get("dimension") in DIMENSIONS else "segment"
    return {
        "overview": "Checking the headline figures",
        "trend": f"Tracking {metric} over time",
        "compare": f"Comparing {metric} by {dim}",
        "breakdown": f"Splitting {metric} two ways",
        "explain_change": f"Finding where the change in {metric} came from",
        "funnel": f"Following {PROFILE.funnel['of']} step by step",
        "retention": f"Following new {PEOPLE} week by week",
        "features": "Measuring feature use",
        "reasons": "Reading why people cancelled",
        "priorities": f"Sizing where {metric} could improve",
        "profile": f"Profiling {a.get('value', 'a segment')}",
        "infographic": "Designing an infographic",
    }.get(tool, tool)


class FlintTools:
    """The analyses for one question. Collects the charts, tables and steps they produce."""

    def __init__(self, on_step: Any = None, *, month: str | None = None, scope: Scope | None = None) -> None:
        self.scope = scope or Scope(View(month))
        self.default_month = self.scope.view.month or latest_month()
        self.artifacts: list[Artifact] = []
        self.trace: list[ToolStep] = []
        self._on_step = on_step

    # ---- Arguments ----

    def _month(self, args: dict[str, Any]) -> str:
        month = args.get("month") or self.default_month
        if month not in months():
            raise ValueError(f"month must be one of {months()}, got {month!r}")
        return month

    @staticmethod
    def _metric(args: dict[str, Any], default: str | None = None) -> str:
        metric = args.get("metric") or default
        if metric not in METRICS:
            raise ValueError(f"metric must be one of {list(METRICS)}, got {metric!r}")
        return metric

    @staticmethod
    def _dim(value: Any, name: str = "dimension") -> str:
        if value not in DIMENSIONS:
            raise ValueError(f"{name} must be one of {list(DIMENSIONS)}, got {value!r}")
        return value

    def _filters(self, args: dict[str, Any]) -> Filters:
        raw = args.get("filters") or {}
        if not isinstance(raw, dict):
            raise ValueError('filters must be an object like {"device": ["Android"], "country": ["India"]}')
        out: Filters = {}
        for dim, values in raw.items():
            self._dim(dim, "filter key")
            known = {v.lower(): v for v in dimension_values(dim)}
            values = [values] if isinstance(values, str) else list(values or [])
            for v in values:
                hit = known.get(str(v).lower().replace("-", "–")) or known.get(str(v).lower())
                if hit is None:
                    raise ValueError(f"Unknown {dim} {v!r}. Valid values: {list(known.values())}")
                out.setdefault(dim, []).append(hit)
        return out

    @staticmethod
    def _chart(args: dict[str, Any], tool: str) -> str:
        chart = args.get("chart") or CHART_TYPES[tool][0]
        if chart not in CHART_TYPES[tool]:
            raise ValueError(f"chart must be one of {list(CHART_TYPES[tool])}, got {chart!r}")
        return chart

    @staticmethod
    def _who(filters: Filters) -> str:
        return ", ".join(" + ".join(v) for v in filters.values()) or f"All {PEOPLE}"

    def _scope(self, filters: Filters, month: str | None = None) -> dict[str, Any]:
        out = {"covers": self._who(filters)}
        if month:
            before = previous_month(month)
            out |= {"month": period_name(month), "compared_with": period_name(before) if before else "nothing, this is the first month"}
        return out

    @staticmethod
    def _small(named_sizes: list[tuple[str, int]], of: str) -> list[str]:
        few = [f"{name} ({n})" for name, n in named_sizes if n < SMALL_SAMPLE]
        return [f"Small groups, so treat as a rough guide. Number of {of}: {', '.join(few)}"] if few else []

    # ---- Running ----

    def _record(self, title: str, table: pd.DataFrame | None, chart: go.Figure | None, filters: Filters | None = None, month: str | None = None, visual: str | None = None) -> None:
        where = [self._who(filters)] if filters else []
        title = " · ".join([_capital(title), *where, *([period_name(month)] if month else [])])
        self.artifacts = [a for a in self.artifacts if a.call != title]
        self.artifacts.append(Artifact(title=title, call=title, table=table, chart=chart, visual=visual))

    def call_tool(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        if name not in self.tool_specs():
            return {"error": f"Unknown tool: {name}"}
        args = dict(args or {})
        t0 = time.perf_counter()
        try:
            args = self.scope.apply(name, args, self._filters(args), first=not self.trace)
            result = getattr(self, name)(args)
        except Exception as exc:
            # Returned to the model so it can correct its arguments and retry.
            return {"error": f"{type(exc).__name__}: {exc}"}
        step = ToolStep(tool=name, args=args, duration_ms=int((time.perf_counter() - t0) * 1000), summary=str(result.get("summary", ""))[:200])
        self.trace.append(step)
        if self._on_step is not None:
            self._on_step(step)
        return result

    # ---- Analyses ----

    def overview(self, args: dict[str, Any]) -> dict[str, Any]:
        month, filters = self._month(args), self._filters(args)
        if not value_of("active", month, filters)[1]:
            raise ValueError(f"Nobody matches {self._who(filters)} in {period_name(month)}")
        figures = kpis(month, filters, MAIN_METRICS)
        table = pd.DataFrame([{"Metric": _capital(f["label"]), "Now": f["shown"], "Month before": f["previous_shown"], "Change": f["change_shown"]} for f in figures.values()])
        series = measure(select(filters), "active", ["period"])["value"]
        series = series[series.index <= month]
        self._record(f"{ACTIVE} by month", table, charts.line("active", series), filters)
        return {
            "summary": "; ".join(f"{f['label']} {f['shown']} ({f['change_shown']})" for f in list(figures.values())[:5]),
            **self._scope(filters, month),
            "figures": {f["label"]: {"now": f["shown"], "month_before": f["previous_shown"], "change": f["change_shown"], "better_or_worse": f["verdict"]} for f in figures.values()},
            "app_releases_this_month": releases_in(month),
            "notes": self._small([(ACTIVE, figures["active"]["size"])], "people"),
        }

    def trend(self, args: dict[str, Any]) -> dict[str, Any]:
        metric, filters, chart = self._metric(args, "active"), self._filters(args), self._chart(args, "trend")
        grain = args.get("grain") or "month"
        if grain not in ("month", "week"):
            raise ValueError("grain must be month or week")
        split = self._dim(args["split_by"], "split_by") if args.get("split_by") else None
        check(metric, split, filters=filters)
        df = select(filters, grain=grain)
        if grain == "week":
            # The first and last weeks can be partial, which would look like a drop.
            weeks = sorted(df["period"].unique())
            days = pd.to_datetime(select(grain="week")["period"].unique()).sort_values()
            last = pd.Timestamp(latest_month() + "-01") + pd.offsets.MonthEnd(0)
            weeks = [w for w in weeks if w != f"{days[0]:%Y-%m-%d}" and pd.Timestamp(w) + pd.Timedelta(days=6) <= last][-26:]
            df = df[df["period"].isin(weeks)]
        df = df[df["period"].str[:7] <= self.scope.last_month()]
        if df.empty:
            raise ValueError(f"Nobody matches {self._who(filters)}")
        label = METRICS[metric].label
        info = {**self._scope(filters), "metric": label, "means": METRICS[metric].meaning}
        if split:
            out = measure(df, metric, ["period", split])
            top = measure(df, METRICS[metric].bottom and "active" or metric, [split])["value"].sort_values(ascending=False).index[:5]
            frame = out["value"].unstack()[list(top)]
            if METRICS[metric].bottom:
                frame = frame.where(out["size"].unstack()[list(top)] >= MIN_CELL)
            table = frame.map(lambda v: show(metric, v)).rename_axis(columns=None)
            table.index = [period_name(k) for k in table.index]
            self._record(f"{label} by {DIMENSIONS[split][0]}, per {grain}", table.reset_index(names=_capital(grain)), charts.lines(metric, frame, split), filters)
            return {"summary": f"{_capital(label)} per {grain} for {', '.join(map(str, top))}", **info, "rows": json.loads(table.reset_index(names=grain).to_json(orient="records"))}
        s = measure(df, metric, ["period"])["value"]
        seen = s.dropna()
        deltas = [change(metric, b, a) for a, b in zip(s, s.iloc[1:])]
        rows = [{grain: period_name(k), "value": show(metric, v), "change": show_change(metric, d)} for k, v, d in zip(s.index, s, [None, *deltas])]
        table = pd.DataFrame(rows).rename(columns={grain: _capital(grain), "value": _capital(label), "change": "Change"})
        self._record(f"{label} per {grain}", table, charts.line(metric, s, bars=chart == "bar"), filters)
        total = change(metric, seen.iloc[-1], seen.iloc[0])
        return {
            "summary": f"{_capital(label)}: {show(metric, seen.iloc[0])} in {period_name(seen.index[0])}, {show(metric, seen.iloc[-1])} in {period_name(seen.index[-1])}",
            **info, "highest": f"{show(metric, seen.max())} in {period_name(seen.idxmax())}", "lowest": f"{show(metric, seen.min())} in {period_name(seen.idxmin())}",
            "first_to_last": show_change(metric, total), "rows": rows,
            "app_releases": [r for m in months() for r in releases_in(m)],
        }

    def compare(self, args: dict[str, Any]) -> dict[str, Any]:
        month, metric, filters, chart = self._month(args), self._metric(args, "active"), self._filters(args), self._chart(args, "compare")
        dim = self._dim(args.get("dimension"))
        seg = by_segment(metric, dim, month, filters)
        seg = seg[seg["size"] > 0] if METRICS[metric].bottom else seg[seg["value"].fillna(0) > 0]
        if seg.empty:
            raise ValueError(f"Nothing to compare for {self._who(filters)} in {period_name(month)}")
        if args.get("lowest_first"):
            seg = seg.iloc[::-1].reset_index(drop=True)
        if args.get("n"):
            seg = seg.head(max(int(args["n"]), 1))
        label, m = METRICS[metric].label, METRICS[metric]
        total = value_of(metric, month, filters)[0]
        rows = []
        for r in seg.itertuples():
            row = {DIMENSIONS[dim][0]: r.segment, "value": show(metric, r.value), "month_before": show(metric, r.value_before), "change": show_change(metric, r.change),
                   "better_or_worse": verdict(metric, r.change)}
            row |= {f"number_of_{m.of.replace(' ', '_')}": int(r.size)} if m.bottom else {"share_of_total": f"{r.value / max(total or 0, 1e-9):.0%}"}
            rows.append(row)
        table = pd.DataFrame(rows).drop(columns="better_or_worse")
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        notes = self._small(list(zip(seg["segment"], seg["size"])), m.of) if m.bottom else []
        as_pie = chart == "pie" and metric in ADDITIVE
        if chart == "pie" and not as_pie:
            notes.append("Drawn as bars, because rates don't add up to a whole")
        fig = (charts.pie if as_pie else charts.bars)(metric, list(seg["segment"]), list(seg["value"]))
        self._record(f"{label} by {DIMENSIONS[dim][0]}", table, fig, filters, month)
        first = seg.iloc[0]
        return {"summary": f"{'Lowest' if args.get('lowest_first') else 'Highest'}: {first['segment']} at {show(metric, first['value'])}. Overall {show(metric, total)}",
                **self._scope(filters, month), "metric": label, "means": m.meaning, "overall": show(metric, total), "rows": rows, "notes": notes}

    def breakdown(self, args: dict[str, Any]) -> dict[str, Any]:
        month, metric, filters, chart = self._month(args), self._metric(args, "active"), self._filters(args), self._chart(args, "breakdown")
        row, col = self._dim(args.get("row_dimension"), "row_dimension"), self._dim(args.get("column_dimension"), "column_dimension")
        if row == col:
            raise ValueError("row_dimension and column_dimension must differ")
        check(metric, row, col, filters=filters)
        out = measure(select(filters, month), metric, [row, col])
        if METRICS[metric].bottom:
            out = out[out["size"] >= MIN_CELL]
        if out.empty:
            raise ValueError("Every combination is too small to show")
        frame = out["value"].unstack()
        frame = frame.loc[[v for v in dimension_values(row) if v in frame.index], [v for v in dimension_values(col) if v in frame.columns]]
        if chart == "stacked" and metric not in ADDITIVE:
            chart = "grouped"
        table = frame.map(lambda v: show(metric, v)).rename_axis(columns=None).reset_index(names=_capital(DIMENSIONS[row][0]))
        label = METRICS[metric].label
        self._record(f"{label} by {DIMENSIONS[row][0]} and {DIMENSIONS[col][0]}", table, charts.grid(metric, frame, chart, col), filters, month)
        best, worst = out["value"].idxmax(), out["value"].idxmin()
        return {
            "summary": f"Highest: {', '.join(best)} at {show(metric, out['value'].max())}. Lowest: {', '.join(worst)} at {show(metric, out['value'].min())}",
            **self._scope(filters, month), "metric": label, "overall": show(metric, value_of(metric, month, filters)[0]), "rows": json.loads(table.to_json(orient="records")),
            "notes": [f"Combinations with fewer than {MIN_CELL} {METRICS[metric].of} are left out"] if METRICS[metric].bottom else [],
        }

    def explain_change(self, args: dict[str, Any]) -> dict[str, Any]:
        month, metric, filters = self._month(args), self._metric(args), self._filters(args)
        check(metric, filters=filters)
        before = previous_month(month)
        now, size = value_of(metric, month, filters)
        old, old_size = value_of(metric, before, filters) if before else (None, 0)
        delta = change(metric, now, old)
        if delta is None:
            raise ValueError(f"There is no figure for the month before {period_name(month)} to compare with")
        label = METRICS[metric].label
        info = {**self._scope(filters, month), "metric": label, "now": show(metric, now), "month_before": show(metric, old),
                "change": show_change(metric, delta), "better_or_worse": verdict(metric, delta)}
        found = drivers(metric, month, filters)
        # A segment has to move more than chance would explain, otherwise a handful of people can look like a finding.
        clear = [d for d in found if d["excess"] > 0.2 and (d["strength"] is None or d["strength"] >= 2)]
        overall = strength(metric, now, size, old, old_size)
        minor = overall is not None and overall < 2 and not any(d["strength"] >= 3 for d in clear)
        if METRICS[metric].bottom:
            info["based_on"] = f"{size:,} {METRICS[metric].of} in {period_name(month)}, {old_size:,} the month before"
        if minor:
            # Splitting a chance movement would only chart noise, so show how the figure usually moves instead.
            s = measure(select(filters), metric, ["period"])["value"]
            s = s[s.index <= month]
            table = pd.DataFrame({"Month": [period_name(k) for k in s.index], _capital(label): [show(metric, v) for v in s]})
            self._record(f"{label}, months up to {period_name(month)}", table, charts.line(metric, s), filters)
            return {"summary": f"{_capital(label)} went from {show(metric, old)} to {show(metric, now)}, which is normal month-to-month movement", **info,
                    "size_of_change": "Small enough to be normal month-to-month movement. Say this first, and don't suggest a cause",
                    "notes": self._small([(label, size)], METRICS[metric].of) if METRICS[metric].bottom else []}
        chosen = (clear or found)[0]["dimension"] if found else "device"
        parts = contributions(metric, chosen, month, filters)

        def describe(d: dict[str, Any]) -> dict[str, Any]:
            return {"by": DIMENSIONS[d["dimension"]][0], "segment": d["segment"], "now": show(metric, d["value"]), "month_before": show(metric, d["previous"]),
                    "share_of_the_change": _part(d["share"]), "share_expected_from_its_size": f"{d['expected']:.0%}"}

        everyone = [
            {DIMENSIONS[chosen][0]: r.segment, "now": show(metric, r.value), "month_before": show(metric, r.value_before), "change": show_change(metric, change(metric, r.value, r.value_before)),
             "share_of_the_change": _part(r.share)}
            for r in parts.itertuples()
        ]
        table = pd.DataFrame(everyone)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        fig = charts.before_after(metric, list(parts["segment"]), list(parts["value_before"]), list(parts["value"]), period_name(before), period_name(month))
        tone = info["better_or_worse"] if info["better_or_worse"] in ("better", "worse") else "blue"
        drawing = visuals.shift(old, now, (show(metric, old), show(metric, now)), (short_name(before), short_name(month)), tone, f"{label}, before and after")
        self._record(f"{label}, before and after", None, None, filters, None, drawing)
        self._record(f"Where the change in {label} came from", table, fig, filters, month)

        result = {
            "summary": f"{_capital(label)} went from {show(metric, old)} to {show(metric, now)}. " + (
                f"Mostly {clear[0]['segment']}" if clear else "No single segment stands out"),
            **info,
            "stands_out": [describe(d) for d in clear[:3]] or "No segment explains much more of the change than its size would suggest, so it looks spread out",
            f"every_{DIMENSIONS[chosen][0].replace(' ', '_')}": everyone,
            "app_releases_this_month": releases_in(month),
            "notes": ["Segments of different kinds overlap. This shows where the change happened, not why"],
        }
        # Look one level further inside the segment that stands out, or inside the filters if none does.
        inner = {**filters, clear[0]["dimension"]: [clear[0]["segment"]]} if clear else filters
        name = self._who(inner)
        if metric in ("conversion", "completion", "upgrades"):
            result[f"upgrade_steps_for_{name}"] = {
                "this_month": {s["step"]: f"{s['share_of_previous_step']:.1%} of the step before" for s in upgrade_funnel(month, inner)[1:]},
                "month_before": {s["step"]: f"{s['share_of_previous_step']:.1%} of the step before" for s in upgrade_funnel(before, inner)[1:]},
            }
            now_steps, old_steps = upgrade_funnel(month, inner), upgrade_funnel(before, inner)
            step = max(range(1, LAST_STEP + 1), key=lambda i: abs(now_steps[i]["share_of_previous_step"] / max(old_steps[i]["share_of_previous_step"], 1e-9) - 1))
            finding = (f"For {name}, the step that changed most is {now_steps[step - 1]['step']} to {now_steps[step]['step']}: "
                       f"{old_steps[step]['share_of_previous_step']:.1%} carried on in {period_name(before)}, {now_steps[step]['share_of_previous_step']:.1%} in {period_name(month)}")
            versions = completion_by_version(month, inner)
            if len(versions) > 1:
                both = f"{period_name(before)} and {period_name(month)} together"
                result[f"payment_completion_by_app_version_for_{name}"] = {"covers": both, **{f"version {r.version}": f"{r.value:.1%} of {int(r.size)}" for r in versions.itertuples()}}
                if step == LAST_STEP:
                    finding += ". Payments completed by app version: " + ", ".join(f"{r.value:.1%} on {r.version}" for r in versions.itertuples())
                table = pd.DataFrame({"App version": versions["version"], "Payment completion rate": [show("completion", v) for v in versions["value"]], _capital(METRICS["completion"].of): versions["size"]})
                self._record(f"Payments completed by app version, {both}", table, charts.bars("completion", [f"Version {v}" for v in versions["version"]], list(versions["value"])), inner)
                if step == LAST_STEP and not clear:
                    # Nothing else stands out, so the versions are the finding and their chart comes first.
                    self.artifacts.insert(len(self.artifacts) - 2, self.artifacts.pop())
            result["key_finding"] = finding
            if step == LAST_STEP and not clear and len(versions) > 1:
                gap = versions.sort_values("value")
                result["summary"] = (f"{_capital(label)} went from {show(metric, old)} to {show(metric, now)}. The clearest difference is between app versions: "
                                     f"{gap.iloc[0]['version']} completed {gap.iloc[0]['value']:.1%} of payments, {gap.iloc[-1]['version']} completed {gap.iloc[-1]['value']:.1%}")
        if metric in ("cancellation", "cancellations") and "tenure" not in inner:
            why = cancel_reasons(month, inner)
            result[f"reasons_for_{name}"] = {r.reason: {"this_month": int(r.count), "month_before": int(r.before)} for r in why.itertuples(index=False)}
        deeper = [d for d in drivers(metric, month, inner) if d["excess"] > 0.3 and d["size"] >= SMALL_SAMPLE] if clear else []
        if deeper:
            result[f"inside_{name}"] = [describe(d) for d in deeper[:2]]
        result["notes"] += self._small([(label, size)], METRICS[metric].of) if METRICS[metric].bottom else []
        return result

    def funnel(self, args: dict[str, Any]) -> dict[str, Any]:
        month, filters = self._month(args), self._filters(args)
        steps = upgrade_funnel(month, filters)
        if not steps[0]["count"]:
            raise ValueError(f"No {PROFILE.funnel['of']} match {self._who(filters)}")
        before = previous_month(month)
        old = upgrade_funnel(before, filters) if before else None
        rows = []
        for i, s in enumerate(steps):
            row = {"step": s["step"], PEOPLE: s["count"], "carried_on_from_step_before": f"{s['share_of_previous_step']:.1%}" if i else "–", "share_of_start": f"{s['share_of_start']:.1%}"}
            if old:
                row["carried_on_month_before"] = f"{old[i]['share_of_previous_step']:.1%}" if i else "–"
            rows.append(row)
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        self._record(PROFILE.funnel["title"], table, None, filters, month, visuals.river(steps, PROFILE.funnel["title"]))
        lost = min(range(1, LAST_STEP + 1), key=lambda i: steps[i]["share_of_previous_step"])
        result = {
            "summary": f"{steps[-1]['count']:,} of {steps[0]['count']:,} {PROFILE.funnel['of']} {PROFILE.funnel['did']} ({steps[-1]['share_of_start']:.1%})",
            **self._scope(filters, month), "steps": rows,
            "biggest_loss": f"{steps[lost - 1]['step']} to {steps[lost]['step']}: {steps[lost - 1]['count'] - steps[lost]['count']:,} {PEOPLE} stopped, {steps[lost]['share_of_previous_step']:.1%} carried on",
            "notes": self._small([(PROFILE.funnel["of"], steps[0]["count"])], "people"),
        }
        if old:
            moved = max(range(1, LAST_STEP + 1), key=lambda i: abs(steps[i]["share_of_previous_step"] / max(old[i]["share_of_previous_step"], 1e-9) - 1))
            result["biggest_change_from_month_before"] = (f"{steps[moved]['step']}: {steps[moved]['share_of_previous_step']:.1%} carried on, compared with "
                                                          f"{old[moved]['share_of_previous_step']:.1%}")
        return result

    def retention(self, args: dict[str, Any]) -> dict[str, Any]:
        filters = self._filters(args)
        end = self.scope.last_month()
        curves = retention_curves(filters, cohorts=99)
        curves = curves[curves.index <= end].tail(8)
        if curves.empty:
            raise ValueError(f"No sign-ups match {self._who(filters)}")
        weeks = [w for w in (1, 2, 4, 8, 12) if w in curves.columns]
        rows = [{"signed_up": period_name(m), "people": int(r["size"]), **{f"week_{w}": "not yet" if pd.isna(r[w]) else f"{r[w]:.0%}" for w in weeks}} for m, r in curves.iterrows()]
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        self._record(f"Share {PROFILE.product['still']}, by sign-up month", table, charts.retention(curves, height=290), filters)
        day30 = measure(select(filters), "retention", ["period"])
        day30 = day30[(day30["size"] > 0) & (day30.index <= end)]["value"]
        return {
            "summary": f"30-day retention was {show('retention', day30.iloc[-1])} in {period_name(day30.index[-1])}",
            **self._scope(filters), "rows": rows, "rows_mean": f"share of each month's sign-ups who {PROFILE.product['does']} in that week after signing up",
            "thirty_day_retention": {period_name(k): show("retention", v) for k, v in day30.items()},
            "thirty_day_retention_means": METRICS["retention"].meaning,
            "notes": self._small([(r["signed_up"], r["people"]) for r in rows], "people"),
        }

    def features(self, args: dict[str, Any]) -> dict[str, Any]:
        month, filters = self._month(args), self._filters(args)
        use = feature_use(month, filters)
        active = value_of("active", month, filters)[1]
        if not active:
            raise ValueError(f"Nobody matches {self._who(filters)} in {period_name(month)}")
        rows = [{"feature": r.feature, f"{PEOPLE}_using_it": f"{r.share:.1%}", FREE.lower(): show(f"uses_{r.key}", r.free), PAID.lower(): show(f"uses_{r.key}", r.paid),
                 "change_from_month_before": show_change(f"uses_{r.key}", r.change)} for r in use.itertuples()]
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        self._record(f"Feature use, {FREE} and {PAID}" if "plan" not in filters else "Feature use", table, charts.features(use, by_plan="plan" not in filters), filters, month)
        return {"summary": f"Most used: {use.iloc[0]['feature']} ({use.iloc[0]['share']:.0%}). Least used: {use.iloc[-1]['feature']} ({use.iloc[-1]['share']:.0%})",
                **self._scope(filters, month), ACTIVE.replace(" ", "_"): active, "rows": rows,
                "notes": [PROFILE.plans["note"], *self._small([(ACTIVE, active)], "people")]}

    def reasons(self, args: dict[str, Any]) -> dict[str, Any]:
        month, filters = self._month(args), self._filters(args)
        why = cancel_reasons(month, filters)
        total, before = int(why["count"].sum()), int(why["before"].sum())
        if not total:
            raise ValueError(f"Nobody cancelled for {self._who(filters)} in {period_name(month)}")
        rows = [{"reason": r.reason, "cancellations": int(r.count), "share": f"{r.share:.0%}", "month_before": int(r.before)} for r in why.itertuples(index=False)]
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        self._record("Why people cancelled", table, charts.bars("cancellations", list(why["reason"]), list(why["count"])), filters, month)
        return {"summary": f"Top reason: {why.iloc[0]['reason']} ({why.iloc[0]['count']} of {total})", **self._scope(filters, month),
                "cancellations": total, "cancellations_month_before": before, "rows": rows, "notes": self._small([("cancellations", total)], "people")}

    def priorities(self, args: dict[str, Any]) -> dict[str, Any]:
        month, metric, filters = self._month(args), self._metric(args, "conversion"), self._filters(args)
        dims = [self._dim(args["dimension"])] if args.get("dimension") else FIXED
        key = (METRICS[metric].gain or "gain").replace(" ", "_")
        rows = []
        for dim in dims:
            if dim in filters:
                continue
            seg = opportunities(metric, dim, month, filters)
            rows += [{"by": DIMENSIONS[dim][0], "segment": r.segment, "rate": show(metric, r.value), "size": int(r.size), key: int(r.gain)}
                     for r in seg.itertuples() if r.gain > 0]
        if not rows:
            raise ValueError("No segment is behind the overall rate")
        rows = sorted(rows, key=lambda r: -r[key])[:8]
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        overall = show(metric, value_of(metric, month, filters)[0])
        self._record(f"Where to focus: {key.replace('_', ' ')} a month if each segment reached the overall rate", table,
                     charts.bars("active", [r["segment"] for r in rows], [r[key] for r in rows]), filters, month)
        return {"summary": f"Biggest opportunity: {rows[0]['segment']}, {rows[0][key]} {key.replace('_', ' ')} at the overall rate of {overall}", **self._scope(filters, month),
                "metric": METRICS[metric].label, "overall": overall, "rows": rows, "size_means": f"number of {METRICS[metric].of}",
                "notes": ["Gains assume a segment only reaches today's overall rate. Segments overlap, so don't add them up", *self._small([(r["segment"], r["size"]) for r in rows], METRICS[metric].of)]}

    def profile(self, args: dict[str, Any]) -> dict[str, Any]:
        month, dim = self._month(args), self._dim(args.get("dimension"))
        filters = self._filters({"filters": {**(args.get("filters") or {}), dim: [args.get("value")]}})
        everyone = {k: v for k, v in filters.items() if k != dim}
        mine, all_ = kpis(month, filters, MAIN_METRICS), kpis(month, everyone, MAIN_METRICS)
        if not mine["active"]["size"]:
            raise ValueError(f"Nobody matches {self._who(filters)} in {period_name(month)}")
        rows = [{"metric": f["label"], "this_segment": f["shown"], "everyone": all_[k]["shown"], "change_from_month_before": f["change_shown"]} for k, f in mine.items()]
        table = pd.DataFrame(rows)
        table.columns = [_capital(c.replace("_", " ")) for c in table.columns]
        use = feature_use(month, filters)
        self._record("Features used", table, charts.features(use), filters, month)
        return {"summary": f"{self._who(filters)}: {mine['active']['shown']} {ACTIVE}, {mine['active']['value'] / max(all_['active']['value'], 1):.0%} of the total",
                **self._scope(filters, month), "rows": rows, "features_used": {r.feature: f"{r.share:.0%}" for r in use.itertuples()},
                "notes": self._small([(ACTIVE, mine["active"]["size"])], "people")}

    def infographic(self, args: dict[str, Any]) -> dict[str, Any]:
        month, filters = self._month(args), self._filters(args)
        if "plan" in filters:
            raise ValueError("The infographic shows upgrades and cancellations, so it can't be limited to one plan")
        if set(filters) - set(FIXED):
            raise ValueError(f"The infographic can only be limited by {', '.join(FIXED)}")
        figures = kpis(month, filters, PROFILE.dashboard["infographic"])
        if not figures["active"]["size"]:
            raise ValueError(f"Nobody matches {self._who(filters)} in {period_name(month)}")
        steps, use, why = upgrade_funnel(month, filters), feature_use(month, filters), cancel_reasons(month, filters)
        trend = measure(select(filters), "active", ["period"])["value"]
        trend = trend[trend.index <= month].tail(12)
        title = f"{period_name(month)} at a glance"
        drawing = visuals.poster(
            title, self._who(filters), [(_capital(METRICS[k].short or f["label"]), f["shown"], _capital(f["change_shown"]), f["verdict"].replace("no change", "muted")) for k, f in figures.items()],
            [float(v) for v in trend], (short_name(trend.index[0]), short_name(trend.index[-1])), f"{_capital(ACTIVE)}, {figures['active']['change_shown']}",
            steps, f"Out of 100 {PROFILE.funnel['of']}", [(r.feature, float(r.share), f"{r.share:.0%}") for r in use.itertuples()],
            [(r.reason, float(r.count), str(r.count)) for r in why[why["count"] > 0].itertuples(index=False)],
            f"Simulated data for a made-up {PROFILE.product['kind']}" if PROFILE.product["simulated"] else "",
        )
        self._record("Infographic", None, None, filters, month, drawing)
        return {"summary": f"Infographic made: {title}, {self._who(filters)}", **self._scope(filters, month),
                "figures": {f["label"]: {"now": f["shown"], "change": f["change_shown"], "better_or_worse": f["verdict"]} for f in figures.values()},
                "funnel": {s["step"]: s["count"] for s in steps}, "features": {r.feature: f"{r.share:.0%}" for r in use.itertuples()},
                "cancellation_reasons": dict(zip(why["reason"], map(int, why["count"]))),
                "notes": self._small([(ACTIVE, figures["active"]["size"])], "people")}

    # ---- Descriptions for the model ----

    def tool_specs(self) -> dict[str, tuple[str, dict[str, Any]]]:
        filters = {"type": "object", "description": 'Optional, e.g. {"device": ["Android"], "country": ["India"]}. Keys are dimensions.',
                   "additionalProperties": {"type": "array", "items": {"type": "string"}}}
        month = {"type": "string", "description": f"YYYY-MM. Default {self.default_month}, the month on screen."}
        metric = {"type": "string", "enum": list(METRICS)}
        dim = {"type": "string", "enum": list(DIMENSIONS)}
        chart = {k: {"type": "string", "enum": list(v), "description": f"Default {v[0]}."} for k, v in CHART_TYPES.items()}

        def obj(props: dict[str, Any], *required: str) -> dict[str, Any]:
            return {"type": "object", "properties": props, "required": list(required)}

        scope = {"month": month, "filters": filters}
        return {
            "overview": ("All headline figures for a month against the month before. Use for summaries and 'how are we doing'.", obj(scope)),
            "trend": ("One metric over all months, or by week for the last six months, optionally split by a dimension.",
                      obj({"metric": metric, "grain": {"type": "string", "enum": ["month", "week"]}, "split_by": dim, "chart": chart["trend"], "filters": filters}, "metric")),
            "compare": ("One metric for each value of a dimension in a month, with the month before. Use for rankings, best or worst, shares and pie charts.",
                        obj({"metric": metric, "dimension": dim, "n": {"type": "integer"}, "lowest_first": {"type": "boolean"}, "chart": chart["compare"], **scope}, "metric", "dimension")),
            "breakdown": ("One metric split by two dimensions at once.", obj({"metric": metric, "row_dimension": dim, "column_dimension": dim, "chart": chart["breakdown"], **scope}, "metric", "row_dimension", "column_dimension")),
            "explain_change": ("Why a metric rose or fell from the month before: finds which segments the change came from, then looks inside the main one. Use for every 'why did X change' question.",
                               obj({"metric": metric, **scope}, "metric")),
            "funnel": (f"{PROFILE.funnel['title']}: {', '.join(s['label'].lower() for s in PROFILE.funnel['steps'])}. With the month before.", obj(scope)),
            "retention": (f"Share of each month's sign-ups {PROFILE.product['still']} after 1 to 12 weeks, and 30-day retention by month.", obj({"filters": {**filters, "description": filters["description"] + f" Only {', '.join(FIXED)}."}})),
            "features": (f"Share of {PEOPLE} using each feature, for {FREE} and {PAID}, with the change from the month before.", obj(scope)),
            "reasons": (f"The reasons people gave for cancelling {PAID}.", obj(scope)),
            "priorities": (f"Where to focus: what each lagging segment would gain by reaching the overall rate. Without a dimension it checks {', '.join(FIXED)}.",
                           obj({"metric": {"type": "string", "enum": [k for k, m in METRICS.items() if m.gain]}, "dimension": dim, **scope}, "metric")),
            "profile": ("All headline figures for one segment, such as Android or Germany, against everyone. To compare two named segments, call it once for each.", obj({"dimension": dim, "value": {"type": "string"}, **scope}, "dimension", "value")),
            "infographic": ("A one-page visual summary of a month to save as an image. Use when asked for an infographic, one-pager or visual summary.", obj(scope)),
        }

    def openai_tools(self) -> list[dict[str, Any]]:
        return [{"type": "function", "function": {"name": name, "description": text, "parameters": schema}} for name, (text, schema) in self.tool_specs().items()]


__all__ = ["Artifact", "FlintTools", "ToolStep", "step_label"]
