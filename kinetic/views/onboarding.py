"""First run: welcome → connect coach → tell the coach about you → review → program reveal."""
from __future__ import annotations

from html import escape

import streamlit as st

from .. import ai, db, planner
from .. import exercises as X
from ..config import hosted_demo
from ..ui import components as C
from . import common

EXAMPLES = {
    "Desk worker, home": "I'm Sam, 34, I sit at a desk all day and my lower back gets stiff. I have a pair of dumbbells at home and maybe 30 minutes, three times a week. I've never really trained.",
    "Gym newbie": "Just joined a gym, want to get stronger and lose a bit of belly. Can go 4 times a week for about 45 minutes. Knees are a bit sensitive.",
    "Zero equipment": "No equipment, small apartment, I want to feel healthier and have more energy. 20 minutes, twice a week to start. Please no jumping, neighbours downstairs!",
}


def _steps(n: int) -> None:
    dots = "".join(
        f"<div style='flex:1;height:4px;border-radius:4px;background:{'linear-gradient(90deg,#FF5B23,#FF3E7A)' if i < n else 'rgba(255,255,255,.07)'};"
        f"transition:all .6s'></div>" for i in range(4)
    )
    C.html(f"<div style='display:flex;gap:6px;margin:.4rem 0 2.2rem'>{dots}</div>")


def _set_example(choice_key: str) -> None:
    pick = st.session_state.get(choice_key)
    if pick:
        st.session_state.ob_text = EXAMPLES[pick]


def render() -> None:
    st.session_state.setdefault("ob_step", 0)
    step = st.session_state.ob_step
    hosted = hosted_demo()  # no coach to connect there, and nothing is kept

    if step == 0:
        C.html(
            "<div style='padding:9vh 0 2rem;position:relative'>"
            "<div class='k-kicker rise'><span class='dot'></span>" + ("Online demo · nothing is kept" if hosted else "Local · private · AI-coached") + "</div>"
            f"<div data-h='1' class='k-mega' style='margin-top:1.6rem'>{C.letters('KINETIC', 0.15, 0.07)}</div>"
            "<p class='k-lede rise d5' style='margin-top:1.6rem;font-size:1.9rem'>Your first hundred workouts, coached.<br>"
            "<span style='color:#8C877F'>A plan that remembers you, and gets a little harder every time you get a little stronger.</span></p></div>"
        )
        a, b, _ = st.columns([1.3, 1, 3])
        with a:
            if st.button("Begin  →", type="primary", key="ob_next", width="stretch"):
                st.session_state.ob_step = 2 if hosted else 1
                st.rerun()
        C.html(C.marquee([("Exercises", str(len(X.catalog()))), ("Strength", ""), ("Bodyweight", ""), ("Cardio", ""), ("Mobility", ""),
                          *([] if hosted else [("Runs", "offline"), ("Your data", "stays here")]), ("Progression", "automatic")]))
        return

    _steps(step)

    if step == 1:
        C.html("<div class='k-step rise'>Step 01 · Connect your coach</div>"
               "<div data-h='2' class='k-h2 rise d1'>Meet the brain behind your plan.</div>"
               "<p class='k-lede rise d2'>Kinetic's coach runs on a language model. Use a free local one with Ollama "
               "(nothing leaves your computer) or plug in another provider.</p>")
        st.space("small")
        ok = common.coach_connect("ob")
        st.space("medium")
        a, b, _ = st.columns([1.3, 1.3, 2.4])
        with a:
            if st.button("Continue  →", type="primary", key="ob_next", disabled=not ok, width="stretch"):
                st.session_state.ob_step = 2
                st.rerun()
        with b:
            if not ok and st.button("Continue without coach", key="ob_skip", width="stretch",
                                    help="Plans still work with built-in rules. Connect the coach any time in Settings."):
                st.session_state.ob_step = 2
                st.rerun()
        return

    if step == 2:
        name = ""
        C.html("<div class='k-step rise'>Step 02 · Tell me about you</div>"
               "<div data-h='2' class='k-h2 rise d1'>Talk to me like you'd talk to a coach.</div>"
               "<p class='k-lede rise d2'>Your goals, your time, what you have at home, anything that hurts. "
               "Plain words are perfect.</p>")
        st.pills("Need a nudge? Try one of these", list(EXAMPLES), key="ob_example",
                 on_change=_set_example, args=("ob_example",))
        st.session_state.setdefault("ob_text", "")
        st.text_area("About you", key="ob_text", height=150, label_visibility="collapsed",
                     placeholder="e.g. I'm 41, want to get stronger for hiking, have a kettlebell and resistance bands, "
                                 "my right shoulder clicks, 3 days a week, 30 minutes…")
        online, _ = ai.status()
        slot = st.empty()
        a, b, c, _ = st.columns([1.5, 1.3, 1, 1.2])
        with a:
            go = st.button("Read me, coach  →", type="primary", key="ob_intake", width="stretch",
                           disabled=not (online and st.session_state.ob_text.strip()))
        with b:
            manual = st.button("I'll fill it in myself", key="ob_manual", width="stretch")
        with c:
            if st.button("← Back", key="ob_back", width="stretch"):
                st.session_state.ob_step = 0 if hosted else 1
                st.rerun()
        if go:
            C.html(C.loader("Your coach is listening"), slot)
            try:
                draft = ai.intake(st.session_state.ob_text)
                st.session_state.ob_draft = draft
                st.session_state.ob_step = 3
                st.rerun()
            except Exception as e:  # noqa: BLE001
                C.html(f"<div class='k-note'>The coach couldn't answer ({escape(str(e)[:120])}). You can fill it in yourself.</div>", slot)
        if manual:
            st.session_state.ob_draft = {"name": name, "goal": "health", "days": 3, "minutes": 30, "equipment": [],
                                         "limitations": [], "experience": "new", "summary": ""}
            st.session_state.ob_step = 3
            st.rerun()
        if not online:
            C.html("<div class='k-note' style='margin-top:.6rem'>" + (
                "The AI coach is off in this online demo: press “I'll fill it in myself”." if hosted else
                "Coach offline: fill in your details yourself, or go back and connect a model.") + "</div>")
        return

    if step == 3:
        draft = st.session_state.get("ob_draft", {})
        C.html("<div class='k-step rise'>Step 03 · Fine-tune</div>"
               "<div data-h='2' class='k-h2 rise d1'>Here's what I heard.</div>")
        if draft.get("summary"):
            C.html(C.coach_say(draft["summary"], meta="· intake"))
            st.space("small")
        edited = common.profile_editor(draft, key="ob")
        st.space("medium")
        a, b, _ = st.columns([1.6, 1, 2.4])
        with a:
            if st.button("Design my program  →", type="primary", key="ob_design", width="stretch"):
                st.session_state.ob_profile = edited
                st.session_state.ob_step = 4
                st.session_state.pop("ob_program", None)
                st.rerun()
        with b:
            if st.button("← Back", key="ob_back", width="stretch"):
                st.session_state.ob_step = 2
                st.rerun()
        return

    if step == 4:
        profile = st.session_state.ob_profile
        if "ob_program" not in st.session_state:
            slot = st.empty()
            online, _ = ai.status()
            C.html(C.loader("Designing your program" if online else "Building your program"), slot)
            st.session_state.ob_program = planner.generate(profile, use_ai=online)
            slot.empty()
        prog = st.session_state.ob_program
        C.html(f"<div class='k-step rise'>Step 04 · Your program</div>"
               f"<div data-h='2' class='k-mega' style='font-size:clamp(2.6rem,7vw,5.6rem);margin-top:.8rem'>{C.letters(prog['name'], .1, .04, accent_from=1)}</div>")
        if prog.get("intro"):
            C.html(C.coach_say(prog["intro"], meta="· designed for you"))
        common.ai_problem(prog)
        cols = st.columns(len(prog["days"]))
        for i, (col, day) in enumerate(zip(cols, prog["days"])):
            mains = [X.get(it["id"]) for it in day["items"] if it["block"] in ("main", "cardio")]
            rows = "".join(
                f"<div style='display:flex;gap:.6rem;align-items:center;padding:.42rem 0;border-top:1px solid rgba(255,255,255,.05)'>"
                f"<i style='width:6px;height:6px;border-radius:50%;background:{X.KIND_COLORS[m['kind']]};flex:none'></i>"
                f"<span style='font-size:.9rem;color:#D8D1C6'>{escape(m['name'])}</span></div>" for m in mains if m
            )
            with col:
                C.html(f"<div class='k-card rise d{i + 1}' style='padding:1.3rem 1.3rem 1rem;height:100%'>"
                       f"<div class='k-kicker'>Day {chr(65 + i)}</div>"
                       f"<div data-h='3' style='font:700 1.5rem var(--display);margin:.5rem 0 .2rem;letter-spacing:-.03em'>{escape(day['name'])}</div>"
                       f"<div style='font:italic 1.05rem var(--serif);color:#9C958A;margin-bottom:.8rem'>{escape(day['focus'])}</div>{rows}</div>")
        st.space("medium")
        a, b, c, _ = st.columns([1.5, 1.4, 1, 1.1])
        with a:
            if st.button("Enter Kinetic  →", type="primary", key="ob_go", width="stretch"):
                profile = {k: v for k, v in profile.items() if k != "summary"}
                db.save_profile(profile)
                db.save_program(prog)
                for k in [k for k in st.session_state if k.startswith("ob_")]:
                    del st.session_state[k]
                st.session_state.view = "Today"
                st.rerun()
        with b:
            if st.button("↻ Design another", key="ob_again", width="stretch"):
                st.session_state.pop("ob_program", None)
                st.rerun()
        with c:
            if st.button("← Back", key="ob_back", width="stretch"):
                st.session_state.ob_draft = profile
                st.session_state.ob_step = 3
                st.rerun()
