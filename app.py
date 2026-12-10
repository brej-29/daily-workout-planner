"""Kinetic: a local, AI-coached workout planner for beginners.

Run with:  streamlit run app.py      (or: python launcher.py for the desktop window)
"""
from __future__ import annotations

import streamlit as st

from kinetic import db
from kinetic.config import ROOT
from kinetic.ui import theme
from kinetic.views import coach, common, library, onboarding, plan, progress, settings, today

st.set_page_config(
    page_title="Kinetic · AI workout coach",
    page_icon=str(ROOT / "static" / "icon.png"),
    layout="wide",
    initial_sidebar_state="collapsed",
)
db.init()
theme.inject()

profile = db.get_profile()
program = db.active_program()

if not profile or not program:
    onboarding.render()
    st.stop()

profile.setdefault("units", "kg")
view = common.topbar()
{
    "Today": today.render,
    "Plan": plan.render,
    "Progress": progress.render,
    "Library": library.render,
    "Coach": coach.render,
    "Settings": settings.render,
}.get(view, today.render)(profile, program)
