"""Exercise catalog.

Source: free-exercise-db (https://github.com/yuhonas/free-exercise-db),
released into the public domain under the Unlicense, plus a handful of
Kinetic-authored entries (ids prefixed ``k_``) to fill gaps the dataset has
for beginners (walking, marching, dynamic warm-ups).

The raw records are normalised into a few derived fields the planner uses:

* ``kind``      strength | cardio | mobility | power
* ``pattern``   legs | hinge | push | pull | core | accessory (strength only)
* ``role``      warmup | cooldown (mobility only)
* ``needs``     set of equipment keys required to perform it
* ``mode``      weighted | reps | hold | cardio | stretch | flow
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from typing import Iterable

from .config import DATA_DIR

# ---------------------------------------------------------------- equipment
EQUIPMENT: dict[str, str] = {
    "dumbbell": "Dumbbells",
    "kettlebell": "Kettlebell",
    "bands": "Resistance bands",
    "bench": "A bench or sturdy step",
    "bar": "Pull-up bar",
    "barbell": "Barbell & rack",
    "cardio": "Cardio machine, bike or jump rope",
    "extras": "Exercise ball, med ball or foam roller",
    "gym": "Full gym (machines & cables)",
}
GYM_IMPLIES = set(EQUIPMENT)  # a full gym has everything else too

_DB_EQUIP = {
    "body only": set(),
    None: set(),
    "dumbbell": {"dumbbell"},
    "kettlebells": {"kettlebell"},
    "bands": {"bands"},
    "barbell": {"barbell"},
    "e-z curl bar": {"barbell"},
    "machine": {"gym"},
    "cable": {"gym"},
    "medicine ball": {"extras"},
    "exercise ball": {"extras"},
    "foam roll": {"extras"},
    "other": {"other"},
}

# ---------------------------------------------------------------- limitations
LIMITATIONS: dict[str, str] = {
    "knees": "Sensitive knees",
    "lower_back": "Lower-back pain",
    "shoulders": "Cranky shoulders",
    "wrists": "Sore wrists",
    "low_impact": "Keep it low-impact (no jumping)",
}
# Matched against plain_name(): no hyphens or underscores, so "Bent-Over" and "Bent Over" are the same thing.
# ponytail: a name-based screen over a public dataset, deliberately over-cautious. It is not a medical
# screen; hand-tag the catalog if it ever needs to be one.
_LIMIT_RX = {
    "knees": re.compile(
        r"jump|lunge|pistol|sissy|hop\b|bound|skip|burpee|running|jogging|split|step ?up|step mill|stair|depth|tuck|"
        r"leg extension|turkish|box squat|kneeling hip|world's greatest|(full|hack|barbell|front|jefferson|narrow stance|smith machine|lying machine) squat|"
        r"squats? with plate|front squats", re.I),
    "lower_back": re.compile(
        r"deadlift|good morning|bent over|hyperextension|back extension|sit ?up|jackknife|superman|t bar|clean|snatch|swing|jerk|"
        r"barbell row|kettlebell row|cambered|bench mid rows|rowing|slam|throw|jump|turkish|"
        r"(barbell|smith) .*squat|(barbell|full|hack|front|jefferson|narrow stance) squat|front squats|squats? with plate|"
        r"(russian|full|barbell) twist|side bend|leg raise|leg pull in", re.I),
    "shoulders": re.compile(
        r"overhead|over head|above head|shoulder press|military|push press|snatch|clean|jerk|upright|\bdips?\b|"
        r"behind (the )?(neck|head|back)|neck press|guillotine|handstand|arnold|pullover|throw|slam|bradford|turkish|windmill|halo|"
        r"cuban|anti gravity|press up|(front|lateral|side|shoulder|deltoid|dumbbell|cable|single|arm|incline) .*raises?\b|raises? .*(delt|head)|"
        r"laterals|straight raises|pull ?ups?|chin ?up|chin/|muscle up|kettlebell .*press|row to neck", re.I),
    "wrists": re.compile(
        r"push ?ups?|handstand|burpee|front squat|clean|snatch|wrist|finger curl|plank|mountain climber|inchworm|\bdips?\b|"
        r"crawl|bird dog|turkish|chest push|from stance|push press|reverse .*curl|zottman|cat stretch|world's greatest", re.I),
    "low_impact": re.compile(
        r"jump|\bhop|bound|skip|burpee|running|jogging|sprint|depth|plyo|skater|knee tuck|jacks?\b", re.I),
}
# The dataset files overhead pressing under "shoulders" + "push", whatever the name says.
_REAR_DELT_OK = re.compile(r"rear|reverse|pull apart|back flyes|y t w", re.I)


# ---------------------------------------------------------------- curation
# Well-known, beginner-appropriate staples get a ranking boost so plans look
# like something a coach would write, not a random sample of 880 movements.
STAPLES = {
    # legs
    "Goblet_Squat", "Bodyweight_Squat", "Dumbbell_Squat", "Leg_Press", "Sit_Squats",
    "Squats_-_With_Bands", "Split_Squat_with_Dumbbells", "Dumbbell_Lunges",
    "Bodyweight_Walking_Lunge", "Step-up_with_Knee_Raise",
    # hinge
    "Butt_Lift_Bridge", "Single_Leg_Glute_Bridge", "Stiff-Legged_Dumbbell_Deadlift",
    "Romanian_Deadlift", "Hip_Extension_with_Bands", "Physioball_Hip_Bridge",
    "One-Arm_Kettlebell_Swings", "Glute_Kickback", "k_Bird_Dog", "Seated_Leg_Curl",
    "Lying_Leg_Curls",
    # push
    "Pushups", "Incline_Push-Up", "Dumbbell_Bench_Press", "Machine_Bench_Press",
    "Standing_Dumbbell_Press", "Seated_Dumbbell_Press", "Shoulder_Press_-_With_Bands",
    "Bench_Press_-_With_Bands", "Leverage_Chest_Press", "Cable_Chest_Press",
    "Alternating_Floor_Press", "Incline_Dumbbell_Press", "Bench_Dips",
    # pull
    "One-Arm_Dumbbell_Row", "k_Prone_YTW", "k_Doorframe_Row", "Bent_Over_Two-Dumbbell_Row", "Seated_Cable_Rows",
    "Wide-Grip_Lat_Pulldown", "Inverted_Row", "Band_Pull_Apart", "Leverage_Iso_Row",
    "Dumbbell_Incline_Row", "Chin-Up", "Back_Flyes_-_With_Bands", "Scapular_Pull-Up",
    # core
    "Plank", "Dead_Bug", "Side_Bridge", "Bent-Knee_Hip_Raise", "Reverse_Crunch",
    "Pallof_Press", "Crunches",
    # cardio
    "k_Brisk_Walk", "k_March_In_Place", "k_Stair_Climbs", "Jumping_Jacks",
    "Bicycling_Stationary", "Walking_Treadmill", "Rowing_Stationary", "Elliptical_Trainer",
    "Trail_Running_Walking", "Recumbent_Bike", "Shadow_Boxing",
    # mobility
    "Arm_Circles", "Shoulder_Circles", "Standing_Hip_Circles", "Inchworm", "Cat_Stretch",
    "k_Leg_Swings", "k_Worlds_Greatest_Stretch", "k_Thoracic_Open_Book",
    "Childs_Pose", "Hamstring_Stretch", "Kneeling_Hip_Flexor", "Standing_Hip_Flexors",
    "Calf_Stretch_Hands_Against_Wall", "On_Your_Side_Quad_Stretch", "90_90_Hamstring",
    "Seated_Floor_Hamstring_Stretch", "One_Arm_Against_Wall", "Chin_To_Chest_Stretch",
}
_OBSCURE = re.compile(
    r"smith|bosu|bradford|svend|jm press|anti-gravity|rocky|sled|cambered|suspended|"
    r"with chains|neck resistance|harness|zottman|gironda|reverse grip|kneeling cable|"
    r"leverage deadlift|calf-machine shrug|parallel bars|prowler|clock|landmine|"
    r"one arm against|plate|tire|yoke|atlas|axle|keg|log|farmer",
    re.I,
)
_DYNAMIC = re.compile(r"circle|swing|inchworm|cat stretch|rotation|world's|open book|march|walk", re.I)
_BAR = re.compile(r"pull-?up|pullups|chin-?up|scapular pull|hanging|inverted row|muscle up", re.I)
_PARALLEL = re.compile(r"^dips|parallel bar", re.I)
_BENCH = re.compile(r"bench|incline|decline|step-up|seated dumbbell|seated triceps|bench dip", re.I)
_CARDIO_GEAR = re.compile(r"bicycl|rope jumping|rowing|elliptical|stairmaster|step mill|treadmill|fan bike|recumbent", re.I)
_EXCLUDE_ALWAYS = re.compile(r"skating|prowler|sledgehammer|tire|car drive", re.I)

KIND_COLORS = {
    "strength": "#FF5B23",
    "cardio": "#FF3E7A",
    "mobility": "#8F7BFF",
    "power": "#FFC23D",
}
KIND_LABEL = {"strength": "Strength", "cardio": "Cardio", "mobility": "Mobility", "power": "Power"}
PATTERN_LABEL = {
    "legs": "Legs · squat",
    "hinge": "Hips · hinge",
    "push": "Upper · push",
    "pull": "Upper · pull",
    "core": "Core",
    "accessory": "Accessory",
}


def _kind(cat: str) -> str:
    if cat == "stretching":
        return "mobility"
    if cat == "cardio":
        return "cardio"
    if cat == "plyometrics":
        return "power"
    return "strength"


def _pattern(ex: dict) -> str | None:
    if ex["kind"] != "strength":
        return None
    prim = (ex["primaryMuscles"] or ["?"])[0]
    if prim in ("quadriceps", "adductors", "abductors"):
        return "legs"
    if prim in ("hamstrings", "glutes", "lower back"):
        return "hinge"
    if prim in ("chest", "triceps"):
        return "push"
    if prim == "shoulders":
        return "push" if ex.get("force") == "push" else "pull"
    if prim in ("lats", "middle back", "biceps", "traps"):
        return "pull"
    if prim == "abdominals":
        return "core"
    return "accessory"


def _needs(ex: dict) -> set[str]:
    name = ex["name"]
    needs = set(_DB_EQUIP.get(ex.get("equipment"), {"other"}))
    if ex["kind"] == "cardio" and _CARDIO_GEAR.search(name):
        needs = {"cardio"}
    if _BAR.search(name):
        needs.add("bar")
    if _PARALLEL.search(name):
        needs.add("gym")
    if _BENCH.search(name) and needs & {"dumbbell", "barbell"} or re.search(r"bench (?!press)|decline|step-up", name, re.I):
        needs.add("bench")
    if ex["kind"] == "mobility":
        needs.discard("other")  # stretches tagged "other" use a wall, towel or the floor
    return needs


def _mode(ex: dict) -> str:
    if ex["kind"] == "cardio":
        return "cardio"
    if ex["kind"] == "mobility":
        return "flow" if ex["role"] == "warmup" else "stretch"
    if ex.get("force") == "static" or re.search(r"plank|bridge$|side bridge|wall sit|hold", ex["name"], re.I) and "Butt" not in ex["name"] and "Hip" not in ex["name"]:
        return "hold"
    if ex["needs"] & {"dumbbell", "kettlebell", "barbell", "gym"} or "weighted" in ex["name"].lower():
        return "weighted"  # a stability ball or med ball has no load to progress, so those count reps
    return "reps"


def _normalise(raw: dict, original: bool = False) -> dict:
    ex = dict(raw)
    ex["kind"] = _kind(raw["category"])
    ex["pattern"] = _pattern(ex)
    ex["role"] = None
    if ex["kind"] == "mobility":
        ex["role"] = "warmup" if (_DYNAMIC.search(raw["name"]) or raw.get("force") in ("push", "pull")) else "cooldown"
    ex["needs"] = _needs(ex)
    ex["mode"] = _mode(ex)
    ex["staple"] = raw["id"] in STAPLES
    ex["obscure"] = bool(_OBSCURE.search(raw["name"].replace("_", " ")))
    ex["original"] = original
    ex["muscles"] = list(dict.fromkeys((raw.get("primaryMuscles") or []) + (raw.get("secondaryMuscles") or [])))
    return ex


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    raw = json.loads((DATA_DIR / "exercises.json").read_text(encoding="utf-8"))
    extra = json.loads((DATA_DIR / "kinetic_originals.json").read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for r in raw:
        out[r["id"]] = _normalise(r)
    for r in extra:
        out[r["id"]] = _normalise(r, original=True)
    return out


def get(ex_id: str) -> dict | None:
    return catalog().get(ex_id)


def all_muscles() -> list[str]:
    return sorted({m for e in catalog().values() for m in e["muscles"]})


# ---------------------------------------------------------------- filtering
def user_gear(equipment: Iterable[str]) -> set[str]:
    gear = set(equipment or [])
    if "gym" in gear:
        gear |= GYM_IMPLIES
    return gear


def is_available(ex: dict, gear: set[str]) -> bool:
    return ex["needs"] <= gear


def plain_name(ex: dict) -> str:
    return re.sub(r"[-_\s]+", " ", ex["name"])


def is_safe(ex: dict, limitations: Iterable[str]) -> bool:
    name = plain_name(ex)
    lims = set(limitations or [])
    if lims and ex["kind"] == "power":
        return False
    if "shoulders" in lims and ex["kind"] == "strength" and ex["primaryMuscles"][:1] == ["shoulders"] \
            and not _REAR_DELT_OK.search(name):
        return False
    return not any(_LIMIT_RX[l].search(name) for l in lims if l in _LIMIT_RX)


def fits(ex: dict, profile: dict) -> bool:
    """The athlete owns the gear for it and no limitation rules it out."""
    return is_available(ex, user_gear(profile.get("equipment"))) and is_safe(ex, profile.get("limitations") or [])


def level_ok(ex: dict, experience: str) -> bool:
    if ex["kind"] == "mobility":
        return True  # the dataset labels many simple stretches "expert"; ignore for stretches
    if ex["level"] == "beginner":
        return True
    if ex["level"] == "intermediate":
        return experience != "new" or ex["staple"]
    return False


def eligible(profile: dict) -> list[dict]:
    gear = user_gear(profile.get("equipment"))
    lims = profile.get("limitations") or []
    exp = profile.get("experience", "new")
    out = []
    for ex in catalog().values():
        if ex["category"] in ("strongman", "olympic weightlifting", "powerlifting"):
            continue
        if _EXCLUDE_ALWAYS.search(ex["name"]):
            continue
        if not (is_available(ex, gear) and is_safe(ex, lims) and level_ok(ex, exp)):
            continue
        out.append(ex)
    return out


def score(ex: dict, profile: dict) -> float:
    s = 0.0
    s += 6 if ex["staple"] else 0
    s -= 5 if ex["obscure"] else 0
    s += 2 if ex["level"] == "beginner" else 0
    if ex["kind"] == "strength":
        s += 1.5 if ex.get("mechanic") == "compound" else 0
        weighted = bool(ex["needs"] & {"dumbbell", "kettlebell", "barbell", "gym", "bands"})
        has_weights = bool(user_gear(profile.get("equipment")) & {"dumbbell", "kettlebell", "barbell", "gym", "bands"})
        if has_weights:
            s += (2.5 if profile.get("goal") == "strength" else 1.5) if weighted else 0
        if ex["needs"] & {"barbell"} and profile.get("experience") == "new":
            s -= 2  # free barbell work is coach-supervised territory for true beginners
    if ex["kind"] == "cardio" and "cardio" in ex["needs"] and "cardio" in user_gear(profile.get("equipment")):
        s += 3  # they own a machine or bike: use it
    if ex["original"] and ex["kind"] == "mobility":
        s += 1
    elif ex["original"] and ex["kind"] == "strength" and not (user_gear(profile.get("equipment")) - {"bench"}):
        s += 1  # bodyweight-only users benefit most from the home-friendly originals
    return s


def candidates(
    profile: dict,
    *,
    kind: str,
    pattern: str | None = None,
    role: str | None = None,
    muscles: Iterable[str] | None = None,
    exclude: Iterable[str] = (),
    k: int = 6,
    rng: random.Random | None = None,
) -> list[dict]:
    excl = set(exclude)
    pool = [
        e for e in eligible(profile)
        if e["kind"] == kind
        and e["id"] not in excl
        and (pattern is None or e["pattern"] == pattern)
        and (role is None or e["role"] == role)
    ]
    want = set(muscles or [])
    rng = rng or random.Random(0)

    def key(e: dict) -> float:
        bonus = 1.5 * len(want & set(e["muscles"])) if want else 0
        return score(e, profile) + bonus + rng.random() * 1.2  # jitter keeps programs fresh

    return sorted(pool, key=key, reverse=True)[:k]


def search(query: str = "", kind: str | None = None, equipment: str | None = None, muscle: str | None = None) -> list[dict]:
    q = query.strip().lower()
    out = []
    for e in catalog().values():
        if kind and e["kind"] != kind:
            continue
        if muscle and muscle not in e["muscles"]:
            continue
        if equipment == "bodyweight" and e["needs"]:
            continue
        if equipment and equipment != "bodyweight" and equipment not in e["needs"]:
            continue
        if q and q not in e["name"].lower():
            continue
        out.append(e)
    out.sort(key=lambda e: (not e["staple"], e["obscure"], e["name"]))
    return out


def equipment_label(ex: dict) -> str:
    if not ex["needs"]:
        return "Bodyweight"
    return " + ".join(EQUIPMENT.get(n, n.title()).split(" (")[0] for n in sorted(ex["needs"]))
