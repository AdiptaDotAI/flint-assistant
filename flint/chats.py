"""Past chats, and the answers being worked on.

Chats are kept in data/chats.db, which git ignores, under a random id held in the visitor's browser. An answer is
worked out in the background, so it carries on while the user looks at something else.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import plotly.graph_objects as go

from flint import guard, plain
from flint.agent import FlintUnavailable, LLMConfig, ask_flint
from flint.metrics import DIMENSIONS, ROOT, dimension_values, latest_month, months
from flint.scope import Scope, View
from flint.tools import Artifact, ToolStep

DB_PATH = ROOT / "data" / "chats.db"
KEPT = 100  # Chats for each visitor. The oldest go first.
LONGEST = 4000  # Characters in a question.
DAY_S = 24 * 60 * 60
STOPPED = "**Stopped.** You ended this answer before it was finished."

logger = logging.getLogger("flint")


def new_id() -> str:
    return secrets.token_urlsafe(18)


def is_id(text: Any) -> bool:
    return isinstance(text, str) and re.fullmatch(r"[\w-]{20,64}", text) is not None


def _clean(question: str) -> tuple[str, list[str]]:
    """Private details are taken out before a question is saved or sent, so they never leave the page."""
    question, removed = guard.mask(question[: LONGEST * 2])
    return question[:LONGEST], removed


@dataclass
class Chat:
    visitor: str
    id: str = field(default_factory=new_id)
    title: str = ""
    view: View = field(default_factory=View)  # What it covers unless a question says otherwise. No month means the latest.
    messages: list[dict[str, Any]] = field(default_factory=list)
    updated: float = field(default_factory=time.time)

    def now(self) -> View:
        return View(self.view.month or latest_month(), self.view.filters)

    def asked(self) -> list[dict[str, Any]]:
        return [m for m in self.messages if m["role"] == "user"]

    def ask(self, question: str) -> None:
        question, removed = _clean(question)
        self.messages.append({"role": "user", "content": question, "view": self.now(), "removed": removed})
        self.title = self.title or question
        self.updated = time.time()

    def edit(self, index: int, question: str) -> None:
        """Ask a question again in other words. What came after it was about the old one, so it goes."""
        old = self.messages[index]
        question, removed = _clean(question)
        self.title = question if self.title == old["content"] else self.title
        self.messages[index:] = [{**old, "content": question, "removed": removed}]
        self.updated = time.time()

    def scope(self) -> Scope:
        """What the user has said since the view last changed. Anything before that no longer applies."""
        asked, view, since = self.asked(), self.asked()[-1]["view"], []
        for m in reversed(asked):
            if m["view"] != view:
                break
            since.append(m["content"])
        return Scope(view, said=" ".join(since), moved=len(since) < len(asked))

    def history(self) -> list[tuple[str, str]]:
        """Answered question and reply pairs, oldest first, with what each covered."""
        return [
            (f"{q['content']} (On screen: {q['view'].name})", a["content"])
            for q, a in zip(self.messages, self.messages[1:])
            if q["role"] == "user" and a["role"] == "assistant" and not a.get("failed")
        ]


# ---------------------------------------------------------------- storage


def _pack(m: dict[str, Any]) -> dict[str, Any]:
    out = dict(m)
    if "view" in m:
        out["view"] = {"month": m["view"].month, "filters": m["view"].filters}
    if "trace" in m:
        out["trace"] = [vars(s) for s in m["trace"]]
    if "artifacts" in m:
        out["artifacts"] = [{
            "title": a.title, "call": a.call, "visual": a.visual,
            "table": a.table.to_json(orient="split") if a.table is not None else None,
            "chart": a.chart.to_json() if a.chart is not None else None,
        } for a in m["artifacts"]]
    return out


def _view(saved: dict[str, Any]) -> View:
    """A saved view, without any month or filter value that the data no longer has."""
    filters = {d: kept for d, values in (saved.get("filters") or {}).items() if d in DIMENSIONS and (kept := [v for v in values if v in dimension_values(d)])}
    return View(saved.get("month") if saved.get("month") in months() else None, filters)


def _unpack(m: dict[str, Any]) -> dict[str, Any]:
    if "view" in m:
        m["view"] = _view(m["view"])
    if "trace" in m:
        m["trace"] = [ToolStep(**s) for s in m["trace"]]
    if "artifacts" in m:
        m["artifacts"] = [Artifact(**{
            **a,
            "table": pd.DataFrame(**json.loads(a["table"])) if a["table"] else None,
            "chart": go.Figure(json.loads(a["chart"])) if a["chart"] else None,
        }) for a in m["artifacts"]]
    return m


_spare: Path | None = None  # Where chats go when the usual file can't be used. It is lost when the computer cleans up.
_mending = threading.Lock()


def saving() -> bool:
    """Whether chats will still be there after a restart."""
    return _spare is None


def _db() -> Any:
    db = sqlite3.connect(_spare or DB_PATH, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS chats (id TEXT PRIMARY KEY, visitor TEXT, title TEXT, view TEXT, messages TEXT, updated REAL)")
    db.execute("CREATE INDEX IF NOT EXISTS chats_by_visitor ON chats (visitor, updated)")
    db.execute("CREATE TABLE IF NOT EXISTS asked (visitor TEXT, at REAL)")
    return closing(db)


def _mend(exc: Exception) -> None:
    """Make storage usable again: put a damaged file aside, or move to a temporary one if the disk can't be written to."""
    global _spare
    with _mending:
        try:
            with _db() as db, db:
                db.execute("INSERT INTO asked VALUES ('', 0)")
                db.execute("DELETE FROM asked WHERE visitor = ''")
            return  # Another visitor's request has already mended it.
        except sqlite3.DatabaseError:
            pass
        logger.error("Saved chats can't be used: %s", exc)
        if _spare is None and any(sign in str(exc) for sign in ("not a database", "malformed")):
            try:
                DB_PATH.rename(DB_PATH.with_name(f"{DB_PATH.name}.damaged-{int(time.time())}"))
                return
            except OSError:
                pass
        _spare = Path(tempfile.mkdtemp(prefix="flint-")) / DB_PATH.name


def _using(work: Callable[[Any], Any]) -> Any:
    """Run something on the database. If the file is damaged or can't be written to, mend that and try again."""
    for attempt in range(3):
        try:
            with _db() as db, db:
                return work(db)
        except sqlite3.DatabaseError as exc:
            broken = isinstance(exc, sqlite3.OperationalError) or type(exc) is sqlite3.DatabaseError
            if attempt == 2 or not broken or "locked" in str(exc):
                raise
            _mend(exc)


def save(chat: Chat) -> None:
    view = json.dumps({"month": chat.view.month, "filters": chat.view.filters})
    messages = json.dumps([_pack(m) for m in chat.messages], default=str)

    def work(db: Any) -> None:
        db.execute("INSERT OR REPLACE INTO chats VALUES (?, ?, ?, ?, ?, ?)", (chat.id, chat.visitor, chat.title, view, messages, chat.updated))
        db.execute("DELETE FROM chats WHERE visitor = ? AND id NOT IN (SELECT id FROM chats WHERE visitor = ? ORDER BY updated DESC LIMIT ?)",
                   (chat.visitor, chat.visitor, KEPT))

    _using(work)


def load(visitor: str, chat_id: str) -> Chat | None:
    """A visitor's own chat. Knowing the id of someone else's isn't enough to open it."""
    row = _using(lambda db: db.execute("SELECT title, view, messages, updated FROM chats WHERE id = ? AND visitor = ?", (chat_id, visitor)).fetchone())
    if row is None:
        return None
    try:
        messages = [_unpack(m) for m in json.loads(row[2])]
        return Chat(visitor, chat_id, row[0], _view(json.loads(row[1])), messages, row[3]) if messages else None
    except Exception:  # Saved by another version of Flint, or damaged.
        logger.exception("A saved chat can't be read")
        return None


def listing(visitor: str) -> list[tuple[str, str, float]]:
    """Id, title and time of each chat, newest first."""
    return _using(lambda db: db.execute("SELECT id, title, updated FROM chats WHERE visitor = ? ORDER BY updated DESC", (visitor,)).fetchall())


def rename(visitor: str, chat_id: str, title: str) -> None:
    if job := running(visitor, chat_id):
        job.chat.title = title
    _using(lambda db: db.execute("UPDATE chats SET title = ? WHERE id = ? AND visitor = ?", (title, chat_id, visitor)))


def delete(visitor: str, chat_id: str) -> None:
    if job := running(visitor, chat_id):
        job.stop(keep=False)
    _using(lambda db: db.execute("DELETE FROM chats WHERE id = ? AND visitor = ?", (chat_id, visitor)))


# ---------------------------------------------------------------- limits
# Questions are counted apart from chats, so that deleting a chat doesn't give any back. A visitor who clears their
# cookies starts again at nought, which is why there is a limit for everyone together as well.


@dataclass(frozen=True)
class Allowance:
    left: int | None  # Questions this visitor can still ask. None means no limit.
    message: str = ""  # Why they can't ask one now.


def _wait(seconds: float) -> str:
    hours, minutes = round(seconds / 3600), max(1, round(seconds / 60))
    return f"in about {hours} hour{'s' if hours != 1 else ''}" if minutes > 59 else f"in about {minutes} minute{'s' if minutes != 1 else ''}"


def _count(db: Any, visitor: str, config: LLMConfig) -> Allowance:
    now, lefts = time.time(), []
    for limit, where, who, full in (
        (config.per_visitor, "AND visitor = ?", (visitor,), "You've used all of today's questions ({limit})."),
        (config.per_day, "", (), "Flint has answered all the questions it can today."),
    ):
        if not limit:
            continue
        times = [at for (at,) in db.execute(f"SELECT at FROM asked WHERE at > ? {where} ORDER BY at DESC LIMIT ?", (now - DAY_S, *who, limit))]
        if len(times) == limit:
            return Allowance(0, f"{full.format(limit=limit)} You can ask again {_wait(times[-1] + DAY_S - now)}.")
        lefts.append(limit - len(times))
    return Allowance(min(lefts, default=None))


def allowance(visitor: str, config: LLMConfig) -> Allowance:
    return _using(lambda db: _count(db, visitor, config))


def _spend(visitor: str, config: LLMConfig) -> str:
    """Count a question, or say why it can't be asked. Done in one go, so that asking twice at once can't pass the limit."""
    def work(db: Any) -> str:
        db.execute("BEGIN IMMEDIATE")
        if message := _count(db, visitor, config).message:
            return message
        db.execute("DELETE FROM asked WHERE at <= ?", (time.time() - DAY_S,))
        db.execute("INSERT INTO asked VALUES (?, ?)", (visitor, time.time()))
        return ""

    return _using(work)


def _refund(visitor: str) -> None:
    """Give back the last question, because no model did any work on it."""
    _using(lambda db: db.execute("DELETE FROM asked WHERE rowid = (SELECT MAX(rowid) FROM asked WHERE visitor = ?)", (visitor,)))


# ---------------------------------------------------------------- answers being worked on


class _Stop(Exception):
    pass


class Job:
    """One answer, worked out in the background. `events` is everything to show so far, for whoever is watching."""

    def __init__(self, chat: Chat, config: LLMConfig) -> None:
        self.chat, self.config = chat, config
        self.events: list[tuple[str, Any]] = []
        self.started = time.time()
        self.done = False
        self._lock = threading.Lock()

    def _tell(self, kind: str, value: Any = None) -> None:
        if self.done:
            raise _Stop
        self.events.append((kind, value))

    def _finish(self, message: dict[str, Any], keep: bool = True) -> None:
        with self._lock:
            if self.done:
                return
            if keep:
                self.chat.messages.append(message)
                self.chat.updated = time.time()
                try:
                    save(self.chat)
                except sqlite3.Error:  # The answer is still worth showing.
                    logger.exception("An answer couldn't be saved")
            _jobs.pop(self.chat.id, None)
            self.done = True

    def stop(self, keep: bool = True) -> None:
        self._finish({"role": "assistant", "content": STOPPED, "failed": True}, keep)

    def _without_ai(self, asked: dict[str, Any]) -> dict[str, Any] | None:
        """The figures a question needs, worked out without a model."""
        self._tell("plain")
        try:
            ans = plain.answer(asked["content"], self.chat.scope(), on_step=lambda step: self._tell("step", step))
        except _Stop:
            raise
        except Exception:
            logger.exception("Answering without AI failed")
            return None
        return ans and {"role": "assistant", "content": ans.text, "artifacts": ans.artifacts, "trace": ans.trace, "note": ans.note, "duration_ms": ans.duration_ms, "plain": True}

    def run(self) -> None:
        try:
            self._run()
        except _Stop:
            pass
        except Exception:
            logger.exception("Answering failed")
            self._finish({"role": "assistant", "content": "**I couldn't answer that.** Something went wrong on my side.", "failed": True})

    def _run(self) -> None:
        asked = self.chat.asked()[-1]
        try:
            ans = ask_flint(
                asked["content"], self.config, view=asked["view"], scope=self.chat.scope(), history=self.chat.history(),
                on_step=lambda step: self._tell("step", step), on_text=lambda text: self._tell("text", text), on_retry=lambda: self._tell("retry"),
            )
            message = {"role": "assistant", "content": ans.text, "artifacts": ans.artifacts, "trace": ans.trace, "suggestions": ans.suggestions,
                       "note": ans.note, "duration_ms": ans.duration_ms}
        except _Stop:
            raise
        except FlintUnavailable as exc:
            if exc.free:
                _refund(self.chat.visitor)
            message = self._without_ai(asked) or {"role": "assistant", "content": f"**I couldn't answer that.** {exc}", "failed": True}
        except Exception:
            logger.exception("Answering failed")
            message = {"role": "assistant", "content": "**I couldn't answer that.** Something went wrong on my side.", "failed": True}
        self._finish(message)


_jobs: dict[str, Job] = {}


def start(chat: Chat, config: LLMConfig) -> None:
    save(chat)
    job = _jobs[chat.id] = Job(chat, config)
    if message := _spend(chat.visitor, config):
        job._finish({"role": "assistant", "content": f"**I can't answer that yet.** {message}", "failed": True})
        return
    threading.Thread(target=job.run, daemon=True).start()


def running(visitor: str, chat_id: str | None = None) -> Any:
    """The job for one chat, or the ids of every chat being answered."""
    mine = {k: j for k, j in list(_jobs.items()) if j.chat.visitor == visitor}
    return mine.get(chat_id) if chat_id else set(mine)
