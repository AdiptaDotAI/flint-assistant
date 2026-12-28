"""The page: first screen, dashboard, filters and chat."""

import pytest
from streamlit.testing.v1 import AppTest

from conftest import call, say
from flint.metrics import kpis, latest_month, months


@pytest.fixture
def app(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: llm.config)
    return AppTest.from_file("../app.py", default_timeout=60).run()


def press(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def page(app):
    return " ".join(m.value for m in app.markdown)


@pytest.mark.parametrize("tab", ["Ask Flint", "Dashboard"])
def test_both_pages_show_the_calculated_figures(app, tab):
    press(app, tab)
    for figure in kpis(latest_month(), None, ["active", "signups", "conversion", "retention", "cancellation"]).values():
        assert f"<strong>{figure['shown']}</strong>" in page(app)


def test_first_screen_names_the_product_and_its_analyst(app):
    for text in ("What do you want to know", "Listener Insights", "Flint, your AI analyst", "made-up music app", "simulated"):
        assert text in page(app)


def test_changing_filters_mid_chat_changes_the_next_answer(app, llm):
    """The model keeps asking for Android in November after the user has moved to Web in August."""
    stale = call(("explain_change", {"metric": "completion", "month": "2026-11", "filters": {"device": ["Android"]}}))
    app.selectbox(key="filter_device").select("Android").run()
    llm.replies += [stale, say("Fell"), stale, say("Changed"), stale, say("Again")]
    app.chat_input[0].set_value("Why did payment completion fall in November on Android?").run()
    assert "ask_again" not in [b.key for b in app.button]

    app.selectbox(key="filter_device").select("Web").run()
    app.selectbox(key="filter_month").select("2026-08").run()
    assert "August 2026 · Web" in page(app)
    app.chat_input[0].set_value("Why did it change?").run()
    assert not app.exception
    assert app.session_state.messages[-1]["artifacts"][0].title == "Payment completion rate, months up to August 2026 · Web"

    app.selectbox(key="filter_device").select("iPhone").run()
    app.button(key="ask_again").click().run()
    assert app.session_state.messages[-2]["content"] == "Why did it change?"
    assert "August 2026 · iPhone" in app.session_state.messages[-1]["artifacts"][0].title


def test_asking_again_swaps_the_month_and_segment(app, llm):
    app.selectbox(key="filter_device").select("Android").run()
    llm.replies += [say("One"), say("Two")]
    app.chat_input[0].set_value("Why did Android upgrades fall in November?").run()
    app.selectbox(key="filter_device").select("Web").run()
    app.selectbox(key="filter_month").select("2026-08").run()
    app.button(key="ask_again").click().run()
    assert app.session_state.messages[-2]["content"] == "Why did Web upgrades fall in August?"
    press(app, "Clear")
    assert app.selectbox(key="filter_device").value == "All devices"


def test_a_card_asks_the_question_it_shows(app, llm):
    llm.replies.append(say("Answer"))
    app.button(key="card_Compare").click().run()
    assert [m["content"] for m in app.session_state.messages] == ["Compare Android and iPhone", "Answer"]
    # The conversation is still there after a look at the dashboard, and so are the filters.
    app.selectbox(key="filter_country").select("India").run()
    press(app, "Dashboard")
    assert app.selectbox(key="filter_country").value == "India"
    press(app, "Ask Flint")
    assert "Answer" in page(app) and app.selectbox(key="filter_country").value == "India"


def test_filters_change_the_dashboard(app):
    press(app, "Dashboard")
    app.selectbox(key="filter_device").select("Android").run()
    app.selectbox(key="filter_month").select("2026-10").run()
    assert not app.exception
    figures = kpis("2026-10", {"device": ["Android"]}, ["active", "conversion"])
    assert all(f"<strong>{f['shown']}</strong>" in page(app) for f in figures.values())


def test_every_month_and_segment_has_a_dashboard(app):
    press(app, "Dashboard")
    for month in months()[1:]:
        assert not app.selectbox(key="filter_month").select(month).run().exception
    app.selectbox(key="filter_country").select("Australia").run()
    app.selectbox(key="filter_channel").select("Partner offer").run()
    assert not app.selectbox(key="filter_device").select("Web").run().exception


def test_ask_buttons_send_a_question_about_what_is_on_screen(app, llm):
    press(app, "Dashboard")
    app.selectbox(key="filter_month").select("2026-11").run()
    app.selectbox(key="filter_country").select("India").run()
    llm.replies.append(say("Answer"))
    app.button(key="ask_conversion").click().run()
    assert not app.exception
    system, question = (m["content"] for m in llm.requests[0]["messages"])
    assert question.startswith("Why did the free-to-paid rate")
    assert "Month: November 2026 (2026-11). Filters: country: India" in system
    assert app.session_state.messages[-1]["content"] == "Answer"
    assert app.selectbox(key="filter_country").value == "India"


def test_chat_keeps_context_and_survives_repeated_charts(app, llm):
    llm.replies += [call(("funnel", {})), say("First\nNEXT: More?"), call(("funnel", {})), say("Second")]
    for question in ["Where do people stop?", "And again?"]:
        app.chat_input[0].set_value(question).run()
        assert not app.exception
    assert [m["content"] for m in app.session_state.messages] == ["Where do people stop?", "First", "And again?", "Second"]
    earlier = [m["content"] for m in llm.requests[2]["messages"][1:]]
    assert earlier[0].startswith("Where do people stop? (On screen:") and earlier[1] == "First" and earlier[2].startswith("And again? (On screen:")


def test_failed_answer_can_be_retried(app, llm):
    llm.replies += [503, 503, 503]
    app.chat_input[0].set_value("hello").run()
    assert "isn't responding" in app.session_state.messages[-1]["content"]
    llm.replies.append(say("Hi there"))
    press(app, "Try again")
    assert [m["content"] for m in app.session_state.messages] == ["hello", "Hi there"]


def test_missing_key_is_explained_and_the_dashboard_still_works(monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: None)
    app = AppTest.from_file("../app.py", default_timeout=60).run()
    assert "GEMINI_API_KEY" in app.info[0].value
    assert app.chat_input[0].disabled and not app.selectbox(key="filter_month").disabled
    press(app, "Dashboard")
    assert "Active listeners by month" in page(app)


def test_dig_deeper_follows_a_data_answer(app, llm):
    llm.replies += [say("Hello"), call(("funnel", {})), say("Found"), call(("compare", {"metric": "conversion", "dimension": "country"})), say("Deeper")]

    def offered():
        return any(b.label == "Dig deeper" for b in app.button)

    app.chat_input[0].set_value("hi").run()
    assert not offered()
    app.chat_input[0].set_value("Where do people stop?").run()
    press(app, "Dig deeper")
    assert app.session_state.messages[-1]["content"] == "Deeper" and not offered()


def test_new_chat_clears_the_conversation(app, llm):
    llm.replies.append(say("Hello"))
    app.chat_input[0].set_value("hi").run()
    press(app, "New chat")
    assert not app.session_state.messages
