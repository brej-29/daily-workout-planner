"""Program design.

1. ``blueprint`` decides the *shape* of each training day from the profile
   (time budget, goal, sessions per week) and fills every slot with a ranked
   shortlist of safe, available exercises.
2. The AI coach picks one exercise per slot, names the days and writes cues.
3. Every AI choice is validated against the shortlist; anything invalid falls
   back to the top-ranked candidate, so the program is always coherent.

Programs rotate (A → B → C → A…) rather than binding to weekdays: beginners
miss days, and a rotation never punishes them for it.
"""
from __future__ import annotations

import random
import re
from typing import Any

from . import ai, db
from . import exercises as X
from . import progression as P

# Order of strength patterns per day so consecutive days emphasise different things.
DAY_ORDERS = [
    ["legs", "push", "pull", "hinge", "core", "pull"],
    ["hinge", "pull", "push", "legs", "core", "push"],
    ["legs", "pull", "push", "hinge", "core", "pull"],
    ["hinge", "push", "pull", "legs", "core", "push"],
    ["legs", "push", "hinge", "pull", "core", "pull"],
]
FALLBACK_NAMES = {
    "strength": [("Foundation", "Big patterns, honest reps"), ("Backbone", "Hinge, pull, stand tall"),
                 ("Leverage", "Push strong, stay braced"), ("Iron Core", "Brace, breathe, own it"),
                 ("Anchor", "Steady strength from the ground up")],
    "fitness": [("Ignite", "Strength circuit, then the engine"), ("Engine", "Pull, hinge and sweat"),
                ("Tempo", "Move well, keep moving"), ("Spark", "Short, sharp, done"),
                ("Surge", "Legs and lungs")],
    "mobility": [("Unwind", "Loosen hips, free the spine"), ("Open Up", "Shoulders and posture"),
                 ("Flow", "Strength through range"), ("Reset", "Breathe, lengthen, restore"),
                 ("Glide", "Easy strength, easy movement")],
    "health": [("Foundation", "Whole-body strength basics"), ("Rhythm", "Strength plus steady cardio"),
               ("Balance", "Mobility meets strength"), ("Daylight", "Feel-good full body"),
               ("Steady", "Consistency over intensity")],
}
THEMES = {
    "strength": ["full-body strength A", "full-body strength B", "full-body strength C", "strength D", "strength E"],
    "fitness": ["strength + cardio", "cardio-led conditioning", "strength + cardio", "conditioning", "strength + cardio"],
    "mobility": ["mobility-led with light strength", "posture and shoulders", "hips and spine", "flow", "restore"],
    "health": ["balanced full body", "strength + steady cardio", "mobility + strength", "full body", "easy cardio"],
}


def _budget(profile: dict, day_index: int) -> dict[str, Any]:
    minutes = profile["minutes"]
    goal = profile["goal"]
    warm = 2 if minutes < 45 else 3
    cool = 2 if minutes < 45 else 3
    cardio = {"strength": 0, "fitness": max(8, minutes // 3), "mobility": 5, "health": max(6, minutes // 5)}[goal]
    if goal == "fitness" and day_index % 2 == 1:
        cardio = max(cardio, minutes // 2)  # alternate days lean cardio
    if goal == "strength" and minutes >= 45:
        cardio = 5
    mobility_main = max(4, minutes // 8) if goal == "mobility" else 0
    remaining = minutes - warm * 1.0 - cool * 1.2 - cardio - mobility_main * 1.5
    strength = max(2, min(6, int(remaining // 5.5)))
    if goal == "mobility":
        strength = min(strength, 3)
    return {"warm": warm, "cool": cool, "cardio": cardio, "strength": strength, "mobility": mobility_main}


def _slot_rx(profile: dict, slot: dict, ex: dict) -> dict:
    return P.base_rx(ex, profile["goal"], slot.get("minutes", 5 if slot.get("primer") else 10))


def _trim(profile: dict, slots: list[dict]) -> None:
    """Drop the least important slots until the day fits the time the athlete said they have."""
    def minutes() -> float:
        return sum(P.est_minutes(P.compute_target(s["candidates"][0], _slot_rx(profile, s, s["candidates"][0]), [])) for s in slots)

    def last(prefix: str, keep: int) -> dict | None:
        found = [s for s in slots if s["slot"].startswith(prefix)]
        return found[-1] if len(found) > keep else None

    while minutes() > profile["minutes"] * 1.1:
        # two lifts a day is the floor: with one, a short week never reaches push and pull
        drop = (last("strength", 2) or last("mobility", 2) or last("cooldown", 1) or last("warmup", 1)
                or (last("strength", 1) if profile["goal"] == "mobility" else None))
        if not drop:
            break
        slots.remove(drop)


def blueprint(profile: dict, seed: int) -> dict:
    rng = random.Random(seed)
    days = []
    used_main: set[str] = set()
    for di in range(profile["days"]):
        b = _budget(profile, di)
        order = DAY_ORDERS[di % len(DAY_ORDERS)]
        slots: list[dict] = []
        taken: set[str] = set()

        def add(slot_name: str, block: str, cands: list[dict], **meta) -> None:
            cands = [c for c in cands if c["id"] not in taken]
            if not cands:
                return
            slots.append({"slot": slot_name, "block": block, "candidates": cands, **meta})
            taken.add(cands[0]["id"])

        # warm-up: dynamic mobility (+ a gentle cardio primer for longer sessions)
        if profile["minutes"] >= 45:
            add("warmup_cardio", "warmup", X.candidates(profile, kind="cardio", k=4, rng=rng, exclude=taken), primer=True)
        for i in range(b["warm"]):
            add(f"warmup_{i + 1}", "warmup", X.candidates(profile, kind="mobility", role="warmup", exclude=taken, k=6, rng=rng))

        # main strength, avoiding repeats from previous days where possible
        patterns = order[: b["strength"]]
        worked: list[str] = []
        for i, pat in enumerate(patterns):
            pool = X.candidates(profile, kind="strength", pattern=pat, exclude=taken | used_main, k=6, rng=rng)
            if len(pool) < 2:
                pool = X.candidates(profile, kind="strength", pattern=pat, exclude=taken, k=6, rng=rng)
            add(f"strength_{i + 1}_{pat}", "main", pool, pattern=pat)
            if slots and slots[-1]["block"] == "main":
                worked += slots[-1]["candidates"][0]["muscles"]

        # mobility-led main block
        for i in range(b["mobility"]):
            add(f"mobility_{i + 1}", "main", X.candidates(profile, kind="mobility", exclude=taken, k=6, rng=rng))

        # cardio
        if b["cardio"]:
            add("cardio", "cardio", X.candidates(profile, kind="cardio", exclude=taken, k=5, rng=rng), minutes=b["cardio"])

        # cool-down stretches aimed at what was worked
        for i in range(b["cool"]):
            add(f"cooldown_{i + 1}", "cooldown",
                X.candidates(profile, kind="mobility", role="cooldown", muscles=worked, exclude=taken, k=6, rng=rng))

        _trim(profile, slots)
        used_main |= {s["candidates"][0]["id"] for s in slots if s["block"] == "main"}
        days.append({"theme": THEMES[profile["goal"]][di % 5], "slots": slots})
    return {"days": days, "seed": seed}


def _cue(v: Any) -> str:
    cue = str(v or "").strip()[:140]
    return "" if re.match(r"(same as|see above|as above)", cue, re.I) else cue  # cues are shown on their own


def _assemble(profile: dict, bp: dict, choice: dict | None) -> dict:
    names = FALLBACK_NAMES[profile["goal"]]
    out_days = []
    ai_days = {d["day"]: d for d in (choice or {}).get("days", [])}
    for di, day in enumerate(bp["days"]):
        ad = ai_days.get(di + 1, {})
        picks = ad.get("picks") or {}
        cues = ad.get("cues") or {}
        items, taken = [], set()
        for slot in day["slots"]:
            valid = [c["id"] for c in slot["candidates"] if c["id"] not in taken]
            if not valid:
                continue
            pick = picks.get(slot["slot"])
            ex_id = pick if pick in valid else valid[0]
            taken.add(ex_id)
            ex = X.get(ex_id)
            rx = _slot_rx(profile, slot, ex)
            items.append({"id": ex_id, "block": slot["block"], "slot": slot["slot"], "rx": rx,
                          "cue": _cue(cues.get(ex_id))})
        fallback_name, fallback_focus = names[di % len(names)]
        # each day is designed in its own request, so a small model can number the days or name two alike
        name = re.sub(r"^day\s*(\d+|one|two|three|four|five|[a-e]\b)\W*", "", str(ad.get("name") or ""), flags=re.I).strip()[:24]
        seen = {d["name"] for d in out_days}
        if not name or name in seen:
            name = next((n for n in [fallback_name] + [n for n, _ in names] if n not in seen), fallback_name)
        out_days.append({
            "name": name,
            "focus": str(ad.get("focus") or fallback_focus).strip()[:60],
            "items": items,
        })
    return {
        "name": str((choice or {}).get("program_name") or f"{ai.GOALS[profile['goal']]}").strip()[:40],
        "intro": str((choice or {}).get("intro") or "").strip()[:400],
        "days": out_days,
        "seed": bp["seed"],
        "ai": bool(choice),
        "goal": profile["goal"],
    }


def generate(profile: dict, seed: int | None = None, use_ai: bool = True) -> dict:
    seed = seed if seed is not None else random.randint(1, 10**6)
    bp = blueprint(profile, seed)
    choice, problem = None, ""
    if use_ai:
        try:
            choice = ai.design_program(profile, bp)
        except Exception as e:  # model offline or returned junk -> rules-based program, and say so
            problem = str(e)[:200] or type(e).__name__
    return {**_assemble(profile, bp, choice), "ai_error": problem}


def swap_options(profile: dict, ex: dict, exclude: set[str]) -> list[dict]:
    """Alternatives for one exercise. Its next level comes first, so a "level up" suggestion can be acted on."""
    options = _similar(profile, ex, exclude)
    nxt = X.get(P.LEVEL_UP.get(ex["id"], ""))
    if nxt and nxt["id"] not in exclude and X.fits(nxt, profile):
        options = [nxt] + [o for o in options if o["id"] != nxt["id"]]
    return options


def _similar(profile: dict, ex: dict, exclude: set[str]) -> list[dict]:
    rng = random.Random(ex["id"])  # the same list on every rerun, or the radio would change under the user's click
    if ex["kind"] == "strength":
        return X.candidates(profile, kind="strength", pattern=ex["pattern"], exclude=exclude | {ex["id"]}, k=6, muscles=ex["muscles"],
                            rng=rng)
    if ex["kind"] == "mobility":
        return X.candidates(profile, kind="mobility", role=ex["role"], exclude=exclude | {ex["id"]}, k=6, muscles=ex["muscles"],
                            rng=rng)
    return X.candidates(profile, kind=ex["kind"], exclude=exclude | {ex["id"]}, k=6, muscles=ex["muscles"], rng=rng)


# ------------------------------------------------------------------ rotation
def next_day_index(program: dict) -> int:
    last = db.last_finished(program["id"])
    if not last:
        return 0
    return (last["day_index"] + 1) % len(program["days"])


def day_targets(program: dict, day_index: int, units: str) -> list[dict]:
    profile = db.get_profile() or {}
    day = program["days"][day_index]
    out = []
    for it in day["items"]:
        ex = X.get(it["id"])
        if not ex:
            continue
        t = P.compute_target(ex, it["rx"], db.history(it["id"]), units, profile)
        out.append({"id": it["id"], "block": it["block"], "cue": it.get("cue", ""), "target": t,
                    "headline": P.headline(t, units), "rx": it["rx"]})
    return out


def day_minutes(targets: list[dict]) -> int:
    return int(round(sum(P.est_minutes(t["target"]) for t in targets)))
