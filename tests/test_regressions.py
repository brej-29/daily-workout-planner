"""One test per bug found while preparing the public release."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("KINETIC_HOME", tempfile.mkdtemp(prefix="kinetic-test-"))

from kinetic import ai, db, planner  # noqa: E402
from kinetic import exercises as X  # noqa: E402
from kinetic import progression as P  # noqa: E402

BASE = dict(name="T", goal="health", days=3, minutes=30, equipment=["dumbbell"], limitations=[], experience="new", units="kg")


@pytest.fixture(autouse=True)
def clean_db():
    db.init()
    db.reset_all()
    db.save_ai_settings({})


def reply_with(monkeypatch, *replies):
    """Make the model answer with the given raw texts, in order."""
    left = list(replies)
    monkeypatch.setattr(ai, "complete", lambda *a, **k: left.pop(0))


# ------------------------------------------------------------------ the coach
@pytest.mark.parametrize("junk", ['{"day": 1, "slots": {}}', "[1, 2]", '"hi"', "no json here", '{"day_1": null, "day_2": [], "day_3": 7}'])
def test_junk_design_is_never_labelled_as_the_coachs_work(monkeypatch, junk):
    monkeypatch.setattr(ai, "complete", lambda *a, **k: junk)
    prog = planner.generate(BASE, seed=1)
    assert not prog["ai"] and prog["ai_error"] and all(d["items"] for d in prog["days"])


def test_good_design_is_used(monkeypatch):
    bp = planner.blueprint(BASE, 1)
    reply_with(monkeypatch, *[json.dumps({
        "program_name": "First Steps", "intro": "Hello.", "name": f"N{i}", "focus": "F",
        **{s["slot"]: {"id": s["candidates"][-1]["id"], "cue": "Breathe"} for s in d["slots"]}}) for i, d in enumerate(bp["days"], 1)])
    prog = planner.generate(BASE, seed=1)
    assert prog["ai"] and not prog["ai_error"] and prog["name"] == "First Steps" and prog["days"][1]["name"] == "N2"
    assert any(i["cue"] == "Breathe" for i in prog["days"][0]["items"])


def test_every_design_prompt_fits_a_small_context_window(monkeypatch):
    sizes = []
    monkeypatch.setattr(ai, "complete", lambda msgs, **k: sizes.append(sum(len(m["content"]) for m in msgs)) or "{}")
    planner.generate(dict(BASE, equipment=["gym"], days=5, minutes=60), seed=1)
    assert max(sizes) / 3 + 1500 < 4096  # about 3 characters a token for ids, plus room for the reply


def test_incomplete_explanation_is_not_cached(monkeypatch):
    ex = X.get("Plank")
    reply_with(monkeypatch, '{"why": "x", "steps": "just do it"}')
    with pytest.raises(ai.CoachConfused):
        ai.explain(ex)
    assert db.cache_get(f"explain:{ex['id']}") is None


def test_thinking_preamble_is_hidden():
    assert ai._visible("<think>hmm</think>\nHello") == "Hello"
    assert ai._visible("<think>still going") == "" == ai._visible("<thi")
    assert ai._visible("Hello <b>") == "Hello <b>"


def test_profile_with_odd_types_survives():
    p = ai.sanitize_profile({"goal": ["strength"], "equipment": "dumbbell", "limitations": {"knees": 1}, "days": None})
    assert p["goal"] == "health" and p["equipment"] == ["dumbbell"] and p["limitations"] == [] and p["days"] == 3


# ------------------------------------------------------------------ safety
@pytest.mark.parametrize("limitation, ex_id", [
    ("shoulders", "Standing_Dumbbell_Press"), ("shoulders", "Seated_Dumbbell_Press"), ("shoulders", "Side_Lateral_Raise"),
    ("shoulders", "Standing_Barbell_Press_Behind_Neck"), ("shoulders", "Wide-Grip_Rear_Pull-Up"),
    ("lower_back", "Reverse_Grip_Bent-Over_Rows"), ("lower_back", "Barbell_Full_Squat"), ("lower_back", "Two-Arm_Kettlebell_Row"),
    ("wrists", "Bench_Dips"), ("wrists", "k_Bird_Dog"), ("knees", "k_Stair_Climbs"), ("knees", "Leg_Extensions"),
])
def test_moves_that_used_to_slip_past_a_limitation(limitation, ex_id):
    assert X.get(ex_id) and not X.is_safe(X.get(ex_id), [limitation])


def test_every_limitation_still_leaves_a_full_program():
    for lim in X.LIMITATIONS:
        for gear in ([], ["dumbbell"], ["gym"]):
            prog = planner.generate(dict(BASE, equipment=gear, limitations=[lim]), seed=3, use_ai=False)
            patterns = {X.get(i["id"])["pattern"] for d in prog["days"] for i in d["items"]}
            assert {"legs", "push", "pull"} <= patterns, (lim, gear, patterns)


def test_level_up_respects_limitations_and_gear():
    squat = X.get("Bodyweight_Squat")
    hist = [{"sets": [{"r": 15, "done": True}] * 3, "feel": P.GOOD}]
    assert P.compute_target(squat, P.base_rx(squat, "health"), hist, "kg", dict(BASE, limitations=["knees"]))["levelup"] is None
    assert P.compute_target(squat, P.base_rx(squat, "health"), hist, "kg", BASE)["levelup"] == "Bodyweight_Walking_Lunge"


def test_level_up_is_offered_in_the_swap_list():
    assert planner.swap_options(BASE, X.get("Incline_Push-Up"), set())[0]["id"] == "Pushups"


# ------------------------------------------------------------------ progression
def test_weight_only_goes_up_when_every_set_used_it():
    ex = X.get("Dumbbell_Bench_Press")
    sets = [{"w": 10, "r": 12, "done": True}, {"w": 10, "r": 12, "done": True}, {"w": 12, "r": 12, "done": True}]
    assert P.compute_target(ex, P.base_rx(ex, "health"), [{"sets": sets, "feel": P.GOOD}])["status"] != "up"


def test_half_a_session_earns_a_repeat_not_a_harder_target():
    for ex_id, done in [("Dumbbell_Bench_Press", {"w": 10, "r": 9}), ("Pushups", {"r": 15}), ("Plank", {"s": 60})]:
        ex = X.get(ex_id)
        sets = [{**done, "done": True}, {**done, "done": False}, {**done, "done": False}]
        t = P.compute_target(ex, P.base_rx(ex, "health"), [{"sets": sets, "feel": P.GOOD}])
        assert t["status"] == "hold", ex_id


@pytest.mark.parametrize("w", [2, 4, 8, 10, 20])
def test_a_deload_is_never_zero(w):
    ex = X.get("Dumbbell_Bench_Press")
    bad = {"sets": [{"w": w, "r": 5, "done": True}] * 3, "feel": P.TOUGH}
    t = P.compute_target(ex, P.base_rx(ex, "health"), [bad, bad])
    assert t["weight"] < w and t["status"] == "down"


def test_swap_list_does_not_change_between_clicks():
    ex, prof = X.get("Goblet_Squat"), dict(BASE, equipment=["gym"])
    assert len({tuple(o["id"] for o in planner.swap_options(prof, ex, set())) for _ in range(8)}) == 1


def test_sessions_fit_the_time_asked_for():
    for goal in ai.GOALS:
        for minutes in (20, 30, 45, 60):
            prog = planner.generate(dict(BASE, goal=goal, minutes=minutes), seed=2, use_ai=False)
            for day in prog["days"]:
                est = sum(P.est_minutes(P.compute_target(X.get(i["id"]), i["rx"], [])) for i in day["items"])
                assert est <= minutes * 1.25, (goal, minutes, est)


# ------------------------------------------------------------------ data
def _log_one(weight: float) -> int:
    ex = X.get("Dumbbell_Bench_Press")
    sid = db.start_session(1, 0, "A", [{"id": ex["id"], "block": "main", "target": P.compute_target(ex, P.base_rx(ex, "health"), [])}])
    db.save_entry(db.session_entries(sid)[0]["id"], [{"w": weight, "r": 8, "done": True}] * 3, P.GOOD, True)
    db.finish_session(sid)
    return sid


def test_switching_units_converts_the_log():
    db.save_profile(BASE)
    _log_one(20)
    db.save_profile(dict(BASE, units="lb"))
    assert db.history("Dumbbell_Bench_Press")[0]["sets"][0]["w"] == 44
    db.save_profile(dict(BASE, units="lb", name="New"))  # saving again must not convert twice
    assert db.history("Dumbbell_Bench_Press")[0]["sets"][0]["w"] == 44


def test_export_leaves_out_the_api_key():
    db.save_ai_settings({"provider": "openai", "api_key": "sk-secret", "model": "m"})
    db.save_profile(BASE)
    out = json.dumps(db.export_all())
    assert "sk-secret" not in out and "profile" in out


def test_hosted_demo_does_not_use_the_shared_database(monkeypatch):
    from kinetic import config

    normal = config.db_path()
    monkeypatch.setenv("KINETIC_DEMO", "1")
    assert config.db_path() != normal and "kinetic-demo" in str(config.db_path())


def test_only_listens_on_this_computer():
    assert 'address = "127.0.0.1"' in (Path(__file__).parent.parent / ".streamlit" / "config.toml").read_text(encoding="utf-8")


def test_small_model_naming_slips_are_cleaned_up(monkeypatch):
    names = ["Day 1: Balance", "Foundation", "Foundation"]
    replies = [json.dumps({"program_name": "P", "intro": "I", "name": n, "focus": "F", **{
        s["slot"]: {"id": s["candidates"][0]["id"], "cue": "Same as above, but slower"} for s in d["slots"]}})
        for n, d in zip(names, planner.blueprint(BASE, 1)["days"])]
    reply_with(monkeypatch, *replies)
    prog = planner.generate(BASE, seed=1)
    got = [d["name"] for d in prog["days"]]
    assert prog["ai"] and got[:2] == ["Balance", "Foundation"] and len(set(got)) == 3
    assert not any(i["cue"] for d in prog["days"] for i in d["items"])


def test_fonts_load_when_the_app_is_not_at_the_site_root():  # Streamlit Cloud serves it under /~/+/
    assert "url('/" not in (Path(__file__).parent.parent / "kinetic" / "ui" / "theme.py").read_text(encoding="utf-8")


def test_hosted_demo_makes_no_local_privacy_claims_and_skips_the_coach_step(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("KINETIC_DEMO", "1")
    at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=30).run()
    page = " ".join(str(getattr(e, "body", "") or getattr(e, "value", "")) for e in at.main)
    assert not at.exception and "nothing is kept" in page and "stays here" not in page and "private" not in page
    at.button(key="ob_next").click().run()
    assert not at.exception and at.button(key="ob_manual")


def test_page_effects_stay_cheap_and_never_blank_the_page():
    import re

    from kinetic.ui import theme

    assert "documentElement" not in theme.JS  # a per-frame style on <html> restyles every element on the page
    for name in ("rise", "letter"):
        frames = re.search(rf"@keyframes {name}\{{from\{{(.*?)\}}", theme.CSS).group(1)
        assert "blur" not in frames and float(re.search(r"opacity:([\d.]+)", frames).group(1)) >= .5
