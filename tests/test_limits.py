"""How many questions a visitor, and everyone together, can ask in a day."""

import html
import threading
from dataclasses import replace

import pytest

from conftest import say
from flint import chats
from flint.agent import PER_DAY, PER_VISITOR, LLMConfig, resolve_llm_config
from test_flint import ask, click, open_app, page, replies

CONFIG = LLMConfig("k", None, ("m",), "Fake", per_visitor=3, per_day=5)


@pytest.fixture
def clock(monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr("flint.chats.time.time", lambda: now[0])
    return now


def spend(visitor, times, config=CONFIG):
    return [bool(chats._spend(visitor, config)) for _ in range(times)]


def test_a_visitor_has_their_own_limit_and_everyone_shares_another(clock):
    assert spend("a", 4) == [False, False, False, True]
    assert "all of today's questions (3)" in chats.allowance("a", CONFIG).message
    assert spend("b", 3) == [False, False, True]  # The fifth question of the day was the last for anyone.
    assert "Flint has answered all the questions it can today" in chats.allowance("someone new", CONFIG).message


def test_questions_come_back_after_a_day(clock):
    spend("a", 1)
    clock[0] += 3 * 3600
    spend("a", 2)
    assert chats.allowance("a", CONFIG).message.endswith("in about 21 hours.")
    clock[0] += 20.9 * 3600
    assert chats.allowance("a", CONFIG).message.endswith("in about 6 minutes.")
    clock[0] += 3600
    assert chats.allowance("a", CONFIG) == chats.Allowance(1)


def test_nought_means_no_limit(clock):
    free = replace(CONFIG, per_visitor=0, per_day=0)
    assert not any(spend("a", 20, free)) and chats.allowance("a", free) == chats.Allowance(None)
    assert chats.allowance("b", replace(CONFIG, per_visitor=0, per_day=25)).left == 5


def test_asking_many_at_once_cannot_pass_the_limit():
    allowed = []
    asking = [threading.Thread(target=lambda: allowed.append(not chats._spend("a", CONFIG))) for _ in range(12)]
    [t.start() for t in asking]
    [t.join() for t in asking]
    assert sum(allowed) == 3 and len(allowed) == 12


def test_limits_can_be_set_and_a_wrong_setting_is_ignored():
    def limits(**settings):
        config = resolve_llm_config({"GEMINI_API_KEY": "x", **settings})
        return config.per_visitor, config.per_day

    assert limits() == (PER_VISITOR, PER_DAY)
    assert limits(FLINT_QUESTIONS_PER_VISITOR=0, FLINT_QUESTIONS_PER_DAY="80") == (0, 80)
    assert limits(FLINT_QUESTIONS_PER_VISITOR="lots", FLINT_QUESTIONS_PER_DAY=-1) == (PER_VISITOR, PER_DAY)


@pytest.fixture
def few(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: replace(llm.config, per_visitor=2))
    return open_app()


def test_flint_says_when_few_questions_are_left_and_stops_at_the_limit(few, llm):
    assert "You can ask 2 more questions today" in page(few)
    llm.replies += [say("One"), say("Two")]
    ask(few, "first")
    assert "You can ask 1 more question today" in page(few)
    ask(few, "second")
    assert "all of today's questions" in html.unescape(page(few)) and few.chat_input[0].disabled
    click(few, f"delete_{few.session_state.chat.id}")
    click(few, "delete_yes")
    assert few.chat_input[0].disabled and len(llm.requests) == 2  # Deleting a chat gives nothing back.
    click(few, "tab_dashboard")
    assert "Active listeners by month" in page(few)


def test_a_question_sent_from_an_old_page_is_refused_without_reaching_the_model(few, llm):
    spend(few.session_state.visitor, 2, replace(llm.config, per_visitor=2))
    ask(few, "one too many")  # The page was drawn before the limit was reached.
    assert "I can't answer that yet" in replies(few)[-1] and not llm.requests and few.button(key="askf_retry").disabled


def test_plenty_left_is_not_mentioned_and_the_home_page_says_where_questions_go(llm, monkeypatch):
    monkeypatch.setattr("flint.agent.resolve_llm_config", lambda secrets=None: llm.config)
    shown = page(open_app())
    assert "more question" not in shown and "Questions go to Fake, an outside AI service" in shown


def test_a_very_long_question_is_cut_short():
    chat = chats.Chat("a")
    chat.ask("q" * 200_000)
    assert len(chat.messages[0]["content"]) == chats.LONGEST
    chat.edit(0, "w" * 200_000)
    assert len(chat.messages[0]["content"]) == chats.LONGEST
