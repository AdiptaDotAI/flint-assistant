"""Figures must agree with the raw database and with each other."""

import json
import sqlite3

import pandas as pd
import pytest

from flint.metrics import (
    DB_PATH, DIMENSIONS, METRICS, PRICE, by_segment, contributions, dimension_values, latest_month, measure, months, periods, previous_month,
    retention_curves, upgrade_funnel, value_of,
)
from flint.metrics import feature_use
from flint.tools import FlintTools

NOV = "2026-11"
SPLITTABLE = ["device", "country", "age", "channel"]


def sql(query, *args):
    db = sqlite3.connect(DB_PATH)
    try:
        return db.execute(query, args).fetchall()
    finally:
        db.close()


def one(query, *args):
    return sql(query, *args)[0][0]


@pytest.mark.parametrize("month", ["2025-12", "2026-06", NOV])
def test_counts_match_the_database(month):
    low, high = int(month.replace("-", "")) * 100, int(month.replace("-", "")) * 100 + 31
    expected = {
        "active": one("SELECT COUNT(DISTINCT user_id) FROM activity WHERE date BETWEEN ? AND ?", low, high),
        "signups": one("SELECT COUNT(*) FROM users WHERE signup_date BETWEEN ? AND ?", low, high),
        "upgrades": one("SELECT COUNT(*) FROM plan_changes WHERE change = 'Upgraded' AND date BETWEEN ? AND ?", low, high),
        "cancellations": one("SELECT COUNT(*) FROM plan_changes WHERE change = 'Cancelled' AND date BETWEEN ? AND ?", low, high),
        "paying": one("SELECT SUM(CASE change WHEN 'Upgraded' THEN 1 ELSE -1 END) FROM plan_changes WHERE date <= ?", high),
    }
    assert {m: value_of(m, month)[0] for m in expected} == expected
    assert value_of("revenue", month)[0] == pytest.approx(expected["paying"] * PRICE)
    minutes = one("SELECT SUM(minutes) FROM activity WHERE date BETWEEN ? AND ?", low, high)
    assert value_of("hours", month)[0] == pytest.approx(minutes / 60 / expected["active"])


def test_rates_match_the_database():
    starts, finished = sql("""SELECT SUM(s), SUM(s AND u) FROM (SELECT user_id, MAX(started_payment) s,
        user_id IN (SELECT user_id FROM plan_changes WHERE change = 'Upgraded' AND date / 100 = 202611) u FROM activity WHERE date / 100 = 202611 GROUP BY user_id)""")[0]
    assert value_of("completion", NOV) == (pytest.approx(finished / starts), starts)
    # Day 30 in November means signing up between 2 and 31 October.
    kept, due = sql("""SELECT SUM(EXISTS (SELECT 1 FROM activity a WHERE a.user_id = u.user_id AND julianday(substr(date,1,4)||'-'||substr(date,5,2)||'-'||substr(date,7))
        - julianday(substr(signup_date,1,4)||'-'||substr(signup_date,5,2)||'-'||substr(signup_date,7)) BETWEEN 24 AND 30)), COUNT(*)
        FROM users u WHERE signup_date BETWEEN 20261002 AND 20261031""")[0]
    assert value_of("retention", NOV) == (pytest.approx(kept / due), due)


@pytest.mark.parametrize("dim", SPLITTABLE)
def test_segments_add_up_to_the_whole(dim):
    for metric in ("active", "signups", "upgrades", "paying"):
        assert by_segment(metric, dim, NOV)["value"].sum() == value_of(metric, NOV)[0]


@pytest.mark.parametrize("metric", ["conversion", "retention", "cancellation", "active", "signups"])
@pytest.mark.parametrize("dim", SPLITTABLE)
def test_parts_of_a_change_add_up(metric, dim):
    for month in months()[2:]:
        total = value_of(metric, month)[0] - value_of(metric, previous_month(month))[0]
        assert contributions(metric, dim, month)["part"].sum() == pytest.approx(total)


def test_funnel_narrows_and_matches_the_rate():
    for month in months():
        steps = upgrade_funnel(month)
        counts = [s["count"] for s in steps]
        assert counts == sorted(counts, reverse=True)
        assert counts[-1] / counts[0] == pytest.approx(value_of("conversion", month)[0])


def test_months_and_weeks_agree():
    for metric in ("signups", "upgrades", "cancellations"):
        assert measure(periods("week"), metric)["value"].sum() == measure(periods("month"), metric)["value"].sum()


def test_retention_curves_leave_out_unfinished_weeks():
    curves = retention_curves(cohorts=99)
    newest = curves.iloc[-1].drop("size").dropna()
    assert len(newest) <= 5 and curves.iloc[0].drop("size").notna().sum() > 40
    assert (curves[0] > 0.9).all()


# ---- The analyses ----


def run(tool, **args):
    tools = FlintTools(month=args.pop("on_screen", None))
    result = tools.call_tool(tool, args)
    assert "error" not in result, result
    return result, tools.artifacts


def test_the_android_payment_problem_is_found():
    result, art = run("explain_change", metric="conversion", month=NOV)
    assert result["stands_out"][0]["segment"] == "Android"
    # The same finding when the page is already filtered to Android.
    key = "payment_completion_by_app_version_for_Android"
    assert run("explain_change", metric="conversion", month=NOV, filters={"device": ["Android"]})[0][key] == result[key]
    by_version = {k: float(v.split("%")[0]) for k, v in result[key].items() if k != "covers"}
    assert by_version["version 6.2"] < 40 < by_version["version 6.1"]
    assert [bool(a.visual) for a in art] == [True, False, False]  # Before and after, then where it came from, then the versions.


@pytest.mark.parametrize(("metric", "month", "segment"), [("cancellation", "2026-10", "Germany"), ("signups", "2026-02", "Friend invite"), ("signups", "2026-05", "Social media")])
def test_other_planted_events_are_found(metric, month, segment):
    assert run("explain_change", metric=metric, month=month)[0]["stands_out"][0]["segment"] == segment


ARGS = {
    "trend": {"metric": "conversion"}, "compare": {"metric": "conversion", "dimension": "device"}, "explain_change": {"metric": "conversion"},
    "breakdown": {"metric": "conversion", "row_dimension": "device", "column_dimension": "country"}, "profile": {"dimension": "country", "value": "Germany"},
}


@pytest.mark.parametrize("name", list(FlintTools().tool_specs()))
def test_every_analysis_gives_figures_and_a_chart(name):
    result, art = run(name, **ARGS.get(name, {}))
    json.dumps(result)
    assert result["summary"] and (art[0].chart or art[0].visual)


@pytest.mark.parametrize("metric", list(METRICS))
def test_every_metric_can_be_tracked_and_compared(metric):
    run("trend", metric=metric)
    run("trend", metric=metric, grain="week", split_by="device")
    run("compare", metric=metric, dimension="country")


@pytest.mark.parametrize("dim", list(DIMENSIONS))
def test_every_segment_can_be_analysed(dim):
    for value in dimension_values(dim):
        for tool in ("overview", "features", *(["funnel", "infographic", "reasons"] if dim in SPLITTABLE else [])):
            result = FlintTools(month=NOV).call_tool(tool, {"filters": {dim: [value]}})
            assert result.get("covers") == value or "Nobody" in result["error"], result


def test_misleading_splits_are_refused():
    for args in ({"metric": "conversion", "dimension": "plan"}, {"metric": "conversion", "dimension": "app_version"}, {"metric": "retention", "dimension": "app_version"}):
        assert "error" in FlintTools().call_tool("compare", args)
    assert "error" in FlintTools().call_tool("compare", {"metric": "active", "dimension": "device", "filters": {"country": ["France"]}})
    assert "error" in FlintTools().call_tool("overview", {"month": "2031-01"})


def test_filters_forgive_small_differences():
    assert run("overview", filters={"age": "18-24", "device": ["android"]})[0]["covers"] == "18–24, Android"


def test_changes_say_which_way_is_good():
    rows = run("overview", month="2026-10")[0]["figures"]
    assert rows["cancellation rate"]["change"].startswith("up") and rows["cancellation rate"]["better_or_worse"] == "worse"


def test_small_groups_are_flagged():
    result, _ = run("compare", metric="cancellation", dimension="country", month=NOV, filters={"device": ["Web"]})
    assert "Small groups" in result["notes"][0]


def test_pies_are_only_drawn_for_parts_of_a_whole():
    assert run("compare", metric="active", dimension="country", chart="pie")[1][0].chart.data[0].type == "pie"
    assert run("compare", metric="conversion", dimension="country", chart="pie")[1][0].chart.data[0].type == "bar"


def test_weekly_trend_leaves_out_partial_weeks():
    rows = run("trend", metric="active", grain="week")[0]["rows"]
    values = [int(r["value"].replace(",", "")) for r in rows]
    assert min(values) > max(values) / 2


def test_latest_month_is_complete():
    month = latest_month()
    assert one("SELECT COUNT(DISTINCT date) FROM activity WHERE date / 100 = ?", int(month.replace("-", ""))) == pd.Period(month).days_in_month


def test_chance_movements_are_not_presented_as_findings():
    small = run("explain_change", metric="completion", month="2026-08", filters={"device": ["Web"]})[0]
    assert "normal" in small["size_of_change"] and not {"key_finding", "stands_out"} & set(small)
    assert "people who started payment" in small["based_on"]
    for metric, month in (("conversion", NOV), ("cancellation", "2026-10")):
        assert "size_of_change" not in run("explain_change", metric=metric, month=month)[0]


def test_a_feature_is_left_out_until_it_launches():
    launched = {m: "Daily mixes" in set(feature_use(m)["feature"]) for m in ("2026-08", "2026-09")}
    assert launched == {"2026-08": False, "2026-09": True}
