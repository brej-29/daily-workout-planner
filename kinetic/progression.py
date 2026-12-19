"""Deterministic progression rules.

Beginners progress fastest with simple, predictable rules, so the numbers
never come from the language model; the coach explains them, it does not
invent them.

* Weighted lifts use *double progression*: work inside a rep range; once every
  set reaches the top of the range without it feeling "tough", add the
  smallest sensible load and drop back to the bottom of the range.
* Bodyweight moves add reps, then graduate to a harder variation.
* Holds add 5 seconds at a time up to 60 s, stretches up to 45 s.
* Cardio grows by about 10 % when it felt easy, up to 5 minutes more than planned,
  so sessions keep to the length the athlete asked for.
* Two "tough" sessions in a row with missed reps trigger a 10 % deload.

Feel scale logged after each exercise: 1 = easy, 2 = just right, 3 = tough.
"""
from __future__ import annotations

import math
from typing import Any

from . import exercises as X

EASY, GOOD, TOUGH = 1, 2, 3
FEEL_LABEL = {EASY: "Easy", GOOD: "Just right", TOUGH: "Tough"}

# Easier -> harder bodyweight ladders (ids from free-exercise-db / k_ originals).
LADDERS: list[list[str]] = [
    ["Incline_Push-Up", "Pushups", "Push-Ups_With_Feet_Elevated"],
    ["Sit_Squats", "Bodyweight_Squat", "Bodyweight_Walking_Lunge"],
    ["Butt_Lift_Bridge", "Single_Leg_Glute_Bridge"],
    ["Scapular_Pull-Up", "Inverted_Row", "Chin-Up", "Pullups"],
    ["Dead_Bug", "k_Bird_Dog"],
    ["Plank", "Side_Bridge"],
    ["Crunches", "Reverse_Crunch", "Bent-Knee_Hip_Raise"],
    ["Bench_Dips", "Dips_-_Triceps_Version"],
]
LEVEL_UP = {a: b for ladder in LADDERS for a, b in zip(ladder, ladder[1:])}

BASE_RX: dict[str, dict[str, Any]] = {
    "weighted": {"mode": "weighted", "sets": 3, "lo": 8, "hi": 12, "rest": 90},
    "reps": {"mode": "reps", "sets": 3, "lo": 6, "hi": 15, "rest": 60},
    "hold": {"mode": "hold", "sets": 3, "sec": 20, "max": 60, "rest": 45},
    "cardio": {"mode": "cardio", "sets": 1, "minutes": 10, "max": 40, "rest": 0},
    "stretch": {"mode": "stretch", "sets": 2, "sec": 30, "max": 45, "rest": 0},
    "flow": {"mode": "flow", "sets": 1, "sec": 45, "rest": 0},
}


def base_rx(ex: dict, goal: str, cardio_minutes: int = 10) -> dict:
    rx = dict(BASE_RX[ex["mode"]])
    if rx["mode"] == "weighted" and goal == "strength":
        rx.update(lo=6, hi=10, rest=120)
    if rx["mode"] == "weighted" and goal == "fitness":
        rx.update(lo=10, hi=15, rest=60)
    if rx["mode"] == "cardio":
        rx["minutes"] = cardio_minutes
        rx["max"] = cardio_minutes + 5  # a 30-minute plan has to stay a 30-minute plan
    return rx


def increment(ex: dict, units: str) -> float:
    lower = ex.get("pattern") in ("legs", "hinge")
    needs = ex.get("needs", set())
    kg = units != "lb"
    if "kettlebell" in needs:
        return 4.0 if kg else 10.0
    if "dumbbell" in needs:
        return 2.0 if kg else 5.0
    if "barbell" in needs:
        return (5.0 if lower else 2.5) if kg else (10.0 if lower else 5.0)
    if "gym" in needs:
        return (5.0 if lower else 2.5) if kg else (10.0 if lower else 5.0)
    return 2.0 if kg else 5.0


def _round_down(x: float, step: float) -> float:
    return max(step, math.floor(x / step) * step)


def fmt_w(w: float | None, units: str) -> str:
    if w is None:
        return "—"
    return f"{w:g} {units}"


def _done_sets(entry: dict) -> list[dict]:
    return [s for s in entry.get("sets", []) if s.get("done")]


def _tough_streak(hist: list[dict]) -> int:
    n = 0
    for h in hist:
        if h.get("feel") == TOUGH:
            n += 1
        else:
            break
    return n


def _next_level(ex: dict, profile: dict | None) -> dict | None:
    """The next rung of the ladder, unless the athlete's gear or limitations rule it out."""
    nxt = X.get(LEVEL_UP.get(ex["id"], ""))
    return nxt if nxt and X.fits(nxt, profile or {}) else None


def compute_target(ex: dict, rx: dict, hist: list[dict], units: str = "kg", profile: dict | None = None) -> dict:
    """Return today's target for one exercise given its recent history (newest first)."""
    t: dict[str, Any] = dict(rx)
    t.update(status="new", delta="", reason="", levelup=None, weight=None)
    mode = rx["mode"]
    last = hist[0] if hist else None
    done = _done_sets(last) if last else []
    feel = last.get("feel") if last else None
    complete = len(done) >= rx.get("sets", 1)  # half a session earns a repeat, not a harder target

    if mode == "weighted":
        t["reps"] = rx["lo"]
        weights = [s.get("w") for s in done if s.get("w")]
        if not weights:
            t["reason"] = (
                f"First time: pick a weight you could lift about {rx['hi'] + 3} times. "
                f"Stop each set with two or three reps left in the tank."
            )
            return t
        w = max(weights)
        reps = [int(s.get("r") or 0) for s in done if s.get("w") == w] or [0]
        inc = increment(ex, units)
        hit_top = len(reps) >= rx["sets"] and min(reps) >= rx["hi"]  # every set, at the same weight
        missed = min(reps) < rx["lo"]
        if hit_top and feel != TOUGH:
            t.update(weight=w + inc, reps=rx["lo"], status="up", delta=f"+{inc:g} {units}",
                     reason=f"Every set reached {rx['hi']} reps last time. Go up to {w + inc:g} {units} and restart at {rx['lo']}.")
        elif missed and _tough_streak(hist) >= 2 and (nw := _round_down(w * 0.9, inc / 2)) < w:
            t.update(weight=nw, reps=rx["lo"], status="down", delta=f"−{w - nw:g} {units}",
                     reason="Two tough sessions in a row. Take 10 % off this week, rebuild, then push past it.")
        elif missed or feel == TOUGH:
            t.update(weight=w, reps=rx["lo"], status="hold",
                     reason=f"Stay at {w:g} {units}. Aim for clean reps at the bottom of the range before adding load.")
        elif not complete:
            t.update(weight=w, reps=min(reps), status="hold", reason=f"Stay at {w:g} {units} and finish every set this time.")
        else:
            target = min(rx["hi"], min(reps) + 1)
            t.update(weight=w, reps=target, status="steady", delta="+1 rep",
                     reason=f"Same weight. Try to get {target} reps on every set.")
        return t

    if mode == "reps":
        reps = [int(s.get("r") or 0) for s in done]
        if not reps:
            t["reps"] = rx["lo"] + 2
            t["reason"] = "First time: do as many good reps as you can up to the target, with smooth control."
            return t
        low = min(reps)
        if complete and low >= rx["hi"] and feel != TOUGH:
            nxt = _next_level(ex, profile)
            if nxt:
                t.update(reps=rx["hi"], status="levelup", levelup=nxt["id"], delta="Level up",
                         reason=f"You own this one. Next step: {nxt['name']}.")
            else:
                t.update(sets=min(rx["sets"] + 1, 4), reps=rx["hi"], status="up", delta="+1 set",
                         reason="Top of the range on every set. Add a set.")
            return t
        if feel == TOUGH:
            t.update(reps=max(rx["lo"], low), status="hold", reason="Same target. Smooth reps beat extra reps.")
        elif not complete:
            t.update(reps=low, status="hold", reason="Same target. Finish every set this time.")
        else:
            add = 2 if feel == EASY else 1
            target = min(rx["hi"], low + add)
            t.update(reps=target, status="steady", delta=f"+{target - low} rep" + ("s" if target - low != 1 else ""),
                     reason=f"Beat last time: {target} reps a set.")
        return t

    if mode in ("hold", "stretch"):
        secs = [int(s.get("s") or 0) for s in done]
        if not secs:
            t["reason"] = "Breathe slowly through the hold. Ease off if anything pinches."
            return t
        low = min(secs)
        cap = rx.get("max", 60)
        if feel == TOUGH:
            t.update(sec=max(rx["sec"], low), status="hold", reason="Same time. Focus on breathing.")
        elif not complete:
            t.update(sec=low, status="hold", reason="Same time. Finish every set this time.")
        elif low >= cap:
            nxt = _next_level(ex, profile) if mode == "hold" else None
            if nxt:
                t.update(sec=cap, status="levelup", levelup=nxt["id"], delta="Level up",
                         reason=f"You've maxed the hold. Graduate to {nxt['name']}.")
            else:
                t.update(sec=cap, status="steady", reason="Holding at the top. Make it feel calmer.")
        else:
            nsec = min(cap, max(rx["sec"], low) + 5)
            t.update(sec=nsec, status="up", delta="+5 s", reason=f"Add five seconds: {nsec} s holds.")
        return t

    if mode == "cardio":
        mins = [int(round((s.get("s") or 0) / 60)) for s in done]
        if not mins or not max(mins):
            t["reason"] = "Keep it conversational: you should be able to talk in short sentences."
            return t
        m = max(mins)
        cap = rx.get("max", 40)
        if feel == EASY:
            nm = min(cap, max(m + 1, math.ceil(m * 1.1)))
        elif feel == GOOD:
            nm = min(cap, m + 1)
        else:
            nm = m
        t.update(minutes=nm, status="up" if nm > m else "hold",
                 delta=f"+{nm - m} min" if nm > m else "",
                 reason="Growing your engine about 10 % at a time." if nm > m
                 else "Same duration. Let it feel easier first." if m < cap
                 else "This fills your session time. To progress, go a little faster instead of longer.")
        return t

    t["reason"] = "Move gently and let your body warm up."
    return t


def headline(t: dict, units: str = "kg") -> str:
    m = t["mode"]
    if m == "weighted":
        w = fmt_w(t.get("weight"), units) if t.get("weight") else "your weight"
        return f"{t['sets']} × {t.get('reps', t['lo'])}–{t['hi']} @ {w}"
    if m == "reps":
        return f"{t['sets']} × {t.get('reps', t['lo'])} reps"
    if m == "hold":
        return f"{t['sets']} × {t['sec']} s hold"
    if m == "stretch":
        return f"{t['sets']} × {t['sec']} s each side"
    if m == "cardio":
        return f"{t['minutes']} min · easy pace"
    return f"{t.get('sec', 45)} s · flowing"


def est_minutes(t: dict) -> float:
    m = t["mode"]
    if m == "cardio":
        return float(t["minutes"])
    if m == "flow":
        return 1.0
    if m == "stretch":
        return t["sets"] * t["sec"] * 2 / 60 + 0.3
    if m == "hold":
        return t["sets"] * (t["sec"] + t["rest"]) / 60
    return t["sets"] * (40 + t["rest"]) / 60


# ------------------------------------------------------------------ stats
def entry_volume(entry: dict) -> float:
    return sum((s.get("w") or 0) * (s.get("r") or 0) for s in _done_sets(entry))


def entry_minutes(entry: dict) -> float:
    t = entry["target"]
    if t["mode"] == "cardio":
        return sum((s.get("s") or 0) for s in _done_sets(entry)) / 60
    return est_minutes(t)


def best_of(entry: dict) -> dict:
    ds = _done_sets(entry)
    return {
        "w": max((s.get("w") or 0 for s in ds), default=0),
        "r": max((s.get("r") or 0 for s in ds), default=0),
        "s": max((s.get("s") or 0 for s in ds), default=0),
    }


def personal_records(entry: dict, previous: list[dict]) -> list[str]:
    """Human-readable PRs set by ``entry`` versus earlier history."""
    now = best_of(entry)
    if not previous:
        return []
    before = [best_of(p) for p in previous]
    out = []
    mode = entry["target"]["mode"]
    if mode in ("stretch", "flow"):
        return []  # flexibility "records" are noise for beginners
    if mode == "weighted" and now["w"] > max(b["w"] for b in before):
        out.append(f"Heaviest yet · {now['w']:g}")
    elif mode == "reps" and now["r"] > max(b["r"] for b in before):
        out.append(f"Most reps · {now['r']}")
    elif mode in ("hold", "stretch", "cardio") and now["s"] > max(b["s"] for b in before):
        out.append("Longest yet")
    return out
