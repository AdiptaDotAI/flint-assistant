"""The page: home, chats, dashboard and windows."""

import pytest
from streamlit.testing.v1 import AppTest

from conftest import call, say
from flint import charts, chats, stories, theme
from flint.metrics import SEGMENTS, dimension_values, kpis, latest_month, months, retention_curves, upgrade_funnel
from flint.suggest import suggestions


def open_app(**where):
    app = AppTest.from_file("../app.py", default_timeout=60)
    for k, v in where.items():
        app.query_params[k] = v
    app.run()
    assert not app.exception
    return app


@pytest.fixture
def app(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: llm.config)
    return open_app()


def click(app, key):
    app.button(key=key).click().run()
    assert not app.exception


def ask(app, question):
    app.chat_input[0].set_value(question).run()
    assert not app.exception


def page(app):
    return " ".join([m.value for m in app.markdown] + [h.proto.body for h in app.get("html")])


def keys(app):
    return {b.key for b in app.button}


def replies(app):
    return [m["content"] for m in app.session_state.chat.messages]


def test_home_says_what_flint_is_and_shows_what_stood_out(app):
    shown = page(app)
    assert "really doing?" in shown and "made-up music streaming app, with simulated data" in shown
    assert "What stood out in" in shown and "<svg" in shown
    assert not app.selectbox and not app.multiselect  # A question says what it covers, so the message box needs no filters.


def test_the_name_leads_home_and_the_chat_stays_in_the_list(app, llm):
    llm.replies.append(say("Hello"))
    ask(app, "hi")
    chat_id = app.session_state.chat.id
    assert chat_id in app.query_params["chat"] and "really doing?" not in page(app)
    click(app, "home")
    assert not app.query_params.get("chat") and "really doing?" in page(app)
    assert app.button(key=f"chat_{chat_id}").label == "hi"
    click(app, f"chat_{chat_id}")
    assert replies(app) == ["hi", "Hello"] and "Hello" in page(app)


def test_the_chat_tab_returns_to_the_open_chat(app, llm):
    llm.replies.append(say("Hello"))
    ask(app, "hi")
    click(app, "tab_dashboard")
    assert "How " in page(app) and app.selectbox(key="board_month")
    click(app, "tab_chat")
    assert "Hello" in page(app)


def test_a_saved_chat_keeps_its_charts_and_tables(app, llm):
    llm.replies += [call(("funnel", {}), ("compare", {"metric": "conversion", "dimension": "country"})), say("Found")]
    ask(app, "Where do people stop?")
    chat = app.session_state.chat
    back = chats.load(chat.visitor, chat.id)
    assert [a.title for a in back.messages[1]["artifacts"]] == [a.title for a in chat.messages[1]["artifacts"]]
    for old, new in zip(chat.messages[1]["artifacts"], back.messages[1]["artifacts"]):
        assert old.visual == new.visual and (old.chart is None or old.chart.to_plotly_json().keys() == new.chart.to_plotly_json().keys())
        assert old.table is None or old.table.astype(str).equals(new.table.astype(str))
    assert back.messages[0]["view"] == chat.messages[0]["view"] and back.messages[1]["trace"] == chat.messages[1]["trace"]


def test_nobody_can_open_another_visitors_chat(app, llm):
    llm.replies.append(say("Private"))
    ask(app, "hi")
    other = open_app(chat=app.session_state.chat.id)
    assert other.session_state.visitor != app.session_state.visitor
    assert "Private" not in page(other) and "really doing?" in page(other) and f"chat_{app.session_state.chat.id}" not in keys(other)


def test_chats_can_be_renamed_and_deleted(app, llm):
    llm.replies.append(say("Hello"))
    ask(app, "hi")
    chat_id = app.session_state.chat.id
    click(app, f"rename_{chat_id}")
    app.text_input(key="new_name").set_value("Not this")
    click(app, "name_cancel")
    assert app.button(key=f"chat_{chat_id}").label == "hi"
    click(app, f"rename_{chat_id}")
    app.text_input(key="new_name").set_value("My chat")
    click(app, "name_save")
    assert app.button(key=f"chat_{chat_id}").label == "My chat" and "Hello" in page(app)
    click(app, f"delete_{chat_id}")
    click(app, "delete_no")
    click(app, f"delete_{chat_id}")
    click(app, "delete_yes")
    assert "really doing?" in page(app) and f"chat_{chat_id}" not in keys(app) and chats.load(app.session_state.visitor, chat_id) is None


def test_an_edited_question_is_asked_again_and_replaces_what_followed(app, llm):
    llm.replies += [say("First"), say("Second"), say("Better")]
    ask(app, "one")
    ask(app, "two")
    click(app, "edit_0")
    assert "replaces everything after it" in page(app)
    app.text_area(key="edited").set_value("one, but clearer")
    click(app, "resend_go")
    assert replies(app) == ["one, but clearer", "Better"]
    assert "Second" not in page(app) and app.button(key=f"chat_{app.session_state.chat.id}").label == "one, but clearer"
    assert len(llm.requests[2]["messages"]) == 2  # The old question isn't sent along.
    click(app, "edit_0")
    click(app, "resend_cancel")
    assert replies(app) == ["one, but clearer", "Better"] and not app.text_area


def test_a_table_is_shown_only_when_asked_for(app, llm):
    llm.replies += [call(("funnel", {})), say("Found"), call(("funnel", {})), say("Here")]
    ask(app, "Where do people stop?")
    assert not app.dataframe
    ask(app, "Show me that as a table")
    assert len(app.dataframe) == 1


def test_an_interrupted_answer_can_be_asked_again(app, llm):
    chat = chats.Chat(app.session_state.visitor)
    chat.ask("hi")
    chats.save(chat)
    click(app, "home")
    click(app, f"chat_{chat.id}")
    assert "interrupted" in page(app)
    llm.replies.append(say("Hello"))
    click(app, "askf_retry")
    assert replies(app) == ["hi", "Hello"]


def test_stopping_an_answer_keeps_the_question(llm):
    chat = chats.Chat("v" * 24)
    chat.ask("hi")
    job = chats.Job(chat, llm.config)
    job.stop()
    llm.replies.append(say("Too late"))
    job.run()
    assert [m["content"] for m in chats.load(chat.visitor, chat.id).messages] == ["hi", chats.STOPPED]


def test_deleting_a_chat_being_answered_does_not_bring_it_back(llm):
    chat = chats.Chat("v" * 24)
    chat.ask("hi")
    chats.save(chat)
    job = chats._jobs[chat.id] = chats.Job(chat, llm.config)
    chats.delete(chat.visitor, chat.id)
    llm.replies.append(say("Too late"))
    job.run()
    assert not chats.listing(chat.visitor) and not chats.running(chat.visitor)


def test_dashboard_filters_cover_every_segment(app):
    click(app, "tab_dashboard")
    assert {m.key for m in app.multiselect} == {f"filter_{d}" for d in SEGMENTS}
    app.selectbox(key="board_month").select("2026-10").run()
    app.multiselect(key="filter_device").set_value(["Android", "Web"]).run()
    app.multiselect(key="filter_country").set_value(["India"]).run()
    assert not app.exception
    filters = {"device": ["Android", "Web"], "country": ["India"]}
    assert kpis("2026-10", filters)["active"]["shown"] in page(app)
    click(app, "tab_chat")
    click(app, "tab_dashboard")
    assert app.multiselect(key="filter_device").value == ["Android", "Web"]
    click(app, "chip_device_Web")
    assert app.multiselect(key="filter_device").value == ["Android"]
    click(app, "clear_filters")
    assert not app.multiselect(key="filter_country").value and "chip_country_India" not in keys(app)


@pytest.mark.parametrize("dim", SEGMENTS)
def test_the_dashboard_works_with_any_filter(app, dim):
    click(app, "tab_dashboard")
    for value in dimension_values(dim):
        app.multiselect(key=f"filter_{dim}").set_value([value]).run()
        assert not app.exception, value


def test_every_month_has_a_home_story_and_dashboard(app):
    click(app, "tab_dashboard")
    for month in months()[1:]:
        assert not app.selectbox(key="board_month").select(month).run().exception
        slides = stories.story(month)
        assert 3 <= len(slides) <= 6 and all("<svg" in s["visual"] and s["question"] for s in slides)


def test_asking_from_the_dashboard_takes_its_filters_along(app, llm):
    click(app, "tab_dashboard")
    app.selectbox(key="board_month").select("2026-10").run()
    app.multiselect(key="filter_country").set_value(["India"]).run()
    llm.replies += [say("Answer"), say("Wider")]
    click(app, "ask_conversion")
    system, question = (m["content"] for m in llm.requests[0]["messages"])
    assert question.startswith("Why did the free-to-paid rate") and "Month: October 2026 (2026-10). Filters: country: India" in system
    assert "India" in app.button(key="widen").label
    click(app, "widen")
    assert "widen" not in keys(app)
    ask(app, "And now?")
    assert "Month: November 2026" in llm.requests[1]["messages"][0]["content"] and "Filters: none" in llm.requests[1]["messages"][0]["content"]


def test_the_story_opens_and_its_question_starts_a_chat(app, llm):
    click(app, "play")
    assert "flint-story" in page(app)
    llm.replies.append(say("Because"))
    click(app, "story_ask_1")
    assert replies(app)[-1] == "Because"


def test_chat_keeps_context_and_survives_repeated_charts(app, llm):
    llm.replies += [call(("funnel", {})), say("First\nNEXT: More?"), call(("funnel", {})), say("Second")]
    for question in ["Where do people stop?", "And again?"]:
        ask(app, question)
    assert replies(app) == ["Where do people stop?", "First", "And again?", "Second"]
    earlier = [m["content"] for m in llm.requests[2]["messages"][1:]]
    assert earlier[0].startswith("Where do people stop? (On screen:") and earlier[1] == "First" and earlier[2].startswith("And again? (On screen:")


def test_failed_answer_can_be_retried(app, llm):
    llm.replies += [503, 503, 503]
    ask(app, "hello")
    assert "isn't responding" in replies(app)[-1]
    llm.replies.append(say("Hi there"))
    click(app, "askf_retry")
    assert replies(app) == ["hello", "Hi there"]


def test_missing_key_is_explained_and_the_dashboard_still_works(monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: None)
    app = open_app()
    assert "GEMINI_API_KEY" in app.info[0].value and app.chat_input[0].disabled
    click(app, "tab_dashboard")
    assert "Active listeners by month" in page(app)


def test_the_dashboard_has_ask_buttons_instead_of_a_message_box(app):
    assert app.chat_input
    click(app, "tab_dashboard")
    assert not app.chat_input and {"ask_conversion", "ask_growth"} <= set(keys(app))


def test_dig_deeper_follows_a_data_answer(app, llm):
    llm.replies += [say("Hello"), call(("funnel", {})), say("Found"), call(("compare", {"metric": "conversion", "dimension": "country"})), say("Deeper")]
    ask(app, "hi")
    assert "askf_dig" not in keys(app)
    ask(app, "Where do people stop?")
    click(app, "askf_dig")
    assert replies(app)[-1] == "Deeper" and "askf_dig" not in keys(app)


def test_new_chat_starts_afresh(app, llm):
    llm.replies += [say("Hello"), say("Again")]
    ask(app, "hi")
    click(app, "new_chat")
    ask(app, "hello")
    assert replies(app) == ["hello", "Again"] and len(chats.listing(app.session_state.visitor)) == 2


def test_windows_list_every_definition_and_example(app):
    click(app, "guide")
    for text in ("30-day retention", "Payment completion rate", "Daily mixes", "`started_payment`", "Splits that would mislead"):
        assert text in page(app)
    click(app, "ideas")
    assert "Ways to split them" in page(app)


def test_steps_show_what_each_analysis_found(app, llm):
    llm.replies += [call(("funnel", {})), say("**Most stop early**\n- One")]
    ask(app, "Where do people stop?")
    assert app.status[0].label.startswith("Worked it out in 1 step")
    count = upgrade_funnel(latest_month())[-1]["count"]
    assert f"Following free listeners step by step</strong>{count:,} of" in page(app)


def test_light_mode_changes_every_chart_colour():
    """A colour without a light version would stay dark on a white card."""
    dark = {theme.INK, theme.MUTED, theme.LINE, theme.CARD, theme.MIST, theme.TIP, *theme.SERIES, *(c for _, c in theme.SCALE)}
    assert dark == set(theme.LIGHT)
    fig = charts.retention(retention_curves(cohorts=6))
    light = charts.themed(fig, True)
    assert light.layout.paper_bgcolor == "#FFFFFF" and charts.themed(fig, False) is fig
    assert not [c for c in dark if c in light.to_json()]


def test_suggestions_leave_out_what_flint_would_refuse():
    offered = suggestions(["First?"])
    assert offered[0] == "First?" and len(offered) == len(set(offered)) > 100
    assert "Compare free-to-paid rate by device" in offered and "Compare free-to-paid rate by plan" not in offered
