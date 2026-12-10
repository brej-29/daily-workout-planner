"""A tiny fake Ollama / OpenAI-compatible server for tests and offline demos.

    python tests/fake_llm.py 11434

It answers every Kinetic coach request with plausible, well-formed output so
the AI code paths can be exercised end-to-end without a real model.
"""
from __future__ import annotations

import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "fake-coach:1b"


def reply(messages: list[dict]) -> str:
    system = messages[0]["content"] if messages else ""
    user = messages[-1]["content"] if messages else ""
    if "Extract a training profile" in system:
        low = user.lower()
        eq = [k for k, w in [("dumbbell", "dumbbell"), ("kettlebell", "kettlebell"), ("bands", "band"), ("gym", "gym")] if w in low]
        lim = [k for k, w in [("knees", "knee"), ("lower_back", "back"), ("shoulders", "shoulder"), ("low_impact", "jump")] if w in low]
        days = int(m.group(1)) if (m := re.search(r"(\d)\s*(?:times|x|days)", low)) else 3
        mins = int(m.group(1)) if (m := re.search(r"(\d{2})\s*min", low)) else 30
        name = m.group(1) if (m := re.search(r"i'?m ([A-Z][a-z]+)", user)) else ""
        goal = "strength" if "strong" in low else "fitness" if ("lose" in low or "fat" in low) else "mobility" if "stiff" in low else "health"
        return json.dumps({"name": name, "goal": goal, "days": days, "minutes": mins, "equipment": eq, "limitations": lim,
                           "experience": "new", "summary": f"You want to {goal} with {days} short sessions a week, and we'll respect your body while we do it."})
    if "Design a beginner program" in system:
        data = json.loads(user)
        names = [("Foundation", "Big basics, done well"), ("Engine", "Build the motor"), ("Balance", "Strong and supple"),
                 ("Ignite", "Short and sharp"), ("Anchor", "Steady strength")]
        days = []
        for d in data["days"]:
            picks = {slot: opts[min(1, len(opts) - 1)]["id"] for slot, opts in d["slots"].items() if opts}
            cues = {v: "Move slowly, breathe out as you push." for v in picks.values()}
            n, f = names[(d["day"] - 1) % 5]
            days.append({"day": d["day"], "name": n, "focus": f, "picks": picks, "cues": cues})
        return json.dumps({"program_name": "First Ascent", "intro": "We start simple and repeat what works. Log honestly and the numbers will climb on their own.", "days": days})
    if "Explain this exercise" in system:
        d = json.loads(user)
        return json.dumps({"why": f"{d['name']} builds strength you will feel in everyday life.",
                           "steps": ["Set up tall and braced.", "Move slowly through the full range.", "Pause briefly, then return with control."],
                           "feel": ", ".join(d["muscles"][:3]), "mistakes": ["Rushing the reps", "Holding your breath"],
                           "easier": "Shorten the range of motion.", "harder": "Slow the lowering phase to three seconds."})
    if "swap an exercise" in system:
        d = json.loads(user)
        return json.dumps({"id": d["options"][-1]["id"], "why": "Same muscles, gentler on what's bothering you."})
    if "pre-workout brief" in system:
        return "Today is about owning the basics. Breathe out on every effort and leave one rep in the tank on each set."
    if "post-workout debrief" in system:
        return "Great consistency today. Your effort was right where it should be. Next time, slow the lowering phase on your first lift."
    return "Good question. Keep the effort around a 7 out of 10, prioritise sleep, and progress one small step at a time."


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/tags"):
            return self._json({"models": [{"name": MODEL}]})
        if self.path.startswith("/v1/models"):
            return self._json({"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "fake"}]})
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        text = reply(req.get("messages", []))
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for w in re.findall(r"\S+\s*", text):
                chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": MODEL,
                         "choices": [{"index": 0, "delta": {"content": w}, "finish_reason": None}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.flush()
                time.sleep(0.02)
            self.wfile.write(b"data: [DONE]\n\n")
            return
        self._json({"id": "x", "object": "chat.completion", "created": 0, "model": MODEL,
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 11434
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
