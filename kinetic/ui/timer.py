"""Animated rest / hold / cardio timer that lives in the page (no reruns).

Only markup is rendered here. The timer engine is global (``theme.JS``): one
delegated click handler and one ticker paint every ``.k-timer`` on the page
from its data attributes. State is kept on ``window`` keyed by timer id, so
Streamlit reruns, which reuse or replace DOM nodes, never break a countdown.
"""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
.k-timer{display:grid;grid-template-columns:auto 1fr;gap:1.4rem;align-items:center;padding:1.2rem 1.4rem}
.k-timer .dial{position:relative;width:132px;height:132px}
.k-timer .dial svg{width:100%;height:100%;transform:rotate(-90deg)}
.k-timer .dial .trk{fill:none;stroke:rgba(255,255,255,.07);stroke-width:7}
.k-timer .dial .arc{fill:none;stroke:var(--tc,#FF5B23);stroke-width:7;stroke-linecap:round;transition:stroke-dashoffset .25s linear;filter:drop-shadow(0 0 8px var(--tc,#FF5B23))}
.k-timer .dial .sec{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.k-timer .dial .sec b{font:700 1.9rem/1 'JetBrains Mono',monospace;letter-spacing:-.04em;color:#F3EEE6}
.k-timer .dial .sec span{font:500 .58rem 'JetBrains Mono',monospace;letter-spacing:.2em;color:#8C877F;margin-top:.4rem;text-transform:uppercase}
.k-timer.run .dial .sec b{color:#fff}
.k-timer.done .dial{animation:tdone .5s ease 3}
@keyframes tdone{50%{transform:scale(1.08)}}
.k-timer .ctl{display:flex;flex-wrap:wrap;gap:.45rem}
.k-timer .ctl button{font:600 .7rem 'JetBrains Mono',monospace;letter-spacing:.1em;text-transform:uppercase;color:#CFC8BD;background:rgba(255,255,255,.03);
  border:1px solid rgba(243,238,230,.14);border-radius:10px;padding:.55rem .75rem;cursor:pointer;transition:all .3s cubic-bezier(.2,.8,.2,1)}
.k-timer .ctl button:hover{border-color:#FF5B23;color:#fff;transform:translateY(-1px)}
.k-timer .ctl button.on{background:rgba(255,91,35,.15);border-color:#FF5B23;color:#fff}
.k-timer .ctl button.go{background:linear-gradient(180deg,#FF7A45,#FF5B23);color:#140803;border:0;padding:.55rem 1.1rem}
.k-timer .hint{font:400 1rem/1.3 'Instrument Serif',serif;font-style:italic;color:#8C877F;margin-top:.6rem;width:100%}
</style>
"""




def timer(timer_id: str, mode: str = "rest", presets: tuple[int, ...] = (45, 60, 90, 120), default: int = 60,
          color: str = "#FF5B23", target_seconds: int = 0, hint: str = "") -> None:
    label = {"rest": "rest", "hold": "hold", "cardio": "elapsed"}.get(mode, mode)
    buttons = "" if mode == "cardio" else "".join(f"<button data-s='{p}'>{p}s</button>" for p in presets)
    hint_html = f"<div class='hint'>{hint}</div>" if hint else ""
    body = (
        f"{CSS}<div class='k-card k-timer' data-ktimer='{timer_id}' data-mode='{mode}' data-dflt='{default}' "
        f"data-target='{target_seconds}' style='--tc:{color}'>"
        "<div class='dial'><svg viewBox='0 0 132 132'><circle class='trk' cx='66' cy='66' r='58'/>"
        "<circle class='arc' cx='66' cy='66' r='58' style='stroke-dasharray:364.4'/></svg>"
        f"<div class='sec'><b>{default // 60:02d}:{default % 60:02d}</b><span>{label}</span></div></div>"
        f"<div><div class='ctl'>{buttons}<button class='go'>Start</button><button class='rst'>↺ Reset</button></div>{hint_html}</div></div>"
    )
    st.markdown(body.replace("\n", " "), unsafe_allow_html=True)
