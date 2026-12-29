"""Checks on what goes to the AI model and what comes back. They are plain code, so a model can't be talked out of them."""

from __future__ import annotations

import re

# ---------------------------------------------------------------- before a question is sent

_CARD = r"(?<![\d.,])\d(?:[ -]?\d){12,18}(?![\d,]|\.\d)"
PRIVATE = [
    ("an email address", "[email removed]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("a key or password", "[key removed]", re.compile(r"\b(?:AIza|AQ\.|sk-|gsk_|gh[pousr]_|github_pat_|xox[abp]-|AKIA)[\w.-]{12,}")),
    ("a card number", "[card number removed]", re.compile(_CARD)),
    ("an ID number", "[ID number removed]", re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])")),
    ("a phone number", "[phone number removed]", re.compile(r"(?<![\w+])\+\d(?:[ ().-]{0,2}\d){8,14}(?!\d)")),
]


def _is_card(text: str) -> bool:
    """The check digit that real card numbers have, so that a long figure isn't taken for one."""
    digits = [int(c) for c in reversed(text) if c.isdigit()]
    return sum(d if i % 2 == 0 else sum(divmod(d * 2, 10)) for i, d in enumerate(digits)) % 10 == 0


def mask(text: str) -> tuple[str, list[str]]:
    """The text without private details, and what was taken out."""
    removed = []
    for what, instead, pattern in PRIVATE:
        def swap(m: re.Match[str], what: str = what, instead: str = instead) -> str:
            if what == "a card number" and not _is_card(m.group()):
                return m.group()
            removed.append(what)
            return instead
        text = pattern.sub(swap, text)
    return text, list(dict.fromkeys(removed))


# ---------------------------------------------------------------- before a reply is shown

DOWN = {"fell", "dropped", "declined", "decreased", "down"}
_WAY = r"\b(?:fell|dropped|declined|decreased|down|rose|grew|increased|climbed|up)\b"
_MOVE = re.compile(rf"({_WAY})(?:(?!{_WAY})[^.\n%])*?\bfrom \$?(\d[\d.,]*)%? to \$?(\d[\d.,]*)", re.I)


def backwards(text: str) -> list[str]:
    """Changes whose words disagree with their figures, such as "fell from 4% to 5%"."""
    out = []
    for m in _MOVE.finditer(text.replace("*", "")):
        before, after = (float(m.group(i).replace(",", "").rstrip(".")) for i in (2, 3))
        if before != after and (m.group(1).lower() in DOWN) != (after < before):
            out.append(m.group(0))
    return out


def _runs(text: str, length: int) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z']+", text.lower())
    return {tuple(words[i : i + length]) for i in range(len(words) - length + 1)}


def repeats(text: str, secret: str, length: int = 12) -> bool:
    """Whether the text copies a run of words from something that should stay private."""
    return not _runs(text, length).isdisjoint(_runs(secret, length))
