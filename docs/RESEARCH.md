# Daily Workout Planner — Revival Research

_Date: 2026-12-10. Research only; no application code changed._

## 1. Audit of the current project

**What it is:** a ~1.2k-line Streamlit app. The user fills a sidebar form (goal, gym/home, level, duration, calories, equipment, constraints) and the app produces a **single-day** plan (warm-up / main / cool-down, max 3 exercises per block), optional per-exercise images, a motivational MP3, and HTML/PDF export.

**Stack:** Streamlit · OpenAI `gpt-4o-mini` (JSON-schema plan) · `dall-e-2` (images) · `gpt-5-nano` + `tts-1` (motivation audio) · Playwright/Chromium (PDF).

**Why it is not a "real" app today**

| Issue | Evidence |
|---|---|
| Needs a paid cloud API key to do anything | `make_client()` raises without `OPENAI_API_KEY`; every feature goes through OpenAI |
| No memory | State lives in `st.session_state` only; no DB, no history, no logged weights/reps |
| One day at a time | No weekly split, no progression, no way to know what you did yesterday |
| Exercises are free-text LLM output | `title`/`prescription` are strings; no validated exercise library, so names, muscles, and equipment can be wrong or inconsistent between runs |
| Gimmick-heavy | DALL·E-2 images of exercises (unreliable anatomy/form) and motivational TTS add cost, not value |
| Heavy install | Playwright + Chromium just to print a PDF |
| Model names are likely stale | Hardcoded `gpt-4o-mini`, `dall-e-2`, `gpt-5-nano`, `tts-1`; deprecations are a recurring risk |

Verdict: **as a product it's a demo, not a tool** — it is a thin prompt wrapper. The idea is still relevant, but the value has to move from "generate text" to "remember, adapt, and track".

## 2. Problems people have in this domain

Findings are directional: most sources are review blogs/SEO pages, not rigorous studies.

1. **Generic, repetitive plans.** Reviews of Fitbod, Hevy Coach and Muscle Booster repeatedly describe plans as generic, repetitive, or not adapting to injuries/limitations. ([Fitbod complaint](https://www.sikayetvar.com/en/fitbod-us/fitbod-gave-me-repetitive-workouts-and-an-unreliable-app-experience), [Hevy Coach reviews](https://zoftwarehub.com/products/hevy-coach/reviews), [Muscle Booster review](https://dr-muscle.com/muscle-booster-workout-app-review/))
2. **No real progression.** MyFitnessPal and Adidas Training are described as lacking periodization/progression guidance. ([MFP review](https://dr-muscle.com/my-fitness-pal-app-review/), [Adidas review](https://dr-muscle.com/adidas-training-app-review/)) Hevy is characterised as "a logger, not a coach" (single opinion) — the gap between *logging* apps and *coaching* apps is real.
3. **Paywalls and subscriptions.** Free tiers are capped (Strong: 3 custom routines; Hevy: reports conflict, ~4 routines / limited history — verify), and Fitbod complaints cluster on App Store billing. ([Strong/Hevy pricing](https://www.sensai.fit/blog/fitness-app-pricing-free-tier-comparison), [Strong review](https://aitoolsbakery.com/?p=18425))
4. **Needs data before it personalises.** AI coaching apps reportedly need about a week of logging before output improves. ([Lindy roundup](https://wf.lindy.ai/blog/workout-planner-app))
5. **LLM-only plans have safety and quality gaps.** Expert-rated studies find ChatGPT plans often omit medical-clearance advice, are imprecise for health conditions, cover ~41% of a gold-standard recommendation (though ~91% of what's said is accurate), and vary between runs/models. ([T2DM safety study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12031090/), [GPT-4 prescription evaluation](https://www.termedia.pl/Using-artificial-intelligence-for-exercise-prescription-in-personalised-health-promotion-A-critical-evaluation-of-OpenAI-s-GPT-4-model,78,52030,1,1.html), [ACSM comparison](https://mededu.jmir.org/2024/1/e51308), [consistency study](https://arxiv.org/pdf/2604.11287)) Small samples, mostly hypothetical patients.
6. **Privacy / cost of cloud AI.** Health data going to a third party and per-call API cost are recurring motivations for local setups. ([local-LLM wellness example](https://dev.to/kennedyraju55/your-health-data-deserves-better-building-privacy-first-wellness-ai-with-local-llms-3emn))

**Distilled problem statement:** *People who train on their own (home or gym) want a plan that fits their equipment and limits, **tells them what weight/reps to do today based on what they did last time**, and doesn't cost a subscription or ship their data to a cloud.*

## 3. Existing landscape

| Tool | Type | Strength | Gap |
|---|---|---|---|
| [wger](https://github.com/wger-project/wger) | Self-hosted, AGPL | Routines, nutrition, REST API, large exercise DB | Heavy (multi-container Docker stack per one comparison); more manager than coach |
| FitTrackee | Self-hosted | GPS/outdoor activities | Not strength planning |
| Hevy / Strong | Commercial loggers | Great logging UX | Limited coaching; free-tier caps |
| Fitbod / FitnessAI | Commercial AI coaches | Auto-generated, adaptive | Subscription, generic complaints, cloud |
| [free-exercise-db](https://github.com/yuhonas/free-exercise-db) | Unlicense dataset | ~870 exercises with muscles, equipment, images | Image license unclear (open issue) — check before shipping images |

Open niche: **a lightweight, single-command, local-first app that is both planner *and* logger with deterministic progression.**

## 4. Rebuild options

### Option A — "Local Coach" (recommended)
Local-first **planner + logger**. Rules engine does the training logic; LLM is optional polish.
- **Data:** SQLite. Seed with free-exercise-db (name, primary/secondary muscles, equipment, level).
- **Planning:** deterministic generator — pick split from days/week (full body / upper-lower / PPL), choose exercises by muscle + available equipment + injuries filter, sets/reps by goal.
- **Progression:** double progression / RPE-based "next time do X" computed from logged sets. This is the actual differentiator.
- **Logging:** today's workout screen, check off sets, enter weight/reps, history charts, PRs.
- **AI (optional, off by default):** Ollama or any OpenAI-compatible endpoint for swapping exercises, explaining the plan, or free-text constraints → structured filters. LLM output is validated against the exercise DB so it can't invent exercises.
- **Stack:** Keep Python. FastAPI + HTMX/Jinja (or Streamlit if speed matters more than polish). `pip install` / `uv run` and open `localhost`. Optional Dockerfile.
- **Export:** printable HTML via CSS print (drops Playwright).
- **Pros:** works offline, no keys, no cost, reuses existing Python skills, solves the progression gap. **Cons:** more engineering than a prompt wrapper; progression rules need care.

### Option B — Keep Streamlit, add memory, swap to local LLM
Minimal path: SQLite for saved plans/logs, Ollama backend alongside OpenAI, drop DALL·E/TTS, use free-exercise-db images.
- **Pros:** fastest (days). **Cons:** still LLM-led so quality/consistency/safety issues remain; Streamlit's rerun model is awkward for a set-by-set logging UI.

### Option C — Extend wger instead of building
Build a planner/progression plugin or companion service against wger's REST API.
- **Pros:** mature exercise DB, tracking, community. **Cons:** AGPL, heavy stack, you inherit its architecture; weaker as a portfolio "I built this" piece.

### Option D — Mobile/PWA-first logger
Offline PWA (IndexedDB) with the same rules engine in TypeScript.
- **Pros:** the gym is where phones live. **Cons:** new stack, biggest rewrite. Better as phase 2 of A (responsive UI first).

### Comparison

| | A Local Coach | B Streamlit+memory | C wger plugin | D PWA |
|---|---|---|---|---|
| Effort | Medium | Low | Medium | High |
| Runs fully offline | Yes | Yes (with Ollama) | Yes | Yes |
| Fixes progression gap | **Yes** | Partly | Partly | Yes |
| Reliability of plans | High (rules) | Medium (LLM) | High | High |
| Reuses current code | Little | Most | None | None |

## 5. Recommendation

Go with **Option A**, using **Streamlit-free FastAPI + HTMX (mobile-friendly)**, shipped in phases:

1. **MVP:** seed exercise DB → profile (equipment, days/week, goal, injuries) → generate week plan → "Today" logging screen → SQLite history.
2. **Progression:** double-progression suggestions + PR tracking + simple charts + deload prompt.
3. **Optional AI:** Ollama/OpenAI-compatible adapter for swaps and plain-English constraints, validated against the DB; always show a "not medical advice / check with a doctor" notice (study finding #5).
4. **Polish:** printable plan, CSV/JSON export, Dockerfile, PWA install.

Success test: someone can clone, run one command, create a profile, do a workout, and next session see a correct "try 62.5 kg × 8" suggestion — with no internet.

## 6. Decisions (answered)
Built as **Option A inside Streamlit**: beginners plus portfolio showcase, AI at the centre, strength + bodyweight + cardio + mobility, public-domain exercise data (free-exercise-db, Unlicense; its photos are not shipped because their licence is unclear), packaged as a desktop app/.exe. See the README.

### Original questions
1. Primary user: you/gym-goers, home-workout beginners, or a portfolio showcase? (affects UI polish vs. depth)
2. Stack: stay Python (FastAPI+HTMX recommended) or open to TypeScript?
3. Should AI be central, optional, or absent?
4. Strength only, or include bodyweight/cardio/mobility?
5. Image license: use free-exercise-db images (verify license) or text/diagram only?

## 7. Caveats on this research
Based on web search snippets, not full-text reads. Pricing and free-tier limits conflict between sources and should be verified before being cited. Clinical studies are small; they justify caution, not firm conclusions.
