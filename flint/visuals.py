"""Drawings for the home page, the monthly story and the infographic.

Each is an SVG designed about 360 wide, so its text stays readable on a phone and it can grow on a bigger screen.
Colours come from the page's CSS, so they follow light and dark by themselves.
"""

from __future__ import annotations

import html
from typing import Any

Steps = list[dict[str, Any]]


def _svg(width: float, height: float, body: str, name: str = "", place: str = "") -> str:
    label = f'role="img" aria-label="{html.escape(name)}"' if name else 'aria-hidden="true"'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" {place} class="viz" {label}>{body}</svg>'


def text(x: float, y: float, words: str, size: float = 12, ink: str = "ink", anchor: str = "start", weight: int = 500) -> str:
    return f'<text x="{x:g}" y="{y:g}" class="v-{ink}" font-size="{size:g}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(words)}</text>'


def wrap(words: str, width: int) -> list[str]:
    lines = [""]
    for word in words.split():
        if lines[-1] and len(lines[-1]) + len(word) + 1 > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def _box(x: float, y: float, w: float, h: float, ink: str, radius: float = 6, extra: str = "") -> str:
    return f'<rect x="{x:g}" y="{y:g}" width="{max(w, 0):g}" height="{max(h, 0):g}" rx="{min(radius, w / 2, h / 2):g}" class="v-{ink}" {extra}/>'


def spark(values: list[float | None], ink: str = "blue", name: str = "") -> str:
    """A trend without axes. Its height shows the shape, not the size, so figures always go beside it."""
    known = [(i, v) for i, v in enumerate(values) if v is not None and v == v]
    if len(known) < 2:
        return ""
    low, high = min(v for _, v in known), max(v for _, v in known)
    at = [(6 + i / (len(values) - 1) * 148, 42 - (v - low) / ((high - low) or 1) * 34) for i, v in known]
    line = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in at)
    x, y = at[-1]
    return _svg(160, 50, f'<path d="{line}" class="v-line v-{ink}-line" pathLength="1"/><circle cx="{x:.1f}" cy="{y:.1f}" r="4" class="v-{ink}"/>', name)


def levels(values: list[float], first: str, last: str, shown: tuple[str, str], name: str = "") -> str:
    """Growth as rising bars, with the first and last labelled."""
    top, n = max(values) or 1, len(values)
    step = 340 / n
    body = "".join(_box(10 + i * step, 170 - v / top * 130, step - 6, v / top * 130, "blue" if i == n - 1 else "soft", 5, f'style="--i:{i}" data-rise=""') for i, v in enumerate(values))
    body += text(10, 170 - values[0] / top * 130 - 9, shown[0], 13, "muted") + text(350 - 6, 170 - values[-1] / top * 130 - 9, shown[1], 16, "ink", "end", 700)
    body += text(10, 190, first, 12, "muted") + text(344, 190, last, 12, "muted", "end")
    return _svg(360, 200, body, name)


def shift(before: float, now: float, shown: tuple[str, str], months: tuple[str, str], ink: str, name: str = "") -> str:
    """Two bars from zero: how it was, and how it is."""
    top = max(before, now) or 1
    body = ""
    for x, v, label, month, fill in ((50, before, shown[0], months[0], "soft"), (195, now, shown[1], months[1], ink)):
        h = v / top * 118
        body += _box(x, 170 - h, 115, h, fill, 10, 'data-rise=""')
        body += text(x + 57.5, 170 - h - 10, label, 22, "ink" if fill != "soft" else "muted", "middle", 700) + text(x + 57.5, 190, month, 13, "muted", "middle")
    return _svg(360, 200, body, name)


def river(steps: Steps, name: str = "") -> str:
    """How many carry on from each step to the next, as a stream that narrows. Heights are to scale."""
    n, start = len(steps), max(steps[0]["count"], 1)
    wide = 360 / n
    half = [max(s["count"] / start * 62, 0.8) for s in steps]
    mid, body = 70, ""
    for i in range(n):
        x0, x1, h0 = i * wide, (i + 1) * wide, half[i]
        h1 = half[i + 1] if i + 1 < n else h0
        flat = x0 + wide * 0.62 if i + 1 < n else x1
        bend = (flat + x1) / 2
        body += (f'<path class="v-step{i * 3 // max(n - 1, 1)}" d="M{x0:.1f} {mid - h0:.1f} L{flat:.1f} {mid - h0:.1f} C{bend:.1f} {mid - h0:.1f} {bend:.1f} {mid - h1:.1f} {x1:.1f} {mid - h1:.1f} '
                 f'L{x1:.1f} {mid + h1:.1f} C{bend:.1f} {mid + h1:.1f} {bend:.1f} {mid + h0:.1f} {flat:.1f} {mid + h0:.1f} L{x0:.1f} {mid + h0:.1f} Z"/>')
    for i, s in enumerate(steps):
        x = i * wide + 4
        body += text(x, 160, f"{s['count']:,}", 17, "ink", weight=700)
        body += text(x, 175, f"{s['share_of_previous_step']:.0%} went on", 10.5, "accent", weight=600) if i else text(x, 175, "Start here", 10.5, "accent", weight=600)
        for j, line in enumerate(wrap(s["step"], 14)[:3]):
            body += text(x, 190 + j * 13, line, 10.5, "muted")
    return _svg(360, 222, body, name)


def people(steps: Steps, name: str = "") -> str:
    """A hundred dots, coloured by how far each person got."""
    reached = [round(s["share_of_start"] * 100) for s in steps]
    body = ""
    for i in range(100):
        got = max(k for k, r in enumerate(reached) if i < r)
        body += f'<circle cx="{17 + i % 20 * 17.1:.1f}" cy="{12 + i // 20 * 18}" r="6" class="v-stage{got * 3 // max(len(steps) - 1, 1)}" style="--i:{i // 4}" data-pop=""/>'
    for k, s in enumerate(steps[1:], 1):
        y = 126 + (k - 1) * 21
        body += f'<circle cx="17" cy="{y - 4}" r="6" class="v-stage{k * 3 // max(len(steps) - 1, 1)}"/>' + text(32, y, f"{reached[k]}", 14, "ink", weight=700) + text(56, y, s["step"], 13, "muted")
    return _svg(360, 116 + 21 * (len(steps) - 1), body, name)


def rows(items: list[tuple[str, float, str]], ink: str = "blue", name: str = "") -> str:
    """Ranked bars from zero, with their names and figures."""
    top, body = max((v for _, v, _ in items), default=0) or 1, ""
    for i, (label, value, shown) in enumerate(items):
        y = i * 27
        body += text(0, y + 17, label if len(label) < 25 else label[:23] + "…", 12.5, "ink") + _box(150, y + 5, value / top * 165, 16, ink, 5, 'data-grow=""')
        body += text(356, y + 17.5, shown, 12.5, "ink", "end", 700)
    return _svg(360, 27 * len(items), body, name)


def logo(x: float, y: float, size: float) -> str:
    parts = [("logo-1", "6 34 24 10 31 34 22 58"), ("logo-2", "24 10 34 8 31 34"), ("logo-3", "22 58 31 34 40 58"), ("logo-4", "41 7 58 26 38 31"), ("logo-5", "38 31 58 26 50 52")]
    return _svg(64, 64, "".join(f'<path class="v-{c}" d="M{p}Z"/>' for c, p in parts), place=f'x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}"')


def poster(title: str, where: str, tiles: list[tuple[str, str, str, str]], trend: list[float], ends: tuple[str, str], growth: str, steps: Steps, path: str,
           features: list[tuple[str, float, str]], reasons: list[tuple[str, float, str]], foot: str) -> str:
    """The infographic: one tall page that reads from top to bottom."""
    def place(svg: str, x: float, y: float, w: float) -> tuple[str, float]:
        _, _, vw, vh = (float(v) for v in svg.split('viewBox="')[1].split('"')[0].split())
        return svg.replace("<svg ", f'<svg x="{x:g}" y="{y:g}" width="{w:g}" height="{w * vh / vw:g}" ', 1), y + w * vh / vw

    body, y = logo(24, 22, 34) + text(64, 45, "Flint", 17, "ink", weight=700) + text(396, 44, where, 12.5, "muted", "end"), 92.0
    for line in wrap(title, 22):
        body += text(24, y, line, 31, "ink", weight=600)
        y += 34
    y += 2
    for i, (label, value, note, tone) in enumerate(tiles):
        x, top = 24 + i % 2 * 190, y + i // 2 * 84
        body += _box(x, top, 182, 76, "card", 16) + text(x + 14, top + 22, label, 11.5, "muted") + text(x + 14, top + 48, value, 23, "ink", weight=700) + text(x + 14, top + 66, note, 11.5, tone, weight=600)
    y += (len(tiles) + 1) // 2 * 84 + 34

    def part(heading: str, svg: str) -> None:
        nonlocal body, y
        body += text(24, y, heading, 17, "ink", weight=700)
        drawn, y = place(svg, 24, y + 14, 372)
        body += drawn
        y += 40

    part(growth, levels(trend, *ends, (f"{trend[0]:,.0f}", f"{trend[-1]:,.0f}")))
    part(path, people(steps))
    part("What they use", rows(features))
    if reasons:
        part("Why people cancelled", rows(reasons, "pink"))
    body += text(24, y - 8, foot, 10.5, "muted")
    height = y + 14
    glow = ('<defs><radialGradient id="glow-a"><stop offset="0" class="v-glow-a"/><stop offset="1" class="v-glow-a" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="glow-b"><stop offset="0" class="v-glow-b"/><stop offset="1" class="v-glow-b" stop-opacity="0"/></radialGradient></defs>')
    back = f'<rect width="420" height="{height:g}" class="v-page"/><circle cx="380" cy="60" r="260" fill="url(#glow-a)"/><circle cx="20" cy="{height * 0.62:g}" r="280" fill="url(#glow-b)"/>'
    return _svg(420, height, glow + back + body, f"Infographic: {title}")
