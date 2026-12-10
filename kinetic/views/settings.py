"""Settings: profile, coach connection, data and credits."""
from __future__ import annotations

import json

import streamlit as st

from .. import ai, db, planner
from ..config import db_path
from ..ui import components as C
from . import common


@st.dialog("Start over?")
def _reset() -> None:
    st.write("This deletes your profile, programs, every logged session and the chat. Your coach connection is kept.")
    if st.button("Yes, erase everything", type="primary", key="reset_go", width="stretch"):
        db.reset_all()
        st.session_state.clear()
        st.rerun()


def render(profile: dict, program: dict) -> None:
    C.html("<div style='padding:1.6rem 0 .6rem'><div class='k-kicker rise'><span class='dot'></span>Settings</div>"
           f"<div data-h='1' class='k-title' style='font-size:clamp(2.4rem,5vw,4.4rem)'>{C.letters('Tune it', .05, .04, accent_from=1)}</div></div>")

    C.section("01", "You", "changes apply to your next program")
    edited = common.profile_editor(profile, key="set")
    changed = {k: edited.get(k) for k in edited} != {k: profile.get(k) for k in edited}
    a, b, _ = st.columns([1.3, 1.8, 2])
    with a:
        if st.button("Save profile", type="primary", key="set_save", disabled=not changed, width="stretch"):
            db.save_profile(edited)
            st.toast("Profile saved")
            st.rerun()
    with b:
        if st.button("Save & redesign program", key="set_redesign", disabled=not changed, width="stretch"):
            db.save_profile(edited)
            online, _ = ai.status()
            with st.spinner("Designing your new program…"):
                db.save_program(planner.generate(edited, use_ai=online))
            st.session_state.pop("day_pick", None)
            common.go("Plan")
            st.rerun()

    C.section("02", "Coach", "language model connection")
    common.coach_connect("set")

    C.section("03", "Your data", str(db_path()))
    a, b, _ = st.columns([1.3, 1.3, 2.4])
    with a:
        st.download_button("⇣ Export everything (JSON)", data=json.dumps(db.export_all(), indent=2, default=str),
                           file_name="kinetic-export.json", mime="application/json", key="set_export", width="stretch")
    with b:
        if st.button("Erase & start over", key="set_reset", width="stretch"):
            _reset()

    C.section("04", "Credits", "")
    C.html(
        "<div class='k-note' style='line-height:2'>"
        "Exercise data: <a href='https://github.com/yuhonas/free-exercise-db' target='_blank'>free-exercise-db</a> "
        "(Unlicense / public domain), plus Kinetic originals.<br>"
        "Type: Unbounded, Bricolage Grotesque, Instrument Serif, JetBrains Mono (SIL Open Font License).<br>"
        "Kinetic is a coaching tool, not medical advice. Check with a doctor before starting if you have a health condition."
        "</div>"
    )
