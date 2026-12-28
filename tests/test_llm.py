import json

import pytest

from conftest import CUT_OFF, call, say
from flint.agent import GEMINI_MODELS, FlintUnavailable, View, _unsupported, ask_flint, resolve_llm_config
from flint.metrics import latest_month, value_of
from flint.tools import FlintTools

NOV = View(month="2026-11")
RATE = f"{value_of('conversion', '2026-11')[0]:.1%}"


def test_tool_loop_runs_analyses_and_streams_the_reply(llm):
    android = {"filters": {"device": ["Android"]}}
    llm.replies += [
        call(("funnel", {}), ("funnel", android)),
        say("**Done**\n- One\nNEXT: Why? | What about India? | And web?"),
    ]
    seen = []
    answer = ask_flint("Where do people stop?", llm.config, history=[("hi", "hello")], on_text=seen.append)

    assert answer.text == "**Done**\n- One"
    assert answer.suggestions == ["Why?", "What about India?", "And web?"]
    assert [s.args for s in answer.trace] == [{}, android]
    assert len(answer.artifacts) == 2
    assert seen == ["**Done**", "**Done**\n- One"]
    assert llm.requests[0]["messages"][1]["content"] == "hi"
    assistant, first, second = llm.requests[1]["messages"][-3:]
    assert [c["extra_content"]["google"]["thought_signature"] for c in assistant["tool_calls"]] == ["sig0", "sig1"]
    assert (first["tool_call_id"], second["tool_call_id"]) == ("c0", "c1")
    assert json.loads(second["content"])["covers"] == "Android"


def test_tool_arguments_can_arrive_in_pieces(llm):
    pieces = [
        {"tool_calls": [{"index": 0, "id": "a", "type": "function", "function": {"name": "trend", "arguments": '{"metric": "active", "gra'}}]},
        {"tool_calls": [{"index": 0, "function": {"arguments": 'in": "month"}'}}]},
    ]
    llm.replies += [pieces, say("ok")]
    assert ask_flint("trend", llm.config).trace[0].args == {"metric": "active", "grain": "month"}


def test_invented_figures_are_rejected(llm):
    llm.replies += [say("**41,000 upgraded**"), call(("compare", {"metric": "active", "dimension": "country", "chart": "pie"})), say("**Here it is**")]
    answer = ask_flint("Show active listeners by country as a pie chart", llm.config)
    assert answer.text == "**Here it is**"
    assert [r["tool_choice"] for r in llm.requests] == ["auto", "required", "auto"]
    assert answer.artifacts[0].chart.data[0].type == "pie"


def test_invented_figures_are_caught_after_a_tool_call_too(llm):
    llm.replies += [call(("funnel", {})), say(f"**{RATE} upgraded** out of 80,724"), say(f"**{RATE} upgraded**")]
    seen = []
    answer = ask_flint("How many upgraded?", llm.config, view=NOV, on_text=seen.append)
    assert answer.text == f"**{RATE} upgraded**" and answer.model == "first"
    assert "80,724 did not come from a tool" in llm.requests[-1]["messages"][-1]["content"]
    assert "" in seen


def test_an_invented_figure_is_never_shown(llm):
    llm.replies += [call(("funnel", {})), say(f"**{RATE} upgraded**\n- That is 80,724 people\n- More"), say(f"**{RATE} upgraded**")]
    seen = []
    ask_flint("How many upgraded?", llm.config, view=NOV, on_text=seen.append)
    assert seen == [f"**{RATE} upgraded**", "", f"**{RATE} upgraded**"]


def test_repeated_invention_moves_to_the_next_model(llm):
    bad = say("80,724 upgraded")
    llm.replies += [call(("funnel", {})), bad, bad, call(("funnel", {})), say(f"{RATE} upgraded")]
    assert ask_flint("How many upgraded?", llm.config, view=NOV).model == "second"


@pytest.mark.parametrize(("reply", "wrong"), [
    ("4.1% now, 5.0% before, down 0.9 points", []), ("120 of 480, or 25%", []), ("120 plus 480 is 600", []), ("About 5%", []),
    ("4.8% now", [4.8]), ("7,512 people", [7512]), ("33% of them", [33]),
])
def test_figure_check(reply, wrong):
    assert _unsupported(reply, ["rates 4.1% and 5.0%", "120 of 480"], allow_sums=True) == wrong


def test_figures_from_earlier_can_be_reused_without_a_tool(llm):
    llm.replies.append(say("7,512 upgraded"))
    assert ask_flint("Shorten that", llm.config, history=[("How many?", "7,512 people upgraded.")]).text == "7,512 upgraded"
    assert len(llm.requests) == 1


def test_model_is_told_the_dates_segments_and_view(llm):
    llm.replies.append(say("Hello"))
    answer = ask_flint("hi", llm.config, view=View("2026-10", {"device": ["Android"]}))
    system = llm.requests[0]["messages"][0]["content"]
    assert latest_month() in system and "United Kingdom" in system and "{context}" not in system and "{view}" not in system
    assert "Month: October 2026 (2026-10). Filters: device: Android" in system
    assert answer.text == "Hello" and not answer.trace and not answer.suggestions


def test_tools_use_the_month_on_screen(llm):
    llm.replies += [call(("overview", {})), say("ok")]
    ask_flint("How are we doing?", llm.config, view=View("2026-08"))
    assert json.loads(llm.requests[1]["messages"][-1]["content"])["month"] == "August 2026"


@pytest.mark.parametrize("args", [{"dimension": "nope"}, "not json", "[]"])
def test_bad_arguments_go_back_to_the_model(llm, args):
    llm.replies += [call(("compare", args)), say("Recovered")]
    assert ask_flint("compare", llm.config).text == "Recovered"
    assert "error" in json.loads(llm.requests[1]["messages"][-1]["content"])


def test_endless_tool_calls_are_cut_off(llm):
    llm.replies += [call(("overview", {}))] * 4 + [say("Enough")]
    assert ask_flint("overview", llm.config).text == "Enough"
    assert llm.requests[-1]["tool_choice"] == "none"


@pytest.mark.parametrize("failure", [503, 404, 429, [], [*say("**Half an ans"), CUT_OFF]])
def test_next_model_takes_over(llm, failure):
    llm.replies += [call(("overview", {})), failure, call(("overview", {})), say("Hi")]
    retries = []
    answer = ask_flint("hi", llm.config, on_retry=lambda: retries.append(1))
    assert (answer.text, answer.model, len(answer.trace), retries) == ("Hi", "second", 1, [1])


@pytest.mark.parametrize(("failures", "message"), [
    ([503, 503, 503], "isn't responding"), ([429, 503, 503], "usage limit"), ([401], "rejected the API key"),
])
def test_failure_is_explained(llm, failures, message):
    llm.replies += failures
    with pytest.raises(FlintUnavailable, match=message):
        ask_flint("hi", llm.config)


def test_first_model_gets_a_second_chance(llm):
    llm.replies += [503, 503, say("Hi")]
    assert ask_flint("hi", llm.config).model == "first"


def test_provider_choice(monkeypatch):
    for name in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "FLINT_API_KEY", "FLINT_MODEL", "FLINT_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    assert resolve_llm_config({}) is None
    config = resolve_llm_config({"GROQ_API_KEY": "g", "GEMINI_API_KEY": "secret"})
    assert (config.provider, config.models) == ("Gemini", GEMINI_MODELS)
    assert "secret" not in repr(config)
    assert resolve_llm_config({"GEMINI_API_KEY": "x", "FLINT_MODEL": "m"}).models == ("m",)


@pytest.mark.parametrize(("said", "tools"), [
    (["Ask me questions so that you can tailor the insights for me"], "none"),
    (["Interview me", "I look after growth"], "none"),
    (["Interview me", "Growth, go ahead"], "required"),
    (["Interview me", "Why did upgrades fall?"], "auto"),
    (["Interview me", "Show upgrades by country as a table"], "auto"),
    (["Interview me", "Growth", "Can you compare Android and iPhone"], "auto"),
    (["Interview me", "Growth", "Upgrades"], "required"),
    (["Interview me", "Growth", "Upgrades", "Thanks"], "auto"),
    (["What questions should I ask my team?"], "auto"),
    (["Why did upgrades fall?"], "auto"),
])
def test_an_interview_asks_two_questions_before_reporting(llm, said, tools):
    llm.replies.append(say("What is your role?"))
    ask_flint(said[-1], llm.config, history=[(q, "And?") for q in said[:-1]])
    assert llm.requests[0]["tool_choice"] == tools
