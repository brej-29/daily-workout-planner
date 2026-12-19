"""Kinetic design system.

Concept: *training ground*. A dark, warm-black field with living topographic
contour lines (elevation = progress). An ember light follows the cursor and
lights the terrain under it. Type pairs a wide, athletic display face
(Unbounded) with a characterful grotesque (Bricolage Grotesque), an editorial
italic serif for the coach's voice (Instrument Serif) and a mono for numbers
and labels (JetBrains Mono). All fonts are SIL OFL and bundled locally.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import streamlit as st

INK = "#09090B"
BONE = "#F3EEE6"
MUTE = "#8C877F"
EMBER = "#FF5B23"
EMBER_2 = "#FF8A4C"
VOLT = "#D4FF3F"
ROSE = "#FF3E7A"
VIOLET = "#8F7BFF"
AMBER = "#FFC23D"


@lru_cache(maxsize=1)
def _topo_paths() -> str:
    """Procedural topographic map: two hills of wobbly concentric contours."""
    rng = random.Random(42)
    hills = [(380, 300, 17, 1.0), (1260, 760, 15, 0.9), (1450, 120, 7, 0.7)]
    paths = []
    for hx, hy, rings, sq in hills:
        p1, p2, p3 = (rng.random() * 6.28 for _ in range(3))
        for i in range(rings):
            r0 = 34 + i * 36
            pts = []
            n = 140
            for k in range(n + 1):
                th = 2 * math.pi * k / n
                r = r0 * (1 + 0.13 * math.sin(3 * th + p1 + i * 0.21)
                          + 0.07 * math.sin(5 * th + p2 - i * 0.33)
                          + 0.035 * math.sin(9 * th + p3 + i * 0.5))
                pts.append(f"{hx + r * math.cos(th) * 1.25:.1f},{hy + r * math.sin(th) * sq:.1f}")
            idx = " class='ix'" if i % 5 == 4 else ""
            paths.append(f"<path{idx} d='M{' L'.join(pts)}Z'/>")
    return "".join(paths)


def _topo_svg(cls: str) -> str:
    return (
        f"<svg class='{cls}' viewBox='0 0 1600 1000' preserveAspectRatio='xMidYMid slice' "
        f"xmlns='http://www.w3.org/2000/svg'>{_topo_paths()}</svg>"
    )


GRAIN = (
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'>"
    "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
    "<feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .9 0'/></filter>"
    "<rect width='100%25' height='100%25' filter='url(%23n)'/></svg>"
)

CSS = r"""
@font-face{font-family:'Unbounded';src:url('app/static/fonts/Unbounded.ttf') format('truetype');font-weight:200 900;font-display:swap}
@font-face{font-family:'Bricolage';src:url('app/static/fonts/BricolageGrotesque.ttf') format('truetype');font-weight:200 800;font-display:swap}
@font-face{font-family:'Instrument Serif';src:url('app/static/fonts/InstrumentSerif-Italic.ttf') format('truetype');font-style:italic;font-display:swap}
@font-face{font-family:'Instrument Serif';src:url('app/static/fonts/InstrumentSerif-Regular.ttf') format('truetype');font-style:normal;font-display:swap}
@font-face{font-family:'JetBrains Mono';src:url('app/static/fonts/JetBrainsMono.ttf') format('truetype');font-weight:100 800;font-display:swap}

:root{
  --ink:#09090B; --ink2:#111114; --ink3:#18181C; --line:rgba(243,238,230,.08); --line2:rgba(243,238,230,.14);
  --bone:#F3EEE6; --mute:#8C877F; --dim:#918C84;
  --ember:#FF5B23; --ember2:#FF8A4C; --volt:#D4FF3F; --rose:#FF3E7A; --violet:#8F7BFF; --amber:#FFC23D;
  --display:'Unbounded',system-ui,sans-serif; --body:'Bricolage',system-ui,sans-serif;
  --serif:'Instrument Serif',Georgia,serif; --mono:'JetBrains Mono',ui-monospace,monospace;
  --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
  --cx:50vw; --cy:40vh;
}

/* ---------- chrome ---------- */
html,body{background:var(--ink)!important}
.stApp{background:transparent!important;color:var(--bone);font-family:var(--body)}
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"],#MainMenu,footer{display:none!important}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none!important}
[data-testid="stAppViewContainer"]{background:transparent!important}
[data-testid="stMainBlockContainer"]{max-width:1240px;padding:1.4rem 2rem 6rem!important;position:relative;z-index:2}
[data-testid="stBottom"]>div{background:transparent!important}
[data-testid="stBottomBlockContainer"]{max-width:1240px;padding-bottom:1.6rem!important}
::selection{background:var(--ember);color:var(--ink)}
*{scrollbar-width:thin;scrollbar-color:#2a2a30 transparent}
h1,h2,h3,h4,[data-h]{font-family:var(--display);letter-spacing:-.02em}
p,li,label,span,div{font-family:inherit}
.stMarkdown p{color:#CFC9BF}
[data-testid="stHtml"]{line-height:1.35}

/* helper elements (background, scripts) take no space */
[data-testid="stElementContainer"]:has(.k-bg),[data-testid="stElementContainer"]:has(.k-js),
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] style:only-child){position:absolute!important;height:0!important;margin:0!important;overflow:visible}

/* ---------- living background ---------- */
.k-bg{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;background:
  radial-gradient(1200px 700px at 85% -10%,rgba(255,91,35,.10),transparent 60%),
  radial-gradient(900px 700px at -10% 110%,rgba(143,123,255,.08),transparent 60%),var(--ink)}
.k-aurora{position:absolute;border-radius:50%;filter:blur(90px);opacity:.38;mix-blend-mode:screen;will-change:transform}
.k-aurora.a1{width:46vmax;height:46vmax;left:-12vmax;top:-16vmax;background:radial-gradient(circle,#FF5B23 0,transparent 62%);animation:drift1 38s var(--ease) infinite alternate}
.k-aurora.a2{width:40vmax;height:40vmax;right:-14vmax;top:22vh;background:radial-gradient(circle,#FF3E7A 0,transparent 62%);opacity:.22;animation:drift2 46s var(--ease) infinite alternate}
.k-aurora.a3{width:50vmax;height:50vmax;left:30vw;bottom:-34vmax;background:radial-gradient(circle,#8F7BFF 0,transparent 60%);opacity:.20;animation:drift3 52s var(--ease) infinite alternate}
@keyframes drift1{to{transform:translate(18vw,14vh) scale(1.15)}}
@keyframes drift2{to{transform:translate(-22vw,-10vh) scale(.85)}}
@keyframes drift3{to{transform:translate(-18vw,-12vh) scale(1.1)}}
.k-topo,.k-topo-lit{position:absolute;inset:-4%;width:108%;height:108%;animation:topo 140s ease-in-out infinite alternate}
.k-topo path{fill:none;stroke:rgba(243,238,230,.045);stroke-width:1}
.k-topo path.ix{stroke:rgba(243,238,230,.09);stroke-width:1.2}
.k-topo text,.k-topo-lit text{font:9px var(--mono);fill:rgba(243,238,230,.16);letter-spacing:.1em}
.k-topo-lit path{fill:none;stroke:var(--ember);stroke-width:1.3;opacity:.85}
.k-topo-lit path.ix{stroke:var(--ember2);stroke-width:1.8}
.k-topo-lit text{fill:var(--ember2)}
.k-topo-lit{-webkit-mask-image:radial-gradient(circle at var(--cx) var(--cy),#000 0,rgba(0,0,0,.35) 9vmax,transparent 22vmax);
  mask-image:radial-gradient(circle at var(--cx) var(--cy),#000 0,rgba(0,0,0,.35) 9vmax,transparent 22vmax)}
@keyframes topo{to{transform:translate(-2.5%,-1.5%) scale(1.05) rotate(.6deg)}}
.k-grid{position:absolute;inset:0;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);
  background-size:88px 88px;opacity:.35;-webkit-mask-image:linear-gradient(180deg,#000 0,transparent 38%);mask-image:linear-gradient(180deg,#000 0,transparent 38%)}
.k-grain{position:absolute;inset:-50%;background-image:url("__GRAIN__");opacity:.075;mix-blend-mode:overlay;animation:grain 1.2s steps(6) infinite}
@keyframes grain{0%{transform:translate(0,0)}20%{transform:translate(-3%,2%)}40%{transform:translate(2%,-4%)}60%{transform:translate(-4%,-2%)}80%{transform:translate(3%,4%)}100%{transform:translate(0,0)}}
.k-vignette{position:absolute;inset:0;background:radial-gradient(ellipse at center,transparent 45%,rgba(0,0,0,.65) 100%)}

/* ---------- motion primitives ---------- */
@keyframes rise{from{opacity:0;transform:translateY(22px);filter:blur(6px)}to{opacity:1;transform:none;filter:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes letter{from{opacity:0;transform:translateY(.6em) rotate(6deg);filter:blur(8px)}to{opacity:1;transform:none;filter:none}}
@keyframes sweep{from{transform:translateX(-120%) skewX(-20deg)}to{transform:translateX(320%) skewX(-20deg)}}
@keyframes pulseDot{0%,100%{box-shadow:0 0 0 0 rgba(255,91,35,.55)}50%{box-shadow:0 0 0 7px rgba(255,91,35,0)}}
@keyframes marquee{to{transform:translateX(-50%)}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes orb{0%,100%{transform:scale(1) rotate(0)}50%{transform:scale(1.08) rotate(180deg)}}
@keyframes breathe{0%,100%{opacity:.55}50%{opacity:1}}
@keyframes spin{to{transform:rotate(360deg)}}
.rise{animation:rise .35s var(--ease) both}
.d1{animation-delay:0.02s}.d2{animation-delay:0.05s}.d3{animation-delay:0.07s}.d4{animation-delay:0.10s}.d5{animation-delay:0.12s}.d6{animation-delay:0.14s}

/* ---------- labels ---------- */
.k-kicker{font:500 .72rem/1 var(--mono);letter-spacing:.18em;text-transform:uppercase;color:var(--mute);display:flex;gap:.7rem;align-items:center}
.k-kicker .dot{width:7px;height:7px;border-radius:50%;background:var(--ember);animation:pulseDot 2s infinite}
.k-sec{display:flex;align-items:baseline;gap:1rem;margin:2.4rem 0 1rem;animation:rise .35s var(--ease) both}
.k-sec .n{font:600 .75rem var(--mono);color:var(--ember);letter-spacing:.12em}
.k-sec .t{font:600 1.05rem var(--display);letter-spacing:.02em;text-transform:uppercase;color:var(--bone)}
.k-sec .l{flex:1;height:1px;background:linear-gradient(90deg,var(--line2),transparent);transform-origin:left;animation:grow .35s var(--ease) both 0.06s}
.k-sec .m{text-align:right;overflow-wrap:anywhere;font:500 .72rem var(--mono);color:var(--mute);letter-spacing:.1em}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.k-tag{display:inline-flex;align-items:center;gap:.35rem;font:500 .66rem/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;
  padding:.38rem .55rem;border:1px solid var(--line2);border-radius:99px;color:#BDB6AB;background:rgba(255,255,255,.02);white-space:nowrap}
.k-tag i{width:6px;height:6px;border-radius:50%;display:inline-block}
.k-delta{font:600 .7rem/1 var(--mono);padding:.36rem .5rem;border-radius:6px;letter-spacing:.06em;white-space:nowrap}
.k-delta.up{background:rgba(212,255,63,.12);color:var(--volt);box-shadow:inset 0 0 0 1px rgba(212,255,63,.3)}
.k-delta.levelup{background:linear-gradient(90deg,rgba(212,255,63,.18),rgba(255,194,61,.18));color:var(--volt);box-shadow:inset 0 0 0 1px rgba(212,255,63,.35)}
.k-delta.steady{background:rgba(255,138,76,.10);color:var(--ember2);box-shadow:inset 0 0 0 1px rgba(255,138,76,.25)}
.k-delta.hold,.k-delta.new{background:rgba(243,238,230,.05);color:var(--mute);box-shadow:inset 0 0 0 1px var(--line2)}
.k-delta.down{background:rgba(143,123,255,.12);color:#B4A8FF;box-shadow:inset 0 0 0 1px rgba(143,123,255,.3)}

/* the hero echo and the ticker are wider than the page on purpose; never let them scroll it sideways */
[data-testid="stMainBlockContainer"]{overflow-x:clip}
/* ---------- topbar ---------- */
[data-testid="stLayoutWrapper"]:has(> .st-key-topbar){position:sticky;top:.8rem;z-index:50}  /* the wrapper, or it has no room to stick */
.st-key-topbar{padding:.55rem .6rem .55rem 1.1rem!important;border-radius:20px;
  background:rgba(17,17,20,.62);backdrop-filter:blur(18px) saturate(1.4);-webkit-backdrop-filter:blur(18px) saturate(1.4);
  border:1px solid var(--line);box-shadow:0 20px 60px -30px rgba(0,0,0,.8);animation:rise .35s var(--ease) both;margin-bottom:.6rem}
.k-logo{display:flex;align-items:center;gap:.7rem;height:100%}
.k-logo svg{width:34px;height:34px;filter:drop-shadow(0 0 12px rgba(255,91,35,.5))}
.k-logo b{font:800 1.02rem var(--display);letter-spacing:.24em;color:var(--bone)}
.k-logo small{display:block;font:500 .58rem var(--mono);letter-spacing:.2em;color:var(--mute);margin-top:.18rem}
.st-key-topbar [data-testid='stMarkdown'],.st-key-topbar [data-testid='stMarkdownContainer']{margin-bottom:0!important}
.k-card.k-coach,.k-card.k-win{margin-bottom:1rem}
.k-status{display:flex;justify-content:flex-end;align-items:center;gap:.55rem;font:500 .66rem var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--mute);height:100%}
.k-status .led{width:8px;height:8px;border-radius:50%;background:#555}
.k-status.on .led{background:var(--volt);box-shadow:0 0 12px var(--volt);animation:breathe 2.4s infinite}
.k-status.off .led{background:var(--rose);box-shadow:0 0 10px var(--rose)}
.k-status em{font-style:normal;color:var(--bone);max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* segmented control (nav + choices) */
[data-testid="stButtonGroup"] [role="radiogroup"]{gap:.25rem!important;background:rgba(255,255,255,.03);padding:.3rem;border-radius:14px;border:1px solid var(--line)}
[data-testid="stButtonGroup"] button[data-variant="segmented_control"]{border:0!important;background:transparent!important;border-radius:10px!important;
  color:var(--mute)!important;transition:all .35s var(--ease);padding:.5rem 1rem!important;min-height:0}
[data-testid="stButtonGroup"] button[data-variant="segmented_control"] p{font:600 .74rem var(--mono)!important;letter-spacing:.12em;text-transform:uppercase}
[data-testid="stButtonGroup"] button[data-variant="segmented_control"]:hover{color:var(--bone)!important;background:rgba(255,255,255,.04)!important}
[data-testid="stButtonGroup"] button[data-variant="segmented_control"][aria-checked="true"]{color:var(--ink)!important;
  background:linear-gradient(180deg,#FF7A45,#FF5B23)!important;box-shadow:0 8px 24px -8px rgba(255,91,35,.8),inset 0 1px 0 rgba(255,255,255,.35)}
.st-key-topbar [data-testid="stButtonGroup"]{display:flex;justify-content:center}

/* pills */
[data-testid="stButtonGroup"]:has(button[data-variant="pills"]) div:has(> button[data-variant="pills"]){background:transparent!important;border:0!important;padding:0!important;flex-wrap:wrap!important;gap:.45rem!important}
[data-testid="stButtonGroup"] button[data-variant="pills"]{border:1px solid var(--line2)!important;background:rgba(255,255,255,.02)!important;border-radius:99px!important;
  color:#BDB6AB!important;transition:all .3s var(--ease);padding:.45rem .95rem!important}
[data-testid="stButtonGroup"] button[data-variant="pills"] p{font:500 .86rem var(--body)!important}
[data-testid="stButtonGroup"] button[data-variant="pills"]:hover{border-color:rgba(255,91,35,.6)!important;color:var(--bone)!important;transform:translateY(-1px)}
[data-testid="stButtonGroup"] button[data-variant="pills"][aria-checked="true"],
[data-testid="stButtonGroup"] button[data-variant="pills"][aria-pressed="true"]{background:rgba(255,91,35,.14)!important;border-color:var(--ember)!important;color:var(--bone)!important;
  box-shadow:0 0 0 3px rgba(255,91,35,.12),0 10px 30px -12px rgba(255,91,35,.7)}

/* ---------- buttons ---------- */
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button,[data-testid="stFormSubmitButton"] button{
  font:600 .8rem var(--mono)!important;letter-spacing:.12em;text-transform:uppercase;border-radius:14px!important;min-height:2.9rem;
  transition:transform .4s var(--spring),box-shadow .4s var(--ease),background .3s,border-color .3s,color .3s;position:relative;overflow:hidden}
[data-testid="stButton"] button p,[data-testid="stDownloadButton"] button p{font:inherit!important}
button[data-testid="stBaseButton-primary"]{background:linear-gradient(180deg,#FF7A45 0%,#FF5B23 55%,#E9471A 100%)!important;color:#140803!important;border:0!important;
  box-shadow:0 14px 40px -14px rgba(255,91,35,.9),inset 0 1px 0 rgba(255,255,255,.4),inset 0 -2px 0 rgba(0,0,0,.15)}
button[data-testid="stBaseButton-primary"]:disabled{opacity:.35;box-shadow:none!important;pointer-events:none}
button[data-testid="stBaseButton-primary"]::after{content:"";position:absolute;top:0;left:0;width:30%;height:100%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent);transform:translateX(-120%) skewX(-20deg)}
button[data-testid="stBaseButton-primary"]:hover::after{animation:sweep .9s var(--ease)}
button[data-testid="stBaseButton-primary"]:hover{transform:translateY(-2px) scale(1.01);box-shadow:0 22px 50px -14px rgba(255,91,35,1),inset 0 1px 0 rgba(255,255,255,.4)}
button[data-testid="stBaseButton-primary"]:active{transform:translateY(1px) scale(.98)}
button[data-testid="stBaseButton-secondary"]{background:rgba(255,255,255,.03)!important;border:1px solid var(--line2)!important;color:var(--bone)!important}
button[data-testid="stBaseButton-secondary"]:hover{border-color:rgba(255,91,35,.7)!important;color:#fff!important;background:rgba(255,91,35,.08)!important;transform:translateY(-2px)}
button[data-testid="stBaseButton-tertiary"]{color:var(--mute)!important;min-height:2.2rem}
button[data-testid="stBaseButton-tertiary"]:hover{color:var(--ember)!important}
.k-big button{min-height:3.8rem!important;font-size:.9rem!important;border-radius:18px!important}
.st-key-start button,.st-key-finish button,.st-key-ob_back button,.st-key-ob_skip button,.st-key-ob_manual button,.st-key-ob_again button,.st-key-to_coach button,.st-key-review button,.st-key-done_today button,.st-key-done_prog button,.st-key-ob_next button,.st-key-ob_intake button,.st-key-ob_design button,.st-key-ob_go button,.st-key-complete button{min-height:3.8rem!important;font-size:.88rem!important;border-radius:18px!important}
.st-key-start button[data-testid="stBaseButton-primary"]{animation:glow 2.8s ease-in-out infinite}
@keyframes glow{0%,100%{box-shadow:0 14px 40px -14px rgba(255,91,35,.9),inset 0 1px 0 rgba(255,255,255,.4)}50%{box-shadow:0 18px 70px -10px rgba(255,91,35,1),0 0 0 6px rgba(255,91,35,.08),inset 0 1px 0 rgba(255,255,255,.4)}}

/* ---------- inputs ---------- */
[data-testid="stWidgetLabel"] p{font:500 .7rem var(--mono)!important;letter-spacing:.14em;text-transform:uppercase;color:var(--mute)!important}
[data-testid="stTextInputRootElement"],[data-testid="stNumberInputContainer"],[data-testid="stTextAreaRootElement"],
[data-baseweb="select"]>div{background:rgba(255,255,255,.03)!important;border:1px solid var(--line2)!important;border-radius:12px!important;transition:border-color .3s,box-shadow .3s}
[data-testid="stTextInputRootElement"]:focus-within,[data-testid="stNumberInputContainer"]:focus-within,[data-testid="stTextAreaRootElement"]:focus-within{
  border-color:var(--ember)!important;box-shadow:0 0 0 4px rgba(255,91,35,.14)!important}
input,textarea{color:var(--bone)!important;font-family:var(--body)!important;background:transparent!important}
[data-testid="stNumberInputField"]{font:600 1.25rem var(--mono)!important;text-align:center}
[data-testid="stNumberInputField"]::placeholder{color:var(--mute)!important;opacity:.7;font-weight:400}
[data-testid="stNumberInputStepDown"],[data-testid="stNumberInputStepUp"]{background:transparent!important;color:var(--bone)!important;border:0!important;border-left:1px solid var(--line2)!important;width:2.75rem!important}
[data-testid="stNumberInputStepDown"]:hover,[data-testid="stNumberInputStepUp"]:hover{color:var(--ember)!important}
textarea{font-size:1.05rem!important;line-height:1.55!important}
[data-testid="stSlider"] [role="slider"]{background:var(--ember)!important;box-shadow:0 0 0 6px rgba(255,91,35,.18),0 0 18px rgba(255,91,35,.7)!important;border:0!important}
[data-testid="stSliderThumbValue"]{font:600 .8rem var(--mono)!important;color:var(--ember)!important}
[data-testid="stCheckbox"] label span:first-child{border-radius:6px!important}
[data-testid="stExpander"] details{border:1px solid var(--line)!important;border-radius:16px!important;background:rgba(255,255,255,.02)}
[data-testid="stExpander"] summary p{font:600 .78rem var(--mono)!important;letter-spacing:.1em;text-transform:uppercase}
[data-testid="stTab"] p,[data-testid="stTabs"] button[role="tab"] p{font:600 .74rem var(--mono)!important;letter-spacing:.12em;text-transform:uppercase}
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{background:var(--ember)!important}
div[role="dialog"]{background:rgba(14,14,17,.92)!important;backdrop-filter:blur(24px);border:1px solid var(--line2)!important;border-radius:26px!important;
  box-shadow:0 40px 120px -30px rgba(0,0,0,.9),0 0 0 1px rgba(255,91,35,.08)!important;animation:rise .35s var(--ease) both}
div[role="dialog"] h2{font:700 1.2rem var(--display)!important}
[data-testid="stAlert"]{border-radius:14px!important;border:1px solid var(--line2)!important;background:rgba(255,255,255,.03)!important}
[data-testid="stToast"]{background:#151518!important;border:1px solid var(--line2)!important;border-radius:14px!important}

/* chat */
[data-testid="stChatMessage"]{background:transparent!important;padding:.4rem 0!important;animation:rise .35s var(--ease) both}
[data-testid="stChatMessageContent"]{background:rgba(255,255,255,.03);border:1px solid var(--line);border-radius:18px;padding:.9rem 1.1rem!important}
[data-testid="stChatMessageAvatarAssistant"]{background:conic-gradient(from 0deg,#FF5B23,#FF3E7A,#8F7BFF,#FF5B23)!important;border-radius:50%!important;animation:orb 8s linear infinite}
[data-testid="stChatMessageAvatarAssistant"] svg{display:none}
[data-testid="stChatInput"]{border-radius:18px!important;border:1px solid var(--line2)!important;background:rgba(17,17,20,.85)!important;backdrop-filter:blur(16px)}
[data-testid="stChatInput"]:focus-within{border-color:var(--ember)!important;box-shadow:0 0 0 4px rgba(255,91,35,.14)!important}
[data-testid="stChatInputSubmitButton"]{background:var(--ember)!important;border-radius:12px!important;color:var(--ink)!important}

/* ---------- cards ---------- */
.k-card{position:relative;border-radius:22px;background:linear-gradient(180deg,rgba(24,24,28,.78),rgba(14,14,17,.78));
  border:1px solid var(--line);overflow:hidden;isolation:isolate;transition:transform .55s var(--spring),border-color .4s,box-shadow .5s var(--ease);
  backdrop-filter:blur(10px)}
.k-card::before{content:"";position:absolute;inset:0;z-index:-1;opacity:0;transition:opacity .4s;
  background:radial-gradient(420px circle at var(--mx,50%) var(--my,50%),rgba(255,91,35,.13),transparent 45%)}
.k-card:hover{transform:translateY(-3px);border-color:rgba(255,91,35,.28);box-shadow:0 30px 70px -40px rgba(255,91,35,.55)}
.k-card:hover::before{opacity:1}

/* hero */
.k-hero{position:relative;padding:2.4rem 2.4rem 2.2rem;min-height:300px;display:grid;grid-template-columns:1fr auto;gap:2rem;align-items:end}
.k-hero .echo{position:absolute;left:0;top:50%;transform:translateY(-62%);white-space:nowrap;pointer-events:none;z-index:-1;opacity:.9}
.k-hero .echo span{display:inline-block;font:900 9.5rem/1 var(--display);color:transparent;-webkit-text-stroke:1px rgba(243,238,230,.07);
  letter-spacing:-.02em;padding-right:3rem;animation:marquee 60s linear infinite}
.k-title{font:800 clamp(2.6rem,6.2vw,5.4rem)/.92 var(--display)!important;letter-spacing:-.045em!important;margin:.9rem 0 .6rem!important;color:var(--bone)}
.k-title .ch{display:inline-block;animation:letter .35s var(--ease) both}
.k-title .accent .ch,.k-mega .accent .ch{background:linear-gradient(180deg,#FFC2A3 0%,#FF6A2E 48%,#FF3E7A 100%);-webkit-background-clip:text;background-clip:text;color:transparent;padding-bottom:.08em}
.k-sub{font:400 1.5rem/1.25 var(--serif);font-style:italic;color:#D7D0C5;margin:0;animation:rise .35s var(--ease) both 0.10s}
.k-meta{display:flex;flex-wrap:wrap;gap:.5rem;margin-top:1.3rem;animation:rise .35s var(--ease) both 0.14s}
.k-ring{position:relative;width:190px;height:190px;animation:rise .35s var(--ease) both 0.09s}
.k-ring svg{width:100%;height:100%;transform:rotate(-90deg)}
.k-ring .trk{fill:none;stroke:rgba(255,255,255,.06);stroke-width:10}
.k-ring .val{fill:none;stroke:url(#kg);stroke-width:10;stroke-linecap:round;animation:draw .7s var(--ease) both .1s;filter:drop-shadow(0 0 10px rgba(255,91,35,.7))}
.k-ring .tick{stroke:rgba(255,255,255,.18);stroke-width:2}
.k-ring .c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.k-ring .c b{font:800 3rem/1 var(--display);letter-spacing:-.04em}
.k-ring .c b small{font-size:1.2rem;color:var(--mute);font-weight:500}
.k-ring .c span{font:500 .62rem var(--mono);letter-spacing:.18em;text-transform:uppercase;color:var(--mute);margin-top:.5rem}
.k-ring .orbit{position:absolute;inset:-10px;border-radius:50%;border:1px dashed rgba(255,255,255,.07);animation:spin 40s linear infinite}
.k-ring .orbit::after{content:"";position:absolute;top:-4px;left:50%;width:8px;height:8px;border-radius:50%;background:var(--volt);box-shadow:0 0 14px var(--volt)}

/* coach voice */
.k-coach{display:grid;grid-template-columns:auto 1fr;gap:1.3rem;padding:1.5rem 1.7rem;align-items:start}
.k-orb{width:54px;height:54px;border-radius:50%;position:relative;flex:none}
.k-orb::before{content:"";position:absolute;inset:0;border-radius:50%;background:conic-gradient(from 0deg,#FF5B23,#FF3E7A,#8F7BFF,#FFC23D,#FF5B23);animation:orb 7s linear infinite;filter:blur(1px)}
.k-orb::after{content:"";position:absolute;inset:5px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#2a2522,#0c0c0e 70%)}
.k-orb.think::before{animation:orb 1.4s linear infinite}
.k-coach .who{font:600 .66rem var(--mono);letter-spacing:.2em;color:var(--ember);text-transform:uppercase;margin-bottom:.45rem;display:flex;gap:.6rem;align-items:center}
.st-key-set_reset button{color:#FF8FB0!important;border-color:rgba(255,62,122,.45)!important}
.k-coach .who{flex-wrap:wrap;row-gap:.3rem}
.k-coach .who span{color:var(--dim)}
.k-coach .say{font:400 1.42rem/1.32 var(--serif);font-style:italic;color:#EAE3D8}
.k-coach .say .w{display:inline-block;animation:letter .35s var(--ease) both;white-space:pre}

/* exercise rows */
.k-ex{display:grid;grid-template-columns:64px 1fr auto 104px;gap:1.2rem;align-items:center;padding:1.05rem 1.3rem;margin-bottom:.7rem;animation:rise .35s var(--ease) both}
.k-ex .num{font:300 2.3rem/1 var(--display);color:rgba(243,238,230,.16);letter-spacing:-.06em;transition:color .4s}
.k-ex:hover .num{color:var(--c,var(--ember))}
.k-ex .bar{position:absolute;left:0;top:18%;bottom:18%;width:3px;border-radius:3px;background:var(--c,var(--ember));box-shadow:0 0 14px var(--c,var(--ember));transition:top .4s var(--ease),bottom .4s var(--ease)}
.k-ex:hover .bar{top:0;bottom:0}
.k-ex [data-h='4']{font:600 1.08rem/1.2 var(--display)!important;margin:0 0 .45rem!important;letter-spacing:-.01em;color:var(--bone)}
.k-ex .tags{display:flex;gap:.4rem;flex-wrap:wrap}
.k-ex .cue{font:400 1.02rem/1.3 var(--serif);font-style:italic;color:#B9B2A7;margin-top:.5rem}
.k-ex .rx{text-align:right}
.k-ex .rx b{display:block;font:600 1.05rem var(--mono);color:var(--bone);letter-spacing:-.01em;margin-bottom:.45rem}
.k-ex .map svg{width:104px;height:auto}

/* stat tiles */
.k-stat{padding:1.3rem 1.4rem 1.2rem;min-height:140px;display:flex;flex-direction:column;justify-content:space-between}
.k-stat .lab{font:500 .66rem var(--mono);letter-spacing:.16em;text-transform:uppercase;color:var(--mute)}
.k-stat .val{font:800 2.6rem/1 var(--display);letter-spacing:-.05em;color:var(--bone)}
.k-stat .val small{font:500 .95rem var(--mono);color:var(--mute);letter-spacing:0;margin-left:.3rem}
.k-stat .spark{height:34px;margin-top:.5rem}
.k-stat .glow{position:absolute;right:-30px;top:-30px;width:120px;height:120px;border-radius:50%;filter:blur(40px);opacity:.35}

/* marquee */
.k-marquee{overflow:hidden;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:.85rem 0;margin:2rem 0 .5rem;
  -webkit-mask-image:linear-gradient(90deg,transparent,#000 10%,#000 90%,transparent);mask-image:linear-gradient(90deg,transparent,#000 10%,#000 90%,transparent)}
.k-marquee .tr{display:inline-flex;white-space:nowrap;animation:marquee 42s linear infinite}
.k-marquee span{font:500 .78rem var(--mono);letter-spacing:.2em;text-transform:uppercase;color:var(--mute);padding:0 1.6rem}
.k-marquee span b{color:var(--bone);font-weight:700}
.k-marquee span i{font-style:normal;color:var(--ember)}

/* body map */
.k-body .m{fill:rgba(243,238,230,.07);stroke:rgba(243,238,230,.16);stroke-width:.5;transition:fill .5s}
.k-body .base{fill:rgba(243,238,230,.035);stroke:rgba(243,238,230,.1);stroke-width:.5}
.k-body .m.p{fill:var(--c,#FF5B23);stroke:#FFD0B8;filter:drop-shadow(0 0 4px var(--c,#FF5B23));animation:breathe 2.6s ease-in-out infinite}
.k-body .m.s{fill:var(--c,#FF5B23);fill-opacity:.32;stroke:rgba(255,138,76,.5)}

/* workout focus */
.k-rail{display:flex;gap:4px;margin:.4rem 0 1.4rem}
.k-rail div{flex:1;height:6px;border-radius:4px;background:rgba(255,255,255,.07);position:relative;overflow:hidden;transition:all .5s var(--ease)}
.k-rail div.done{background:var(--c)}
.k-rail div.now{background:rgba(255,255,255,.12);flex:2.4}
.k-rail div.now::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--c),transparent);animation:sweep 1.6s linear infinite;width:50%}
.k-rail div.skip{background:repeating-linear-gradient(45deg,rgba(255,255,255,.1) 0 3px,transparent 3px 6px)}
.k-focus{padding:2rem 2.2rem;display:grid;grid-template-columns:1fr 200px;gap:2rem;align-items:center}
.k-focus [data-h='2']{font:800 clamp(2rem,4.4vw,3.6rem)/.95 var(--display)!important;letter-spacing:-.045em!important;margin:.7rem 0 .9rem!important}
.k-focus .target{font:700 1.7rem var(--mono);color:var(--bone);letter-spacing:-.02em;display:flex;align-items:center;gap:.8rem;flex-wrap:wrap}
.k-focus .why{display:flex;gap:.7rem;align-items:flex-start;margin-top:1rem;padding:.8rem 1rem;border-radius:14px;background:rgba(255,255,255,.025);border:1px solid var(--line);
  font:400 .95rem/1.4 var(--body);color:#C9C2B7}
.k-focus .why b{font:600 .62rem var(--mono);letter-spacing:.16em;color:var(--volt);text-transform:uppercase;white-space:nowrap;margin-top:.2rem}
.k-focus .map svg{width:200px}
.k-setlab{font:700 .72rem var(--mono);letter-spacing:.16em;color:var(--mute);display:flex;align-items:center;height:2.9rem;gap:.6rem}
.st-key-logsets [data-testid="stMarkdownContainer"]:has(.k-setlab){margin-bottom:0!important}
[class*="st-key-stats_"]{margin-bottom:1rem}
.st-key-explain{margin-top:1rem}
.k-setlab i{width:26px;height:26px;border-radius:8px;display:inline-flex;align-items:center;justify-content:center;font-style:normal;background:rgba(255,255,255,.05);color:var(--bone)}
.k-setlab.ok i{background:var(--volt);color:var(--ink);box-shadow:0 0 16px rgba(212,255,63,.5)}

/* heat calendar */
.k-heatwrap{display:flex;justify-content:flex-end;overflow:hidden;margin:.9rem 1.4rem 1.2rem;padding-right:2px}  /* narrow screens lose the oldest weeks */
.k-heatwrap>div{flex:none}
.k-heat{display:grid;grid-auto-flow:column;grid-template-rows:repeat(7,14px);grid-auto-columns:14px;gap:4px;padding:.4rem 0 2px}
.k-heat div{width:14px;height:14px;border-radius:4px;background:rgba(255,255,255,.04);animation:fade .3s both}
.k-heat div.l1{background:rgba(255,91,35,.35)}.k-heat div.l2{background:rgba(255,91,35,.65)}.k-heat div.l3{background:#FF5B23;box-shadow:0 0 10px rgba(255,91,35,.6)}
.k-heat div.today{outline:1px solid var(--volt);outline-offset:1px}

/* celebrate */
.k-win{position:relative;text-align:center;padding:3.2rem 2rem 2.4rem;overflow:hidden}
.k-win [data-h='1']{font:900 clamp(2.6rem,7vw,6rem)/.9 var(--display)!important;letter-spacing:-.05em!important;margin:.6rem 0!important}
.k-burst{position:absolute;left:50%;top:44%;width:0;height:0}
.k-burst i{position:absolute;width:2px;height:70px;left:-1px;top:-35px;border-radius:2px;background:linear-gradient(var(--c),transparent);
  transform:rotate(var(--r)) translateY(-40px);opacity:0;animation:burst 1.6s var(--ease) forwards;animation-delay:var(--d)}
@keyframes burst{0%{opacity:0;transform:rotate(var(--r)) translateY(-10px) scaleY(.2)}30%{opacity:1}100%{opacity:0;transform:rotate(var(--r)) translateY(-260px) scaleY(1)}}
.k-pr{display:inline-flex;gap:.5rem;align-items:center;padding:.55rem .9rem;border-radius:99px;background:rgba(212,255,63,.1);border:1px solid rgba(212,255,63,.35);
  color:var(--volt);font:600 .74rem var(--mono);letter-spacing:.1em;text-transform:uppercase;margin:.25rem;animation:rise .35s var(--spring) both}

/* onboarding */
.k-mega{font:900 clamp(3.4rem,13vw,11rem)/.82 var(--display);letter-spacing:-.06em;margin:0;color:var(--bone)}
.k-mega .ch{display:inline-block;animation:letter .35s var(--ease) both}
.k-mega .o{color:transparent;-webkit-text-stroke:2px var(--ember)}
.k-step{font:600 .7rem var(--mono);letter-spacing:.2em;color:var(--ember);text-transform:uppercase}
.k-h2{font:700 clamp(1.8rem,3.6vw,2.8rem)/1.02 var(--display);letter-spacing:-.04em;margin:.6rem 0 .5rem;color:var(--bone)}
.k-lede{font:400 1.35rem/1.35 var(--serif);font-style:italic;color:#CFC8BD;max-width:46rem}
.k-loader{display:flex;flex-direction:column;align-items:center;gap:1.2rem;padding:3rem}
.k-loader .rings{position:relative;width:120px;height:120px}
.k-loader .rings i{position:absolute;inset:0;border-radius:50%;border:2px solid transparent;border-top-color:var(--ember);animation:spin 1.2s var(--ease) infinite}
.k-loader .rings i:nth-child(2){inset:14px;border-top-color:var(--rose);animation-duration:1.6s;animation-direction:reverse}
.k-loader .rings i:nth-child(3){inset:28px;border-top-color:var(--violet);animation-duration:2s}
.k-loader p{font:500 .72rem var(--mono);letter-spacing:.2em;color:var(--mute);text-transform:uppercase}

/* library */
.k-lib{padding:1.2rem 1.3rem 3.6rem;min-height:190px;display:flex;flex-direction:column;gap:.6rem;animation:rise .35s var(--ease) both}
.k-lib [data-h='4']{font:600 .98rem/1.2 var(--display)!important;margin:0!important;color:var(--bone)}
.k-lib .top{display:flex;justify-content:space-between;align-items:flex-start;gap:.8rem}
.k-lib svg{width:64px;flex:none}
[class*="st-key-lib_open_"]{margin-top:-3.55rem!important;position:relative;z-index:3;padding:0 .9rem .7rem;display:flex;justify-content:flex-end}
[class*="st-key-lib_open_"] button{min-height:2.1rem!important;width:auto!important;padding:.3rem .8rem!important;border-radius:10px!important;color:var(--ember2)!important}
[class*="st-key-lib_open_"] button:hover{background:rgba(255,91,35,.1)!important}
.k-chip-kind{font:600 .6rem var(--mono);letter-spacing:.16em;text-transform:uppercase;color:var(--c)}

.k-empty{padding:2.6rem;text-align:center}
.k-empty [data-h='3']{font:700 1.4rem var(--display)!important}
.k-note{font:500 .72rem/1.6 var(--mono);color:var(--dim);letter-spacing:.04em}
.k-note a{color:var(--mute)}

@media (max-width: 860px){
  [data-testid="stMainBlockContainer"]{padding:1rem .9rem 5rem!important}
  .k-hero{grid-template-columns:1fr;padding:1.6rem}
  .k-ex{grid-template-columns:40px 1fr;}
  .k-ex .rx{text-align:left;grid-column:2}
  .k-ex .map{display:none}
  .k-ex .num{font-size:1.35rem;letter-spacing:-.02em;align-self:start}
  .k-focus{grid-template-columns:1fr;padding:1.4rem}
  .k-focus .map svg{width:150px}
  .k-status{justify-content:flex-start}
  /* phone: just the navigation, always in reach */
  [data-testid="stLayoutWrapper"]:has(> .st-key-topbar){top:.4rem}
  .st-key-topbar .st-key-view,.st-key-topbar [data-testid="stButtonGroup"]{width:100%!important}
  .st-key-topbar{padding:.3rem!important;background:rgba(17,17,20,.92)}
  .st-key-topbar [data-testid="stColumn"]:not(:nth-child(2)){display:none}
  .st-key-topbar [role="radiogroup"]{width:100%;flex-wrap:nowrap!important;gap:0!important;padding:0!important;border:0!important}
  .st-key-topbar button[data-variant="segmented_control"]{flex:1 1 auto;min-width:0;min-height:44px!important;padding:.4rem .1rem!important}
  .st-key-topbar button[data-variant="segmented_control"] p{font-size:.68rem!important;letter-spacing:0!important}
  [data-testid="stButtonGroup"] [role="radiogroup"]{flex-wrap:wrap}
  [class*="st-key-stats_"] [data-testid="stColumn"]{min-width:calc(50% - .5rem)!important;flex:1 1 calc(50% - .5rem)!important}
  [class*="st-key-stats_"] [data-testid="stHorizontalBlock"]{row-gap:1.7rem}
  [class*="st-key-stats_"] .k-stat{min-height:110px;padding:1rem}
  [class*="st-key-stats_"] .k-stat .val{font-size:1.9rem}
  .st-key-logsets [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:.5rem}
  .st-key-logsets [data-testid="stColumn"]{min-width:0!important}
  .st-key-logsets [data-testid="stColumn"]:first-child:has(.k-setlab){flex:0 0 2rem!important}
  .st-key-logsets .k-setlab{font-size:0}.st-key-logsets .k-setlab i{font-size:.72rem}
  .st-key-logsets [data-testid="stNumberInputField"]{padding:0 .2rem!important}
  .st-key-logsets [data-testid="stNumberInputStepDown"],.st-key-logsets [data-testid="stNumberInputStepUp"]{width:2.4rem!important}
  [class*="st-key-pact_"]{flex-direction:row!important;margin:-.5rem 0 .6rem}
  [class*="st-key-pact_"]>*{flex:1 1 0}
  [role="dialog"] [data-testid="stRadioOption"]{min-height:44px!important;align-items:center!important}
}
/* jump to the end state: with "animation:none" the ring and sparklines would never be drawn */
@media (prefers-reduced-motion: reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-delay:0s!important;animation-iteration-count:1!important;transition:none!important}}
"""

JS = r"""
<span class="k-js"></span><script>
(function(){
  if (window.__kineticFx) return; window.__kineticFx = true;
  const root = document.documentElement; let tx = innerWidth*.5, ty = innerHeight*.4, x = tx, y = ty;
  addEventListener('pointermove', e => { tx = e.clientX; ty = e.clientY;
    const card = e.target.closest && e.target.closest('.k-card');
    if (card){ const r = card.getBoundingClientRect(); card.style.setProperty('--mx', (e.clientX-r.left)+'px'); card.style.setProperty('--my', (e.clientY-r.top)+'px'); }
  }, {passive:true});
  (function loop(){ x += (tx-x)*.08; y += (ty-y)*.08; root.style.setProperty('--cx', x+'px'); root.style.setProperty('--cy', y+'px'); requestAnimationFrame(loop); })();
  // count-up numbers
  const seen = new WeakSet();
  const tick = () => { document.querySelectorAll('.k-count').forEach(el => { if (seen.has(el)) return; seen.add(el);
      const raw = el.textContent.trim(), end = parseFloat(raw), dec = (raw.split('.')[1]||'').length, t0 = performance.now(), dur = 1400;
      if (isNaN(end)) return;
      const step = t => { const p = Math.min(1,(t-t0)/dur), e = 1-Math.pow(1-p,4); el.textContent = (end*e).toLocaleString(undefined,{minimumFractionDigits:dec,maximumFractionDigits:dec}); if(p<1) requestAnimationFrame(step); };
      requestAnimationFrame(step); }); };
  new MutationObserver(tick).observe(document.body,{childList:true,subtree:true}); tick();
  // ---- timer engine (rest / hold / cardio) ----
  const T = window.__ktimers = window.__ktimers || {}; const C = 2*Math.PI*58;
  const st = el => { const id = el.dataset.ktimer, d = +el.dataset.dflt||60;
    return T[id] = T[id] || {dur:d, left:d, end:0, run:false, up:el.dataset.mode==='cardio', acc:0, start:0, rung:false}; };
  let ac; const beep = (f,d,w) => { try{ ac = ac || new (window.AudioContext||window.webkitAudioContext)(); const o=ac.createOscillator(), g=ac.createGain();
    o.frequency.value=f; g.gain.setValueAtTime(.0001,ac.currentTime+w); g.gain.exponentialRampToValueAtTime(.25,ac.currentTime+w+.02);
    g.gain.exponentialRampToValueAtTime(.0001,ac.currentTime+w+d); o.connect(g).connect(ac.destination); o.start(ac.currentTime+w); o.stop(ac.currentTime+w+d+.05);}catch(e){} };
  const fmt = t => { t=Math.max(0,Math.round(t)); return String(Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0'); };
  const elapsed = s => s.acc + (s.run ? (Date.now()-s.start)/1000 : 0);
  const paint = el => { const s = st(el), arc = el.querySelector('.arc'), num = el.querySelector('.sec b'), go = el.querySelector('.go'); if(!arc) return;
    if (s.up){ const e = elapsed(s); num.textContent = fmt(e); arc.style.strokeDashoffset = C*(1-Math.min(1,e/((+el.dataset.target)||600))); }
    else { let left = s.run ? (s.end-Date.now())/1000 : s.left;
      if (s.run && left<=0){ s.run=false; s.left=0; left=0; if(!s.rung){ s.rung=true; el.classList.add('done'); beep(880,.18,0); beep(880,.18,.25); beep(1320,.35,.5); if(navigator.vibrate) navigator.vibrate([120,80,120]); } }
      num.textContent = fmt(left); arc.style.strokeDashoffset = C*(1-Math.max(0,left)/s.dur); }
    el.classList.toggle('run', s.run); go.textContent = s.run ? 'Pause' : (s.up && elapsed(s)>0 ? 'Resume' : 'Start');
    el.querySelectorAll('[data-s]').forEach(b => b.classList.toggle('on', +b.dataset.s===s.dur)); };
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('.k-timer button'); if(!b) return;
    const el = b.closest('.k-timer'), s = st(el);
    if (b.dataset.s){ s.dur=+b.dataset.s; s.left=s.dur; s.end=Date.now()+s.dur*1000; s.run=true; s.rung=false; el.classList.remove('done'); beep(660,.08,0); }
    else if (b.classList.contains('go')){
      if (s.up){ if(s.run){ s.acc=elapsed(s); s.run=false; } else { s.start=Date.now(); s.run=true; } }
      else if (s.run){ s.left=(s.end-Date.now())/1000; s.run=false; }
      else { if(s.left<=0) s.left=s.dur; s.end=Date.now()+s.left*1000; s.run=true; s.rung=false; el.classList.remove('done'); beep(660,.08,0); } }
    else if (b.classList.contains('rst')){ s.run=false; s.acc=0; s.left=s.dur; s.rung=false; el.classList.remove('done'); }
    paint(el); });
  setInterval(() => document.querySelectorAll('.k-timer').forEach(paint), 200);
  setInterval(() => document.querySelectorAll('.k-clock').forEach(el => { const t0 = new Date(el.dataset.t0).getTime(); if (isNaN(t0)) return;
    const x = Math.max(0, Math.floor((Date.now()-t0)/1000)); el.textContent = String(Math.floor(x/60)).padStart(2,'0')+':'+String(x%60).padStart(2,'0'); }), 500);

})();
</script>
"""


def background_html() -> str:
    return (
        "<div class='k-bg'><div class='k-aurora a1'></div><div class='k-aurora a2'></div><div class='k-aurora a3'></div>"
        f"{_topo_svg('k-topo')}{_topo_svg('k-topo-lit')}"
        "<div class='k-grid'></div><div class='k-grain'></div><div class='k-vignette'></div></div>"
    )


def inject() -> None:
    st.markdown("<style>" + CSS.replace("__GRAIN__", GRAIN) + "</style>", unsafe_allow_html=True)
    st.markdown(background_html(), unsafe_allow_html=True)
    st.html(_safe_script(JS), unsafe_allow_javascript=True)


def _safe_script(js_html: str) -> str:
    """Streamlit's sanitiser drops any <script> whose code contains '<'.
    Ship the code base64-encoded and decode it in the page instead."""
    import base64
    import re as _re

    code = _re.search(r"<script>(.*)</script>", js_html, _re.S).group(1)
    b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
    return ("<span class='k-js'></span><script>(new Function(new TextDecoder().decode("
            f"Uint8Array.from(atob('{b64}'),c=>c.charCodeAt(0)))))()</script>")
