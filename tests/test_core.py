"""Core logic tests: progression, planner safety, AI-output validation, storage."""
from __future__ import annotations

import os
import tempfile

import pytest

os.environ["KINETIC_HOME"] = tempfile.mkdtemp(prefix="kinetic-test-")

from kinetic import ai, db, planner  # noqa: E402
from kinetic import exercises as X  # noqa: E402
from kinetic import progression as P  # noqa: E402

BASE = dict(name="T", goal="health", days=3, minutes=30, equipment=[], limitations=[], experience="new", units="kg")


def hist(sets, feel=P.GOOD, mode="weighted"):
    return {"sets": [dict(s, done=True) for s in sets], "feel": feel, "target": {"mode": mode}}


# ------------------------------------------------------------------ progression
def test_weighted_first_time_asks_for_a_weight():
    ex = X.get("Goblet_Squat")
    t = P.compute_target(ex, P.base_rx(ex, "health"), [])
    assert t["status"] == "new" and t["weight"] is None and "pick a weight" in t["reason"].lower()


def test_weighted_goes_up_when_top_of_range_hit():
    ex = X.get("Goblet_Squat")  # kettlebell -> +4 kg
    rx = P.base_rx(ex, "health")
    t = P.compute_target(ex, rx, [hist([{"w": 12, "r": 12}] * 3)])
    assert t["status"] == "up" and t["weight"] == 16 and t["reps"] == rx["lo"]


def test_weighted_holds_when_tough():
    ex = X.get("Dumbbell_Bench_Press")
    rx = P.base_rx(ex, "health")
    t = P.compute_target(ex, rx, [hist([{"w": 10, "r": 12}] * 3, feel=P.TOUGH)])
    assert t["status"] == "hold" and t["weight"] == 10


def test_weighted_adds_a_rep_in_the_middle_of_the_range():
    ex = X.get("Dumbbell_Bench_Press")
    t = P.compute_target(ex, P.base_rx(ex, "health"), [hist([{"w": 10, "r": 9}, {"w": 10, "r": 9}, {"w": 10, "r": 8}])])
    assert t["status"] == "steady" and t["reps"] == 9 and t["weight"] == 10


def test_deload_after_two_tough_sessions_with_missed_reps():
    ex = X.get("Dumbbell_Bench_Press")
    bad = hist([{"w": 20, "r": 5}] * 3, feel=P.TOUGH)
    t = P.compute_target(ex, P.base_rx(ex, "health"), [bad, bad])
    assert t["status"] == "down" and t["weight"] < 20


def test_bodyweight_levels_up_along_the_ladder():
    ex = X.get("Incline_Push-Up")
    rx = P.base_rx(ex, "health")
    t = P.compute_target(ex, rx, [hist([{"r": 15}] * 3, mode="reps")])
    assert t["status"] == "levelup" and t["levelup"] == "Pushups"


def test_cardio_grows_about_ten_percent_when_easy():
    ex = X.get("k_Brisk_Walk")
    rx = P.base_rx(ex, "health", 20)
    t = P.compute_target(ex, rx, [hist([{"s": 20 * 60}], feel=P.EASY, mode="cardio")])
    assert t["minutes"] == 22


def test_hold_adds_five_seconds():
    ex = X.get("Plank")
    t = P.compute_target(ex, P.base_rx(ex, "health"), [hist([{"s": 20}] * 3, mode="hold")])
    assert t["sec"] == 25 and t["status"] == "up"


def test_stretches_never_count_as_records():
    e = {"target": {"mode": "stretch"}, "sets": [{"s": 60, "done": True}]}
    assert P.personal_records(e, [{"target": {"mode": "stretch"}, "sets": [{"s": 30, "done": True}]}]) == []


def test_lb_increments():
    assert P.increment(X.get("Dumbbell_Bench_Press"), "lb") == 5.0


# ------------------------------------------------------------------ catalog & planner
def test_catalog_loads_with_originals():
    cat = X.catalog()
    assert len(cat) > 880 and "k_Brisk_Walk" in cat


@pytest.mark.parametrize("lim", list(X.LIMITATIONS))
def test_limitations_filter_risky_moves(lim):
    prof = dict(BASE, equipment=["gym"], limitations=[lim])
    names = [e["name"] for e in X.eligible(prof)]
    rx = X._LIMIT_RX[lim]
    assert not any(rx.search(n) for n in names)


def test_bodyweight_only_never_needs_equipment():
    for goal in ai.GOALS:
        prog = planner.generate(dict(BASE, goal=goal), seed=1, use_ai=False)
        for day in prog["days"]:
            for it in day["items"]:
                assert not X.get(it["id"])["needs"], it["id"]


def test_bodyweight_only_still_gets_a_pull():
    prog = planner.generate(BASE, seed=2, use_ai=False)
    patterns = {X.get(i["id"])["pattern"] for d in prog["days"] for i in d["items"]}
    assert "pull" in patterns


def test_program_has_no_duplicate_exercises_within_a_day():
    prog = planner.generate(dict(BASE, equipment=["dumbbell", "bench"], minutes=60, days=5), seed=3, use_ai=False)
    for day in prog["days"]:
        ids = [i["id"] for i in day["items"]]
        assert len(ids) == len(set(ids))


def test_invalid_ai_picks_fall_back_to_shortlist():
    prof = dict(BASE, equipment=["dumbbell"])
    bp = planner.blueprint(prof, seed=4)
    junk = {"program_name": "X", "days": [{"day": 1, "picks": {s["slot"]: "Not_A_Real_Exercise" for s in bp["days"][0]["slots"]}}]}
    prog = planner._assemble(prof, bp, junk)
    for slot, it in zip(bp["days"][0]["slots"], prog["days"][0]["items"]):
        assert it["id"] in {c["id"] for c in slot["candidates"]}


def test_valid_ai_picks_are_respected():
    prof = dict(BASE, equipment=["dumbbell"])
    bp = planner.blueprint(prof, seed=5)
    picks = {s["slot"]: s["candidates"][-1]["id"] for s in bp["days"][0]["slots"]}
    prog = planner._assemble(prof, bp, {"days": [{"day": 1, "name": "Test", "picks": picks}]})
    assert prog["days"][0]["name"] == "Test"
    assert [i["id"] for i in prog["days"][0]["items"]][0] == list(picks.values())[0]


def test_sanitize_profile_clamps_model_output():
    p = ai.sanitize_profile({"goal": "become batman", "days": 9, "minutes": "37", "equipment": ["dumbbell", "laser"],
                             "limitations": ["knees", "everything"], "experience": "legend"})
    assert p["goal"] == "health" and p["days"] == 5 and p["minutes"] == 30
    assert p["equipment"] == ["dumbbell"] and p["limitations"] == ["knees"] and p["experience"] == "new"


def test_extract_json_from_chatty_model():
    assert ai._extract_json('Sure! ```json\n{"a": 1}\n```') == {"a": 1}
    assert ai._extract_json('Here you go: {"a": {"b": 2}} hope it helps') == {"a": {"b": 2}}


# ------------------------------------------------------------------ storage round-trip
def test_session_roundtrip_drives_progression():
    db.init()
    db.reset_all()
    prof = dict(BASE, equipment=["dumbbell"])
    prog = planner.generate(prof, seed=6, use_ai=False)
    prog["id"] = db.save_program(prog)
    prog = db.active_program()
    targets = planner.day_targets(prog, 0, "kg")
    weighted = next(t for t in targets if t["target"]["mode"] == "weighted")
    sid = db.start_session(prog["id"], 0, prog["days"][0]["name"], [{"id": t["id"], "block": t["block"], "target": t["target"]} for t in targets])
    for e in db.session_entries(sid):
        if e["exercise_id"] == weighted["id"]:
            db.save_entry(e["id"], [{"w": 10, "r": e["target"]["hi"], "done": True}] * e["target"]["sets"], P.GOOD, True)
        else:
            db.save_entry(e["id"], [], None, False, True)
    db.finish_session(sid)
    assert planner.next_day_index(prog) == 1 % len(prog["days"])
    again = {t["id"]: t for t in planner.day_targets(prog, 0, "kg")}[weighted["id"]]
    assert again["target"]["status"] == "up" and again["target"]["weight"] > 10
