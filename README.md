<div align="center">

# 🔥 KINETIC

### Your first hundred workouts, coached.

A private, AI-coached workout planner for beginners. It builds a plan around your body, kit and time,
remembers every set you log, and raises the numbers only when you have earned it.

[![Open the live demo](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://brejesh-daily-workout-planner.streamlit.app/)

![Python](https://img.shields.io/badge/Python-3.12-FF5B23?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF5B23?logo=streamlit&logoColor=white)
![Local AI](https://img.shields.io/badge/AI-Ollama%20or%20any%20OpenAI--compatible-FF5B23)
[![Tests](https://github.com/brej-29/daily-workout-planner/actions/workflows/desktop.yml/badge.svg)](https://github.com/brej-29/daily-workout-planner/actions/workflows/desktop.yml)
[![MIT](https://img.shields.io/badge/licence-MIT-FF5B23)](LICENSE)

<img src="docs/media/plan.gif" alt="Describing yourself in a sentence, the coach filling in your profile, then designing a three-day program" width="800">

<sub>Recorded with `llama3.2:3b` running on a laptop. The waits are sped up: designing a program took about 28 s in our test.</sub>

</div>

> 🌐 **The live demo** has no AI coach connected and keeps nothing. Press *I'll fill it in myself* to try it. For the full thing, run it on your computer.

## 🤔 The problem

Beginner fitness apps tend to fail in the same ways ([research notes](docs/RESEARCH.md)).

| 😩 What people report | 💪 What Kinetic does |
|---|---|
| Generic, repetitive plans | Interviews you in plain words, then picks from safe moves that fit your kit and your limits |
| No real progression | Reps first, then weight. Harder versions for bodyweight moves. An easier session after two tough ones with missed reps |
| AI plans that invent things | The AI can only **choose from a checked list**. It never sets your weights or reps |
| Subscriptions and cloud data | Runs on your computer with a free local model. Your data is one file |

## 🧠 How it works

```mermaid
flowchart LR
  A["💬 You, in a sentence"] --> B["🧠 Coach reads it"]
  B --> C["✏️ You check and correct"]
  C --> D["🛡️ Filter 889 moves<br/>kit, level, sore spots"]
  D --> E["🤖 AI picks from the shortlist"]
  E --> F["📋 Your program"]
  F --> G["🏋️ Train and log"]
  G --> H["📈 Rules set next targets"]
  H --> G
```

The rules do the training maths. The AI does the talking. If no model is connected, the rules carry on alone:

| Feature | 🤖 With AI | 📏 Without |
|---|---|---|
| Getting to know you | Free text becomes a profile | A short form |
| Designing the program | Picks one move per slot, writes cues | The top-ranked move, and the plan says so |
| Briefing and debrief | Short personal text | Built-in copy |
| Explaining a move | Beginner-friendly how-to | The dataset's instructions |
| Swapping a move | Best alternative for your reason | You choose from the same list |
| Chat | Knows your plan and recent training | Asks you to reconnect |

### How the numbers go up

```mermaid
flowchart TD
  S["✅ Log a set"] --> Q{"Hit every rep?"}
  Q -- "Not yet" --> R["Same weight, aim for more reps"]
  Q -- "Yes, and it did not feel tough" --> W["⬆️ Add weight, or a harder version"]
  R --> T{"Two tough sessions<br/>with missed reps?"}
  T -- Yes --> D["😮‍💨 Easier session"]
  T -- No --> S
  W --> S
  D --> S
```

## ✨ What's inside

<div align="center">
<img src="docs/media/workout.gif" alt="Logging a live workout, finishing it, and seeing the muscle map and progress" width="800">
<br><sub>A whole session, with the later sets sped up.</sub>
</div>

| | |
|---|---|
| 📅 **Today** | The next session, a coach briefing, a time estimate and what went up |
| ⏱️ **Live workout** | One move at a time, set logging, "why this number", timers with a chime |
| 🎉 **Finish** | Personal records, session stats and a short debrief |
| 🗺️ **Plan** | The whole rotation. Swap, remove, redesign or export |
| 📈 **Progress** | Streaks, consistency, a front-and-back muscle map, trends |
| 📚 **Library** | 889 moves, filtered to what you can do, with "explain it like I'm new" |
| 💬 **Coach** | Chat that knows your profile and recent training |

## 🚀 Run it

**1. Get a local coach** (free, private, optional): install [Ollama](https://ollama.com/download), then

```bash
ollama pull llama3.2
```

**2. Start Kinetic**

```bash
git clone https://github.com/brej-29/daily-workout-planner
cd daily-workout-planner
pip install -r requirements.txt
streamlit run app.py
```

LM Studio, OpenAI and any OpenAI-compatible server work too. Choose one in the app.

<details>
<summary>🖥️ <b>Run it as a desktop app, or build the .exe</b></summary>

In its own window:

```bash
pip install -r requirements.txt -r requirements-desktop.txt
python launcher.py
```

Build for Windows:

```powershell
scripts\build_exe.ps1                # makes dist\Kinetic\Kinetic.exe
```

The **Tests and desktop build** GitHub Action builds Windows and macOS packages. A `v*` tag attaches them to a release. The macOS build has not been tried on a real Mac.

</details>

<details>
<summary>📱 <b>Use it on your phone, and where your data lives</b></summary>

Kinetic only accepts connections from your own computer, because it has no login. To open it on your phone over your Wi-Fi, run `streamlit run app.py --server.address 0.0.0.0`. Anyone on that network can then open it too.

| System | Data folder |
|---|---|
| Windows | `%LOCALAPPDATA%\Kinetic` |
| macOS | `~/Library/Application Support/Kinetic` |
| Linux | `~/.local/share/Kinetic` |

Set `KINETIC_HOME` to use another folder.

</details>

## 🧪 Does it work?

Measured on 19 December 2026 on a laptop with an RTX 3050 (6 GB), one run per model. Small sample: a sanity check, not a ranking.

**The coach, with a real local model** (`python bench/coach_bench.py ollama llama3.2:3b`)

| Check | `llama3.2:3b` | `qwen2.5:7b` |
|---|---|---|
| Facts read correctly from 12 introductions | 59 of 62 | 59 of 62 |
| Stated injuries and limits caught | 8 of 9 | 9 of 9 |
| Limits added that nobody mentioned | 1 | 2 |
| Programs designed without falling back to the rules | 4 of 4 | 4 of 4 |
| Valid swaps / complete explanations | 3 of 3 / 3 of 3 | 3 of 3 / 3 of 3 |
| Time to read an introduction / design a program | 1.3 s / 28 s | 3.6 s / 51 s |

A limit can be missed, so Kinetic always shows what it understood and lets you correct it first.

**Plans and progression, no model** (`python bench/plan_quality.py`)

| Check | Result |
|---|---|
| 1,065 training days for 300 random people: within 20% of the requested length | 95% |
| Furthest from the requested length | 31% short (a 60-minute mobility plan) |
| Days with no main work | 0 |
| 60 simulated beginners, 100 sessions each: typical load | 75% of their true one-rep max |
| Highest load ever prescribed | ⚠️ 111% of true one-rep max |
| Average session length after 100 sessions | ⚠️ 129% of the requested time (longest 163%) |

⚠️ Two known limits: one very optimistic log can push a target too high, and sessions grow as you do more. Lower the weight or remove a move when that happens.

## 🗂️ Project layout

<details>
<summary>Show the files</summary>

```
app.py                  Streamlit entry point
launcher.py             desktop window and frozen-exe entry
kinetic/
  exercises.py          catalog, kit and safety filters, ranking
  planner.py            time-budgeted blueprint, AI selection, validation
  progression.py        progression, ladders, holds, cardio, deloads, records
  ai.py                 OpenAI-compatible client, prompts, JSON hardening
  db.py                 SQLite storage
  ui/                   design system, components, muscle map, timer
  views/                onboarding, today, workout, plan, progress, library, coach, settings
data/                   exercise dataset and Kinetic originals
static/                 bundled fonts and icon
tests/                  test suite and a fake LLM server
bench/                  plan simulation and real-model benchmark
```

Run the tests with `pip install pytest` and `pytest -q`.

</details>

## 🙏 Credits

- 📄 Code: [MIT](LICENSE)
- 🏋️ Exercise data: [free-exercise-db](https://github.com/yuhonas/free-exercise-db), public domain (see `data/LICENSE-free-exercise-db.md`). Its photos are not shipped because their licence is unclear, so Kinetic draws its own muscle maps. Ids starting `k_` are Kinetic originals
- 🔤 Fonts: Unbounded, Bricolage Grotesque, Instrument Serif and JetBrains Mono, SIL Open Font License

> ⚕️ Kinetic is a coaching tool, not medical advice. If you have a health condition, check with a doctor before starting. The sore-spot filter is cautious, but it is not medical clearance.
