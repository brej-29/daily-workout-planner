"""Today: the next session in the rotation, briefed by the coach."""
from __future__ import annotations

from datetime import datetime, timedelta
from html import escape

import streamlit as st

from .. import ai, db, planner
from .. import exercises as X
from .. import progression as P
from ..ui import components as C
from . import common, workout


def week_count() -> int:
    start = datetime.now() - timedelta(days=datetime.now().weekday())
    start = start.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    return sum(1 for s in db.finished_sessions(100) if s["finished_at"] >= start)


def render(profile: dict, program: dict) -> None:
    if st.session_state.get("just_finished"):
        workout.celebrate(profile, st.session_state.just_finished)
        return
    open_s = db.open_session()
    if open_s:
        workout.render(profile, program, open_s)
        return

    units = profile.get("units", "kg")
    nxt = planner.next_day_index(program)
    st.session_state.setdefault("day_pick", nxt)
    di = st.session_state.day_pick if st.session_state.day_pick < len(program["days"]) else nxt
    day = program["days"][di]
    targets = planner.day_targets(program, di, units)
    total = len(db.finished_sessions(1000))
    mins = planner.day_minutes(targets)
    kinds = {}
    for t in targets:
        k = X.get(t["id"])["kind"]
        kinds[k] = kinds.get(k, 0) + 1
    now = datetime.now()
    created = datetime.fromisoformat(program["created_at"])
    week_no = (now - created).days // 7 + 1
    done_week = week_count()

    # ---------------------------------------------------------------- hero
    meta = [C.tag(f"{mins} min"), C.tag(f"{len(targets)} moves")]
    meta += [C.tag(f"{n} {X.KIND_LABEL[k].lower()}", X.KIND_COLORS[k]) for k, n in kinds.items()]
    echo = " ".join([day["name"].upper()] * 6)
    greet = f"Hey {profile['name']}" if profile.get("name") else "Ready"
    C.html(
        f"<div class='k-hero'><div class='echo'><span>{escape(echo)}</span><span>{escape(echo)}</span></div><div>"
        f"<div class='k-kicker rise'><span class='dot'></span>{now:%A %d %b} · Session {total + 1:02d} · Week {week_no} · Day {chr(65 + di)}</div>"
        f"<div data-h='1' class='k-title'>{C.letters(greet + ',', 0.05, 0.03)}<br>{C.letters(day['name'], 0.35, 0.04, accent_from=0)}</div>"
        f"<p class='k-sub'>{escape(day['focus'])}</p><div class='k-meta'>{''.join(meta)}</div></div>"
        f"{C.ring(min(done_week, profile['days']), profile['days'], 'this week')}</div>"
    )

    prev = db.last_finished()
    rested = not prev or prev["finished_at"][:10] != now.date().isoformat()
    if not rested:
        C.html(f"<div class='k-card' style='padding:1rem 1.4rem;margin-bottom:1rem;color:#D8D1C6'><b style='color:#D4FF3F'>✓ Done for today.</b> "
               f"{escape(prev['day_name'])} is saved. Rest up: this is your next session, ready whenever you are.</div>")
    brief_slot = st.empty()

    a, b, c, _ = st.columns([1.7, 1.25, 1.25, 1.6], vertical_alignment="center")
    with a:
        start = st.button("Start session  →" if rested else "Train again today", type="primary" if rested else "secondary", key="start", width="stretch")
    with b:
        names = [f"{chr(65 + i)} · {d['name']}" for i, d in enumerate(program["days"])]
        pick = st.selectbox("Switch day", range(len(names)), index=di, format_func=lambda i: names[i],
                            label_visibility="collapsed", key="day_select")
        if pick != di:
            st.session_state.day_pick = pick
            st.rerun()
    with c:
        if st.button("Ask the coach", key="to_coach", width="stretch"):
            common.go("Coach")
            st.rerun()
    if start:
        items = [{"id": t["id"], "block": t["block"], "target": t["target"]} for t in targets]
        db.start_session(program["id"], di, day["name"], items)
        st.session_state.ws_idx = 0
        st.session_state.pop("day_pick", None)
        st.rerun()

    # ---------------------------------------------------------------- session list
    n = 0
    for bi, (block, label) in enumerate(common.BLOCK_LABEL.items()):
        rows = [t for t in targets if t["block"] == block]
        if not rows:
            continue
        bmin = int(round(sum(P.est_minutes(t["target"]) for t in rows)))
        C.section(f"0{bi + 1}", label, f"{len(rows)} move{'s' if len(rows) != 1 else ''} · ~{bmin} min")
        out = []
        for t in rows:
            n += 1
            out.append(C.exercise_row(n, X.get(t["id"]), t["headline"], t["target"], t.get("cue", ""), delay=0.04 * n))
        C.html("".join(out))

    # ---------------------------------------------------------------- ticker
    last = db.last_finished()
    ticker = [("Program", program["name"]), ("Sessions", str(total)), ("This week", f"{done_week}/{profile['days']}"),
              ("Goal", ai.GOALS[profile["goal"]])]
    if last:
        ticker.append(("Last", f"{last['day_name']} · {last['finished_at'][:10]}"))
    ups = [X.get(t["id"])["name"] for t in targets if t["target"].get("status") in ("up", "levelup")]
    if ups:
        ticker.append(("Progressing", ", ".join(ups[:3])))
    C.html(C.marquee(ticker))

    # ---------------------------------------------------------------- coach brief (streams in last)
    key = f"brief:{program['id']}:{di}:{last['id'] if last else 0}:" + ",".join(t["id"] for t in targets)
    brief = db.cache_get(key)
    online, _ = ai.status()
    if not brief and online and st.session_state.get("brief_failed") != key:
        C.html(C.coach_say("Reading your last sessions…", meta="· briefing", thinking=True), brief_slot)
        brief = common.stream_say(ai.session_brief(profile, day, targets, last.get("debrief") if last else None), brief_slot, "· briefing")
        if brief:
            db.cache_set(key, brief)
        else:
            st.session_state.brief_failed = key  # don't make every click on this page wait for it again
    from_coach = bool(brief)
    if not brief:
        ups_txt = f" {ups[0]} is moving up today." if ups else ""
        brief = (f"{day['focus']}. Move with control, breathe out on the effort, and stop each set with a rep or two in the tank.{ups_txt}")
    C.html(C.coach_say(brief, meta="· today's brief" if from_coach else "· built-in coach"), brief_slot)
