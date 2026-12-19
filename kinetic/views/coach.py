"""Coach: chat with the AI coach, grounded in the athlete's profile and history."""
from __future__ import annotations

from html import escape

import streamlit as st

from .. import ai, db
from ..ui import components as C
from . import common

PROMPTS = [
    "Why did my target change?",
    "I only have 15 minutes today. What should I do?",
    "My legs are sore from last time. Train or rest?",
    "How do I know if I'm pushing hard enough?",
    "What should I eat after a workout?",
]
FIRST_PROMPTS = [
    "How do I pick a starting weight?",
    "I only have 15 minutes today. What should I do?",
    "How sore is normal after a first workout?",
    "How do I know if I'm pushing hard enough?",
    "What should I eat after a workout?",
]


def render(profile: dict, program: dict) -> None:
    online, detail = ai.status()
    C.html("<div style='padding:1.6rem 0 .4rem;display:flex;gap:1.4rem;align-items:center'>"
           f"<div class='k-orb{'' if online else ''}' style='width:76px;height:76px'></div><div>"
           f"<div class='k-kicker rise'><span class='dot'></span>{'Online · ' + escape(detail) if online else 'Offline'}</div>"
           f"<div data-h='1' class='k-title' style='font-size:clamp(2.2rem,4.6vw,4rem);margin:.4rem 0 0!important'>{C.letters('Ask your coach', .05, .03, accent_from=2)}</div></div></div>")
    if not online:
        C.html(C.coach_say("I'm offline right now. Connect a model in Settings and I'll be right here, "
                           "with your whole training history in mind.", meta="· offline"))
        if st.button("Open settings  →", type="primary", key="coach_settings"):
            common.go("Settings")
            st.rerun()
        return

    history = db.chat_history()
    if not history:
        C.html(C.coach_say(f"Hi{' ' + profile['name'] if profile.get('name') else ''}. I can see your program and every set "
                           "you've logged. Ask me anything: technique, soreness, swapping things around, motivation.",
                           meta="· chat"))
    pick = st.pills("Try asking", PROMPTS if db.last_finished() else FIRST_PROMPTS, key="coach_pick", label_visibility="collapsed")
    for h in history:
        with st.chat_message(h["role"], avatar=":material/person:" if h["role"] == "user" else None):
            st.markdown(h["content"])
    q = st.chat_input("Ask about your training…")
    if pick and not q:
        q = pick
        st.session_state.pop("coach_pick", None)
    if q:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(q)
        db.chat_add("user", q)
        msgs = ai.chat_messages(profile, program, common.recent_lines(profile.get("units", "kg")), history, q)
        with st.chat_message("assistant"):
            try:
                answer = st.write_stream(ai.stream(msgs))
            except (ai.CoachOffline, ai.CoachConfused) as e:
                answer = f"I couldn't get an answer from the model ({str(e)[:80]}). Try again in a moment."
                st.markdown(answer)
        db.chat_add("assistant", answer if isinstance(answer, str) else str(answer))
        if pick:
            st.rerun()
    if history:
        if st.button("Clear conversation", key="coach_clear", type="tertiary"):
            db.chat_clear()
            st.rerun()
    C.html("<div class='k-note' style='margin-top:1.4rem'>Coaching, not medical advice. If something hurts sharply, stop and see a professional.</div>")
