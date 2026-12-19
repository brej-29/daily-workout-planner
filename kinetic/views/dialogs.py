"""Modal dialogs shared by several views."""
from __future__ import annotations

from html import escape

import streamlit as st

from .. import ai, db, planner
from .. import exercises as X
from .. import progression as P
from ..ui import components as C
from ..ui.bodymap import body_svg


def exercise_detail(ex: dict, *, allow_add: bool = False) -> None:
    color = X.KIND_COLORS[ex["kind"]]
    left, right = st.columns([1, 1.5], gap="large")
    with left:
        C.html(f"<div style='padding:.4rem'>{body_svg(ex['primaryMuscles'], ex['secondaryMuscles'], color, labels=True)}</div>")
        tags = [C.tag(X.KIND_LABEL[ex["kind"]], color), C.tag(X.equipment_label(ex)), C.tag(ex["level"])]
        tags += [C.tag(m) for m in ex["primaryMuscles"]]
        C.html(f"<div style='display:flex;flex-wrap:wrap;gap:.4rem'>{''.join(tags)}</div>")
        src = "Kinetic original" if ex.get("original") else "free-exercise-db · public domain"
        C.html(f"<div class='k-note' style='margin-top:.8rem'>Source: {src}</div>")
    with right:
        online, _ = ai.status()
        data = db.cache_get(f"explain:{ex['id']}")
        if not data and online:
            if st.button("✦ Explain it like I'm new", type="primary", key=f"explain_{ex['id']}", width="stretch"):
                slot = st.empty()
                C.html(C.loader("Coach is writing it up"), slot)
                try:
                    data = ai.explain(ex)
                except (ai.CoachOffline, ai.CoachConfused):
                    data = None
                slot.empty()
                if not data:
                    st.caption("The coach couldn't answer, so here are the standard instructions.")
        if data:
            steps = "".join(f"<li>{escape(str(s))}</li>" for s in data.get("steps", []))
            mistakes = "".join(f"<li>{escape(str(s))}</li>" for s in data.get("mistakes", []))
            C.html(
                f"<div class='k-coach' style='padding:0 0 1rem;grid-template-columns:auto 1fr'><div class='k-orb'></div>"
                f"<div><div class='who'>Kinetic Coach<span>· explained</span></div><div class='say' style='font-size:1.25rem'>{escape(str(data.get('why', '')))}</div></div></div>"
                f"<div class='k-kicker' style='margin:.6rem 0'>How to</div><ol style='color:#D8D1C6;line-height:1.6;padding-left:1.2rem'>{steps}</ol>"
                f"<div class='k-kicker' style='margin:.8rem 0 .4rem'>Feel it in</div><div style='color:#D8D1C6'>{escape(str(data.get('feel', '')))}</div>"
                f"<div class='k-kicker' style='margin:1rem 0 .4rem'>Watch out for</div><ul style='color:#D8D1C6;line-height:1.6;padding-left:1.2rem'>{mistakes}</ul>"
                f"<div style='display:grid;grid-template-columns:1fr 1fr;gap:.8rem;margin-top:.8rem'>"
                f"<div class='k-card' style='padding:.9rem'><div class='k-kicker'>Easier</div><div style='color:#CFC9BF;margin-top:.4rem;font-size:.92rem'>{escape(str(data.get('easier', '')))}</div></div>"
                f"<div class='k-card' style='padding:.9rem'><div class='k-kicker'>Harder</div><div style='color:#CFC9BF;margin-top:.4rem;font-size:.92rem'>{escape(str(data.get('harder', '')))}</div></div></div>"
            )
        else:
            steps = "".join(f"<li style='margin-bottom:.5rem'>{escape(s)}</li>" for s in ex.get("instructions") or
                            ["The exercise library has no written steps for this one. Look up a short video before you try it."])
            C.html(f"<div class='k-kicker' style='margin-bottom:.6rem'>Instructions</div>"
                   f"<ol style='color:#D8D1C6;line-height:1.55;padding-left:1.2rem'>{steps}</ol>")
    if allow_add:
        program = db.active_program()
        if program:
            st.divider()
            if not X.fits(ex, db.get_profile()):
                st.warning("This one doesn't match the equipment or limitations in your profile.")
            c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
            with c1:
                di = st.selectbox("Add to my program", range(len(program["days"])),
                                  format_func=lambda i: f"Day {chr(65 + i)} · {program['days'][i]['name']}", key=f"add_day_{ex['id']}")
            with c2:
                if st.button("Add", key=f"add_btn_{ex['id']}", width="stretch"):
                    if ex["id"] in {it["id"] for it in program["days"][di]["items"]}:
                        st.toast(f"{ex['name']} is already in Day {chr(65 + di)}")
                        return
                    profile = db.get_profile()
                    block = "cardio" if ex["kind"] == "cardio" else ("warmup" if ex.get("role") == "warmup" else
                                                                     "cooldown" if ex.get("role") == "cooldown" else "main")
                    program["days"][di]["items"].append({"id": ex["id"], "block": block, "slot": "custom",
                                                         "rx": P.base_rx(ex, profile["goal"]), "cue": ""})
                    order = {"warmup": 0, "main": 1, "cardio": 2, "cooldown": 3}
                    program["days"][di]["items"].sort(key=lambda it: order[it["block"]])
                    db.update_program(program)
                    st.toast(f"Added {ex['name']} to Day {chr(65 + di)}")


@st.dialog("Exercise", width="large")
def detail_dialog(ex_id: str, allow_add: bool = False) -> None:
    ex = X.get(ex_id)
    C.html(f"<div data-h='2' style='font:800 2rem/1 var(--display);letter-spacing:-.04em;margin:0 0 1rem'>{escape(ex['name'])}</div>")
    exercise_detail(ex, allow_add=allow_add)


@st.dialog("Swap exercise", width="large")
def swap_dialog(entry: dict | None, program_item: tuple[int, int] | None = None) -> None:
    """Swap either a live session entry or a program item (day_index, item_index)."""
    profile = db.get_profile()
    program = db.active_program()
    if entry:
        current = X.get(entry["exercise_id"])
        session_ids = {e["exercise_id"] for e in db.session_entries(entry["session_id"])}
    else:
        di, ii = program_item
        current = X.get(program["days"][di]["items"][ii]["id"])
        session_ids = {it["id"] for it in program["days"][di]["items"]}
    C.html(f"<div class='k-kicker'>Replacing</div><div data-h='3' style='font:700 1.5rem var(--display);margin:.4rem 0 1rem'>{escape(current['name'])}</div>")
    if st.session_state.get("swap_for") != current["id"]:  # a dialog closed with X leaves its picks behind
        for k in ("swap_pick", "swap_why", "swap_reason"):
            st.session_state.pop(k, None)
        st.session_state.swap_for = current["id"]
    options = planner.swap_options(profile, current, session_ids)
    if not options:
        st.info("No safe alternatives with your equipment. Try adding equipment in Settings.")
        return
    reason = st.text_input("Why swap? (optional, helps the coach)", placeholder="e.g. hurts my wrist, gym is busy, bored of it",
                           key="swap_reason")
    st.session_state.setdefault("swap_pick", options[0]["id"])
    online, _ = ai.status()
    if online and st.button("✦ Let the coach choose", key="swap_ai"):
        with st.spinner("Thinking…"):
            res = None
            try:
                res = ai.suggest_swap(profile, current, reason, options)
            except (ai.CoachOffline, ai.CoachConfused):
                st.caption("The coach couldn't answer. Pick from the list below.")
        if res:
            st.session_state.swap_pick = res["id"]
            st.session_state.swap_why = res.get("why", "")
    if st.session_state.get("swap_why"):
        C.html(C.coach_say(st.session_state.swap_why, meta="· swap"))
    ids = [o["id"] for o in options]
    if st.session_state.swap_pick not in ids:
        st.session_state.swap_pick = ids[0]
    pick = st.radio("Pick a replacement", ids, key="swap_pick",
                    format_func=lambda i: f"{X.get(i)['name']}  ·  {X.equipment_label(X.get(i))}  ·  {', '.join(X.get(i)['primaryMuscles'][:2])}")
    keep = st.checkbox("Keep this change in my program", value=True, key="swap_keep") if entry else True
    if st.button("Swap it  ⇄", type="primary", key="swap_go", width="stretch"):
        new = X.get(pick)
        units = profile.get("units", "kg")
        if entry:
            rx = P.base_rx(new, profile["goal"], entry["target"].get("minutes", 10))
            t = P.compute_target(new, rx, db.history(new["id"]), units)
            db.swap_entry(entry["id"], new["id"], t)
            if keep:
                sess = db.get_session(entry["session_id"])
                if sess["program_id"] == program["id"]:  # it may have been redesigned since this session started
                    for it in program["days"][sess["day_index"]]["items"]:
                        if it["id"] == current["id"]:
                            it.update(id=new["id"], rx=rx, cue="")
                    db.update_program(program)
        else:
            it = program["days"][di]["items"][ii]
            it.update(id=new["id"], rx=P.base_rx(new, profile["goal"], it["rx"].get("minutes", 10)), cue="")
            db.update_program(program)
        for k in ("swap_pick", "swap_why", "swap_reason"):
            st.session_state.pop(k, None)
        st.rerun()
