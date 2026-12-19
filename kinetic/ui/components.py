"""HTML building blocks.

Rendered through ``st.markdown(unsafe_allow_html=True)`` because ``st.html``
sanitises away ``<svg>`` and ``<style>``. Markup is kept on one line so the
Markdown parser treats every snippet as a single raw HTML block.
"""
from __future__ import annotations

import math
from html import escape

import streamlit as st

from .. import exercises as X
from .bodymap import body_svg

LOGO = (
    "<svg viewBox='0 0 40 40' xmlns='http://www.w3.org/2000/svg'><defs><linearGradient id='lg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#FFB089'/><stop offset='.5' stop-color='#FF5B23'/><stop offset='1' stop-color='#FF3E7A'/></linearGradient></defs>"
    "<rect x='1' y='1' width='38' height='38' rx='11' fill='none' stroke='url(#lg)' stroke-width='1.6'/>"
    "<path d='M11 9v22M11 21l12-12M15.5 17.5 28 31' stroke='url(#lg)' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round' fill='none'/>"
    "<circle cx='29.5' cy='10.5' r='2.6' fill='#D4FF3F'/></svg>"
)


def html(s: str, target=None) -> None:
    (target or st).markdown(s.replace("\n", " "), unsafe_allow_html=True)


def letters(text: str, base_delay: float = 0.0, step: float = 0.035, accent_from: int | None = None) -> str:
    out = []
    i = 0
    for wi, word in enumerate(text.split(" ")):
        cls = " accent" if accent_from is not None and wi >= accent_from else ""
        chars = "".join(
            f"<span class='ch' style='animation-delay:{(base_delay + (i + k) * step) * .25:.3f}s'>{escape(c)}</span>"
            for k, c in enumerate(word)
        )
        i += len(word) + 1
        out.append(f"<span class='wd{cls}' style='display:inline-block'>{chars}</span>")
    return "&nbsp;".join(out)


def words(text: str, base_delay: float = 0.15, step: float = 0.03) -> str:
    step = min(step, .3 / max(1, len(text.split())))  # long texts must not take longer to appear
    return "".join(
        f"<span class='w' style='animation-delay:{i * step:.3f}s'>{escape(w)} </span>"
        for i, w in enumerate(text.split())
    )


def section(num: str, title: str, meta: str = "") -> None:
    html(f"<div class='k-sec'><span class='n'>{num}</span><span class='t'>{escape(title)}</span>"
         f"<span class='l'></span><span class='m'>{escape(meta)}</span></div>")


def tag(text: str, color: str | None = None) -> str:
    dot = f"<i style='background:{color};box-shadow:0 0 8px {color}'></i>" if color else ""
    return f"<span class='k-tag'>{dot}{escape(text)}</span>"


def delta(status: str, text: str) -> str:
    if not text:
        return ""
    arrow = {"up": "↑ ", "levelup": "★ ", "down": "↓ ", "steady": "→ "}.get(status, "")
    return f"<span class='k-delta {status}'>{arrow}{escape(text)}</span>"


def ring(value: float, total: float, label: str, size: int = 190) -> str:
    r = 80
    c = 2 * math.pi * r
    frac = 0 if not total else max(0.0, min(1.0, value / total))
    ticks = "".join(
        f"<line class='tick' x1='{100 + 92 * math.cos(2 * math.pi * k / max(1, int(total)))}' "
        f"y1='{100 + 92 * math.sin(2 * math.pi * k / max(1, int(total)))}' "
        f"x2='{100 + 97 * math.cos(2 * math.pi * k / max(1, int(total)))}' "
        f"y2='{100 + 97 * math.sin(2 * math.pi * k / max(1, int(total)))}'/>"
        for k in range(int(total))
    )
    return (
        f"<div class='k-ring' style='width:{size}px;height:{size}px'><div class='orbit'></div>"
        "<svg viewBox='0 0 200 200'><defs><linearGradient id='kg' x1='0' y1='0' x2='1' y2='1'>"
        "<stop offset='0' stop-color='#FFC23D'/><stop offset='.5' stop-color='#FF5B23'/><stop offset='1' stop-color='#FF3E7A'/></linearGradient></defs>"
        f"<circle class='trk' cx='100' cy='100' r='{r}'/>{ticks}"
        f"<circle class='val' cx='100' cy='100' r='{r}' stroke-dasharray='{c:.1f}' stroke-dashoffset='{c:.1f}' "
        f"style='animation-name:rd{int(frac * 1000)}'/></svg>"
        f"<style>@keyframes rd{int(frac * 1000)}{{to{{stroke-dashoffset:{c * (1 - frac):.1f}}}}}</style>"
        f"<div class='c'><b>{int(value)}<small>/{int(total)}</small></b><span>{escape(label)}</span></div></div>"
    )


def coach_say(text: str, who: str = "Kinetic Coach", meta: str = "", thinking: bool = False, animate: bool = True) -> str:
    return (
        f"<div class='k-card k-coach rise'><div class='k-orb{' think' if thinking else ''}'></div><div>"
        f"<div class='who'>{escape(who)}<span>{escape(meta)}</span></div>"
        f"<div class='say'>{words(text) if animate else escape(text)}</div></div></div>"
    )


def marquee(items: list[tuple[str, str]]) -> str:
    seq = "".join(f"<span>{escape(k)} <b>{escape(v)}</b> <i>◆</i></span>" for k, v in items)
    return f"<div class='k-marquee'><div class='tr'>{seq}{seq}</div></div>"


def stat(label: str, value: float | str, unit: str = "", color: str = "#FF5B23", spark: list[float] | None = None, delay: int = 0) -> str:
    if isinstance(value, (int, float)):
        dec = 0 if float(value).is_integer() else 1
        val = f"<span class='k-count'>{value:.{dec}f}</span>"
    else:
        val = f"<span style='font-size:1.5rem;letter-spacing:-.03em'>{escape(str(value))}</span>"
    sp = ""
    if spark and sum(v > 0 for v in spark) > 1:  # one week is not a trend
        n = len(spark)
        top = max(spark)
        pts = " ".join(f"{i * 100 / max(1, n - 1):.1f},{30 - 26 * v / top:.1f}" for i, v in enumerate(spark))
        sp = (f"<svg class='spark' viewBox='0 0 100 32' preserveAspectRatio='none'><polyline points='{pts}' fill='none' "
              f"stroke='{color}' stroke-width='1.6' vector-effect='non-scaling-stroke' stroke-linejoin='round' "
              f"style='stroke-dasharray:400;stroke-dashoffset:400;animation:draw 2s var(--ease) forwards .4s'/></svg>")
    return (
        f"<div class='k-card k-stat rise d{delay}'><div class='glow' style='background:{color}'></div>"
        f"<div class='lab'>{escape(label)}</div><div><div class='val'>{val}<small>{escape(unit)}</small></div>{sp}</div></div>"
    )


def exercise_row(i: int, ex: dict, headline: str, t: dict, cue: str = "", delay: float = 0) -> str:
    color = X.KIND_COLORS[ex["kind"]]
    tags = [tag(X.KIND_LABEL[ex["kind"]], color)]
    if ex.get("pattern"):
        tags.append(tag(X.PATTERN_LABEL[ex["pattern"]]))
    tags.append(tag(X.equipment_label(ex)))
    cue_html = f"<div class='cue'>“{escape(cue)}”</div>" if cue else ""
    return (
        f"<div class='k-card k-ex' style='--c:{color};animation-delay:{delay * .3:.2f}s'><div class='bar'></div>"
        f"<div class='num'>{i:02d}</div>"
        f"<div><div data-h='4'>{escape(ex['name'])}</div><div class='tags'>{''.join(tags)}</div>{cue_html}</div>"
        f"<div class='rx'><b>{escape(headline)}</b>{delta(t.get('status', ''), t.get('delta', ''))}</div>"
        f"<div class='map'>{body_svg(ex.get('primaryMuscles', []), ex.get('secondaryMuscles', []), color)}</div></div>"
    )


def burst(n: int = 28) -> str:
    colors = ["#FF5B23", "#FF3E7A", "#D4FF3F", "#FFC23D", "#8F7BFF"]
    rays = "".join(
        f"<i style='--r:{k * 360 / n:.0f}deg;--c:{colors[k % 5]};--d:{(k % 7) * 0.04:.2f}s'></i>" for k in range(n)
    )
    return f"<div class='k-burst'>{rays}</div>"


def loader(text: str) -> str:
    return f"<div class='k-loader'><div class='rings'><i></i><i></i><i></i></div><p>{escape(text)}</p></div>"
