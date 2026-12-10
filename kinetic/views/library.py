"""Library: browse all 887 exercises with filters."""
from __future__ import annotations

from html import escape

import streamlit as st

from .. import exercises as X
from ..ui import components as C
from ..ui.bodymap import body_svg
from . import dialogs

PER_PAGE = 12


def render(profile: dict, program: dict) -> None:
    C.html("<div style='padding:1.6rem 0 .6rem'><div class='k-kicker rise'><span class='dot'></span>Library · "
           f"{len(X.catalog())} movements</div>"
           f"<div data-h='1' class='k-title' style='font-size:clamp(2.4rem,5vw,4.4rem)'>{C.letters('Every move', .05, .04, accent_from=1)}</div></div>")
    a, b, c, d = st.columns([1.8, 2.3, 1.25, 1.25], vertical_alignment="bottom")
    with a:
        q = st.text_input("Search", placeholder="squat, plank, stretch…", key="lib_q")
    with b:
        kind = st.segmented_control("Type", ["strength", "cardio", "mobility", "power"], format_func=X.KIND_LABEL.get,
                                    key="lib_kind")
    with c:
        eq = st.selectbox("Equipment", [None, "bodyweight", *X.EQUIPMENT],
                          format_func=lambda e: "Any equipment" if e is None else "Bodyweight" if e == "bodyweight" else X.EQUIPMENT[e].split(" (")[0],
                          key="lib_eq")
    with d:
        mus = st.selectbox("Muscle", [None, *X.all_muscles()], format_func=lambda m: "Any muscle" if m is None else m.title(),
                           key="lib_mus")
    mine = st.toggle("Only what I can do with my equipment", value=True, key="lib_mine")
    results = X.search(q, kind, eq, mus)
    if mine:
        ok = {e["id"] for e in X.eligible(profile)} | {e["id"] for e in X.catalog().values()
                                                          if e["kind"] == "mobility" and X.is_available(e, X.user_gear(profile.get("equipment")))}
        results = [e for e in results if e["id"] in ok]
    pages = max(1, (len(results) + PER_PAGE - 1) // PER_PAGE)
    C.html(f"<div class='k-note' style='margin:.4rem 0 1rem'>{len(results)} result{'s' if len(results) != 1 else ''}</div>")
    if not results:
        C.html("<div class='k-card k-empty'><div data-h='3'>Nothing matches.</div><p class='k-lede' style='margin:0 auto'>Loosen a filter.</p></div>")
        return
    sig = f"{q}|{kind}|{eq}|{mus}|{mine}"
    if st.session_state.get("lib_sig") != sig:
        st.session_state.lib_sig = sig
        st.session_state.pop("lib_page", None)
    page = st.session_state.get("lib_page", 1)
    chunk = results[(page - 1) * PER_PAGE: page * PER_PAGE]
    for r in range(0, len(chunk), 3):
        cols = st.columns(3)
        for j, (col, ex) in enumerate(zip(cols, chunk[r:r + 3])):
            color = X.KIND_COLORS[ex["kind"]]
            with col:
                C.html(
                    f"<div class='k-card k-lib' style='--c:{color};animation-delay:{(r + j) * .04:.2f}s'>"
                    f"<div class='top'><div><div class='k-chip-kind'>{X.KIND_LABEL[ex['kind']]}{' · ★ staple' if ex['staple'] else ''}</div>"
                    f"<div data-h='4' style='margin-top:.45rem!important'>{escape(ex['name'])}</div></div>"
                    f"{body_svg(ex['primaryMuscles'], ex['secondaryMuscles'], color)}</div>"
                    f"<div style='display:flex;flex-wrap:wrap;gap:.35rem;margin-top:auto'>{C.tag(X.equipment_label(ex))}{C.tag(ex['level'])}</div></div>"
                )
                if st.button("Details  →", key=f"lib_open_{ex['id']}", type="tertiary"):
                    dialogs.detail_dialog(ex["id"], allow_add=True)
    if pages > 1:
        st.space("small")
        st.pagination(pages, key="lib_page")
