"""How good are the rules-based plans? No model needed.

    python bench/plan_quality.py [n_profiles]

1. Generates programs for random profiles and checks length, coverage and variety.
2. Trains simulated beginners through 100 sessions and checks that the numbers stay sane.
"""
from __future__ import annotations

import os
import random
import statistics as st
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["KINETIC_HOME"] = tempfile.mkdtemp(prefix="kinetic-bench-")

from kinetic import ai, planner  # noqa: E402
from kinetic import exercises as X  # noqa: E402
from kinetic import progression as P  # noqa: E402

GEAR = [[], ["dumbbell"], ["bands"], ["dumbbell", "bench"], ["kettlebell", "bands"], ["bar", "bench"], ["gym"]]


def random_profile(rng: random.Random) -> dict:
    return dict(name="T", goal=rng.choice(list(ai.GOALS)), days=rng.choice([2, 3, 4, 5]), minutes=rng.choice([20, 30, 45, 60]),
                equipment=rng.choice(GEAR), limitations=rng.sample(list(X.LIMITATIONS), rng.choice([0, 0, 1, 1, 2])),
                experience=rng.choice(list(ai.EXPERIENCE)), units="kg")


def targets(program: dict, day: int, hist: dict, profile: dict) -> list[tuple[dict, dict]]:
    return [(X.get(i["id"]), P.compute_target(X.get(i["id"]), i["rx"], hist.get(i["id"], []), "kg", profile))
            for i in program["days"][day]["items"]]


def check_plans(n: int) -> None:
    rng = random.Random(1)
    off, short, no_main, repeats, missing, worst = [], 0, 0, [], {}, (0, None)
    for k in range(n):
        p = random_profile(rng)
        prog = planner.generate(p, seed=k, use_ai=False)
        mains, patterns = [], set()
        for d in range(len(prog["days"])):
            ts = targets(prog, d, {}, p)
            mins = sum(P.est_minutes(t) for _, t in ts)
            off.append((mins - p["minutes"]) / p["minutes"])
            if abs(off[-1]) > abs(worst[0]):
                worst = (off[-1], {a: p[a] for a in ("goal", "minutes", "equipment", "limitations")})
            day_main = [i["id"] for i in prog["days"][d]["items"] if i["block"] == "main"]
            no_main += not day_main
            mains += day_main
        patterns = {X.get(i)["pattern"] for i in mains}
        for want in ("legs", "hinge", "push", "pull"):
            if want not in patterns and p["goal"] != "mobility":  # mobility plans only carry a little strength
                missing.setdefault(want, []).append({a: p[a] for a in ("goal", "days", "minutes", "equipment", "limitations")})
        repeats.append(1 - len(set(mains)) / len(mains))
    print(f"{n} random profiles, {len(off)} training days")
    print(f"  length vs requested: mean {100 * st.mean(off):+.0f}%, within 20%: {100 * sum(abs(o) <= .2 for o in off) / len(off):.0f}% of days, worst {100 * worst[0]:+.0f}% {worst[1]}")
    print(f"  days with no main work: {no_main}")
    print(f"  main exercises repeated across the week: {100 * st.mean(repeats):.0f}%")
    for k, v in missing.items():
        print(f"  no {k} exercise in the whole program: {len(v)} profiles, e.g. {v[0]}")


def simulate(n_athletes: int, sessions: int = 100) -> None:
    """Each athlete can lift a hidden, slowly rising load; reps fall off and the set feels tough near that limit."""
    rng = random.Random(2)
    start_len, end_len, over, stuck, ups = [], [], [], 0, 0
    for a in range(n_athletes):
        p = random_profile(rng)
        prog = planner.generate(p, seed=a, use_ai=False)
        hist: dict[str, list[dict]] = {}
        cap: dict[str, float] = {}
        for s in range(sessions):
            day = s % len(prog["days"])
            ts = targets(prog, day, hist, p)
            mins = sum(P.est_minutes(t) for _, t in ts)
            if s < len(prog["days"]):
                start_len.append(mins / p["minutes"])
            if s >= sessions - len(prog["days"]):
                end_len.append(mins / p["minutes"])
            for item, (ex, t) in zip(prog["days"][day]["items"], ts):
                m = t["mode"]
                if t.get("levelup"):
                    ups += 1
                    if t["levelup"] not in {i["id"] for i in prog["days"][day]["items"]}:
                        item.update(id=t["levelup"], rx=P.base_rx(X.get(t["levelup"]), p["goal"]))
                        continue
                if m == "weighted":
                    c = cap.setdefault(ex["id"], rng.uniform(8, 40))
                    cap[ex["id"]] = c = c * 1.004
                    w = t["weight"] if t["weight"] is not None else round(c * .6 / 2) * 2 or 2
                    over.append(w / c)
                    can = max(0, int(30 * (c / w - 1)) + rng.choice([-1, 0, 1]))  # Epley, with c as the one-rep max
                    r = min(t["hi"], can)
                    sets = [{"w": w, "r": r, "done": r > 0}] * t["sets"]
                    feel = P.TOUGH if can <= t["reps"] else P.GOOD
                elif m == "reps":
                    r = min(t["hi"], t["reps"] + rng.choice([-1, 0, 1]))
                    sets, feel = [{"r": r, "done": True}] * t["sets"], P.GOOD
                elif m == "cardio":
                    sets, feel = [{"s": t["minutes"] * 60, "done": True}], rng.choice([P.EASY, P.GOOD])
                else:
                    sets, feel = [{"s": t.get("sec", 45), "done": True}] * t["sets"], P.GOOD
                hist.setdefault(ex["id"], []).insert(0, {"sets": sets, "feel": feel, "target": t})
        stuck += any(len(h) > 8 and h[0]["target"]["mode"] == "weighted" and h[0]["sets"][0]["w"] <= h[-1]["sets"][0]["w"] for h in hist.values())
    print(f"{n_athletes} simulated beginners, {sessions} sessions each")
    print(f"  prescribed load vs true one-rep max: median {100 * st.median(over):.0f}%, highest {100 * max(over):.0f}%")
    print(f"  athletes with a lift that never went up: {stuck}")
    print(f"  bodyweight level-ups taken: {ups}")
    print(f"  session length vs requested: first week {100 * st.mean(start_len):.0f}%, after {sessions} sessions {100 * st.mean(end_len):.0f}% (longest {100 * max(end_len):.0f}%)")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    check_plans(n)
    simulate(max(20, n // 5))
