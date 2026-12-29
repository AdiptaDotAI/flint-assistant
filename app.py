"""The page: Flint, an AI analyst that explains a product's figures, with past chats beside it and a dashboard one click away."""

from __future__ import annotations

import datetime as dt
import html
import json
import logging
import re
import threading
import time
import tomllib
from pathlib import Path
from typing import Any

import streamlit as st

logger = logging.getLogger("flint")

try:
    from flint import charts, chats, stories, styles, visuals
    from flint.agent import resolve_llm_config, step_label
    from flint.metrics import (
        APP_NAME,
        DIMENSIONS,
        FEATURE_NAMES,
        MAIN_METRICS,
        METRICS,
        PROFILE,
        ROOT,
        SEGMENTS,
        brief,
        check,
        dimension_values,
        feature_use,
        kpis,
        latest_month,
        measure,
        months,
        period_name,
        retention_curves,
        select,
        upgrade_funnel,
    )
    from flint.scope import View
    from flint.suggest import suggestions

    latest_month()  # Everything needs the data, so find out now whether it can be read.
except Exception:
    # The product profile or the data can't be used. The next visit tries again, so fixing the file is enough.
    logger.exception("Flint can't start")
    st.set_page_config(page_title="Flint", layout="centered")
    st.title("Flint can't start right now")
    st.markdown("Its data can't be read. Please come back later.\n\nIf you run this copy of Flint, the reason is in the terminal. "
                "[How to fix it](https://github.com/AdiptaDotAI/flint-assistant/blob/main/docs/development.md#when-something-goes-wrong)")
    st.button("Try again", type="primary")
    st.stop()

st.set_page_config(page_title=APP_NAME, page_icon=str(ROOT / "assets" / "logo.svg"), layout="wide", initial_sidebar_state="auto")
st.html(styles.FLINT_CSS)

CHART_CFG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtons": [["toImage"]],
    "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "flint-chart"},
}
LLM_CONFIG = resolve_llm_config(st.secrets)
FEW_LEFT = 5  # Questions left when Flint starts to mention it.
KPI_TILES = PROFILE.dashboard["tiles"]
LIGHT = st.context.theme.type == "light"
# A table comes with an answer only when the question asks for one: people chat to be spared the numbers.
TABLE = re.compile(r"\b(tables?|tabular|spreadsheet|csv|excel|raw (data|numbers|figures)|exact (numbers|figures))\b", re.I)
CHART_CODE = next((f.name for f in (Path(st.__file__).parent / "static" / "static" / "js").glob("PlotlyChart*.js")), "")
DIG_DEEPER = "Dig deeper: split that finding in other ways"

# ---------------------------------------------------------------- questions


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _why(metric: str, figure: dict[str, Any], month: str) -> str:
    """A question about a figure that fits what it did."""
    if not figure["change"]:
        return f"How has {figure['label']} changed over time?"
    verb = "rise" if figure["change"] > 0 else "fall"
    many = METRICS[metric].bottom is None
    return f"Why did {'the ' if figure['label'].endswith(' rate') else ''}{figure['label']} {verb} in {period_name(month).split()[0]}?" if not many else (
        f"Where did the {verb} in {figure['label']} come from in {period_name(month).split()[0]}?")


def _likely(view: View) -> list[str]:
    """Questions that suit this month: why each figure moved, then the library."""
    figures = kpis(view.month, view.filters, MAIN_METRICS)
    return [*(_why(m, f, view.month) for m, f in figures.items()), *(q for group in _library(view.month).values() for q in group)]


def _library(month: str) -> dict[str, list[str]]:
    name = period_name(month).split()[0]
    return {group: [q.replace("{month}", name) for q in questions] for group, questions in PROFILE.questions["library"].items()}


# ---------------------------------------------------------------- where we are
# The address says what is open, so refreshing, bookmarking and the Back button all work.


def _go(**where: str) -> None:
    st.query_params.from_dict(where)
    st.session_state.moves = st.session_state.get("moves", 0) + 1


def _visitor() -> str:
    """A random id kept in the browser, so that each visitor sees their own chats."""
    if "visitor" not in st.session_state:
        known = st.context.cookies.get("flint_visitor")
        st.session_state.visitor = known if chats.is_id(known) else chats.new_id()
    return st.session_state.visitor


def _open_chat() -> chats.Chat | None:
    chat_id = st.query_params.get("chat")
    if not chats.is_id(chat_id):
        return None
    if job := chats.running(VISITOR, chat_id):
        st.session_state.chat = job.chat
    elif getattr(st.session_state.get("chat"), "id", None) != chat_id:
        st.session_state.chat = chats.load(VISITOR, chat_id)
        if st.session_state.chat is None:
            st.query_params.clear()
            st.toast("That chat can't be opened. It may have been deleted, or belong to another browser.", icon=":material/info:", duration="long")
    return st.session_state.chat


def _ask(question: str, view: View | None = None) -> None:
    """Ask in the open chat, or in a new one when there is none or the question comes with its own view."""
    question = (question or "").strip()
    chat = CHAT if view is None else None
    if not question or CANT_ASK or (chat and chats.running(VISITOR, chat.id)):
        return
    if chat is None:
        chat = chats.Chat(VISITOR, view=view or View())
    chat.ask(question)
    st.session_state.chat = chat
    chats.start(chat, LLM_CONFIG)
    _go(chat=chat.id)


def _submit() -> None:
    _ask(st.session_state.get("askf_input", ""))


def _retry() -> None:
    """Drop the failed reply, if there is one, and answer its question again."""
    if CHAT.messages[-1]["role"] == "assistant":
        CHAT.messages.pop()
    chats.start(CHAT, LLM_CONFIG)


def _edit(index: int | None) -> None:
    """Open a sent question for editing, or close it again."""
    st.session_state.editing = None if index is None else (CHAT.id, index)


def _resend(index: int) -> None:
    question = st.session_state.get("edited", "").strip()
    if question and not CANT_ASK and not chats.running(VISITOR, CHAT.id):
        CHAT.edit(index, question)
        _edit(None)
        _go(chat=CHAT.id)
        chats.start(CHAT, LLM_CONFIG)


def _widen() -> None:
    CHAT.view = View()
    chats.save(CHAT)


def _show(dialog: str, about: Any = None) -> None:
    st.session_state.dialog = (dialog, about)


# ---------------------------------------------------------------- answers


def _inline_md(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<em>\1</em>", s)
    return s


def _chat_html(text: str) -> str:
    blocks: list[str] = []
    bullets: list[str] = []

    def flush() -> None:
        if bullets:
            blocks.append("<ul>" + "".join(f"<li>{b}</li>" for b in bullets) + "</ul>")
            bullets.clear()

    for line in text.splitlines():
        s = line.strip()
        if not s:
            flush()
            continue
        if s.startswith(("- ", "• ")):
            bullets.append(_inline_md(s[2:].strip()))
            continue
        flush()
        rendered = _inline_md(s)
        if not blocks and re.fullmatch(r"<strong>[^<]+</strong>", rendered):
            blocks.append(f"<p class='askf-lead'>{rendered}</p>")
        elif re.fullmatch(r"<strong>[^<]{1,56}</strong>:?", rendered):
            blocks.append(f"<div class='askf-h'>{rendered.rstrip(':')}</div>")
        else:
            blocks.append(f"<p>{rendered}</p>")
    flush()
    return f"<div class='askf-text'>{''.join(blocks)}</div>"


def _typing_html(text: str) -> str:
    """A reply that is still being typed: unfinished bold is closed, and a caret marks where it has got to."""
    text = re.sub(r"\n-?\s*$", "", text.rstrip())
    if text.rpartition("\n")[2].count("**") % 2:
        text += "▍**"
    else:
        text = f"{text[:-2]}▍**" if text.endswith("**") else f"{text}▍"
    return _chat_html(text).replace("▍", '<span class="flint-caret"></span>')


def _step(place: Any, title: str, detail: str = "") -> None:
    place.markdown(f'<div class="trace-step"><strong>{html.escape(title)}</strong>{html.escape(detail)}</div>', unsafe_allow_html=True)


def _follow(job: chats.Job, idx: int) -> None:
    """Show an answer as it is worked out: each analysis, then the reply as it is written, then the charts one by one.

    Everything goes where _render_answer puts it, so nothing moves when the finished answer takes over. What had
    already happened when the user came back to this chat is shown at once.
    """
    _bot_head(working=True)
    status = st.empty().status("Thinking…", expanded=True)
    reply = st.empty()
    shown, label, seen, missed = "", "Thinking…", 0, len(job.events)
    _step(status, "Reading your question", f"For {job.chat.asked()[-1]['view'].name}")

    def pause(seconds: float) -> None:
        if seen >= missed:
            time.sleep(seconds)

    while True:
        finished = job.done
        for kind, value in job.events[seen:]:
            if kind == "step":
                _step(status, step_label(value.tool, value.args), value.summary)
                label = "Reading the results…"
                pause(styles.STEP_S)
            elif kind == "text" and value:
                label = "Writing the answer…"
                status.update(label=label, expanded=False)
                shown = shown if value.startswith(shown) else ""
                for words in re.findall(r"\S+\s*(?:\S+\s*)?", value[len(shown):]) if seen >= missed else [value[len(shown):]]:
                    shown += words
                    reply.markdown(_typing_html(shown), unsafe_allow_html=True)
                    pause(styles.WORD_S)
                shown = value
            else:
                shown = ""
                reply.empty()
                label, *step = {
                    "retry": ("Trying again…", "Switching to another AI model", "The last one couldn't answer"),
                    "plain": ("Working out the figures…", "Working without AI", "No AI model could be reached"),
                }.get(kind, ("Correcting the answer…", "Checking the answer", "It didn't match the data, so I'm writing it again"))
                status.update(label=label, expanded=True)
                _step(status, *step)
                pause(styles.STEP_S)
            seen += 1
        if finished:
            break
        # Also gives Streamlit the chance to react to a click.
        status.update(label=f"{label} {time.time() - job.started:.0f} s")
        time.sleep(0.1)
    if job.chat.messages and job.chat.messages[-1].get("artifacts"):
        m = job.chat.messages[-1]
        reply.markdown(_chat_html(m["content"]), unsafe_allow_html=True)
        status.update(label="Drawing the charts…")
        _extras(m, idx, job.chat.asked()[-1]["content"], wait=styles.CHART_S)
    st.rerun()


def _bot_head(working: bool = False) -> None:
    st.markdown(f'<div class="askf-bot-head{" flint-working" if working else ""}">{visuals.logo(0, 0, 26)}<span>{APP_NAME}</span></div>', unsafe_allow_html=True)


def _plot(fig: Any, key: str, **config: Any) -> None:
    st.plotly_chart(charts.themed(fig, LIGHT), width="stretch", config={**CHART_CFG, **config}, theme=None, key=key)


def _cant_draw() -> None:
    logger.exception("A chart can't be drawn")
    st.markdown('<div class="flint-cant">This chart can\'t be drawn right now.</div>', unsafe_allow_html=True)


def _html(body: str) -> None:
    """For anything with a drawing in it: st.html would remove the drawing."""
    st.markdown(body, unsafe_allow_html=True)


def _drawing(svg: str, kind: str = "") -> None:
    _html(f'<div class="flint-viz {kind}">{svg}</div>')


def _extras(m: dict, idx: int, question: str, wait: float = 0) -> None:
    """What comes with a reply: a note about what it covers, then its charts, and its tables if they were asked for."""
    if m.get("note"):
        st.markdown(f'<div class="askf-note">{html.escape(m["note"])}</div>', unsafe_allow_html=True)
    for j, art in enumerate(m.get("artifacts") or []):
        time.sleep(wait)
        poster = art.call.startswith("Infographic")
        with st.container(key=f"askf_chart_{idx}_{j}"):
            with st.container(key=f"askf_art_{idx}_{j}", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.markdown(f'<div class="askf-art-title">{html.escape(art.title)}</div>', unsafe_allow_html=True)
                if poster:
                    st.button("Save as image", key=f"save_poster_{idx}_{j}", icon=":material/download:")  # page.js does this.
            try:
                if art.visual:
                    _drawing(art.visual, "poster" if poster else "")
                if art.chart is not None:
                    _plot(art.chart, f"askf_plot_{idx}_{j}")
                if art.table is not None and not art.table.empty and TABLE.search(question):
                    st.dataframe(art.table, width="stretch", hide_index=True, key=f"askf_table_{idx}_{j}")
            except Exception:  # The words of the answer still stand.
                _cant_draw()


def _render_answer(m: dict, idx: int, question: str) -> None:
    _bot_head()
    steps, trace = st.empty(), m.get("trace") or []
    if trace:
        took = (m.get("duration_ms") or 0) / 1000
        done = steps.status(f"Worked it out in {len(trace)} step{'s' if len(trace) != 1 else ''}, {f'{took:.0f} s' if took >= 1 else 'under a second'}", state="complete")
        for step in trace:
            _step(done, step_label(step.tool, step.args), step.summary)
    st.empty().markdown(_chat_html(m["content"]), unsafe_allow_html=True)
    _extras(m, idx, question)


def _next(chat: chats.Chat) -> None:
    """What to do after the latest answer."""
    m = chat.messages[-1]
    if m["role"] == "user" or m.get("failed"):
        if m["role"] == "user":
            st.markdown("This answer was interrupted.")
        st.button("Try again", key="askf_retry", icon=":material/refresh:", on_click=_retry, disabled=CANT_ASK)
        return
    with st.container(key="askf_next", horizontal=True, gap="small"):
        if m.get("plain"):
            st.button("Ask the AI again", key="askf_retry", icon=":material/refresh:", on_click=_retry, disabled=CANT_ASK)
            return
        # Only offered for data answers, and once per finding.
        if m.get("trace") and chat.asked()[-1]["content"] != DIG_DEEPER:
            st.button("Dig deeper", key="askf_dig", icon=":material/zoom_in:", on_click=_ask, args=(DIG_DEEPER,), disabled=CANT_ASK, help="Split this finding in other ways, such as by country or age")
        for i, prompt in enumerate(m.get("suggestions") or []):
            st.button(prompt, key=f"pick_next_{i}", on_click=_ask, args=(prompt,), disabled=CANT_ASK)


# ---------------------------------------------------------------- shared pieces


def _composer(placeholder: str, job: chats.Job | None = None) -> None:
    """The message box. It has no filters: a question says what it is about, such as "on Android in October"."""
    with st.container(key="askf_composer"):
        if CHAT and _narrowed(CHAT.view):
            with st.container(key="askf_about", horizontal=True, vertical_alignment="center", gap="small"):
                st.button(f"About {CHAT.now().name}", key="widen", icon=":material/close:", icon_position="right", on_click=_widen, disabled=bool(job),
                          help=f"From your dashboard filters. Click to look at all {PROFILE.people} in the latest month instead")
        if LLM_CONFIG and ALLOWANCE.left is not None and ALLOWANCE.left <= FEW_LEFT:
            left = ALLOWANCE.message or f"You can ask {ALLOWANCE.left} more question{'s' if ALLOWANCE.left != 1 else ''} today."
            st.markdown(f'<div class="flint-left">{html.escape(left)}</div>', unsafe_allow_html=True)
        st.chat_input(placeholder, key="askf_input", max_chars=chats.LONGEST, on_submit=_submit, disabled=CANT_ASK or bool(job))
        if job:
            st.button("Stop", key="stop", icon=":material/stop:", on_click=job.stop, help="Stop this answer")


def _narrowed(view: View) -> bool:
    return bool(view.filters) or view.month not in (None, latest_month())


def _provider() -> str:
    names = [c.provider for c in LLM_CONFIG.everyone if c.provider != "Custom"]
    return f"{' or '.join(names)}, an outside AI service" if names else "an outside AI service"


def _no_key() -> None:
    secrets = ROOT / ".streamlit" / "secrets.toml"
    if LLM_CONFIG is None and secrets.exists():
        try:
            tomllib.loads(secrets.read_text(encoding="utf-8"))
        except ValueError:
            st.info("`.streamlit/secrets.toml` has a mistake in it, so Flint can't read your key. Check that the key is between two quote marks, then restart the app.", icon=":material/key:")
            return
    if LLM_CONFIG is None:
        st.info("Flint needs a language model key. Add `GEMINI_API_KEY` to `.streamlit/secrets.toml`, then restart the app.", icon=":material/key:")


def _change(figure: dict[str, Any]) -> str:
    arrow = "" if not figure["change"] else "▲ " if figure["change"] > 0 else "▼ "
    return f'<span class="{figure["verdict"].replace(" ", "-")}">{arrow}{_capital(figure["change_shown"])}</span>'


def _stood_out(month: str, view: View | None = None) -> None:
    """What stood out in a month: its headline, then the clearest changes. They differ every month."""
    news, found = brief(month), stories.findings(month)
    cards = []
    if news:
        top = METRICS[news["metric"]].top
        same = next((f for f in found if METRICS[f["metric"]].top == top), None)
        metric, segment = (same["metric"], same["segment"]) if same else (news["metric"], None)
        figure = kpis(month, None, [news["metric"]])[news["metric"]]
        cards.append(("lead", "Biggest change", news["headline"], news["detail"], metric, segment, figure["verdict"], _why(news["metric"], figure, month)))
        found = [f for f in found if f is not same]
    cards += [(str(i), {"better": "Good news", "worse": "Needs a look"}.get(f["verdict"], "Worth knowing"), f["headline"], f"From {f['shown'][0]} to {f['shown'][1]}.",
               f["metric"], f["segment"], f["verdict"], f["question"]) for i, f in enumerate(found[:2])]
    if chance := stories.biggest_opportunity(month):
        cards.append(("chance", "Where to look next", f"{chance['segment']} could add {chance['gain']} upgrades a month", f"If it reached the overall rate of {chance['overall']:.1%}.", None, None, "blue", PROFILE.questions["decide"]))
    if len(cards) < 3:
        growth = kpis(month, None, ["active"])["active"]
        cards.append(("growth", "The big picture", f"{growth['shown']} {growth['label']}, {growth['change_shown']}", "The last 12 months.", "active", None, growth["verdict"], PROFILE.dashboard["cards"]["growth"]["ask"]))
    with st.container(key="flint_cards"):
        for key, kicker, headline, detail, metric, segment, tone, question in cards:
            with st.container(key=f"flint_news_{key}"):
                if metric:
                    ink = tone if tone in ("better", "worse") else "blue"
                    line = visuals.spark([v for _, v in stories.series(metric, month, {segment[0]: [segment[1]]} if segment else None)], ink)
                    about = f"{_capital(METRICS[metric].label)}{f', {segment[1]}' if segment else ''}, 12 months"
                else:
                    line, about = visuals.rows(chance["rows"][:3]), f"Extra upgrades by {chance['by']}"
                _html(f'<div class="flint-label tone-{tone.replace(" ", "-")}"><i></i>{kicker}</div><div class="flint-headline">{html.escape(headline)}</div><div class="flint-detail">{html.escape(detail)}</div>'
                        f'<div class="flint-trend">{line}<span>{html.escape(about)}</span></div>')
                st.button("Ask Flint", key=f"ask_news_{key}", icon=":material/arrow_forward:", icon_position="right", type="tertiary", on_click=_ask, args=(question, view or View(month)), disabled=CANT_ASK, help=question)


# ---------------------------------------------------------------- home


def _home() -> None:
    month = latest_month()
    name, about = period_name(month).split()[0], PROFILE.product
    figures = kpis(month, None, KPI_TILES)
    movers = sorted((m for m in KPI_TILES if METRICS[m].bottom and figures[m]["change"]), key=lambda m: (figures[m]["verdict"] != "worse", -abs(figures[m]["change"])))
    asks = [
        ("Explain", ":material/query_stats:", _why(movers[0], figures[movers[0]], month) if movers else f"Summarise {name} for me"),
        ("Compare", ":material/compare_arrows:", PROFILE.questions["compare"]),
        ("Decide", ":material/target:", PROFILE.questions["decide"]),
        ("Present", ":material/auto_awesome_mosaic:", f"Create an infographic for {name}"),
    ]
    demo = f" This demo covers {about['summary'][0].lower()}{about['summary'][1:]}, with simulated data." if about["simulated"] else ""
    with st.container(key="flint_hero"):
        _html(f'<div class="flint-stone">{visuals.logo(0, 0, 64)}</div>')
        st.html(f'<h1 class="flint-hello">What are your users <em>really doing?</em></h1>'
                f'<p class="flint-intro">Ask in plain words. {APP_NAME} finds what changed and where, then shows you.{demo}</p>')
        _no_key()
        _composer(PROFILE.questions["example"])
        with st.container(key="flint_asks", horizontal=True, horizontal_alignment="center", gap="small"):
            for title, icon, question in asks:
                st.button(question, key=f"card_{title}", icon=icon, on_click=_ask, args=(question,), disabled=CANT_ASK)
        if LLM_CONFIG:
            _html(f'<p class="flint-small">Questions go to {_provider()}, so leave out anything confidential.</p>')
    with st.container(key="flint_month_head", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(f'<h2 class="flint-title">What stood out in {name}</h2>')
        st.button(f"Play {name}'s story", key="play", icon=":material/play_arrow:", on_click=_show, args=("story", month))
    _stood_out(month)


# ---------------------------------------------------------------- conversation


def _conversation(chat: chats.Chat) -> None:
    job = chats.running(VISITOR, chat.id)
    msgs = list(chat.messages)
    last = len(msgs) if job or msgs[-1]["role"] == "user" else len(msgs) - 1
    _show_latest(f"{chat.id} {len(chat.asked())} {st.session_state.get('moves', 0)}")
    # Room below the newest question, so that it can sit at the top of the page while its answer arrives.
    st.html(f"<style>.st-key-askf_answer_{last} {{ min-height: calc(100dvh - 300px); }}</style>")
    with st.container(key="flint_thread"):
        for i, m in enumerate(msgs):
            if m["role"] == "user":
                _question(chat, i, m, bool(job))
                continue
            with st.container(key=f"askf_answer_{i}"):
                _render_answer(m, i, msgs[i - 1]["content"])
                if i == last:
                    _next(chat)
        live = st.container(key=f"askf_answer_{last}") if last == len(msgs) else None
    # The message box comes before the answer is worked out, so that it stays on screen meanwhile.
    _composer(f"Ask {APP_NAME} a follow-up", job=job)
    if live:
        with live:
            if job:
                _follow(job, last)
            else:
                _next(chat)


def _question(chat: chats.Chat, index: int, m: dict, busy: bool) -> None:
    """Something the user asked, which they can change and ask again."""
    if st.session_state.get("editing") == (chat.id, index) and not busy:
        with st.container(key=f"flint_asked_{index}"), st.form("flint_edit", border=False):
            st.text_area("Edit your message", m["content"][:chats.LONGEST], key="edited", max_chars=chats.LONGEST, height="content", label_visibility="collapsed")
            with st.container(key="flint_edit_end", horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small"):
                if index < len(chat.messages) - 2:
                    st.markdown('<div class="flint-hint">This replaces everything after it.</div>', unsafe_allow_html=True)
                st.form_submit_button("Cancel", key="resend_cancel", type="tertiary", on_click=_edit, args=(None,))
                st.form_submit_button("Send", key="resend_go", type="primary", on_click=_resend, args=(index,), disabled=CANT_ASK)
        return
    covers = f"<span>{html.escape(m['view'].name)}</span>" if _narrowed(m["view"]) else ""
    if removed := m.get("removed"):
        covers += f"<span>I took out {html.escape(' and '.join(removed))} before sending this</span>"
    with st.container(key=f"flint_asked_{index}", horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap=None):
        if not busy:
            st.button("Edit message", key=f"edit_{index}", icon=":material/edit:", type="tertiary", on_click=_edit, args=(index,))
        st.markdown(f'<div class="askf-user"><div>{html.escape(m["content"])}</div>{covers}</div>', unsafe_allow_html=True)


def _show_latest(turn: str) -> None:
    """Bring the newest question to the top of the page, so its answer reads from the start."""
    st.html(
        f"""<script>/* {turn} */ setTimeout(() => {{
          const asked = [...document.querySelectorAll(".askf-user")].pop();
          const moving = document.documentElement.hasAttribute("data-moving");
          if (asked) asked.scrollIntoView({{block: "start", behavior: moving ? "instant" : "smooth"}});
        }}, 250);</script>""",
        unsafe_allow_javascript=True,
    )


def _show_top(moves: int) -> None:
    """Start a newly opened page at its top, not where the last one was scrolled to."""
    st.html(f"""<script>/* {moves} */ document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0);</script>""", unsafe_allow_javascript=True)


# ---------------------------------------------------------------- dashboard


def _board() -> dict[str, Any]:
    """The dashboard's month and filters. Kept apart from the widgets, which forget them when another page is open."""
    return st.session_state.setdefault("board", {"month": latest_month(), "filters": {}})


def _set_month() -> None:
    _board()["month"] = st.session_state.board_month


def _set_filter(dim: str) -> None:
    chosen = st.session_state[f"filter_{dim}"]
    _board()["filters"] = {d: v for d in SEGMENTS if (v := chosen if d == dim else _board()["filters"].get(d))}


def _drop_filter(dim: str, value: str) -> None:
    _board()["filters"] = {d: left for d, v in _board()["filters"].items() if (left := [x for x in v if (d, x) != (dim, value)])}


def _clear_filters() -> None:
    _board()["filters"] = {}


def _controls(view: View) -> None:
    with st.container(key="flint_controls", horizontal=True, gap="small", vertical_alignment="center"):
        st.session_state.board_month = view.month
        st.selectbox("Month", months()[:0:-1], format_func=period_name, key="board_month", on_change=_set_month, label_visibility="collapsed", width=170)
        with st.popover(f"Filter · {n}" if (n := sum(map(len, view.filters.values()))) else "Filter", icon=":material/tune:", key="filter_menu"):
            st.markdown(f"Show only {PROFILE.people} who match. Leave a box empty to include everyone.")
            with st.container(key="flint_filter_grid"):
                for dim, segment in SEGMENTS.items():
                    st.session_state[f"filter_{dim}"] = view.filters.get(dim, [])
                    st.multiselect(_capital(segment.label), dimension_values(dim), key=f"filter_{dim}", on_change=_set_filter, args=(dim,), placeholder="Everyone", help=_capital(segment.meaning))


def _card(key: str, draw: Any, view: View) -> None:
    words = PROFILE.dashboard["cards"][key]
    with st.container(key=f"flint_card_{key}"):
        with st.container(key=f"flint_card_head_{key}", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.markdown(f'<div class="flint-card-title">{words["title"]}</div>', unsafe_allow_html=True)
            _ask_link(words["ask"], key, view)
        try:
            draw()
        except ValueError as exc:  # A filter that would mislead here. The message says why.
            st.markdown(f'<div class="flint-cant">{html.escape(str(exc))}.</div>', unsafe_allow_html=True)
        except Exception:
            _cant_draw()


def _ask_link(question: str, key: str, view: View) -> None:
    st.button("Ask", key=f"ask_{key}", icon=":material/arrow_forward:", icon_position="right", on_click=_ask, args=(question, view), disabled=CANT_ASK, help=question, type="tertiary")


def _dashboard() -> None:
    view = View(_board()["month"], _board()["filters"])
    month, filters = view.month, view.filters
    with st.container(key="flint_board_head", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(f'<h1 class="flint-title">How {period_name(month).split()[0]} went</h1>')
        _controls(view)
    if filters:
        with st.container(key="flint_chips", horizontal=True, gap="small", vertical_alignment="center"):
            for dim, values in filters.items():
                for value in values:
                    st.button(value, key=f"chip_{dim}_{value}", icon=":material/close:", icon_position="right", on_click=_drop_filter, args=(dim, value), help=f"Remove this {SEGMENTS[dim].label} filter")
            st.button("Clear all", key="clear_filters", type="tertiary", on_click=_clear_filters)
    _no_key()
    figures = kpis(month, filters, KPI_TILES)
    if not figures["active"]["size"]:
        st.info("Nobody matches these filters. Try removing one.")
    else:
        with st.container(key="flint_kpis"):
            for metric in KPI_TILES:
                with st.container(key=f"flint_kpi_{metric}"):
                    if metric not in figures:
                        try:
                            check(metric, filters=filters)
                        except ValueError as exc:
                            st.markdown(f'<div class="flint-kpi" title="{html.escape(str(exc))}"><span>{_capital(METRICS[metric].label)}</span><strong>–</strong><span class="no-change">Not with this filter</span></div>', unsafe_allow_html=True)
                        continue
                    f = figures[metric]
                    line = visuals.spark([v for _, v in stories.series(metric, month, filters)], name=f"{f['label']}, last 12 months")
                    _html(f'<div class="flint-kpi" title="{html.escape(_capital(METRICS[metric].meaning))}"><span>{_capital(f["label"])}</span><strong>{f["shown"]}</strong>{_change(f)}{line}</div>')
                    _ask_link(_why(metric, f, month), metric, view)
        active = measure(select(filters), "active", ["period"])["value"]
        with st.container(key="flint_charts"):
            _card("growth", lambda: _plot(charts.line("active", active[active.index <= month].tail(12), height=300), "plot_growth", displayModeBar=False), view)
            _card("funnel", lambda: _drawing(visuals.river(upgrade_funnel(month, filters), PROFILE.funnel["title"])), view)

            def curves() -> None:
                found = retention_curves(filters, cohorts=99)
                _plot(charts.retention(found[found.index <= month].tail(7), height=290), "plot_curves", displayModeBar=False)

            _card("curves", curves, view)
            _card("features", lambda: _plot(charts.features(feature_use(month, filters), height=290), "plot_features", displayModeBar=False), view)
        if not filters:
            with st.container(key="flint_month_head", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.html(f'<h2 class="flint-title">What stood out in {period_name(month).split()[0]}</h2>')
                st.button("Play the story", key="play", icon=":material/play_arrow:", on_click=_show, args=("story", month))
            _stood_out(month)


# ---------------------------------------------------------------- windows


def _pick(prompt: str, key: str) -> None:
    """A question in a window. Asking it closes the window."""
    if st.button(prompt, key=key, disabled=CANT_ASK, width="stretch"):
        _ask(prompt)
        st.rerun()


@st.dialog("What can I ask?", width="large")
def _ideas(_: Any) -> None:
    st.markdown("Name a month, country, device or any other group in your question, such as **in Germany in October**.")
    with st.container(key="flint_ideas"):
        for group, prompts in _library(latest_month()).items():
            with st.container(key=f"flint_idea_{group}"):
                st.markdown(f"**{group}**")
                for i, prompt in enumerate(prompts):
                    _pick(prompt, f"pick_idea_{group}_{i}")
    st.markdown(
        f"**Figures you can ask about**  \n{_capital(', '.join(m.label for k, m in METRICS.items() if not k.startswith('uses_')))}. "
        f"Also the use of {', '.join(n.lower() for n in FEATURE_NAMES.values())}.\n\n"
        f"**Ways to split them**  \n{_capital(', '.join(one for one, _ in DIMENSIONS.values()))}.\n\n"
        f"**Not in this data**  \n{_capital(', '.join(PROFILE.product['not_in_data']))}."
    )


def _table(heads: list[str], rows: list[list[str]]) -> None:
    st.markdown("\n".join("| " + " | ".join(r) + " |" for r in (heads, ["---"] * len(heads), *rows)))


@st.dialog("About this data", width="large")
def _guide(_: Any) -> None:
    """What the demo is, then every metric, segment, feature and field, as the product's profile defines them."""
    about, metrics, segments, features, fields = st.tabs(["About", "Metrics", "Segments", "Features", "Data fields"])
    with about:
        st.markdown(
            f"""
**The product.** {PROFILE.product["summary"]} with {PROFILE.product["offer"]}.

{"**The data is simulated.** No real people or company are behind it. A new month is added at the start of each month, and some months contain a problem or a success for Flint to find." if PROFILE.product["simulated"] else ""}

**How answers are made.** An AI model picks the analyses and writes the reply. The figures come from calculations on the data. It can still misread a result, so open the steps above an answer to see what each one found, or ask for a table of the figures.

**What counts as standing out.** A change has to be clearly bigger than normal month-to-month movement. Quiet months have fewer cards.

**Privacy.** Your questions go to the AI provider{f" ({' or '.join(c.provider for c in LLM_CONFIG.everyone)})" if LLM_CONFIG else ""}, so don't enter anything confidential. Email addresses, phone and card numbers and keys are taken out first, but other private details aren't. Your chats are saved where Flint is running, and only this browser can open them. If Flint is hosted online, they can be lost when it restarts. Rename or delete one with the buttons beside its name.
"""
        )
    with metrics:
        _table(["Metric", "What it means", "Out of", "Good when"],
               [[_capital(m.label), _capital(m.meaning), _capital(m.of) if m.bottom else "–", "Lower" if m.lower_is_better else "Higher"] for m in PROFILE.metrics.values()])
    with segments:
        _table(["Segment", "What it means", "Values"], [[_capital(s.label), _capital(s.meaning), ", ".join(dimension_values(k))] for k, s in SEGMENTS.items()])
        st.markdown("**Splits that would mislead**  \n" + "\n".join(
            f"- **By {SEGMENTS[r['segment']].label}:** {', '.join(METRICS[m].label for m in r['metrics'])}. Reason: {r['because']}." for r in PROFILE.not_split))
    with features:
        _table(["Feature", "Counted when someone", "Available since"],
               [[f["label"], _capital(f["meaning"]), f"{f['launched'].day} {f['launched']:%B %Y}" if f.get("launched") else "Before the data starts"] for f in PROFILE.features.values()])
    with fields:
        for table in PROFILE.data.values():
            st.markdown(f"**{table['about']}**")
            _table(["Field", "Label", "What it means"], [[f"`{name}`", label, _capital(meaning)] for name, (label, meaning) in table["fields"].items()])


@st.dialog(" ", width="large")
def _story(month: str) -> None:
    """The month as a few full cards that play one after another. page.js moves between them."""
    slides = stories.story(month)
    body = "".join(
        f'<section class="{"on" if i == 0 else ""}" aria-hidden="{"false" if i == 0 else "true"}"><div class="kicker">{html.escape(s["kicker"])}</div><div class="h2" role="heading" aria-level="2">{html.escape(s["headline"])}</div><p>{html.escape(s["detail"])}</p><div class="art">{s["visual"]}</div></section>'
        for i, s in enumerate(slides))
    _html(f'<div id="flint-story" tabindex="0" aria-label="{period_name(month)} in {len(slides)} cards"><div class="bars">{"<i><b></b></i>" * len(slides)}</div>{body}</div>')
    with st.container(key="flint_story_nav", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.button("Back", key="story_back", icon=":material/arrow_back:", type="tertiary")  # page.js handles these three.
        st.button("Pause", key="story_pause", icon=":material/pause:", type="tertiary")
        with st.container(key="story_asks", width="content"):
            for i, s in enumerate(slides):
                if st.button("Ask Flint about this", key=f"story_ask_{i}", type="primary", disabled=CANT_ASK, help=s["question"]):
                    _ask(s["question"], View(month))
                    st.rerun()
        st.button("Next", key="story_next", icon=":material/arrow_forward:", icon_position="right", type="tertiary")


DIALOGS = {"ideas": _ideas, "guide": _guide, "story": _story}

# ---------------------------------------------------------------- frame


def _when(updated: float) -> str:
    days = (dt.date.today() - dt.date.fromtimestamp(updated)).days
    return "Today" if days < 1 else "Yesterday" if days == 1 else "Last 7 days" if days < 7 else "Last 30 days" if days < 30 else "Older"


def _row(chat_id: str = "", action: str = "") -> None:
    """Start renaming or deleting a chat in its own row, or go back to showing it."""
    st.session_state.row = (chat_id, action) if chat_id else None


def _rename(chat_id: str) -> None:
    if name := st.session_state.get("new_name", "").strip():
        chats.rename(VISITOR, chat_id, name)
        if CHAT and CHAT.id == chat_id:
            CHAT.title = name
    _row()


def _delete(chat_id: str) -> None:
    chats.delete(VISITOR, chat_id)
    if getattr(st.session_state.get("chat"), "id", None) == chat_id:
        st.session_state.chat = None
        if PAGE == "chat":
            _go()
    _row()


def _rename_row(chat_id: str, title: str) -> None:
    with st.container(key="flint_rename"), st.form("flint_rename_form", border=False), st.container(horizontal=True, gap=None, vertical_alignment="center"):
        st.text_input("Chat name", title, key="new_name", max_chars=120, label_visibility="collapsed")
        st.form_submit_button("Save name", key="name_save", icon=":material/check:", type="tertiary", on_click=_rename, args=(chat_id,))
        st.form_submit_button("Cancel", key="name_cancel", icon=":material/close:", type="tertiary", on_click=_row)


def _delete_row(chat_id: str) -> None:
    with st.container(key="flint_delete", horizontal=True, gap="small", vertical_alignment="center"):
        st.markdown("Delete chat?")
        st.button("Delete", key="delete_yes", on_click=_delete, args=(chat_id,))
        st.button("Keep", key="delete_no", type="tertiary", on_click=_row)


def _sidebar() -> None:
    with st.sidebar:
        with st.container(key="flint_side_top"):
            st.button(APP_NAME, key="home", on_click=_go, type="tertiary", help="Go to the home page")
            st.button("New chat", key="new_chat", icon=":material/edit_square:", on_click=_go, width="stretch")
        past, busy = chats.listing(VISITOR), chats.running(VISITOR)
        with st.container(key="flint_chats"):
            if len(past) > 8:
                wanted = st.text_input("Search chats", key="find_chat", placeholder="Search chats", label_visibility="collapsed", icon=":material/search:").lower()
                past = [p for p in past if wanted in p[1].lower()]
            if not chats.saving():
                st.markdown('<div class="flint-group">Chats can\'t be saved right now. These will be lost when Flint restarts.</div>', unsafe_allow_html=True)
            if not past:
                st.markdown('<div class="flint-group">Your chats will be kept here.</div>', unsafe_allow_html=True)
            group = None
            for chat_id, title, updated in past:
                if (when := _when(updated)) != group:
                    group = when
                    st.markdown(f'<div class="flint-group">{group}</div>', unsafe_allow_html=True)
                here = bool(CHAT) and PAGE == "chat" and CHAT.id == chat_id
                doing = st.session_state.get("row")
                if doing == (chat_id, "rename"):
                    _rename_row(chat_id, title)
                    continue
                if doing == (chat_id, "delete"):
                    _delete_row(chat_id)
                    continue
                with st.container(key=f"chat_row_{'on_' if here else ''}{chat_id}", horizontal=True, gap=None, vertical_alignment="center"):
                    st.button(title.replace("[", "(").replace("]", ")"), key=f"chat_{chat_id}", icon=":material/progress_activity:" if chat_id in busy else None, type="tertiary", on_click=_go, kwargs={"chat": chat_id}, width="stretch")
                    st.button("Rename", key=f"rename_{chat_id}", icon=":material/edit:", type="tertiary", on_click=_row, args=(chat_id, "rename"))
                    st.button("Delete", key=f"delete_{chat_id}", icon=":material/delete:", type="tertiary", on_click=_row, args=(chat_id, "delete"))
        with st.container(key="flint_side_end"):
            st.button("What can I ask?", key="ideas", icon=":material/lightbulb:", type="tertiary", on_click=_show, args=("ideas",), width="stretch")
            st.button("About this data", key="guide", icon=":material/info:", type="tertiary", on_click=_show, args=("guide",), width="stretch")


def _bar() -> None:
    """Three fixed places, so that nothing moves from page to page."""
    with st.container(key="flint_bar"):
        with st.container(key="flint_bar_left", horizontal=True, gap="small", vertical_alignment="center"):
            st.button("Show chats", key="open_side", icon=":material/left_panel_open:", type="tertiary")  # page.js opens the sidebar.
            st.button(APP_NAME, key="home_bar", on_click=_go, type="tertiary", help="Go to the home page")
        with st.container(key="flint_tabs", horizontal=True, gap=None, width="content"):
            back = {"chat": st.session_state.chat.id} if st.session_state.get("chat") else {}
            st.button("Chat", key="tab_chat", type="tertiary" if PAGE == "dashboard" else "primary", on_click=_go if PAGE == "dashboard" else None, kwargs=back if PAGE == "dashboard" else None)
            st.button("Dashboard", key="tab_dashboard", type="primary" if PAGE == "dashboard" else "tertiary", on_click=_go, kwargs={"page": "dashboard"})
        with st.container(key="flint_bar_right", horizontal=True, horizontal_alignment="right"):
            # page.js makes the change in the browser, then lets the click through so that the charts follow.
            st.button(":material/light_mode: :material/dark_mode:", key="theme_switch", help="Switch between light and dark")


@st.fragment(run_every=2)
def _watch(busy: set[str]) -> None:
    """Refresh the list of chats when an answer finishes while another page is open."""
    if chats.running(VISITOR) != busy:
        st.rerun()


@st.cache_resource
def _get_ready() -> None:
    """Work out what stood out in recent months ahead of time, so that choosing one on the dashboard is quick."""
    def work() -> None:
        for month in months()[:0:-1][:6]:
            time.sleep(2)  # Leaves room for whoever is using the page.
            stories.findings(month)
    threading.Thread(target=work, daemon=True).start()


_get_ready()
VISITOR = _visitor()
ALLOWANCE = chats.allowance(VISITOR, LLM_CONFIG) if LLM_CONFIG else chats.Allowance(0)
CANT_ASK = ALLOWANCE.left == 0
CHAT = _open_chat()
PAGE = "dashboard" if st.query_params.get("page") == "dashboard" else "chat" if CHAT else "home"

if PAGE == "home":
    st.session_state.pop("chat", None)  # So that the Chat button leads back here, not to the last chat.

_sidebar()
_bar()
try:
    offered = json.dumps(suggestions(_likely(View(latest_month())))).replace("<", "\\u003c")
except Exception:  # Suggestions while typing are only a help.
    logger.exception("Suggestions can't be worked out")
    offered = "[]"
st.html(f"<script>window.flintQuestions = {offered}; window.flintCharts = '{CHART_CODE}'; document.cookie = 'flint_visitor={VISITOR}; max-age=31536000; path=/; SameSite=Lax';</script>", unsafe_allow_javascript=True)
st.html(f"<script>{(ROOT / 'flint' / 'page.js').read_text(encoding='utf-8')}</script>", unsafe_allow_javascript=True)


def _page() -> None:
    if dialog := st.session_state.pop("dialog", None):
        DIALOGS[dialog[0]](dialog[1])
    if PAGE != "chat":
        _show_top(st.session_state.get("moves", 0))
        if busy := chats.running(VISITOR):
            _watch(busy)
    if PAGE == "chat":
        _conversation(CHAT)
    else:
        (_dashboard if PAGE == "dashboard" else _home)()


try:
    _page()
except Exception:
    logger.exception("A page can't be shown")
    st.error("Something went wrong while showing this page. Reload the page, or go to the home page and try again.", icon=":material/error:")
    st.button("Go to the home page", key="home_error", on_click=_go)
