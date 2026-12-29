"""What happens when something Flint relies on fails: an AI provider, the saved chats, the data or a chart."""

import os
import sqlite3
import time
from dataclasses import replace

import pytest
from streamlit.testing.v1 import AppTest

from conftest import call, say
from flint import chats, plain
from flint.agent import FlintUnavailable, LLMConfig, View, ask_flint, resolve_llm_config
from flint.scope import Scope
from test_flint import ask, click, open_app, page, replies


def with_backup(llm):
    return replace(llm.config, models=("first",), backups=(LLMConfig("other", llm.config.base_url + "/", ("spare",), "Backup"),))


# ---------------------------------------------------------------- AI providers


@pytest.mark.parametrize("failure", [401, 403, 429, 503, []])
def test_another_provider_takes_over(llm, failure):
    llm.replies += [failure, say("Hi")]
    assert ask_flint("hi", with_backup(llm)).model == "spare"


def test_a_provider_that_failed_goes_last_next_time(llm):
    llm.replies += [429, say("Hi"), say("Hi again")]
    config = with_backup(llm)
    ask_flint("hi", config)
    assert ask_flint("hi", config).model == "spare" and [r["model"] for r in llm.requests] == ["first", "spare", "spare"]


def test_a_rejected_key_is_not_tried_twice_and_is_only_blamed_when_every_key_is(llm):
    llm.replies += [401, 503]
    with pytest.raises(FlintUnavailable, match="^Backup isn't responding"):
        ask_flint("hi", with_backup(llm))
    assert len(llm.requests) == 2
    llm.replies += [401, 401]
    with pytest.raises(FlintUnavailable, match="rejected the API key"):
        ask_flint("hi", with_backup(llm))


def test_an_answer_that_never_ends_is_given_up(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.MODEL_S", -1)
    llm.replies += [say("Too slow"), say("Too slow as well"), say("In time")]
    assert ask_flint("hi", with_backup(llm)).model == "first"  # The last attempt has whatever time is left.


def test_every_key_is_used_and_overrides_go_to_your_own_provider(monkeypatch):
    for name in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "FLINT_API_KEY", "FLINT_MODEL", "FLINT_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    config = resolve_llm_config({"GROQ_API_KEY": "g", "GEMINI_API_KEY": "x", "FLINT_API_KEY": "mine", "FLINT_BASE_URL": "https://my.host/v1", "FLINT_MODEL": "m"})
    assert [c.provider for c in config.everyone] == ["Gemini", "Groq", "Custom"]
    assert [(c.base_url, c.models) == ("https://my.host/v1", ("m",)) for c in config.everyone] == [False, False, True]
    assert "mine" not in repr(config)


# ---------------------------------------------------------------- without AI


@pytest.mark.parametrize(("question", "tool", "args"), [
    ("Why did the free-to-paid rate fall in November?", "explain_change", {"metric": "conversion", "month": "2026-11"}),
    ("Why did upgrades drop on Android?", "explain_change", {"metric": "upgrades", "filters": {"device": ["Android"]}}),
    ("Compare Android and iPhone", "compare", {"dimension": "device"}),
    ("Which countries keep new listeners best?", "compare", {"dimension": "country"}),
    ("Show active listeners by country as a pie chart", "compare", {"dimension": "country", "metric": "active"}),
    ("Where do free listeners stop before upgrading?", "funnel", {}),
    ("Did retention improve in India?", "explain_change", {"metric": "retention", "filters": {"country": ["India"]}}),
    ("Why do people cancel?", "reasons", {}),
    ("Where should we focus to get more upgrades?", "priorities", {}),
    ("Which features do paying listeners use more?", "features", {}),
    ("Summarise October for me", "overview", {"month": "2026-10"}),
    ("Create an infographic for Germany", "infographic", {"filters": {"country": ["Germany"]}}),
])
def test_figures_are_found_without_ai(question, tool, args):
    answer = plain.answer(question, Scope(View("2026-11"), said=question))
    step = answer.trace[0]
    assert step.tool == tool and args.items() <= step.args.items()
    assert answer.artifacts and "No AI model" in answer.note and answer.text.startswith("**")


@pytest.mark.parametrize("question", ["Hi", "Is this data real?", "Ask me questions", "Write a poem", "What about Android?"])
def test_without_ai_it_does_not_guess(question):
    assert plain.answer(question, Scope(View("2026-11"), said=question)) is None


@pytest.fixture
def app(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: llm.config)
    return open_app()


def test_a_data_question_still_gets_its_figures_and_the_ai_can_be_asked_again(app, llm):
    llm.replies += [503, 503, 503]
    ask(app, "Why did the free-to-paid rate fall in November?")
    assert "Mostly Android" in replies(app)[-1] and "No AI model could be reached" in page(app) and app.get("plotly_chart")
    assert not chats._using(lambda db: db.execute("SELECT * FROM asked").fetchall())  # Nothing was used, so nothing is counted.
    llm.replies.append(say("Back again"))
    click(app, "askf_retry")
    assert replies(app)[-1] == "Back again"


def test_a_question_that_cost_something_still_counts(app, llm):
    llm.replies += [call(("overview", {})), 503, 503, 503]
    ask(app, "hi")
    assert "couldn't answer" in replies(app)[-1] and len(chats._using(lambda db: db.execute("SELECT * FROM asked").fetchall())) == 1


# ---------------------------------------------------------------- saved chats


def saved():
    chat = chats.Chat(chats.new_id())
    chat.ask("hi")
    chats.save(chat)
    return chat


def test_a_damaged_file_is_put_aside_not_deleted():
    chats.DB_PATH.write_bytes(b"not a database" * 100)
    chat = saved()
    assert chats.load(chat.visitor, chat.id) and chats.saving()
    assert [f.read_bytes()[:14] for f in chats.DB_PATH.parent.glob("chats.db.damaged-*")] == [b"not a database"]


def test_chats_carry_on_when_the_disk_cannot_be_written_to(app):
    folder = chats.DB_PATH.parent
    for f in folder.iterdir():
        os.chmod(f, 0o444)
    os.chmod(folder, 0o555)
    try:
        chat = saved()
        assert chats.load(chat.visitor, chat.id) and not chats.saving()
        app.run()
        assert "Chats can't be saved right now" in page(app)
    finally:
        os.chmod(folder, 0o755)


def test_a_chat_that_cannot_be_read_does_not_break_the_page(app, llm):
    llm.replies.append(say("Hello"))
    ask(app, "hi")
    chat = app.session_state.chat
    with sqlite3.connect(chats.DB_PATH) as db:
        db.execute("UPDATE chats SET messages = '[{\"role\": \"assistant\", \"trace\": [{\"gone\": 1}]}]'")
    click(app, "home")
    click(app, f"chat_{chat.id}")
    assert "really doing?" in page(app) and "can't be opened" in app.toast[0].value


def test_a_saved_view_drops_what_the_data_no_longer_has():
    assert chats._view({"month": "1999-01", "filters": {"device": ["Android", "Pager"], "planet": ["Mars"]}}) == View(None, {"device": ["Android"]})


def test_an_answer_is_shown_even_if_it_cannot_be_saved(llm, monkeypatch):
    chat = saved()
    job = chats.Job(chat, llm.config)
    monkeypatch.setattr("flint.chats.save", lambda chat: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked")))
    job._finish({"role": "assistant", "content": "Hello"})
    assert job.done and chat.messages[-1]["content"] == "Hello"


def test_an_unexpected_error_never_leaves_an_answer_hanging(llm, monkeypatch):
    monkeypatch.setattr("flint.chats.Job._run", lambda self: 1 / 0)
    chat = saved()
    chats.start(chat, llm.config)
    until = time.time() + 5
    while chats.running(chat.visitor) and time.time() < until:
        time.sleep(0.01)
    assert chat.messages[-1]["failed"]


# ---------------------------------------------------------------- the page


def test_a_chart_that_cannot_be_drawn_leaves_the_rest(app, monkeypatch):
    monkeypatch.setattr("flint.charts.themed", lambda *a: 1 / 0)
    click(app, "tab_dashboard")
    assert "can't be drawn right now" in page(app) and "How " in page(app)


def test_a_broken_page_offers_a_way_out(app, monkeypatch):
    monkeypatch.setattr("flint.metrics.kpis", lambda *a, **k: 1 / 0)
    app.run()
    assert "Something went wrong" in app.error[0].value and app.button(key="home_error")


def test_missing_data_is_explained_without_details(monkeypatch, tmp_path):
    monkeypatch.setattr("flint.metrics.DB_PATH", tmp_path / "gone.db")
    app = AppTest.from_file("../app.py", default_timeout=60).run()
    shown = app.title[0].value + app.markdown[0].value
    assert "can't start right now" in shown and str(tmp_path) not in shown and not app.exception


def test_a_mistake_in_the_secrets_file_is_named(monkeypatch, tmp_path):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: None)
    monkeypatch.setattr("flint.metrics.ROOT", _root_with_bad_secrets(tmp_path))
    assert "has a mistake in it" in open_app().info[0].value


def _root_with_bad_secrets(tmp_path):
    from flint.metrics import ROOT
    for name in ("assets", "flint", "data", "products"):
        (tmp_path / name).symlink_to(ROOT / name)
    (tmp_path / ".streamlit").mkdir()
    (tmp_path / ".streamlit" / "secrets.toml").write_text('GEMINI_API_KEY = "abc')
    return tmp_path
