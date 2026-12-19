"""Shared view pieces: top bar, profile editor, coach connection, summaries."""
from __future__ import annotations

import time
from html import escape
from typing import Iterator

import streamlit as st

from .. import ai, db
from ..config import hosted_demo
from .. import exercises as X
from .. import progression as P
from ..ui import components as C

BLOCK_LABEL = {"warmup": "Warm-up", "main": "The work", "cardio": "Engine", "cooldown": "Cool-down"}
NAV = ["Today", "Plan", "Progress", "Library", "Coach", "Settings"]


def topbar() -> str:
    st.session_state.setdefault("view", "Today")
    if st.session_state.get("nav_to"):
        st.session_state.view = st.session_state.pop("nav_to")
    online, detail = ai.status()
    if hosted_demo():
        C.html("<div class='k-note' style='text-align:center'>Online demo: nothing you enter is kept after you close this tab. "
               "Run Kinetic on your own computer to keep your history and use the AI coach.</div>")
    with st.container(key="topbar"):
        c1, c2, c3 = st.columns([2.1, 5.2, 2.1], vertical_alignment="center")
        with c1:
            C.html(f"<div class='k-logo'>{C.LOGO}<div><b>KINETIC</b><small>AI WORKOUT COACH</small></div></div>")
        with c2:
            st.segmented_control("Navigate", NAV, key="view", label_visibility="collapsed", required=True)
        with c3:
            state = "on" if online else "off"
            word = "Coach online" if online else "Coach offline"
            C.html(f"<div class='k-status {state}' title='{escape(detail)}'><span class='led'></span>{word}"
                   f"<em>· {escape(detail or '—')}</em></div>")
    return st.session_state.view or "Today"


def go(view: str) -> None:
    st.session_state.nav_to = view


# ------------------------------------------------------------------ profile editor
def profile_editor(draft: dict, key: str = "pf") -> dict:
    """Interactive editor for a profile dict; returns the edited copy."""
    d = dict(draft)
    a, b = st.columns([1, 1], gap="large")
    with a:
        d["name"] = st.text_input("What should your coach call you?", value=d.get("name", ""), key=f"{key}_name",
                                  placeholder="First name")
        d["goal"] = st.pills("Main goal", list(ai.GOALS), format_func=ai.GOALS.get, default=d.get("goal", "health"),
                             key=f"{key}_goal", required=True)
        d["experience"] = st.pills("Experience", list(ai.EXPERIENCE), format_func=ai.EXPERIENCE.get,
                                   default=d.get("experience", "new"), key=f"{key}_exp", required=True)
        c1, c2 = st.columns(2)
        with c1:
            d["days"] = st.segmented_control("Sessions / week", [2, 3, 4, 5], default=d.get("days", 3),
                                             key=f"{key}_days", required=True)
        with c2:
            d["minutes"] = st.segmented_control("Minutes / session", [20, 30, 45, 60], default=d.get("minutes", 30),
                                                key=f"{key}_min", required=True)
    with b:
        d["equipment"] = st.pills("Equipment you can use (bodyweight always counts)", list(X.EQUIPMENT),
                                  format_func=X.EQUIPMENT.get, selection_mode="multi",
                                  default=d.get("equipment", []), key=f"{key}_eq")
        d["limitations"] = st.pills("Anything to be careful with?", list(X.LIMITATIONS),
                                    format_func=X.LIMITATIONS.get, selection_mode="multi",
                                    default=d.get("limitations", []), key=f"{key}_lim")
        d["units"] = st.segmented_control("Units", ["kg", "lb"], default=d.get("units", "kg"), key=f"{key}_units",
                                          required=True)
    return d


# ------------------------------------------------------------------ coach connection
RECOMMENDED = ["llama3.2:3b", "qwen2.5:7b", "gemma3:4b", "llama3.1:8b"]


def coach_connect(key: str = "cc") -> bool:
    """Provider + model picker. Returns True when a working model is saved."""
    if hosted_demo():
        C.html("<div class='k-note'>The AI coach needs a model on your own computer, so it is off in this online demo. "
               "Plans, logging and progression all work with the built-in rules.</div>")
        return False
    s = ai.settings()
    prov = st.segmented_control("Where does your coach run?", list(ai.PROVIDERS),
                                format_func=lambda p: ai.PROVIDERS[p]["label"].split(" ·")[0],
                                default=s["provider"], key=f"{key}_prov", required=True)
    meta = ai.PROVIDERS[prov]
    base = s["base_url"] if prov == s["provider"] else meta["base_url"]
    c1, c2 = st.columns([3, 2])
    with c1:
        base = st.text_input("Server address", value=base, key=f"{key}_url_{prov}")
    with c2:
        key_val = st.text_input("API key", value=s.get("keys", {}).get(prov, ""),
                                type="password", key=f"{key}_key_{prov}",
                                placeholder="needed for OpenAI" if meta["needs_key"] else "not needed locally")
    trial = {"provider": prov, "base_url": base.strip(), "api_key": key_val.strip(), "model": s.get("model", ""),
             "keys": {**s.get("keys", {}), prov: key_val.strip()}}  # looking at another provider must not lose a key
    models: list[str] = []
    err = ""
    try:
        models = ai.list_models(trial)
    except ai.CoachOffline as e:
        err = str(e)
    if models:
        default = s["model"] if s["model"] in models else next((m for r in RECOMMENDED for m in models if m.startswith(r.split(":")[0])), models[0])
        model = st.selectbox(f"Model · {len(models)} found", models, index=models.index(default), key=f"{key}_model_{prov}")
        trial["model"] = model
        if trial != s:
            db.save_ai_settings(trial)
            ai.invalidate_status()
        C.html(f"<div class='k-note'>● Connected to {escape(meta['label'])} using <b style='color:#D4FF3F'>{escape(model)}</b></div>")
        return True
    if prov == "ollama":
        C.html(
            "<div class='k-card' style='padding:1.2rem 1.4rem'><div class='k-kicker'><span class='dot'></span>Set up a free local coach in 2 steps</div>"
            "<ol style='margin:.9rem 0 0;color:#CFC9BF;line-height:1.9'>"
            "<li>Install <b>Ollama</b> from <span style='color:#FF8A4C'>ollama.com/download</span> and open it.</li>"
            "<li>In a terminal run <code style='color:#D4FF3F'>ollama pull llama3.2</code> (about 2 GB, one time).</li></ol>"
            "<div class='k-note' style='margin-top:.8rem'>Everything stays on this computer. Then press “Check again”.</div></div>"
        )
    elif err:
        C.html(f"<div class='k-note'>Couldn't connect: {escape(err[:160])}</div>")
    st.button("↻ Check again", key=f"{key}_retry", on_click=ai.invalidate_status)
    return False


# ------------------------------------------------------------------ summaries
def entry_line(e: dict, units: str) -> str:
    ex = X.get(e["exercise_id"]) or {"name": e["exercise_id"]}
    ds = [s for s in e["sets"] if s.get("done")]
    m = e["target"]["mode"]
    if m == "weighted":
        body = ", ".join(f"{s.get('w') or 0:g}{units}×{s.get('r') or 0}" for s in ds)
    elif m == "reps":
        body = ", ".join(f"{s.get('r') or 0} reps" for s in ds)
    elif m in ("hold", "stretch", "flow"):
        body = ", ".join(f"{s.get('s') or 0}s" for s in ds)
    else:
        body = f"{round(sum((s.get('s') or 0) for s in ds) / 60)} min"
    feel = P.FEEL_LABEL.get(e.get("feel"), "")
    return f"{ex['name']}: {body}" + (f" (felt {feel.lower()})" if feel else "")


def recent_lines(units: str, n_sessions: int = 4) -> list[str]:
    out = []
    for s in db.finished_sessions(n_sessions):
        es = [e for e in db.session_entries(s["id"]) if e["done"] and not e["skipped"] and e["block"] in ("main", "cardio")]
        out.append(f"{s['finished_at'][:10]} {s['day_name']}: " + "; ".join(entry_line(e, units) for e in es))
    return out


def stream_say(chunks: Iterator[str], slot, meta: str) -> str:
    """Show the coach's words as they arrive; returns "" if the model failed.

    Streaming matters for more than looks: Streamlit only notices a button press between updates, so one
    long blocking call would freeze "Start session" until the model had finished.
    """
    text, painted = "", 0.0
    try:
        for c in chunks:
            text += c
            if time.time() - painted > 0.08:
                C.html(C.coach_say(text, meta=meta, thinking=True, animate=False), slot)
                painted = time.time()
    except (ai.CoachOffline, ai.CoachConfused):
        return ""
    return text.strip().strip('"“”')  # small models like to quote themselves


def ai_problem(program: dict) -> None:
    """Say so when the coach was asked to design the program but the built-in rules had to."""
    if program.get("ai_error"):
        C.html("<div class='k-note' style='color:#FFC23D;margin:.6rem 0'>The coach couldn't design this one, so Kinetic's built-in rules did. "
               f"It is a complete plan. Reason: {escape(program['ai_error'])}</div>")
