"""A stand-in for a Cortensor Router node, for offline tests.

It speaks the router completions API that OpenMinion's `cortensor` provider calls
(POST .../completions with a JSON body holding `prompt` and `session_id`) and answers
in the tool-calling contract OpenMinion puts in the prompt:

    {"tool_calls":[{"name":"<tool_name>","arguments":{}}]}

It is scripted: call recent_commits, then previous_update, then save_update with the
"Draft to start from" it finds in the recent_commits result, then finish. It is not
Cortensor and says nothing about Cortensor's output quality.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DRAFT_MARK = "Draft to start from ("
_MARK_END = "you may reword the bullets):"


def _tool_call(name: str, args: dict) -> str:
    return json.dumps({"tool_calls": [{"name": name, "arguments": args}]})


class ScriptedRouter:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.headers: list[dict] = []
        self.judge_style = "tool_call"

    def reply(self, prompt: str) -> str:
        low = prompt.lower()
        if "freshness-routing classifier" in low:
            return _tool_call("submit_output", {
                "intent": "draft weekly update", "domain": "general", "time_sensitive": False,
                "needs_live_data": False, "needs_sources": False, "needs_exact_date": False,
                "answer_mode": "local_only", "reason": "uses local git history", "confidence": 0.9})
        if "purpose: reflect" in low:
            return _tool_call("submit_output", {"items": []})
        if "turn-closure gate" in low:
            saved = "Saved " in prompt
            if self.judge_style == "json":
                return json.dumps({
                    "satisfied": saved, "reason": "update saved" if saved else "not saved yet",
                    "next_action": "close" if saved else "continue",
                    "final_answer": "Saved the weekly update." if saved else None,
                    "memory_use_refs": [], "mutation_claimed": saved})
            return _tool_call("submit_output", {
                "satisfied": saved, "reason": "update saved" if saved else "not saved yet",
                "next_action": "close" if saved else "continue",
                "final_answer": "Saved the weekly update." if saved else None,
                "memory_use_refs": [], "mutation_claimed": saved})
        if "typed finalization status" in low:
            return _tool_call("submit_output", {"status": "final_answer",
                                                "reasoning": "the update was saved"})
        done = set(re.findall(r"Successful tool calls already completed in this turn: ([^\n.]*)", prompt))
        done_text = " ".join(done)
        if "recent_commits" not in done_text:
            return _tool_call("recent_commits", {})
        if "previous_update" not in done_text:
            return _tool_call("previous_update", {})
        if "save_update" not in done_text:
            return _tool_call("save_update", {"markdown": self.extract_draft(prompt)})
        return "Saved the weekly update."

    @staticmethod
    def extract_draft(prompt: str) -> str:
        text = prompt.replace('\\"', '"').replace("\\n", "\n")
        if DRAFT_MARK not in text or _MARK_END not in text:
            return "# Weekly update\n\n(no draft found)\n"
        draft = text.split(DRAFT_MARK, 1)[1].split(_MARK_END, 1)[1]
        m = re.search(r"\n\s*(assistant|user)\s*:", draft)
        if m:
            draft = draft[: m.start()]
        return draft.strip().strip('"').strip() + "\n"

def start(router: ScriptedRouter) -> tuple[ThreadingHTTPServer, str]:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
            router.requests.append(body)
            router.headers.append({k.lower(): v for k, v in self.headers.items()})
            text = router.reply(str(body.get("prompt", "")))
            out = json.dumps({"choices": [{"text": text}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/api/v2/completions"
