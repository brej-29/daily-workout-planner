"""How well does a given model coach? Needs a running model; every call is real.

    python bench/coach_bench.py ollama llama3.2:3b
    python bench/coach_bench.py custom some-model --base-url https://host/v1 --api-key-env MY_KEY

Scores the intake against hand-labelled descriptions, then checks program design, swaps and explanations.
Writes bench/results_<label>.json.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["KINETIC_HOME"] = tempfile.mkdtemp(prefix="kinetic-bench-")

from kinetic import ai, db, planner  # noqa: E402
from kinetic import exercises as X  # noqa: E402

# (what the user types, what a careful human would fill in; only stated facts are scored)
INTAKE = [
    ("I'm Sam, 34, I sit at a desk all day and my lower back gets sore. I have a pair of dumbbells at home and 30 minutes, three times a week. Never trained.",
     dict(days=3, minutes=30, equipment=["dumbbell"], limitations=["lower_back"], experience="new")),
    ("Just joined a gym, want to get stronger. Can go 4 times a week for about 45 minutes. Knees are a bit sensitive.",
     dict(goal="strength", days=4, minutes=45, equipment=["gym"], limitations=["knees"])),
    ("No equipment, small apartment. I want to feel healthier. 20 minutes, twice a week. Please no jumping, neighbours downstairs!",
     dict(goal="health", days=2, minutes=20, equipment=[], limitations=["low_impact"])),
    ("I'm 41 and want to get stronger for hiking. I own a kettlebell and resistance bands, my right shoulder clicks. 3 days a week, 30 minutes.",
     dict(goal="strength", days=3, minutes=30, equipment=["kettlebell", "bands"], limitations=["shoulders"])),
    ("Used to lift years ago, coming back after having kids. Home barbell and rack plus a bench. An hour, 4 days. Want my strength back.",
     dict(goal="strength", days=4, minutes=60, equipment=["barbell", "bench"], limitations=[], experience="returning")),
    ("I feel stiff and creaky everywhere and just want to move better. No gear. Half an hour, 5 days a week.",
     dict(goal="mobility", days=5, minutes=30, equipment=[], limitations=[])),
    ("Need to lose weight. I have an exercise bike. My wrists hurt from typing and my knees are bad. 3x a week, 45 min.",
     dict(goal="fitness", days=3, minutes=45, equipment=["cardio"], limitations=["knees", "wrists"])),
    ("I train a bit already, two runs a week. Want to add strength with a pull-up bar and dumbbells, 2 sessions, 45 minutes each.",
     dict(goal="strength", days=2, minutes=45, equipment=["dumbbell", "bar"], limitations=[], experience="some")),
    # added after the intake prompt was last tuned, so these four are a fair test of it
    ("Hi, Priya here. Total beginner. Hotel rooms most weeks so nothing but the floor. 4 days, 20 minutes. Bad wrists.",
     dict(days=4, minutes=20, equipment=[], limitations=["wrists"], experience="new")),
    ("Two kettlebells in the garage and a skipping rope. Want to drop some fat. 3 evenings, 30 min.",
     dict(goal="fitness", days=3, minutes=30, equipment=["kettlebell", "cardio"], limitations=[])),
    ("My physio cleared me after a back strain, I have to be careful with it. Gym membership, 2 times a week, one hour. I lifted for years before this.",
     dict(days=2, minutes=60, equipment=["gym"], limitations=["lower_back"], experience="returning")),
    ("Want to touch my toes one day! Got a foam roller and some bands. 20 mins, five days. No running or jumping please.",
     dict(goal="mobility", days=5, minutes=20, equipment=["bands", "extras"], limitations=["low_impact"])),
]
PROFILES = [
    dict(name="Sam", goal="health", days=3, minutes=30, equipment=["dumbbell"], limitations=["knees"], experience="new", units="kg"),
    dict(name="", goal="mobility", days=2, minutes=20, equipment=[], limitations=["low_impact"], experience="new", units="kg"),
    dict(name="Ana", goal="strength", days=4, minutes=45, equipment=["gym"], limitations=["shoulders"], experience="returning", units="kg"),
    dict(name="Lee", goal="fitness", days=5, minutes=60, equipment=["gym"], limitations=[], experience="some", units="kg"),  # the longest prompt
]


def timed(fn):
    t = time.time()
    try:
        return fn(), time.time() - t, None
    except Exception as e:  # noqa: BLE001
        return None, time.time() - t, f"{type(e).__name__}: {str(e)[:160]}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("provider", choices=list(ai.PROVIDERS))
    ap.add_argument("model")
    ap.add_argument("--base-url")
    ap.add_argument("--api-key-env", help="name of the environment variable holding the key")
    ap.add_argument("--label")
    a = ap.parse_args()
    db.init()
    db.save_ai_settings({"provider": a.provider, "model": a.model, "base_url": a.base_url or ai.PROVIDERS[a.provider]["base_url"],
                         "api_key": os.environ.get(a.api_key_env or "", "")})
    errors = []

    def note(what, err):
        if err:
            errors.append(f"{what}: {err}")

    timed(lambda: ai.complete([{"role": "user", "content": "Say ready."}], max_tokens=5))  # load the model before timing it

    right = total = lim_found = lim_total = lim_extra = intake_s = 0
    misses = []
    for text, want in INTAKE:
        got, sec, err = timed(lambda: ai.intake(text))
        note("intake", err)
        intake_s += sec
        for k, v in want.items():
            g = (got or {}).get(k)
            ok = sorted(g or []) == sorted(v) if isinstance(v, list) else g == v
            total, right = total + 1, right + ok
            if not ok:
                misses.append(f"{k}: wanted {v}, got {g}")
        found = set((got or {}).get("limitations") or [])
        lim_total += len(want["limitations"])
        lim_found += len(found & set(want["limitations"]))
        lim_extra += len(found - set(want["limitations"]))

    made = repeats = design_s = 0
    for p in PROFILES:
        bp = planner.blueprint(p, 7)
        choice, sec, err = timed(lambda: ai.design_program(p, bp))
        note("design", err)
        design_s += sec
        made += choice is not None
        if choice:
            for d in choice["days"]:
                repeats += len(d["picks"]) - len(set(d["picks"].values()))

    swaps = 0
    for ex_id, why in [("Dumbbell_Squat", "hurts my knee"), ("Pushups", "my wrists hurt"), ("One-Arm_Dumbbell_Row", "bored of it")]:
        opts = planner.swap_options(PROFILES[0], X.get(ex_id), set())
        asked = []
        real = ai.ask_json
        ai.ask_json = lambda *x, **k: asked.append(real(*x, **k)) or asked[-1]
        _, _, err = timed(lambda: ai.suggest_swap(PROFILES[0], X.get(ex_id), why, opts))
        ai.ask_json = real
        note("swap", err)
        swaps += bool(asked) and asked[-1].get("id") in {o["id"] for o in opts}

    explained = 0
    for ex_id in ("Goblet_Squat", "Plank", "k_Bird_Dog"):
        got, _, err = timed(lambda: ai.explain(X.get(ex_id)))
        note("explain", err)
        explained += got is not None

    prog = planner.generate(PROFILES[0], seed=7, use_ai=False)
    ts = [{"id": i["id"], "headline": "3 x 8", "target": {}} for i in prog["days"][0]["items"]]
    brief, brief_s, err = timed(lambda: "".join(ai.session_brief(PROFILES[0], prog["days"][0], ts, None)))
    note("brief", err)

    out = {
        "model": a.model, "intake_fields_right": f"{right}/{total}", "limitations_found": f"{lim_found}/{lim_total}",
        "limitations_invented": lim_extra, "intake_seconds": round(intake_s / len(INTAKE), 1),
        "programs_designed": f"{made}/{len(PROFILES)}", "repeated_picks": repeats, "design_seconds": round(design_s / len(PROFILES), 1),
        "valid_swaps": f"{swaps}/3", "explanations": f"{explained}/3", "brief_seconds": round(brief_s, 1),
        "brief": brief, "intake_misses": misses, "errors": errors,
    }
    label = a.label or re.sub(r"[^\w.-]+", "-", f"{a.provider}-{a.model}")
    Path(__file__).with_name(f"results_{label}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
