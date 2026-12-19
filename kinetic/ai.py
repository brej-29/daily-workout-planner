"""The AI coach.

Kinetic talks to any OpenAI-compatible chat endpoint:

* **Ollama** (default, fully local): http://127.0.0.1:11434/v1
* **LM Studio** or any other local server: http://127.0.0.1:1234/v1
* **OpenAI** (cloud, needs a key)

The coach is central to the experience: it interviews the user, designs the
program from a pre-filtered shortlist, briefs each session, explains
exercises, suggests swaps, debriefs and chats. It never invents numbers or
exercises: every pick is validated against the exercise catalog and every
load comes from the progression rules. If the model is unreachable mid-way,
each feature degrades to a rules-based answer so the user is never stuck.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from typing import Any, Iterator

from . import db
from . import exercises as X

PROVIDERS = {
    "ollama": {"label": "Ollama · on this computer", "base_url": "http://127.0.0.1:11434/v1", "needs_key": False},
    "lmstudio": {"label": "LM Studio · on this computer", "base_url": "http://127.0.0.1:1234/v1", "needs_key": False},
    "openai": {"label": "OpenAI · cloud", "base_url": "https://api.openai.com/v1", "needs_key": True},
    "custom": {"label": "Other OpenAI-compatible server", "base_url": "http://127.0.0.1:8000/v1", "needs_key": False},
}

PERSONA = (
    "You are Kinetic Coach: a warm, precise strength-and-conditioning coach for complete beginners. "
    "Use plain words, short sentences, no jargon without a one-line explanation. Be encouraging without hype. "
    "You never diagnose. If someone mentions pain, injury, pregnancy, heart or other medical issues, "
    "suggest they check with a doctor or physiotherapist and keep advice conservative."
)


class CoachOffline(RuntimeError):
    """The model could not be reached."""


class CoachConfused(ValueError):
    """The model answered, but not with anything usable."""


def settings() -> dict:
    s = db.get_ai_settings()
    s.setdefault("provider", "ollama")
    s.setdefault("base_url", PROVIDERS[s["provider"]]["base_url"])
    s.setdefault("api_key", "")
    s.setdefault("model", "")
    return s


def _url(s: dict) -> str:
    # Windows tries IPv6 first for "localhost" and stalls about 2 s per call when the server only listens on IPv4.
    return s["base_url"].replace("://localhost", "://127.0.0.1")


def _client(s: dict | None = None, timeout: float = 120):
    from openai import OpenAI

    s = s or settings()
    return OpenAI(base_url=_url(s), api_key=s.get("api_key") or "local", timeout=timeout, max_retries=0)


def list_models(s: dict | None = None) -> list[str]:
    """Models offered by the endpoint. Raises CoachOffline if unreachable."""
    s = s or settings()
    if not s["base_url"].startswith(("http://", "https://")):
        raise CoachOffline("The server address must start with http:// or https://")
    try:
        if s["provider"] == "ollama":
            root = _url(s).rstrip("/").removesuffix("/v1")
            with urllib.request.urlopen(root + "/api/tags", timeout=3) as r:
                data = json.loads(r.read())
            return sorted(m["name"] for m in data.get("models", []))
        models = _client(s, timeout=6).models.list()
        names = sorted(m.id for m in models.data)
        if s["provider"] == "openai":
            names = [n for n in names if n.startswith(("gpt-", "o"))
                     and not re.search(r"audio|realtime|tts|transcribe|image|search|embedding|instruct", n)] or names
        return names
    except Exception as e:  # network, auth, bad URL…
        raise CoachOffline(str(e)) from e


_status_cache: dict[str, Any] = {"t": 0.0, "ok": False, "detail": ""}


def status(force: bool = False) -> tuple[bool, str]:
    """(online, detail). Cached for 20 s so page reruns stay snappy."""
    if not force and time.time() - _status_cache["t"] < 20:
        return _status_cache["ok"], _status_cache["detail"]
    s = settings()
    ok, detail = False, ""
    if not s.get("model"):
        detail = "No model selected"
    else:
        try:
            models = list_models(s)
            ok = (not models) or s["model"] in models or f"{s['model']}:latest" in models
            detail = s["model"] if ok else f"{s['model']} not found"
        except CoachOffline as e:
            detail = "Can't reach " + PROVIDERS.get(s["provider"], {}).get("label", "server").split(" ·")[0]
            _ = e
    _status_cache.update(t=time.time(), ok=ok, detail=detail)
    return ok, detail


def invalidate_status() -> None:
    _status_cache["t"] = 0.0


# ------------------------------------------------------------------ primitives
def _extract_json(text: str) -> Any:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def _visible(raw: str) -> str:
    """Drop the <think>…</think> preamble some reasoning models send inline, even while it is still arriving."""
    t = raw.lstrip()
    if "<think>".startswith(t[:7]):
        return t.split("</think>", 1)[1].lstrip() if "</think>" in t else ""
    return raw


def complete(messages: list[dict], *, json_mode: bool = False, schema: dict | None = None, temperature: float = 0.6,
             max_tokens: int = 1200) -> str:
    from openai import BadRequestError

    s = settings()
    if not s.get("model"):
        raise CoachOffline("No model selected")
    kwargs: dict[str, Any] = {"model": s["model"], "messages": messages, "temperature": temperature}
    if s["provider"] == "openai":
        kwargs["max_completion_tokens"] = max_tokens
        kwargs.pop("temperature")  # some current OpenAI models only accept the default
    else:
        kwargs["max_tokens"] = max_tokens
    if schema:
        kwargs["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}
    elif json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        r = _client(s).chat.completions.create(**kwargs)
    except BadRequestError as e:
        if not (schema or json_mode):
            raise CoachOffline(str(e)) from e
        # this server lacks that output mode: step down from schema to plain JSON mode to no constraint
        return complete(messages, json_mode=bool(schema), temperature=temperature, max_tokens=max_tokens)
    except Exception as e:
        invalidate_status()
        raise CoachOffline(str(e)) from e
    text = (r.choices[0].message.content or "") if r.choices else ""
    text = _visible(text).strip()
    if not text:
        raise CoachConfused("The model sent an empty reply.")
    return text


def _obj(**props: Any) -> dict:
    """A strict JSON-schema object in which every property is required."""
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _one_of(values) -> dict:
    return {"type": "string", "enum": list(values)}


def _list_of(item: dict) -> dict:
    return {"type": "array", "items": item}


STR, INT = {"type": "string"}, {"type": "integer"}


def ask_json(system: str, user: str, schema: dict, **kw) -> dict:
    """Ask for a JSON object. The schema constrains servers that support it; callers still validate."""
    msgs = [{"role": "system", "content": PERSONA + "\n\n" + system + "\nRespond with a single JSON object only."},
            {"role": "user", "content": user}]
    for attempt in ({"schema": schema}, {}):  # the retry is unconstrained; some local models handle it better
        try:
            data = _extract_json(complete(msgs, **attempt, **kw))
        except ValueError:  # bad JSON or an empty reply
            continue
        if isinstance(data, dict):
            return data
    raise CoachConfused("The model did not return usable JSON.")


def stream(messages: list[dict], max_tokens: int = 900) -> Iterator[str]:
    s = settings()
    if not s.get("model"):
        raise CoachOffline("No model selected")
    kwargs: dict[str, Any] = {"model": s["model"], "messages": messages, "stream": True}
    kwargs["max_completion_tokens" if s["provider"] == "openai" else "max_tokens"] = max_tokens
    raw, shown = "", 0
    try:
        for chunk in _client(s).chat.completions.create(**kwargs):
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                raw += chunk.choices[0].delta.content
                text = _visible(raw)
                if len(text) > shown:
                    yield text[shown:]
                    shown = len(text)
    except Exception as e:
        invalidate_status()
        raise CoachOffline(str(e)) from e
    if not shown:
        raise CoachConfused("The model sent an empty reply.")


# ------------------------------------------------------------------ features
GOALS = {
    "strength": "Get stronger",
    "fitness": "Lose fat & get fitter",
    "mobility": "Move better, ache less",
    "health": "Feel healthier overall",
}
EXPERIENCE = {"new": "Brand new", "returning": "Coming back after a break", "some": "I train a bit already"}


def intake(text: str) -> dict:
    """Turn a free-text self-description into a structured profile draft."""
    system = (
        "Extract a training profile from the user's description. Allowed values:\n"
        f"goal: one key from {GOALS}\n"
        "days: integer 2-5 (sessions per week)\n"
        "minutes: one of [20, 30, 45, 60]\n"
        f"equipment: list of keys from {X.EQUIPMENT}. List only what they say they have, nothing else. "
        "A gym member is just ['gym']. No equipment mentioned means [].\n"
        f"limitations: list of keys from {X.LIMITATIONS}\n"
        f"experience: one key from {EXPERIENCE}\n"
        "name: first name if given else \"\"\n"
        "summary: one warm sentence (max 25 words) reflecting back what you heard, addressed to them.\n"
        "Use sensible beginner defaults for anything not mentioned (3 days, 30 minutes, health, new)."
    )
    schema = _obj(name=STR, goal=_one_of(GOALS), days=INT, minutes=INT, equipment=_list_of(_one_of(X.EQUIPMENT)),
                  limitations=_list_of(_one_of(X.LIMITATIONS)), experience=_one_of(EXPERIENCE), summary=STR)
    return sanitize_profile(ask_json(system, text, schema, temperature=0.2, max_tokens=500))


def sanitize_profile(d: dict) -> dict:
    def pick(v, allowed, default):
        return v if isinstance(v, str) and v in allowed else default

    def subset(v, allowed):
        v = [v] if isinstance(v, str) else v if isinstance(v, list) else []
        return [x for x in allowed if x in v]

    minutes = d.get("minutes", 30)
    try:
        minutes = min([20, 30, 45, 60], key=lambda m: abs(m - int(minutes)))
    except (TypeError, ValueError):
        minutes = 30
    try:
        days = max(2, min(5, int(d.get("days", 3))))
    except (TypeError, ValueError):
        days = 3
    return {
        "name": str(d.get("name") or "").strip()[:40],
        "goal": pick(d.get("goal"), GOALS, "health"),
        "days": days,
        "minutes": minutes,
        "equipment": subset(d.get("equipment"), X.EQUIPMENT),
        "limitations": subset(d.get("limitations"), X.LIMITATIONS),
        "experience": pick(d.get("experience"), EXPERIENCE, "new"),
        "summary": str(d.get("summary") or "").strip()[:240],
    }


def design_program(profile: dict, blueprint: dict) -> dict:
    """Ask the coach to choose from shortlists and name/cue the program, one day per request.

    One day at a time because local servers often default to a 4k-token window, and a full week of shortlists
    overflows it without any error. Returns {"program_name", "intro", "days": [{"day", "name", "focus",
    "picks": {slot: id}, "cues": {id: str}}]} holding only picks that are on the shortlist. Raises CoachConfused
    when fewer than half are, so a plan is never presented as the coach's work when the rules chose most of it.
    """
    out: dict[str, Any] = {"program_name": "", "intro": "", "days": []}
    valid = total = 0
    used: list[str] = []
    for di, day in enumerate(blueprint["days"], 1):
        ids = {s["slot"]: [c["id"] for c in s["candidates"]] for s in day["slots"]}
        system = (
            "Design one day of a beginner program. For every slot pick exactly ONE exercise id from that slot's options. "
            "Prefer simple, well-known movements, never repeat one within the day, and avoid the ones already used on other days. "
            "Name the day with a short evocative name (1-2 words, e.g. 'Foundation', 'Engine') and a focus line (max 8 words). "
            "Give each pick one coaching cue a beginner can feel (max 14 words).\n"
            'Return: {"name": str, "focus": str, "<slot>": {"id": str, "cue": str}, ...}'
        )
        shape = {"name": STR, "focus": STR, **{slot: _obj(id=_one_of(opts), cue=STR) for slot, opts in ids.items()}}
        if di == 1:
            system += ' Also return "program_name": str (2-3 words for the whole program) and "intro": str (2 sentences to the user).'
            shape = {"program_name": STR, "intro": STR, **shape}
        user = json.dumps({"athlete": _profile_brief(profile), "day": di, "theme": day["theme"],
                           "already_used": used, "already_named": [d["name"] for d in out["days"]], "options": ids}, ensure_ascii=False)
        try:
            raw = ask_json(system, user, _obj(**shape), temperature=0.5, max_tokens=1500)
        except CoachConfused:
            raw = {}  # the rules fill this day; the count below decides whether the program still counts as the coach's
        picks, cues = {}, {}
        for slot, opts in ids.items():
            got = raw.get(slot)
            ex_id = got.get("id") if isinstance(got, dict) else got
            if ex_id in opts:
                picks[slot] = ex_id
                cues[ex_id] = _text(got.get("cue")) if isinstance(got, dict) else ""
        valid, total = valid + len(picks), total + len(ids)
        used += [i for slot, i in picks.items() if slot.startswith("strength")]
        out["days"].append({"day": di, "name": _text(raw.get("name")), "focus": _text(raw.get("focus")), "picks": picks, "cues": cues})
        if di == 1:
            out.update(program_name=_text(raw.get("program_name")), intro=_text(raw.get("intro")))
    if valid * 2 < total:
        raise CoachConfused(f"The model only made {valid} of {total} choices.")
    return out


def _text(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def session_brief(profile: dict, day: dict, targets: list[dict], last_debrief: str | None) -> Iterator[str]:
    lines = [f"- {X.get(t['id'])['name']}: {t['headline']} ({t['target'].get('reason', '')})" for t in targets]
    system = (
        "Write a pre-workout brief of 2-3 short sentences: what today is about, the one thing to focus on, "
        "and a nod to any progress (weight or reps going up). No lists, no greetings longer than 3 words."
    )
    user = (
        f"Athlete: {_profile_brief(profile)}\nToday: {day['name']}: {day.get('focus', '')}\n"
        f"Plan:\n" + "\n".join(lines) + (f"\nLast session note: {last_debrief}" if last_debrief else "")
    )
    return stream([{"role": "system", "content": PERSONA + "\n" + system}, {"role": "user", "content": user}], max_tokens=220)


def explain(ex: dict) -> dict:
    key = f"explain:{ex['id']}"
    cached = db.cache_get(key)
    if cached:
        return cached
    system = (
        "Explain this exercise to someone who has never done it. Ground everything in the given instructions. "
        'Return {"why": str (1 sentence: what it does for them), "steps": [3-5 short steps], '
        '"feel": str (where they should feel it), "mistakes": [2-3 common mistakes], '
        '"easier": str (how to make it easier), "harder": str (how to make it harder)}'
    )
    user = json.dumps({"name": ex["name"], "muscles": ex["muscles"], "equipment": X.equipment_label(ex),
                       "instructions": ex.get("instructions", [])}, ensure_ascii=False)
    schema = _obj(why=STR, steps=_list_of(STR), feel=STR, mistakes=_list_of(STR), easier=STR, harder=STR)
    data = ask_json(system, user, schema, temperature=0.3, max_tokens=700)
    if not (isinstance(data.get("steps"), list) and data["steps"] and isinstance(data.get("mistakes"), list)):
        raise CoachConfused("The explanation came back incomplete.")
    db.cache_set(key, data)  # cached for good, so only a complete answer gets this far
    return data


def suggest_swap(profile: dict, ex: dict, reason: str, options: list[dict]) -> dict:
    system = (
        "The athlete wants to swap an exercise. Choose the best replacement id from the options, "
        'and explain why in one sentence. Return {"id": str, "why": str}'
    )
    user = json.dumps({
        "athlete": _profile_brief(profile), "current": ex["name"], "reason": reason or "just want something different",
        "options": [{"id": o["id"], "name": o["name"], "gear": X.equipment_label(o)} for o in options],
    }, ensure_ascii=False)
    data = ask_json(system, user, _obj(id=_one_of(o["id"] for o in options), why=STR), temperature=0.3, max_tokens=200)
    if data.get("id") not in [o["id"] for o in options]:
        return {"id": options[0]["id"], "why": "Closest match from your library."}
    return {"id": data["id"], "why": str(data.get("why") or "")}


def debrief(profile: dict, day_name: str, summary: list[str], prs: list[str], feel_avg: float | None) -> Iterator[str]:
    system = (
        "Write a post-workout debrief in 3 short sentences: celebrate one specific thing, "
        "one insight from how it felt, one concrete tip for next session. Warm, specific, no emojis. "
        "You only have the log below; you did not watch. Never claim anything about form, balance, pain or joints. "
        "The app sets weights, reps and rest, so never suggest changing them. Start with the first sentence, no heading."
    )
    user = (f"Athlete: {_profile_brief(profile)}\nSession: {day_name}\nDone:\n" + "\n".join(summary)
            + f"\nPersonal records: {', '.join(prs) or 'none'}\nAverage effort (1 easy-3 tough): {feel_avg or 'n/a'}")
    return stream([{"role": "system", "content": PERSONA + "\n" + system}, {"role": "user", "content": user}], max_tokens=260)


def chat_messages(profile: dict, program: dict | None, recent: list[str], history: list[dict], question: str) -> list[dict]:
    ctx = [f"Athlete: {_profile_brief(profile)}"]
    if program:
        days = "; ".join(f"{d['name']}: " + ", ".join(X.get(i['id'])['name'] for i in d['items'] if X.get(i['id']))
                         for d in program["days"])
        ctx.append(f"Program '{program.get('name')}': {days}")
    if recent:
        ctx.append("Recent training:\n" + "\n".join(recent))
    msgs = [{"role": "system", "content": PERSONA + "\nKeep answers under 150 words unless asked for detail. "
             "Use the athlete context below.\n" + "\n".join(ctx)}]
    msgs += [{"role": h["role"], "content": h["content"]} for h in history[-12:]]
    msgs.append({"role": "user", "content": question})
    return msgs


def _profile_brief(p: dict) -> str:
    eq = ", ".join(X.EQUIPMENT[e] for e in p.get("equipment", []) if e in X.EQUIPMENT) or "bodyweight only"
    lim = ", ".join(X.LIMITATIONS[l] for l in p.get("limitations", []) if l in X.LIMITATIONS) or "none"
    return (f"{p.get('name') or 'Athlete'}; goal: {GOALS.get(p.get('goal'), p.get('goal'))}; "
            f"{p.get('days')}x/week, {p.get('minutes')} min; experience: {EXPERIENCE.get(p.get('experience'), '')}; "
            f"equipment: {eq}; limitations: {lim}")
