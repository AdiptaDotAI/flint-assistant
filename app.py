"""The page: Flint, an AI analyst that explains the product's figures, with the dashboard one click away."""

from __future__ import annotations

import html
import logging
import re
from typing import Any

import streamlit as st

from flint import charts
from flint.agent import FlintUnavailable, ask_flint, resolve_llm_config, step_label
from flint.metrics import (
    ASSISTANT_NAME,
    DIMENSIONS,
    FEATURE_NAMES,
    METRICS,
    PRICE,
    PRODUCT_NAME,
    Filters,
    brief,
    dimension_values,
    feature_use,
    kpis,
    measure,
    months,
    period_name,
    retention_curves,
    select,
    upgrade_funnel,
)
from flint.scope import Scope, View
from flint.styles import FLINT_CSS

st.set_page_config(page_title=PRODUCT_NAME, page_icon="✦", layout="wide", initial_sidebar_state="collapsed")
st.html(FLINT_CSS)

CHART_CFG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtons": [["toImage"]],
    "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "flint-chart"},
}
LLM_CONFIG = resolve_llm_config(st.secrets)
KPI_TILES = ["active", "signups", "conversion", "retention", "cancellation"]
FILTERS = {"device": "All devices", "country": "All countries", "channel": "All sign-up sources"}
CHAT, DASHBOARD = f"Ask {ASSISTANT_NAME}", "Dashboard"
DIG_DEEPER = "Dig deeper: split that finding in other ways"


# ---------------------------------------------------------------- questions


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _why(metric: str, figure: dict[str, Any], month: str) -> str:
    """A question about a figure that fits what it did."""
    if not figure["change"]:
        return f"How has {figure['label']} changed over time?"
    verb = "rise" if figure["change"] > 0 else "fall"
    many = metric in ("active", "signups")
    return f"Why did {'the ' if metric in ('conversion', 'cancellation') else ''}{figure['label']} {verb} in {period_name(month).split()[0]}?" if not many else (
        f"Where did the {verb} in {figure['label']} come from in {period_name(month).split()[0]}?")


def _library(month: str) -> dict[str, list[str]]:
    name = period_name(month).split()[0]
    return {
        "Understand": [f"Summarise {name} for me", "How has monthly revenue grown?"],
        "Explain": ["Where do free listeners stop before upgrading?", "Why do people cancel?"],
        "Compare": ["Compare Android and iPhone", "Which countries keep new listeners best?"],
        "Decide": ["Where should we focus to get more upgrades?", "Which features do paying listeners use more?"],
        "Present": [f"Create an infographic for {name}", "Show active listeners by country as a pie chart"],
    }


# ---------------------------------------------------------------- chat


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


def _go(page: str) -> None:
    st.session_state.page = page
    st.session_state.moves = st.session_state.get("moves", 0) + 1


def _new_chat() -> None:
    _go(CHAT)
    st.session_state.messages = []
    st.session_state.pop("pending_q", None)


def _enqueue(question: str) -> None:
    q = (question or "").strip()
    if not q or "pending_q" in st.session_state:
        return
    st.session_state.page = CHAT
    st.session_state.messages.append({"role": "user", "content": q, "view": _view()})
    st.session_state.pending_q = q


def _retry() -> None:
    """Drop the failed reply and ask its question again."""
    st.session_state.messages.pop()
    st.session_state.pending_q = st.session_state.messages[-1]["content"]


def _submit_input() -> None:
    _enqueue(st.session_state.get("askf_input", ""))


def _view() -> View:
    state = st.session_state
    filters: Filters = {d: [state[f"filter_{d}"]] for d, everyone in FILTERS.items() if state.get(f"filter_{d}", everyone) != everyone}
    return View(month=state.get("filter_month") or months()[-1], filters=filters)


def _clear_filters() -> None:
    for dim, everyone in FILTERS.items():
        st.session_state[f"filter_{dim}"] = everyone


def _asked() -> list[dict]:
    return [m for m in st.session_state.messages if m["role"] == "user"]


def _scope(view: View) -> Scope:
    """What the user has said since they last changed the filters. Anything before that no longer applies."""
    asked, since = _asked(), []
    for m in reversed(asked):
        if m["view"] != view:
            break
        since.append(m["content"])
    return Scope(view, said=" ".join(since), moved=len(since) < len(asked))


def _ask_again() -> None:
    """Repeat the last question for the filters chosen since, swapping any it named from the old ones."""
    last = next((m for m in reversed(_asked()) if m["content"] != DIG_DEEPER), None)
    if last is None:
        return
    old, new, question = last["view"], _view(), last["content"].replace(" Look at all listeners.", "")
    swaps = [(period_name(old.month).split()[0], period_name(new.month).split()[0])]
    swaps += [(old.filters[d][0], new.filters[d][0]) for d in old.filters if d in new.filters]
    for before, after in swaps:
        question = re.sub(rf"\b{re.escape(before)}\b", after, question)
    _enqueue(question)


def _history() -> list[tuple[str, str]]:
    """Answered question and reply pairs, oldest first, with what was on screen."""
    msgs = st.session_state.messages
    return [
        (f"{asked['content']} (On screen: {asked['view'].name})", reply["content"])
        for asked, reply in zip(msgs, msgs[1:])
        if asked["role"] == "user" and reply["role"] == "assistant" and not reply.get("failed")
    ]


def _answer(question: str, view: View) -> dict:
    """Answer a question, showing each analysis and the reply as they arrive."""
    status = st.status("Flint is thinking…", expanded=True)
    reply = st.empty()

    def on_step(step) -> None:
        status.markdown(f"✓ {step_label(step.tool, step.args)}")

    def on_text(text: str) -> None:
        reply.markdown(_chat_html(text + " ▍"), unsafe_allow_html=True)

    def on_retry() -> None:
        reply.empty()
        status.markdown("• That model is busy, trying another…")

    try:
        ans = ask_flint(question, LLM_CONFIG, view=view, scope=_scope(view), history=_history(), on_step=on_step, on_text=on_text, on_retry=on_retry)
    except FlintUnavailable as exc:
        return {"role": "assistant", "content": f"**I couldn't answer that.** {exc}", "failed": True}
    except Exception:
        logging.getLogger("flint").exception("Answering failed")
        return {"role": "assistant", "content": "**I couldn't answer that.** Something went wrong on my side.", "failed": True}
    return {"role": "assistant", "content": ans.text, "artifacts": ans.artifacts, "trace": ans.trace, "suggestions": ans.suggestions, "note": ans.note, "duration_ms": ans.duration_ms}


def _show_latest(turns: int) -> None:
    """Bring the newest question to the top of the page, so its answer reads from the start."""
    st.html(
        f"""<script>/* {turns} */ setTimeout(() => {{
          const asked = [...document.querySelectorAll(".askf-user")].pop();
          if (asked) asked.scrollIntoView({{block: "start", behavior: "smooth"}});
        }}, 250);</script>""",
        unsafe_allow_javascript=True,
    )


def _show_top(moves: int) -> None:
    """Start a newly opened page at its top, not where the last one was scrolled to."""
    st.html(
        f"""<script>/* {moves} */ document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0);</script>""",
        unsafe_allow_javascript=True,
    )


def _picks(options: list[str], key: str, width: str = "stretch") -> None:
    for i, prompt in enumerate(options):
        st.button(prompt, key=f"pick_{key}_{i}", on_click=_enqueue, args=(prompt,), disabled=CANT_ASK, width=width)


def _bot_head() -> None:
    st.markdown(f'<div class="askf-bot-head"><div class="flint-spark"></div><span>{ASSISTANT_NAME}</span></div>', unsafe_allow_html=True)


def _render_answer(m: dict, idx: int) -> None:
    _bot_head()
    st.markdown(_chat_html(m["content"]), unsafe_allow_html=True)
    if m.get("note"):
        st.markdown(f'<div class="askf-note">{html.escape(m["note"])}</div>', unsafe_allow_html=True)
    for j, art in enumerate(m.get("artifacts") or []):
        if art.chart is not None:
            with st.container(key=f"askf_chart_{idx}_{j}"):
                st.markdown(f'<div class="askf-art-title">{html.escape(art.title)}</div>', unsafe_allow_html=True)
                st.plotly_chart(art.chart, width="stretch", config=CHART_CFG, theme=None, key=f"askf_plot_{idx}_{j}")
        if art.table is not None and not art.table.empty:
            with st.expander("Data table"):
                st.dataframe(art.table, width="stretch", hide_index=True, key=f"askf_table_{idx}_{j}")
    trace = m.get("trace") or []
    if trace:
        with st.expander(f"How I worked this out · {len(trace)} step{'s' if len(trace) != 1 else ''}, {(m.get('duration_ms') or 0) / 1000:.0f} s"):
            for n, step in enumerate(trace, 1):
                st.markdown(f'<div class="trace-step"><strong>{n}. {html.escape(step_label(step.tool, step.args))}</strong><br/>{html.escape(step.summary)}</div>', unsafe_allow_html=True)


def _ask_menu(view: View) -> None:
    with st.popover("What can I ask?", icon=":material/lightbulb:", type="tertiary"):
        for group, prompts in _library(view.month).items():
            st.markdown(f"**{group}**")
            for col, i in zip(st.columns(2, gap="small"), range(2)):
                with col:
                    _picks(prompts[i : i + 1], f"menu_{group}_{i}")
        st.markdown(
            f"**Figures you can ask about**  \n{_capital(', '.join(m.label for k, m in METRICS.items() if not k.startswith('uses_')))}. "
            f"Also the use of {', '.join(n.lower() for n in FEATURE_NAMES.values())}.\n\n"
            f"**Ways to split them**  \n{_capital(', '.join(one for one, _ in DIMENSIONS.values()))}.\n\n"
            "**Not in this data**  \nMarketing spend, songs and artists, support tickets, app speed and crashes."
        )


def _filters() -> None:
    """What the figures and the answers cover. Shown once per page, in the message box or above the dashboard."""
    options = months()[:0:-1]  # Newest first, without the first month, which has nothing to compare with.
    with st.container(key="flint_filters", horizontal=True, gap="small"):
        st.selectbox("Month", options, format_func=period_name, key="filter_month", disabled=BUSY, label_visibility="collapsed", width=158)
        for (dim, everyone), width in zip(FILTERS.items(), (130, 144, 180)):
            st.selectbox(DIMENSIONS[dim][0], [everyone, *dimension_values(dim)], key=f"filter_{dim}", disabled=BUSY, label_visibility="collapsed", width=width)
        if _view().filters:
            st.button("Clear", key="clear_filters", icon=":material/close:", on_click=_clear_filters, disabled=BUSY, type="tertiary", help="Remove the device, country and sign-up source filters")


def _composer(placeholder: str, *, filters: bool = True) -> None:
    with st.container(key="askf_composer"):
        if filters and not BUSY and _asked() and _asked()[-1]["view"] != _view():
            with st.container(key="askf_changed", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.markdown(f"Now set to **{_view().name}**. The answers above haven't changed.")
                st.button("Ask the last question again", key="ask_again", icon=":material/refresh:", on_click=_ask_again, disabled=CANT_ASK)
        st.chat_input(placeholder, key="askf_input", on_submit=_submit_input, disabled=CANT_ASK)
        if filters:
            _filters()


def _headline(view: View, key: str) -> None:
    """The month's most important change, with a way to ask about it."""
    news = brief(view.month)
    if not news:
        return
    question = _why(news["metric"], kpis(view.month, None, [news["metric"]])[news["metric"]], view.month)
    with st.container(key=f"flint_headline_{key}"):
        st.markdown(
            f'<div class="flint-label"><i></i>{period_name(view.month).split()[0]}\'s biggest change{", all listeners" if view.filters else ""}</div><div class="flint-headline">{html.escape(news["headline"])}</div>'
            f'<div class="flint-detail">{html.escape(news["detail"])}</div>', unsafe_allow_html=True)
        st.button("Ask why", key="ask_headline", icon=":material/arrow_forward:", icon_position="right", on_click=_enqueue,
                  args=(question + (" Look at all listeners." if view.filters else ""),), disabled=CANT_ASK, help=question)


def _change(figure: dict[str, Any]) -> str:
    arrow = "" if not figure["change"] else "▲ " if figure["change"] > 0 else "▼ "
    return f'<span class="{figure["verdict"].replace(" ", "-")}">{arrow}{_capital(figure["change_shown"])}</span>'


def _glance(view: View, figures: dict[str, dict[str, Any]]) -> None:
    """The key figures beside the first question, with a year of listeners drawn like an equaliser."""
    with st.container(key="flint_glance"):
        active = _listeners(view)
        top = active.max() or 1
        levels = "".join(f'<i style="height:{max(6, v / top * 100):.0f}%" title="{period_name(k)}: {v:,.0f}"></i>' for k, v in active.items())
        rows = "".join(f'<div class="flint-row"><span>{_capital(figures[m]["label"])}</span><strong>{figures[m]["shown"]}</strong>{_change(figures[m])}</div>' for m in KPI_TILES)
        st.markdown(f'<div class="flint-label">Active listeners, last 12 months</div><div class="flint-levels">{levels}</div>{rows}', unsafe_allow_html=True)
        st.button("Open the dashboard", key="open_dashboard", icon=":material/monitoring:", on_click=_go, args=(DASHBOARD,), width="stretch")


def _home(view: View, figures: dict[str, dict[str, Any]]) -> None:
    name = period_name(view.month).split()[0]
    movers = [m for m in ("conversion", "cancellation", "retention") if figures[m]["change"]]
    movers.sort(key=lambda m: (figures[m]["verdict"] != "worse", -abs(figures[m]["change"])))
    segment = next(iter(view.filters.values()), None)
    cards = [
        ("Explain", ":material/query_stats:", _why(movers[0], figures[movers[0]], view.month) if movers else f"Summarise {name} for me"),
        ("Compare", ":material/compare_arrows:", f"How does {segment[0]} compare with everyone?" if segment else "Compare Android and iPhone"),
        ("Decide", ":material/target:", "Where should we focus to get more upgrades?"),
        ("Present", ":material/auto_awesome_mosaic:", f"Create an infographic for {name}"),
    ]
    main, side = st.columns([2.35, 1], gap="large")
    with main, st.container(key="flint_hero"):
        st.markdown(
            f'<div class="flint-pill"><div class="flint-spark"></div>{ASSISTANT_NAME}, your AI analyst</div><div class="flint-hello">What do you want to know <em>about your listeners?</em></div>'
            '<p class="flint-intro">Ask Flint in plain words. It finds what changed and where, then shows you the charts. This demo covers a made-up music app, with simulated data.</p>',
            unsafe_allow_html=True)
        _no_key()
        _composer("Why did upgrades drop on Android?")
        for pair in (cards[:2], cards[2:]):
            for col, (title, icon, question) in zip(st.columns(2, gap="small"), pair):
                col.button(f"**{title}** {question}", key=f"card_{title}", icon=icon, on_click=_enqueue, args=(question,), disabled=CANT_ASK, width="stretch")
    with side:
        _headline(view, "side")
        _glance(view, figures)


def _no_key() -> None:
    if LLM_CONFIG is None:
        st.info("Flint needs a language model key. Add `GEMINI_API_KEY` to `.streamlit/secrets.toml`, then restart the app.", icon=":material/key:")


def _conversation() -> None:
    msgs = st.session_state.messages
    with st.container(key="flint_thread"):
        for i, m in enumerate(msgs):
            if m["role"] == "user":
                st.markdown(f'<div class="askf-user"><div>{html.escape(m["content"])}</div><span>{html.escape(m["view"].name)}</span></div>', unsafe_allow_html=True)
                continue
            _render_answer(m, i)
            if i != len(msgs) - 1:
                continue
            if m.get("failed"):
                st.button("Try again", key=f"askf_retry_{i}", icon=":material/refresh:", on_click=_retry)
                continue
            with st.container(key="askf_next", horizontal=True, gap="small"):
                # Only offered for data answers, and once per finding.
                if m.get("trace") and msgs[i - 1]["content"] != DIG_DEEPER:
                    st.button("Dig deeper", key=f"askf_dig_{i}", icon=":material/zoom_in:", on_click=_enqueue, args=(DIG_DEEPER,), help="Split this finding in other ways, such as by country or age")
                _picks(m.get("suggestions") or [], f"next_{i}", "content")
        _show_latest(len(msgs))
        live = st.container(key="askf_live") if BUSY else None
    # The message box comes before the answer is worked out, so that it stays on screen meanwhile.
    _composer(f"Ask {ASSISTANT_NAME} a follow-up")
    if live:
        with live:
            _bot_head()
            answer = _answer(st.session_state.pending_q, msgs[-1]["view"])
            # Kept until now, so that an interrupted answer starts again rather than getting lost.
            st.session_state.pop("pending_q", None)
            msgs.append(answer)
            st.rerun()


# ---------------------------------------------------------------- dashboard


def _listeners(view: View) -> Any:
    history = measure(select(view.filters), "active", ["period"])["value"]
    return history[history.index <= view.month].tail(12)


def _ask(question: str, key: str) -> None:
    st.button("Ask", key=f"ask_{key}", icon=":material/arrow_forward:", icon_position="right", on_click=_enqueue, args=(question,), disabled=CANT_ASK, help=question, type="tertiary")


def _card(title: str, key: str, question: str, fig: Any) -> None:
    with st.container(key=f"flint_card_{key}"):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.markdown(f'<div class="flint-card-title">{title}</div>', unsafe_allow_html=True)
            _ask(question, key)
        st.plotly_chart(fig, width="stretch", config={**CHART_CFG, "displayModeBar": False}, theme=None, key=f"plot_{key}")


def _dashboard(view: View, figures: dict[str, dict[str, Any]]) -> None:
    month, filters = view.month, view.filters
    with st.container(key="flint_board_head", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.markdown(f'<div class="flint-title">How {period_name(month).split()[0]} went</div>', unsafe_allow_html=True)
        _filters()
    _no_key()
    if not figures["active"]["size"]:
        st.info("Nobody matches these filters. Try removing one.")
    else:
        with st.container(key="flint_kpis"):
            for tile, metric in zip(st.columns(len(KPI_TILES), gap="small"), KPI_TILES):
                f = figures[metric]
                with tile, st.container(key=f"flint_kpi_{metric}"):
                    st.markdown(f'<div class="flint-kpi" title="{html.escape(_capital(METRICS[metric].meaning))}"><span>{_capital(f["label"])}</span><strong>{f["shown"]}</strong>{_change(f)}</div>', unsafe_allow_html=True)
                    _ask(_why(metric, f, month), metric)
        _headline(view, "wide")
        curves = retention_curves(filters, cohorts=99)
        cards = [
            ("Active listeners by month", "growth", "What is behind the growth in active listeners?", charts.line("active", _listeners(view), height=270)),
            ("From free to paid", "funnel", "Where do free listeners stop before upgrading, and what changed?", charts.funnel(upgrade_funnel(month, filters), height=270)),
            ("Listeners who stay, by sign-up month", "curves", "Are new listeners staying longer than before?", charts.retention(curves[curves.index <= month].tail(7), height=290)),
            ("Features used, share of listeners", "features", "Which features do paying listeners use more than free ones?", charts.features(feature_use(month, filters), height=290)),
        ]
        for pair in (cards[:2], cards[2:]):
            for col, card in zip(st.columns(2, gap="medium"), pair):
                with col:
                    _card(*card)
    _composer(f"Ask {ASSISTANT_NAME} about this dashboard", filters=False)


def _about() -> None:
    with st.popover("About this data", icon=":material/info:", type="tertiary"):
        st.markdown(
            f"""
**The product.** A made-up music streaming app with a free plan and Premium at ${PRICE} a month.

**The data is simulated.** No real people or company are behind it. A new month is added at the start of each month, and some months contain a problem or a success for Flint to find.

**What the figures mean**
{chr(10).join(f"- **{_capital(METRICS[k].label)}:** {METRICS[k].meaning}." for k in KPI_TILES)}

**How answers are made.** An AI model picks the analyses and writes the reply. The figures come from calculations on the data. It can still misread a result, so check the data table before you rely on one.

**Privacy.** Your questions go to the AI provider{f" ({LLM_CONFIG.provider})" if LLM_CONFIG else ""}, so don't enter anything confidential.
"""
        )


# ---------------------------------------------------------------- page

st.session_state.setdefault("messages", [])
st.session_state.setdefault("page", CHAT)
BUSY = "pending_q" in st.session_state
CANT_ASK = BUSY or LLM_CONFIG is None

page, chatting = st.session_state.page, bool(st.session_state.messages)
with st.container(key="flint_bar", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.markdown(f'<div class="flint-brand"><div class="flint-logo"><i></i><i></i><i></i><i></i></div>{PRODUCT_NAME}</div>', unsafe_allow_html=True)
    with st.container(key="flint_tabs", horizontal=True, gap=None, width="content"):
        for tab in (CHAT, DASHBOARD):
            st.button(tab, key=f"tab_{tab}", type="primary" if tab == page else "tertiary", on_click=_go, args=(tab,), disabled=BUSY)
    with st.container(key="flint_tools", horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small", width="content"):
        if chatting:
            st.button("New chat", key="new_chat", icon=":material/add:", on_click=_new_chat)
        _ask_menu(_view())
        _about()

current = _view()
if page == CHAT and chatting:
    _conversation()
else:
    shown = kpis(current.month, current.filters, KPI_TILES)
    (_home if page == CHAT else _dashboard)(current, shown)
    if st.session_state.get("moves"):
        _show_top(st.session_state.moves)
