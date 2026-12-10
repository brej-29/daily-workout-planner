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
| No real progression | Deterministic **double progression**: reps first, then weight; bodyweight ladders (incline push-up → push-up → feet-elevated); cardio grows ~10 %; automatic deload after two tough sessions |
| LLM plans that invent things or skip safety | The AI **chooses from** a pre-filtered, validated catalog; it never invents exercises or numbers. Limitations (knees, lower back, shoulders, wrists, low-impact) filter risky moves before the AI sees them |
| Subscriptions and cloud data | Runs on your computer with a free local model (Ollama). Data lives in one SQLite file |

## What's inside

- **Onboarding**: describe yourself in a sentence or two, and the coach turns it into a profile you can fine-tune
- **Today**: the next session in your rotation, with a coach brief, a time estimate, and "why this number" for every move
- **Live workout**: one move at a time, set-by-set logging, an "how did that feel?" rating, built-in rest/hold/cardio timers with a chime, swap and explain buttons
- **Celebration and debrief**: personal records, session stats, and a short coach debrief
- **Plan**: the whole rotation, with swap, remove and redesign, plus Markdown export
- **Progress**: streaks, a consistency heat map, a muscle heat map (front and back), exercise trend charts and a session log
- **Library**: 889 movements across strength, cardio, mobility and power, filtered to what you can do, each with a "explain it like I'm new" option
- **Coach chat**: aware of your profile, program and recent training

### How the AI is used

| Feature | AI role | If the model is offline |
|---|---|---|
| Intake | Free text → structured profile (validated) | Manual form |
| Program design | Picks one exercise per slot from shortlists, names days, writes cues | Rules pick the top-ranked candidate |
| Session brief and debrief | Short, personal coaching text | Built-in copy |
| Explain an exercise | Beginner-friendly how-to, grounded in the dataset's instructions (cached) | Dataset instructions |
| Swap | Chooses the best alternative given your reason | You choose from the same list |
| Chat | Context-aware Q&A, streamed | Prompt to reconnect |

## Run it

### 1. Get a local coach (free, private)

1. Install [Ollama](https://ollama.com/download).
2. Pull a model: `ollama pull llama3.2` (around 2 GB; `qwen2.5:7b` is smarter if you have the RAM).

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

You can also run the **Desktop build** GitHub Action (Actions → Desktop build → Run workflow). It builds and tests Windows and macOS packages and uploads them as artifacts. Pushing a `v*` tag attaches them to a release.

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
```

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
