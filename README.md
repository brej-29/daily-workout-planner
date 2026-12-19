<div align="center">

# KINETIC

**Your first hundred workouts, coached.**

A local, private, AI-coached workout planner for beginners.
It builds a plan around your body, equipment and time, remembers every set you log,
and nudges the numbers up only when you've earned it.

`Python` · `Streamlit 1.68` · `SQLite` · `Ollama / any OpenAI-compatible model` · `PyInstaller` · `pywebview`

</div>

---

## Why this exists

Beginner fitness apps tend to fail in the same ways (see [`docs/RESEARCH.md`](docs/RESEARCH.md)):

| Problem people report | What Kinetic does |
|---|---|
| Generic, repetitive plans | A coach interviews you in plain words, then designs a rotation from a shortlist of safe moves that fit your equipment and limitations |
| No real progression | Deterministic **double progression**: reps first, then weight; bodyweight ladders (incline push-up → push-up → feet-elevated); cardio grows ~10 % until it fills your session; automatic deload after two tough sessions with missed reps |
| LLM plans that invent things or skip safety | The AI **chooses from** a pre-filtered, validated catalog; it cannot invent exercises, and weights and reps never come from it. Limitations (knees, lower back, shoulders, wrists, low-impact) screen out risky moves by name and muscle before the AI sees them. That is a cautious filter, not medical clearance |
| Subscriptions and cloud data | Runs on your computer with a free local model (Ollama). Data lives in one SQLite file |

## What's inside

- **Onboarding**: describe yourself in a sentence or two, and the coach turns it into a profile you can fine-tune
- **Today**: the next session in your rotation, with a coach brief, a time estimate and what went up since last time
- **Live workout**: one move at a time, set-by-set logging, "why this number" for every target, a "how did that feel?" rating, built-in rest/hold/cardio timers with a chime, swap and explain buttons
- **Celebration and debrief**: personal records, session stats, and a short coach debrief
- **Plan**: the whole rotation, with swap, remove and redesign, plus Markdown export
- **Progress**: streaks, a consistency heat map, a muscle heat map (front and back), exercise trend charts and a session log
- **Library**: 889 movements across strength, cardio, mobility and power, filtered to what you can do, each with a "explain it like I'm new" option
- **Coach chat**: aware of your profile, program and recent training

### How the AI is used

| Feature | AI role | If the model is offline |
|---|---|---|
| Intake | Free text → structured profile (validated) | Manual form |
| Program design | Picks one exercise per slot from shortlists, names days, writes cues | Rules pick the top-ranked candidate, and the plan says so |
| Session brief and debrief | Short, personal coaching text | Built-in copy |
| Explain an exercise | Beginner-friendly how-to, grounded in the dataset's instructions (cached) | Dataset instructions |
| Swap | Chooses the best alternative given your reason | You choose from the same list |
| Chat | Context-aware Q&A, streamed | Prompt to reconnect |

## Run it

### 1. Get a local coach (free, private)

1. Install [Ollama](https://ollama.com/download).
2. Pull a model: `ollama pull llama3.2` (around 2 GB). It did as well as the larger `qwen2.5:7b` (4.7 GB) and was faster; see [Test results](#test-results).

LM Studio, OpenAI or any OpenAI-compatible server also work. Pick one in onboarding or Settings.

### 2. Start Kinetic

```bash
pip install -r requirements.txt
streamlit run app.py                 # opens in your browser
```

To run it in its own desktop window:

```bash
pip install -r requirements.txt -r requirements-desktop.txt
python launcher.py
```

### 3. Build the `.exe`

On Windows:

```powershell
scripts\build_exe.ps1                # → dist\Kinetic\Kinetic.exe
```

You can also run the **Tests and desktop build** GitHub Action (Actions → Tests and desktop build → Run workflow). It runs the tests, builds Windows and macOS packages and uploads them as artifacts. Pushing a `v*` tag attaches them to a release.

The app only accepts connections from your own computer, because it has no login. To open it on your phone over your own Wi-Fi, run `streamlit run app.py --server.address 0.0.0.0` and remember that anyone on that network can then open it too.

Your data is stored in the OS user-data folder (`%LOCALAPPDATA%\Kinetic` on Windows, `~/Library/Application Support/Kinetic` on macOS, `~/.local/share/Kinetic` on Linux). Set `KINETIC_HOME` to override it.

## Project layout

```
app.py                  Streamlit entry point
launcher.py             desktop window + frozen-exe entry
kinetic/
  exercises.py          catalog, classification, equipment & safety filters, ranking
  planner.py            time-budgeted blueprint → AI selection → validation
  progression.py        double progression, ladders, holds, cardio, deloads, PRs
  ai.py                 OpenAI-compatible client, prompts, JSON hardening
  db.py                 SQLite storage
  ui/theme.py           design system: terrain background, motion, widget skin
  ui/components.py      HTML building blocks (cards, rings, ticker, stats)
  ui/bodymap.py         faceted front/back SVG muscle map
  ui/timer.py           in-page rest/hold/cardio timer
  views/                onboarding, today, workout, plan, progress, library, coach, settings
data/                   exercise dataset + Kinetic originals
static/                 bundled fonts (SIL OFL) and icon
tests/                  pytest suite + a fake LLM server for offline testing
bench/                  plan-quality simulation and real-model benchmark
```

## Test results

Measured on 19 December 2026 on a laptop with an RTX 3050 (6 GB), one run per model. The sample is small, so read it as a sanity check, not a ranking.

**Coach, with a real local model** (`python bench/coach_bench.py ollama llama3.2:3b`)

| Check | `llama3.2:3b` | `qwen2.5:7b` |
|---|---|---|
| Facts read correctly from 12 written introductions | 59 of 62 | 59 of 62 |
| Stated injuries and limits caught | 8 of 9 | 9 of 9 |
| Limits added that nobody mentioned | 1 | 2 |
| Programs designed without falling back to the rules | 4 of 4 | 3 of 4 |
| Valid swaps / complete explanations | 3 of 3 / 3 of 3 | 3 of 3 / 3 of 3 |
| Average time to read an introduction / design a program | 1.3 s / 22 s | 5.2 s / 58 s |

A missed limit is why onboarding always shows what the coach understood and lets you correct it before a plan is made.

**Plans and progression, no model** (`python bench/plan_quality.py`)

| Check | Result |
|---|---|
| 300 random profiles, 1,065 training days: within 20% of the requested length | 95% of days |
| Furthest from the requested length | 31% short (a 60-minute mobility plan) |
| Days with no main work | 0 |
| 60 simulated beginners, 100 sessions each: typical prescribed load | 75% of their true one-rep max |
| Highest load ever prescribed | 111% of true one-rep max |
| Average session length after 100 sessions | 129% of the requested time (longest 163%) |

The last two are known limits: targets follow what you log, so one very optimistic log can push a target too high, and sessions grow as you do more. Lower the weight or remove a move when that happens.

## Development

```bash
pip install pytest
pytest -q                                   # logic tests
python tests/fake_llm.py 11434 &            # fake Ollama for UI testing without a model
streamlit run app.py
```

## Credits and licences

- Code: MIT (see `LICENSE`).
- Exercise data: [free-exercise-db](https://github.com/yuhonas/free-exercise-db), Unlicense (public domain); see `data/LICENSE-free-exercise-db.md`. Its photos are **not** shipped because their licence is unclear. Kinetic draws its own muscle maps instead. Entries with ids starting `k_` are Kinetic originals.
- Fonts: Unbounded, Bricolage Grotesque, Instrument Serif and JetBrains Mono, all under the SIL Open Font License (licences in `static/fonts/`).

> Kinetic is a coaching tool, not medical advice. If you have a health condition, check with a doctor before starting.
