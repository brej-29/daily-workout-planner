"""Progress: consistency, volume, muscles worked and per-exercise trends."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from .. import db
from .. import exercises as X
from .. import progression as P
from ..ui import components as C
from ..ui.bodymap import body_svg
from . import common


def _weeks_streak(sessions: list[dict], target: int) -> int:
    by_week = defaultdict(int)
    for s in sessions:
        d = datetime.fromisoformat(s["finished_at"]).date()
        by_week[d - timedelta(days=d.weekday())] += 1
    wk = date.today() - timedelta(days=date.today().weekday())
    streak = 0
    if by_week.get(wk, 0) < target:  # current week still in progress: don't break the streak yet
        wk -= timedelta(days=7)
    while by_week.get(wk, 0) >= max(1, target):
        streak += 1
        wk -= timedelta(days=7)
    return streak


def _heat(sessions: list[dict], weeks: int = 36) -> str:
    counts = defaultdict(int)
    for s in sessions:
        counts[s["finished_at"][:10]] += 1
    today = date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    cells = []
    for i in range(weeks * 7):
        d = start + timedelta(days=i)
        if d > today:
            cells.append("<div style='opacity:0'></div>")
            continue
        n = counts.get(d.isoformat(), 0)
        lvl = "" if n == 0 else "l1" if n == 1 and d != today else "l3" if n > 1 else "l2"
        cls = f"{lvl}{' today' if d == today else ''}"
        cells.append(f"<div class='{cls}' title='{d:%a %d %b}: {n} session{'s' if n != 1 else ''}' style='animation-delay:{i * 0.001:.3f}s'></div>")
    months = "".join(
        f"<span style='position:absolute;left:{w * 18}px'>{(start + timedelta(weeks=w)):%b}</span>"
        for w in range(weeks) if (start + timedelta(weeks=w)).day <= 7
    )
    return (f"<div class='k-card rise'><div class='k-kicker' style='padding:1.3rem 1.4rem 0'>Consistency</div>"
            "<div class='k-heatwrap'><div>"
            f"<div style='position:relative;height:1rem;font:500 .6rem var(--mono);color:#918C84;letter-spacing:.1em'>{months}</div>"
            f"<div class='k-heat'>{''.join(cells)}</div></div></div></div>")


def render(profile: dict, program: dict) -> None:
    units = profile.get("units", "kg")
    sessions = db.finished_sessions(2000)
    entries = db.all_done_entries()
    C.html("<div style='padding:1.6rem 0 .6rem'><div class='k-kicker rise'><span class='dot'></span>Progress</div>"
           f"<div data-h='1' class='k-title' style='font-size:clamp(2.4rem,5vw,4.4rem)'>{C.letters('The climb', .05, .04, accent_from=1)}</div></div>")
    if not sessions:
        C.html("<div class='k-card k-empty rise'><div class='k-orb' style='margin:0 auto 1.2rem'></div>"
               "<div data-h='3'>Your map is blank. For now.</div><p class='k-lede' style='margin:0 auto'>Finish your first session and "
               "this page fills with streaks, records and a heat map of every muscle you've worked.</p></div>")
        return

    # weekly series for sparklines
    wk = defaultdict(lambda: {"n": 0, "vol": 0.0, "min": 0.0})
    for s in sessions:
        d = datetime.fromisoformat(s["finished_at"]).date()
        wk[d - timedelta(days=d.weekday())]["n"] += 1
    for e in entries:
        d = datetime.fromisoformat(e["finished_at"]).date()
        k = d - timedelta(days=d.weekday())
        wk[k]["vol"] += P.entry_volume(e)
        wk[k]["min"] += P.entry_minutes(e)
    this = date.today() - timedelta(days=date.today().weekday())
    weeks = [this - timedelta(weeks=i) for i in range(9, -1, -1)]
    total_vol = sum(P.entry_volume(e) for e in entries)
    total_min = sum(P.entry_minutes(e) for e in entries)

    with st.container(key="stats_progress"):
        cols = st.columns(4)
    streak = _weeks_streak(sessions, profile["days"])
    if streak:
        streak_tile = ("Week streak", streak, "wks", "#D4FF3F", [wk[w]["n"] for w in weeks])
    else:  # no full week yet: show this week's progress instead of a discouraging zero
        this_wk = date.today() - timedelta(days=date.today().weekday())
        done = sum(1 for s in sessions
                   if datetime.fromisoformat(s["finished_at"]).date() >= this_wk)
        streak_tile = ("This week", done, f"/ {profile['days']}", "#D4FF3F", [wk[w]["n"] for w in weeks])
    tiles = [
        ("Sessions", len(sessions), "", "#FF5B23", [wk[w]["n"] for w in weeks]),
        streak_tile,
        ("Weight moved", round(total_vol), units, "#FFC23D", [wk[w]["vol"] for w in weeks]),
        ("Time moving", round(total_min), "min", "#FF3E7A", [wk[w]["min"] for w in weeks]),
    ]
    for i, (col, (lab, val, unit, colr, spark)) in enumerate(zip(cols, tiles)):
        with col:
            C.html(C.stat(lab, val, unit, colr, spark, delay=i + 1))

    st.space("small")
    a, b = st.columns([1.55, 1], gap="medium")
    with a:
        C.html(_heat(sessions))
        # per-exercise trend
        C.section("01", "Exercise trends", "pick a move")
        trained = sorted({e["exercise_id"] for e in entries if e["target"]["mode"] in ("weighted", "reps", "hold", "cardio")},
                         key=lambda i: X.get(i)["name"] if X.get(i) else i)
        if trained:
            pick = st.selectbox("Exercise", trained, format_func=lambda i: X.get(i)["name"], label_visibility="collapsed",
                                key="trend_ex")
            rows = []
            for h in reversed(db.history(pick, 60)):
                best = P.best_of(h)
                mode = h["target"]["mode"]
                y = best["w"] if mode == "weighted" else best["r"] if mode == "reps" else best["s"] / (60 if mode == "cardio" else 1)
                rows.append({"date": h["finished_at"][:10], "value": y, "reps": best["r"], "feel": P.FEEL_LABEL.get(h.get("feel"), "")})
            mode = X.get(pick)["mode"]
            ylab = {"weighted": f"Top weight ({units})", "reps": "Best reps", "hold": "Longest hold (s)", "cardio": "Minutes"}.get(mode, "Value")
            df = pd.DataFrame(rows)
            if len(df):
                base = alt.Chart(df).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", labelColor="#8C877F", grid=False, domain=False, tickColor="#333")))
                area = base.mark_area(line={"color": "#FF5B23", "strokeWidth": 2.5}, interpolate="monotone",
                                      color=alt.Gradient(gradient="linear", stops=[alt.GradientStop(color="rgba(255,91,35,0.35)", offset=0),
                                                                                   alt.GradientStop(color="rgba(255,91,35,0)", offset=1)],
                                                         x1=1, x2=1, y1=0, y2=1)).encode(
                    y=alt.Y("value:Q", title=ylab, axis=alt.Axis(labelColor="#8C877F", titleColor="#8C877F", gridColor="rgba(255,255,255,0.05)", domain=False, tickCount=5)))
                pts = base.mark_circle(size=90, color="#D4FF3F", stroke="#09090B", strokeWidth=2).encode(
                    y="value:Q", tooltip=["date:T", alt.Tooltip("value:Q", title=ylab), "reps:Q", "feel:N"])
                chart = (area + pts).properties(height=280).configure_view(strokeWidth=0).configure(background="transparent",
                                                                                                        font="JetBrains Mono")
                st.altair_chart(chart, width="stretch")
    with b:
        heat = defaultdict(float)
        for e in db.all_done_entries(since_days=14):
            ex = X.get(e["exercise_id"])
            if not ex or ex["kind"] == "mobility":
                continue
            n = max(1, len([s for s in e["sets"] if s.get("done")]))
            for m in ex["primaryMuscles"]:
                heat[m] += n
            for m in ex["secondaryMuscles"]:
                heat[m] += n * 0.5
        top = sorted(heat.items(), key=lambda kv: -kv[1])[:3]
        legend = " · ".join(escape(m) for m, _ in top) or "—"
        C.html(f"<div class='k-card rise' style='padding:1.3rem 1.4rem;height:100%'><div class='k-kicker'>Muscles worked · 14 days</div>"
               f"<div style='padding:.6rem 1rem 0'>{body_svg(heat=dict(heat), labels=True)}</div>"
               f"<div class='k-note' style='text-align:center'>Most trained: <span style='color:#F3EEE6'>{legend}</span></div></div>")

    # session log
    C.section("02", "Session log", f"{len(sessions)} total")
    for s in sessions[:8]:
        es = [e for e in db.session_entries(s["id"]) if e["done"] and not e["skipped"]]
        rest = sum(e["block"] not in ("main", "cardio") for e in es)
        es = [e for e in es if e["block"] in ("main", "cardio")]
        lines = "".join(f"<div style='padding:.28rem 0;color:#CFC9BF;font-size:.92rem'>{escape(common.entry_line(e, units))}</div>" for e in es)
        if rest:
            lines += f"<div class='k-note'>+ {rest} warm-up and cool-down move{'s' if rest != 1 else ''}</div>"
        deb = f"<div style='font:italic 1.1rem/1.35 var(--serif);color:#B9B2A7;margin-top:.7rem'>“{escape(s['debrief'])}”</div>" if s.get("debrief") else ""
        C.html(f"<div class='k-card rise' style='padding:1.1rem 1.4rem;margin-bottom:.7rem'>"
               f"<div style='display:flex;justify-content:space-between;align-items:baseline'><b style='font:600 1.05rem var(--display)'>{escape(s['day_name'])}</b>"
               f"<span class='k-note'>{datetime.fromisoformat(s['finished_at']):%a %d %b · %H:%M}</span></div>{lines}{deb}</div>")
