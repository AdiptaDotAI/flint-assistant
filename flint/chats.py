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
import threading
import time
from contextlib import closing
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from flint.agent import FlintUnavailable, LLMConfig, ask_flint
from flint.metrics import ROOT, latest_month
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
        question = question[:LONGEST]
        self.messages.append({"role": "user", "content": question, "view": self.now()})
        self.title = self.title or question
        self.updated = time.time()

    def edit(self, index: int, question: str) -> None:
        """Ask a question again in other words. What came after it was about the old one, so it goes."""
        old, question = self.messages[index], question[:LONGEST]
        self.title = question if self.title == old["content"] else self.title
        self.messages[index:] = [{**old, "content": question}]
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


def _unpack(m: dict[str, Any]) -> dict[str, Any]:
    if "view" in m:
        m["view"] = View(**m["view"])
    if "trace" in m:
        m["trace"] = [ToolStep(**s) for s in m["trace"]]
    if "artifacts" in m:
        m["artifacts"] = [Artifact(**{
            **a,
            "table": pd.DataFrame(**json.loads(a["table"])) if a["table"] else None,
            "chart": go.Figure(json.loads(a["chart"])) if a["chart"] else None,
        }) for a in m["artifacts"]]
    return m


def _db() -> Any:
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS chats (id TEXT PRIMARY KEY, visitor TEXT, title TEXT, view TEXT, messages TEXT, updated REAL)")
    db.execute("CREATE INDEX IF NOT EXISTS chats_by_visitor ON chats (visitor, updated)")
    db.execute("CREATE TABLE IF NOT EXISTS asked (visitor TEXT, at REAL)")
    return closing(db)


def save(chat: Chat) -> None:
    view = json.dumps({"month": chat.view.month, "filters": chat.view.filters})
    messages = json.dumps([_pack(m) for m in chat.messages], default=str)
    with _db() as db, db:
        db.execute("INSERT OR REPLACE INTO chats VALUES (?, ?, ?, ?, ?, ?)", (chat.id, chat.visitor, chat.title, view, messages, chat.updated))
        db.execute("DELETE FROM chats WHERE visitor = ? AND id NOT IN (SELECT id FROM chats WHERE visitor = ? ORDER BY updated DESC LIMIT ?)",
                   (chat.visitor, chat.visitor, KEPT))


def load(visitor: str, chat_id: str) -> Chat | None:
    """A visitor's own chat. Knowing the id of someone else's isn't enough to open it."""
    with _db() as db:
        row = db.execute("SELECT title, view, messages, updated FROM chats WHERE id = ? AND visitor = ?", (chat_id, visitor)).fetchone()
    if row is None:
        return None
    return Chat(visitor, chat_id, row[0], View(**json.loads(row[1])), [_unpack(m) for m in json.loads(row[2])], row[3])


def listing(visitor: str) -> list[tuple[str, str, float]]:
    """Id, title and time of each chat, newest first."""
    with _db() as db:
        return db.execute("SELECT id, title, updated FROM chats WHERE visitor = ? ORDER BY updated DESC", (visitor,)).fetchall()


def rename(visitor: str, chat_id: str, title: str) -> None:
    if job := running(visitor, chat_id):
        job.chat.title = title
    with _db() as db, db:
        db.execute("UPDATE chats SET title = ? WHERE id = ? AND visitor = ?", (title, chat_id, visitor))


def delete(visitor: str, chat_id: str) -> None:
    if job := running(visitor, chat_id):
        job.stop(keep=False)
    with _db() as db, db:
        db.execute("DELETE FROM chats WHERE id = ? AND visitor = ?", (chat_id, visitor))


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
    with _db() as db:
        return _count(db, visitor, config)


def _spend(visitor: str, config: LLMConfig) -> str:
    """Count a question, or say why it can't be asked. Done in one go, so that asking twice at once can't pass the limit."""
    with _db() as db, db:
        db.execute("BEGIN IMMEDIATE")
        if message := _count(db, visitor, config).message:
            return message
        db.execute("DELETE FROM asked WHERE at <= ?", (time.time() - DAY_S,))
        db.execute("INSERT INTO asked VALUES (?, ?)", (visitor, time.time()))
    return ""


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
                save(self.chat)
            _jobs.pop(self.chat.id, None)
            self.done = True

    def stop(self, keep: bool = True) -> None:
        self._finish({"role": "assistant", "content": STOPPED, "failed": True}, keep)

    def run(self) -> None:
        asked = self.chat.asked()[-1]
        try:
            ans = ask_flint(
                asked["content"], self.config, view=asked["view"], scope=self.chat.scope(), history=self.chat.history(),
                on_step=lambda step: self._tell("step", step), on_text=lambda text: self._tell("text", text), on_retry=lambda: self._tell("retry"),
            )
            message = {"role": "assistant", "content": ans.text, "artifacts": ans.artifacts, "trace": ans.trace, "suggestions": ans.suggestions,
                       "note": ans.note, "duration_ms": ans.duration_ms}
        except _Stop:
            return
        except FlintUnavailable as exc:
            message = {"role": "assistant", "content": f"**I couldn't answer that.** {exc}", "failed": True}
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
