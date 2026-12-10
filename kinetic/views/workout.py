"""Live workout: one exercise at a time, logged set by set, then a celebration."""
from __future__ import annotations

from datetime import datetime
from html import escape

import streamlit as st

from .. import ai, db
from .. import exercises as X
from .. import progression as P
from ..ui import components as C
from ..ui.bodymap import body_svg
from ..ui.timer import timer
from . import common, dialogs

CLOCK = ("<div class='k-kicker' style='justify-content:flex-end'><span class='dot'></span>Live · "
         "<b class='k-clock' data-t0='__T0__' style='color:#F3EEE6;font-weight:600'>00:00</b></div>")


def _rail(entries: list[dict], idx: int) -> str:
    segs = []
    for i, e in enumerate(entries):
        ex = X.get(e["exercise_id"])
        cls = "skip" if e["skipped"] else "done" if e["done"] else "now" if i == idx else ""
        segs.append(f"<div class='{cls}' style='--c:{X.KIND_COLORS[ex['kind']]}' title='{escape(ex['name'])}'></div>")
    return f"<div class='k-rail'>{''.join(segs)}</div>"


def render(profile: dict, program: dict, session: dict) -> None:
    units = profile.get("units", "kg")
    entries = db.session_entries(session["id"])
    pending = [i for i, e in enumerate(entries) if not (e["done"] or e["skipped"])]
    idx = st.session_state.get("ws_idx", pending[0] if pending else len(entries))
    if idx < len(entries) and (entries[idx]["done"] or entries[idx]["skipped"]):
        idx = pending[0] if pending else len(entries)
    st.session_state.ws_idx = idx

    top_l, top_r = st.columns([3, 1.2], vertical_alignment="center")
    with top_l:
        C.html(f"<div class='k-kicker'>Day {chr(65 + session['day_index'])} · {escape(session['day_name'])} · "
               f"{len(entries) - len(pending)}/{len(entries)} done</div>")
    with top_r:
        C.html(CLOCK.replace("__T0__", session["started_at"]))
    C.html(_rail(entries, idx))

    if idx >= len(entries):
        _finish_panel(profile, session, entries)
        return

    e = entries[idx]
    ex = X.get(e["exercise_id"])
    t = e["target"]
    color = X.KIND_COLORS[ex["kind"]]
    headline = P.headline(t, units)
    nxt = X.get(entries[idx + 1]["exercise_id"])["name"] if idx + 1 < len(entries) else "Finish line"
    block_label = {"warmup": "Warm-up", "main": "The work", "cardio": "Engine", "cooldown": "Cool-down"}[e["block"]]
    cue = next((it.get("cue") for d in program["days"] for it in d["items"] if it["id"] == ex["id"] and it.get("cue")), "")
    why = t.get("reason") or ""
    levelup = ""
    if t.get("levelup") and X.get(t["levelup"]):
        levelup = f"<div class='why' style='border-color:rgba(212,255,63,.3)'><b>Ready?</b>Swap to <u>{escape(X.get(t['levelup'])['name'])}</u> any time with ⇄ Swap.</div>"
    C.html(
        f"<div class='k-card k-focus rise' style='--c:{color}'><div>"
        f"<div class='k-kicker'><span class='dot' style='background:{color}'></span>Move {idx + 1} of {len(entries)} · {block_label} · {X.KIND_LABEL[ex['kind']]}</div>"
        f"<div data-h='2'>{C.letters(ex['name'], 0, 0.018)}</div>"
        f"<div class='target'>{escape(headline)} {C.delta(t.get('status', ''), t.get('delta', ''))}</div>"
        + (f"<div style='font:italic 1.25rem var(--serif);color:#CFC8BD;margin-top:.9rem'>“{escape(cue)}”</div>" if cue else "")
        + (f"<div class='why'><b>Why this</b><span>{escape(why)}</span></div>" if why else "")
        + levelup
        + f"<div class='k-note' style='margin-top:1rem'>Up next → {escape(nxt)}</div></div>"
        f"<div class='map'>{body_svg(ex['primaryMuscles'], ex['secondaryMuscles'], color, labels=True)}</div></div>"
    )

    log_col, side_col = st.columns([1.35, 1], gap="large")
    sets: list[dict] = []
    mode = t["mode"]
    with log_col:
        C.section("◆", "Log it", "")
        saved = e["sets"]
        n_sets = t.get("sets", 1)
        for k in range(n_sets):
            prev = saved[k] if k < len(saved) else {}
            if mode == "weighted":
                c0, c1, c2 = st.columns([0.9, 1.3, 1.3], vertical_alignment="bottom")
                with c0:
                    C.html(f"<div class='k-setlab'><i>{k + 1}</i>SET</div>")
                with c1:
                    w = st.number_input(f"Weight ({units})", min_value=0.0, max_value=1000.0, step=P.increment(ex, units) / 2,
                                        value=prev.get("w", t.get("weight")), key=f"w_{e['id']}_{k}", placeholder=units,
                                        label_visibility="visible" if k == 0 else "collapsed")
                with c2:
                    r = st.number_input("Reps", min_value=0, max_value=100, step=1, value=prev.get("r", t.get("reps", t["lo"])),
                                        key=f"r_{e['id']}_{k}", label_visibility="visible" if k == 0 else "collapsed")
                sets.append({"w": w, "r": r, "done": bool(r)})
            elif mode == "reps":
                c0, c1 = st.columns([0.9, 2.6], vertical_alignment="bottom")
                with c0:
                    C.html(f"<div class='k-setlab'><i>{k + 1}</i>SET</div>")
                with c1:
                    r = st.number_input("Reps", min_value=0, max_value=200, step=1, value=prev.get("r", t.get("reps", t["lo"])),
                                        key=f"r_{e['id']}_{k}", label_visibility="visible" if k == 0 else "collapsed")
                sets.append({"r": r, "done": bool(r)})
            elif mode in ("hold", "stretch"):
                c0, c1 = st.columns([0.9, 2.6], vertical_alignment="bottom")
                with c0:
                    C.html(f"<div class='k-setlab'><i>{k + 1}</i>{'SIDE' if mode == 'stretch' else 'SET'}</div>")
                with c1:
                    s = st.number_input("Seconds", min_value=0, max_value=600, step=5, value=prev.get("s", t["sec"]),
                                        key=f"s_{e['id']}_{k}", label_visibility="visible" if k == 0 else "collapsed")
                sets.append({"s": s, "done": bool(s)})
            elif mode == "cardio":
                m = st.number_input("Minutes done", min_value=0, max_value=300, step=1,
                                    value=int((prev.get("s") or t["minutes"] * 60) // 60), key=f"m_{e['id']}")
                sets.append({"s": m * 60, "done": bool(m)})
            else:
                sets.append({"s": t.get("sec", 45), "done": True})
        st.space("small")
        feel = st.segmented_control("How did that feel?", [P.EASY, P.GOOD, P.TOUGH], format_func=P.FEEL_LABEL.get,
                                    default=e.get("feel") or P.GOOD, key=f"feel_{e['id']}", required=True)
    with side_col:
        C.section("◆", "Timer", "")
        if mode in ("weighted", "reps"):
            timer(f"rest{e['id']}", "rest", (45, 60, 90, 120), t.get("rest", 60),
                  hint="Tap a time after each set. You'll hear a chime when rest is over.")
        elif mode in ("hold", "stretch", "flow"):
            sec = t.get("sec", 45)
            timer(f"hold{e['id']}", "hold", tuple(sorted({20, 30, 45, 60, sec})), sec, color=color,
                  hint="Breathe slowly. Ease off if anything pinches.")
        else:
            timer(f"cardio{e['id']}", "cardio", (), 0, color=color, target_seconds=t["minutes"] * 60,
                  hint="Talk-test pace: short sentences, not singing.")

    st.space("small")
    a, b, c, d, f = st.columns([2, 1, 1, 1, 1])
    with a:
        if st.button("Complete  →", type="primary", key="complete", width="stretch"):
            done_any = any(s["done"] for s in sets)
            db.save_entry(e["id"], sets, feel, done=done_any, skipped=not done_any)
            st.session_state.ws_idx = idx + 1
            st.rerun()
    with b:
        if st.button("Skip", key="skip", width="stretch"):
            db.save_entry(e["id"], [], None, done=False, skipped=True)
            st.session_state.ws_idx = idx + 1
            st.rerun()
    with c:
        if st.button("⇄ Swap", key="swap", width="stretch"):
            dialogs.swap_dialog(e)
    with d:
        if st.button("? Explain", key="explain", width="stretch"):
            dialogs.detail_dialog(ex["id"])
    with f:
        if idx > 0 and st.button("← Back", key="back", width="stretch"):
            st.session_state.ws_idx = idx - 1
            prev = entries[idx - 1]
            db.save_entry(prev["id"], prev["sets"], prev["feel"], done=False, skipped=False)
            st.rerun()

    st.space("large")
    with st.expander("Session options"):
        x1, x2 = st.columns(2)
        with x1:
            if st.button("Finish early & save", key="finish_early", width="stretch"):
                _finish(session)
        with x2:
            if st.button("Discard this session", key="discard", width="stretch"):
                db.discard_session(session["id"])
                st.session_state.pop("ws_idx", None)
                st.rerun()


def _finish_panel(profile: dict, session: dict, entries: list[dict]) -> None:
    done = sum(1 for e in entries if e["done"])
    C.html(f"<div class='k-card k-win rise'>{C.burst(18)}<div class='k-kicker' style='justify-content:center'>All moves logged</div>"
           f"<div data-h='1'>{C.letters('Last step.', 0, .04)}</div><p class='k-sub'>{done} of {len(entries)} moves done. Seal it in.</p></div>")
    st.space("small")
    a, b, _ = st.columns([1.6, 1, 1.6])
    with a:
        if st.button("Finish session  ✓", type="primary", key="finish", width="stretch"):
            _finish(session)
    with b:
        if st.button("← Review", key="review", width="stretch"):
            st.session_state.ws_idx = max(0, len(entries) - 1)
            last = entries[-1]
            db.save_entry(last["id"], last["sets"], last["feel"], done=False, skipped=False)
            st.rerun()


def _finish(session: dict) -> None:
    db.finish_session(session["id"])
    st.session_state.just_finished = session["id"]
    st.session_state.pop("ws_idx", None)
    st.rerun()


def celebrate(profile: dict, session_id: int) -> None:
    units = profile.get("units", "kg")
    s = db.get_session(session_id)
    if not s:
        st.session_state.pop("just_finished", None)
        st.rerun()
    entries = [e for e in db.session_entries(session_id) if e["done"] and not e["skipped"]]
    dur = (datetime.fromisoformat(s["finished_at"]) - datetime.fromisoformat(s["started_at"])).total_seconds() / 60
    volume = sum(P.entry_volume(e) for e in entries)
    prs: list[str] = []
    for e in entries:
        prev = [h for h in db.history(e["exercise_id"], 30) if h["session_id"] != session_id]
        for p in P.personal_records(e, prev):
            prs.append(f"{X.get(e['exercise_id'])['name']} · {p}{' ' + units if 'Heaviest' in p else ''}")
    feels = [e["feel"] for e in entries if e.get("feel")]
    feel_avg = round(sum(feels) / len(feels), 1) if feels else None

    pr_html = "".join(f"<span class='k-pr' style='animation-delay:{.8 + i * .12:.2f}s'>★ {escape(p)}</span>" for i, p in enumerate(prs))
    C.html(
        f"<div class='k-card k-win'>{C.burst(36)}"
        f"<div class='k-kicker rise' style='justify-content:center'><span class='dot'></span>Session {len(db.finished_sessions(1000)):02d} complete</div>"
        f"<div data-h='1'>{C.letters('Done.', .1, .08)} <span class='k-title' style='font-size:inherit!important;margin:0!important;display:inline'>{C.letters(s['day_name'], .45, .05, accent_from=0)}</span></div>"
        f"<p class='k-sub'>That's another brick in the wall you're building.</p>"
        f"<div style='margin-top:1.2rem'>{pr_html}</div></div>"
    )
    cols = st.columns(4)
    tiles = [("Minutes", round(dur), "min", "#FF5B23"), ("Moves", len(entries), "", "#FF3E7A"),
             ("Volume", round(volume), units, "#FFC23D"), ("Effort", feel_avg or 0, "/ 3", "#8F7BFF")]
    for i, (col, (lab, val, unit, colr)) in enumerate(zip(cols, tiles)):
        with col:
            C.html(C.stat(lab, val, unit, colr, delay=i + 1))

    slot = st.empty()
    debrief = s.get("debrief")
    online, _ = ai.status()
    if not debrief:
        lines = [common.entry_line(e, units) for e in entries if e["block"] in ("main", "cardio")]
        if online:
            C.html(C.coach_say("Looking over your numbers…", meta="· debrief", thinking=True), slot)
            debrief = common.try_ai(ai.debrief, profile, s["day_name"], lines, prs, feel_avg)
        if not debrief:
            debrief = ("Solid work. Every logged set teaches the plan what you can do, so next time the numbers "
                       "will nudge up where you earned it. Sleep well and drink water.")
        db.set_session_field(session_id, "debrief", debrief)
    C.html(C.coach_say(debrief, meta="· debrief"), slot)
    st.space("small")
    a, b, _ = st.columns([1.4, 1.2, 2.4])
    with a:
        if st.button("Back to today  →", type="primary", key="done_today", width="stretch"):
            st.session_state.pop("just_finished", None)
            st.rerun()
    with b:
        if st.button("See progress", key="done_prog", width="stretch"):
            st.session_state.pop("just_finished", None)
            common.go("Progress")
            st.rerun()
