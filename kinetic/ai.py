"""The AI coach.

Kinetic talks to any OpenAI-compatible chat endpoint:

* **Ollama** (default, fully local): http://localhost:11434/v1
* **LM Studio** or any other local server: http://localhost:1234/v1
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
    "ollama": {"label": "Ollama · on this computer", "base_url": "http://localhost:11434/v1", "needs_key": False},
    "lmstudio": {"label": "LM Studio · on this computer", "base_url": "http://localhost:1234/v1", "needs_key": False},
    "openai": {"label": "OpenAI · cloud", "base_url": "https://api.openai.com/v1", "needs_key": True},
    "custom": {"label": "Other OpenAI-compatible server", "base_url": "http://localhost:8000/v1", "needs_key": False},
}

PERSONA = (
    "You are Kinetic Coach: a warm, precise strength-and-conditioning coach for complete beginners. "
    "Use plain words, short sentences, no jargon without a one-line explanation. Be encouraging without hype. "
    "You never diagnose. If someone mentions pain, injury, pregnancy, heart or other medical issues, "
    "suggest they check with a doctor or physiotherapist and keep advice conservative."
)


class CoachOffline(RuntimeError):
    pass


def settings() -> dict:
    s = db.get_ai_settings()
    s.setdefault("provider", "ollama")
    s.setdefault("base_url", PROVIDERS[s["provider"]]["base_url"])
    s.setdefault("api_key", "")
    s.setdefault("model", "")
    return s


def _client(s: dict | None = None, timeout: float = 120):
    from openai import OpenAI

    s = s or settings()
    return OpenAI(base_url=s["base_url"], api_key=s.get("api_key") or "local", timeout=timeout, max_retries=0)


def list_models(s: dict | None = None) -> list[str]:
    """Models offered by the endpoint. Raises CoachOffline if unreachable."""
    s = s or settings()
    try:
        if s["provider"] == "ollama":
            root = s["base_url"].rstrip("/").removesuffix("/v1")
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
            ok = (not models) or any(s["model"] == m or s["model"].split(":")[0] == m.split(":")[0] for m in models)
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


def complete(messages: list[dict], *, json_mode: bool = False, temperature: float = 0.6, max_tokens: int = 1200) -> str:
    s = settings()
    if not s.get("model"):
        raise CoachOffline("No model selected")
    kwargs: dict[str, Any] = {"model": s["model"], "messages": messages, "temperature": temperature}
    if s["provider"] == "openai":
        kwargs["max_completion_tokens"] = max_tokens
        kwargs.pop("temperature")  # some current OpenAI models only accept the default
    else:
        kwargs["max_tokens"] = max_tokens
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        r = _client(s).chat.completions.create(**kwargs)
    except Exception as e:
        invalidate_status()
        raise CoachOffline(str(e)) from e
    return (r.choices[0].message.content or "").strip()


def ask_json(system: str, user: str, **kw) -> Any:
    msgs = [{"role": "system", "content": PERSONA + "\n\n" + system + "\nRespond with a single JSON object only."},
            {"role": "user", "content": user}]
    try:
        return _extract_json(complete(msgs, json_mode=True, **kw))
    except (json.JSONDecodeError, ValueError):
        # one retry without JSON mode; some local models handle it better
        return _extract_json(complete(msgs, json_mode=False, **kw))


def stream(messages: list[dict]) -> Iterator[str]:
    s = settings()
    if not s.get("model"):
        raise CoachOffline("No model selected")
    kwargs: dict[str, Any] = {"model": s["model"], "messages": messages, "stream": True}
    try:
        resp = _client(s).chat.completions.create(**kwargs)
        for chunk in resp:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    except Exception as e:
        invalidate_status()
        raise CoachOffline(str(e)) from e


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
        f"goal: one of {list(GOALS)}\n"
        "days: integer 2-5 (sessions per week)\n"
        "minutes: one of [20, 30, 45, 60]\n"
        f"equipment: subset of {list(X.EQUIPMENT)} (bodyweight is always available; do not list it)\n"
        f"limitations: subset of {list(X.LIMITATIONS)}\n"
        f"experience: one of {list(EXPERIENCE)}\n"
        "name: first name if given else \"\"\n"
        "summary: one warm sentence (max 25 words) reflecting back what you heard, addressed to them.\n"
        "Use sensible beginner defaults for anything not mentioned (3 days, 30 minutes, health, new)."
    )
    data = ask_json(system, text, temperature=0.2, max_tokens=500)
    return sanitize_profile(data)


def sanitize_profile(d: dict) -> dict:
    def pick(v, allowed, default):
        return v if v in allowed else default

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
        "equipment": [e for e in (d.get("equipment") or []) if e in X.EQUIPMENT],
        "limitations": [l for l in (d.get("limitations") or []) if l in X.LIMITATIONS],
        "experience": pick(d.get("experience"), EXPERIENCE, "new"),
        "summary": str(d.get("summary") or "").strip()[:240],
    }


def design_program(profile: dict, blueprint: dict) -> dict:
    """Ask the coach to choose from shortlists and name/cue the program."""
    compact = []
    for di, day in enumerate(blueprint["days"]):
        slots = {}
        for slot in day["slots"]:
            slots[slot["slot"]] = [
                {"id": c["id"], "name": c["name"], "gear": X.equipment_label(c)} for c in slot["candidates"]
            ]
        compact.append({"day": di + 1, "theme": day["theme"], "slots": slots})
    system = (
        "Design a beginner program. For every slot pick exactly ONE exercise id from that slot's options. "
        "Prefer simple, well-known movements, variety across days, and nothing that repeats within a day. "
        "Name each day with a short evocative name (1-2 words, e.g. 'Foundation', 'Engine') and a focus line (max 8 words). "
        "Give each picked exercise one coaching cue a beginner can feel (max 14 words).\n"
        'Return: {"program_name": str (2-3 words), "intro": str (2 sentences to the user), '
        '"days": [{"day": int, "name": str, "focus": str, "picks": {slot: id}, "cues": {id: str}}]}'
    )
    user = json.dumps({"profile": _profile_brief(profile), "days": compact}, ensure_ascii=False)
    return ask_json(system, user, temperature=0.5, max_tokens=2500)


def session_brief(profile: dict, day: dict, targets: list[dict], last_debrief: str | None) -> str:
    lines = [f"- {X.get(t['id'])['name']}: {t['headline']} ({t['target'].get('reason', '')})" for t in targets]
    system = (
        "Write a pre-workout brief of 2-3 short sentences: what today is about, the one thing to focus on, "
        "and a nod to any progress (weight or reps going up). No lists, no greetings longer than 3 words."
    )
    user = (
        f"Athlete: {_profile_brief(profile)}\nToday: {day['name']} — {day.get('focus', '')}\n"
        f"Plan:\n" + "\n".join(lines) + (f"\nLast session note: {last_debrief}" if last_debrief else "")
    )
    return complete([{"role": "system", "content": PERSONA + "\n" + system}, {"role": "user", "content": user}],
                    temperature=0.7, max_tokens=220)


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
    data = ask_json(system, user, temperature=0.3, max_tokens=700)
    db.cache_set(key, data)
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
    data = ask_json(system, user, temperature=0.3, max_tokens=200)
    valid = {o["id"] for o in options}
    if data.get("id") not in valid:
        data = {"id": options[0]["id"], "why": "Closest match from your library."}
    return data


def debrief(profile: dict, day_name: str, summary: list[str], prs: list[str], feel_avg: float | None) -> str:
    system = (
        "Write a post-workout debrief in 3 short sentences: celebrate one specific thing, "
        "one insight from how it felt, one concrete tip for next session. Warm, specific, no emojis."
    )
    user = (f"Athlete: {_profile_brief(profile)}\nSession: {day_name}\nDone:\n" + "\n".join(summary)
            + f"\nPersonal records: {', '.join(prs) or 'none'}\nAverage effort (1 easy-3 tough): {feel_avg or 'n/a'}")
    return complete([{"role": "system", "content": PERSONA + "\n" + system}, {"role": "user", "content": user}],
                    temperature=0.7, max_tokens=260)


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
