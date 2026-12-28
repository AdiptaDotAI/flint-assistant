"""Charts for the dashboard and the chat. Sized to stay readable in a narrow column."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from flint.metrics import METRICS, PRODUCT_NAME, dimension_values, short_name, show
from flint.theme import CARD, FONT, INK, LINE, MAIN, MIST, MUTED, SCALE, SERIES, STEPS

CHART_TYPES = {"compare": ("bar", "pie"), "trend": ("line", "bar"), "breakdown": ("heatmap", "grouped", "stacked")}
LEGEND = dict(orientation="h", x=0, y=1.02, yanchor="bottom", bgcolor="rgba(0,0,0,0)", font=dict(size=12, color=INK))


def _style(fig: go.Figure, height: int = 260, **margin: int) -> go.Figure:
    fig.update_layout(
        paper_bgcolor=CARD, plot_bgcolor=CARD, font=dict(family=FONT, color=INK, size=13), height=height, bargap=0.35, barcornerradius=4,
        margin=dict(l=8, r=16, t=12, b=8) | margin, hoverlabel=dict(bgcolor="#142A52", bordercolor=LINE, font=dict(family=FONT, color=INK)), legend=LEGEND,
    )
    for update in (fig.update_xaxes, fig.update_yaxes):
        update(gridcolor=LINE, zeroline=False, automargin=True, fixedrange=True, ticklabelstandoff=5, tickfont=dict(color=MUTED, size=12), title_font=dict(color=MUTED, size=12))
    return fig


def _axis(metric: str) -> dict[str, Any]:
    unit = METRICS[metric].unit
    return dict(tickformat=".0%" if unit == "percent" else "$,.0f" if unit == "money" else ",", rangemode="tozero")


def _colors(dim: str, names: list[str]) -> dict[str, str]:
    """A segment keeps its colour whatever else is shown."""
    known = dimension_values(dim)[-len(SERIES):]
    return {n: SERIES[known.index(n)] if n in known else MUTED for n in names}


def line(metric: str, s: pd.Series, *, bars: bool = False, height: int = 240) -> go.Figure:
    x, text = [short_name(k) for k in s.index], [show(metric, v) for v in s]
    fig = go.Figure()
    if bars:
        fig.add_bar(x=x, y=s, marker_color=MAIN, customdata=text, hovertemplate="%{x}: %{customdata}<extra></extra>")
    else:
        fig.add_scatter(x=x, y=s, mode="lines", line=dict(color=MAIN, width=2), customdata=text, hovertemplate="%{x}: %{customdata}<extra></extra>")
    seen = s.dropna()
    if len(seen):
        last = len(s) - 1 - s.isna()[::-1].to_numpy().argmin()
        ends = [last - 1, last] if last and pd.notna(s.iloc[last - 1]) else [last]
        # Label the last two points, which are the ones people compare.
        fig.add_scatter(x=[x[i] for i in ends], y=[s.iloc[i] for i in ends], mode="text" if bars else "markers+text", text=[text[i] for i in ends], cliponaxis=False,
                        textposition=["top left", "top center"][-len(ends):] if not bars else "top center", textfont=dict(size=12, color=INK),
                        marker=dict(color=MAIN, size=9, line=dict(color=CARD, width=2)), hoverinfo="skip")
    _style(fig, height, t=22, r=30)
    fig.update_layout(showlegend=False, hovermode="closest" if bars else "x")
    fig.update_yaxes(**_axis(metric), nticks=5)
    fig.update_xaxes(type="category", showgrid=False, nticks=7, tickangle=0)
    return fig


def lines(metric: str, frame: pd.DataFrame, dim: str) -> go.Figure:
    colors, fig = _colors(dim, list(frame.columns)), go.Figure()
    for i, name in enumerate(frame.columns):
        fig.add_scatter(x=[short_name(k) for k in frame.index], y=frame[name], name=str(name), mode="lines",
                        line=dict(color=colors[name], width=2, dash=["solid", "dot", "dash", "longdash", "dashdot"][i % 5]),
                        customdata=[show(metric, v) for v in frame[name]], hovertemplate="%{customdata}")
    _style(fig, 300, t=48)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(**_axis(metric), nticks=6)
    fig.update_xaxes(type="category", showgrid=False, nticks=7, tickangle=0)
    return fig


def bars(metric: str, names: list[str], values: list[float]) -> go.Figure:
    fig = go.Figure(go.Bar(
        y=names[::-1], x=values[::-1], orientation="h", marker_color=MAIN, text=[show(metric, v) for v in values][::-1], textposition="outside",
        cliponaxis=False, textfont=dict(color=INK, size=12), hovertemplate="%{y}: %{text}<extra></extra>",
    ))
    _style(fig, 34 * len(names) + 40, r=56)
    fig.update_xaxes(**_axis(metric), visible=False)
    fig.update_yaxes(tickfont=dict(color=INK, size=12), type="category", ticksuffix="  ", showgrid=False)
    return fig


def pie(metric: str, names: list[str], values: list[float]) -> go.Figure:
    if len(names) > 6:
        names, values = [*names[:5], "Other"], [*values[:5], sum(values[5:])]
    fig = go.Figure(go.Pie(
        labels=names, values=values, hole=0.55, sort=False, marker=dict(colors=SERIES, line=dict(color=CARD, width=2)), texttemplate="%{label}<br>%{percent:.0%}",
        textposition="outside", hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
    ))
    _style(fig, 300, t=30, b=30, l=30, r=30)
    fig.update_layout(showlegend=False)
    return fig


def before_after(metric: str, names: list[str], old: list[float], new: list[float], old_name: str, new_name: str) -> go.Figure:
    fig = go.Figure()
    # Horizontal bars draw upwards, so the newer month goes first to end up below the older one.
    for label, values, color in ((new_name, new, MAIN), (old_name, old, MIST)):
        fig.add_bar(y=names[::-1], x=values[::-1], orientation="h", name=label, marker_color=color, text=[show(metric, v) for v in values][::-1],
                    textposition="outside", cliponaxis=False, textfont=dict(size=12, color=INK), hovertemplate="%{y}: %{text}<extra>" + label + "</extra>")
    _style(fig, 50 * len(names) + 60, t=34, r=56)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, legend=LEGEND | dict(traceorder="reversed"))
    fig.update_xaxes(**_axis(metric), visible=False)
    fig.update_yaxes(tickfont=dict(color=INK, size=12), type="category", ticksuffix="  ", showgrid=False)
    return fig


def funnel(steps: list[dict[str, Any]], *, height: int = 250) -> go.Figure:
    """Counts as bars, with the share that carried on from the step before."""
    names = [s["step"] for s in steps]
    text = [f"{s['count']:,}" + (f"  ·  {s['share_of_previous_step']:.0%} continued" if i else "") for i, s in enumerate(steps)]
    fig = go.Figure(go.Bar(
        y=names[::-1], x=[s["count"] for s in steps][::-1], orientation="h", marker_color=STEPS[: len(steps)][::-1], hovertemplate="%{y}: %{x:,}<extra></extra>",
    ))
    top = max(steps[0]["count"], 1)
    for i, (s, label) in enumerate(zip(steps, text)):
        inside = i == 0
        fig.add_annotation(x=s["count"], y=s["step"], text=label, showarrow=False, xanchor="right" if inside else "left", xshift=-8 if inside else 6,
                           font=dict(size=12, color=CARD if inside else INK))
    _style(fig, height)
    fig.update_xaxes(visible=False, range=[0, top * 1.02])
    fig.update_yaxes(tickfont=dict(color=INK, size=12), ticksuffix="  ", showgrid=False)
    return fig


def grid(metric: str, frame: pd.DataFrame, chart: str, column_dim: str) -> go.Figure:
    fig = go.Figure()
    if chart == "heatmap":
        fig.add_heatmap(
            z=frame.astype(float).values, x=[str(c) for c in frame.columns], y=[str(i) for i in frame.index], colorscale=SCALE, showscale=False,
            xgap=2, ygap=2, text=[[show(metric, v) for v in row] for row in frame.values], texttemplate="%{text}", hovertemplate="%{y}, %{x}: %{text}<extra></extra>",
        )
        _style(fig, 38 * len(frame) + 60, t=8)
        fig.update_yaxes(autorange="reversed", type="category", tickfont=dict(color=INK), ticksuffix="  ")
        fig.update_xaxes(type="category", tickfont=dict(color=INK))
        return fig
    colors = _colors(column_dim, list(frame.columns))
    for name in frame.columns:
        fig.add_bar(name=str(name), x=[str(i) for i in frame.index], y=frame[name], marker=dict(color=colors[name], line=dict(color=CARD, width=1)),
                    customdata=[show(metric, v) for v in frame[name]], hovertemplate="%{x}: %{customdata}")
    _style(fig, 320, t=48)
    fig.update_layout(barmode="stack" if chart == "stacked" else "group")
    fig.update_yaxes(**_axis(metric), nticks=6)
    fig.update_xaxes(type="category", showgrid=False)
    return fig


def retention(curves: pd.DataFrame, *, height: int = 250) -> go.Figure:
    """The newest group in colour and the older ones in grey, so a change stands out."""
    weeks = [c for c in curves.columns if c != "size" and 0 < c <= 12]
    fig = go.Figure()
    shown = [m for m in curves.index if curves.loc[m, weeks].notna().sum() >= 2]
    for month in shown:
        row, newest = curves.loc[month, weeks].dropna(), month == shown[-1]
        fig.add_scatter(x=list(row.index), y=row, mode="lines", name=short_name(month) if newest else "Earlier months", legendgroup="new" if newest else "old",
                        showlegend=newest or month == shown[0], line=dict(color=MAIN if newest else MIST, width=2.5 if newest else 1.5),
                        hovertemplate=f"{short_name(month)}, week %{{x}}: %{{y:.0%}}<extra></extra>")
    _style(fig, height, t=34)
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", nticks=5)
    fig.update_xaxes(title_text="Weeks after signing up", dtick=2, showgrid=False)
    return fig


def features(use: pd.DataFrame, *, by_plan: bool = False, height: int | None = None) -> go.Figure:
    if not by_plan:
        fig = bars("uses_search", list(use["feature"]), list(use["share"]))
        return fig.update_layout(height=height) if height else fig
    names, fig = list(use["feature"])[::-1], go.Figure()
    for key, label, color in (("premium", "Premium", SERIES[1]), ("free", "Free", SERIES[0])):
        values = [None if pd.isna(v) else v for v in use[key]][::-1]
        fig.add_bar(y=names, x=values, orientation="h", name=label, marker_color=color, text=["" if v is None else f"{v:.0%}" for v in values],
                    textposition="outside", cliponaxis=False, textfont=dict(size=12, color=INK), hovertemplate="%{y}: %{text}<extra>" + label + "</extra>")
    _style(fig, 44 * len(names) + 60, t=34, r=44)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, legend=LEGEND | dict(traceorder="reversed"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(tickfont=dict(color=INK, size=12), ticksuffix="  ", showgrid=False)
    return fig


def infographic(title: str, tiles: list[tuple[str, str, str]], trend: pd.Series, steps: list[dict[str, Any]], use: pd.DataFrame, reasons: pd.DataFrame) -> go.Figure:
    """One page to save as an image: figures, growth, funnel, features and why people leave."""
    has_reasons = bool(len(reasons))
    heads = ["Active listeners", "From free to paid", "Features used (share of listeners)"] + (["Why people cancelled"] if has_reasons else [])
    fig = make_subplots(rows=len(heads), cols=1, row_heights=[0.25, 0.22, 0.32, 0.21][: len(heads)], vertical_spacing=0.075, subplot_titles=heads)
    fig.add_bar(x=[short_name(k) for k in trend.index], y=trend, marker_color=MAIN, text=[f"{v / 1000:.1f}k" if v >= 1000 else f"{v:.0f}" for v in trend],
                textposition="outside", textangle=0, textfont=dict(size=9), constraintext="none", cliponaxis=False, row=1, col=1)
    fig.add_bar(y=[s["step"] for s in steps][::-1], x=[s["count"] for s in steps][::-1], orientation="h", marker_color=STEPS[::-1], text=[f"{s['count']:,}" for s in steps][::-1],
                textposition="outside", cliponaxis=False, row=2, col=1)
    fig.add_bar(y=list(use["feature"])[::-1], x=list(use["share"])[::-1], orientation="h", marker_color=MAIN, text=[f"{v:.0%}" for v in use["share"]][::-1],
                textposition="outside", cliponaxis=False, row=3, col=1)
    if has_reasons:
        fig.add_bar(y=list(reasons["reason"])[::-1], x=list(reasons["count"])[::-1], orientation="h", marker_color=SERIES[1], text=list(reasons["count"])[::-1],
                    textposition="outside", cliponaxis=False, row=4, col=1)
    _style(fig, 1080, t=250, b=44, l=16, r=36)
    fig.update_layout(showlegend=False, title=dict(text=f"<b>{title}</b>", x=0.02, y=0.985, yanchor="top", font=dict(size=19)))
    fig.update_xaxes(visible=False)
    fig.update_xaxes(visible=True, showgrid=False, type="category", tickvals=list(range(0, len(trend), 3)), ticktext=[short_name(k) for k in trend.index[::3]], tickangle=0, row=1, col=1)
    fig.update_yaxes(tickfont=dict(color=INK, size=12), ticksuffix="  ")
    fig.update_yaxes(visible=False, row=1, col=1)
    # Room for the labels beside the horizontal bars, while the chart above uses the full width.
    fig.update_yaxes(automargin=False, showgrid=False)
    for row in range(2, len(heads) + 1):
        fig.update_xaxes(domain=[0.52, 0.94], row=row, col=1)
    fig.update_annotations(font=dict(size=13, color=INK), xanchor="left", x=0)
    for i, (label, value, note) in enumerate(tiles[:6]):
        for text, size, color, shift in ((label, 11, MUTED, 0), (f"<b>{value}</b>", 21, INK, -14), (note, 10, MUTED, -42)):
            fig.add_annotation(text=text, font=dict(size=size, color=color), xref="paper", yref="paper", x=(i % 3) / 3, y=1.25 - 0.115 * (i // 3), yshift=shift,
                               xanchor="left", yanchor="top", showarrow=False)
    fig.add_annotation(text=f"{PRODUCT_NAME}. Simulated data for a made-up music app.", xref="paper", yref="paper", x=0, y=-0.05, xanchor="left", showarrow=False, font=dict(size=10, color=MUTED))
    return fig
