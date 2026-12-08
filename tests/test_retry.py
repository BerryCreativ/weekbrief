"""Retries when the runtime refuses with its live-data (freshness) message because the
model answered at the entry step without calling a tool. Uses the local stand-in router."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mock_cortensor_router import ScriptedRouter, start  # noqa: E402

from weekbrief import providers  # noqa: E402
from weekbrief.cli import is_live_data_refusal, main  # noqa: E402

BASE = {
    "default_agent": "openminion",
    "agents": {"openminion": {
        "provider": "ollama",
        "model_connections": {"ollama": {"default": True, "provider": "ollama", "models": ["qwen25-3b"]}},
    }},
    "providers": {"cortensor": {"model": "gpt-oss-20b",
                                "base_url": "http://127.0.0.1:8080/api/v2/completions",
                                "result_wait_interval_seconds": 0}},
}
RETRY_NOTE = "model answered without calling tools; retrying"


def _config(tmp_path: Path, url: str) -> str:
    d = tmp_path / ".om"
    d.mkdir(exist_ok=True)
    data = json.loads(json.dumps(BASE))
    data["providers"]["cortensor"]["base_url"] = url
    src = d / "agents.json"
    src.write_text(json.dumps(data))
    return str(providers.config_for_provider(str(src), "cortensor"))


def _run(repo: Path, tmp_path: Path, router: ScriptedRouter, *extra: str):
    srv, url = start(router)
    try:
        out = tmp_path / "UPDATES"
        rc = main(["--repo", str(repo), "--updates", str(out), "--label", "2026-W50",
                   "--config", _config(tmp_path, url), "--yes", *extra])
    finally:
        srv.shutdown()
    return rc, out


def _flaky(refusals: int) -> ScriptedRouter:
    r = ScriptedRouter()
    r.entry_refusals = refusals
    r.freshness_sensitive = True
    return r


def test_refusal_then_success_retries_once_and_saves(repo, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    router = _flaky(1)
    rc, out = _run(repo, tmp_path, router)
    err = capsys.readouterr().err
    assert rc == 0
    assert err.count(RETRY_NOTE) == 1
    assert f"{RETRY_NOTE} (2/3)" in err
    saved = (out / "2026-W50.md").read_text()
    assert saved.startswith("# Weekly update 2026-W50")


def test_refusal_on_every_attempt_stops_after_three_and_saves_nothing(repo, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    router = _flaky(99)
    rc, out = _run(repo, tmp_path, router)
    cap = capsys.readouterr()
    assert rc == 1
    assert f"{RETRY_NOTE} (2/3)" in cap.err
    assert f"{RETRY_NOTE} (3/3)" in cap.err
    assert cap.err.count(RETRY_NOTE) == 2
    assert "all 3 attempt(s)" in cap.err
    assert "Missing live-data evidence" in cap.out
    assert not (out / "2026-W50.md").exists()


def test_max_attempts_one_disables_retry(repo, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    router = _flaky(99)
    rc, out = _run(repo, tmp_path, router, "--max-attempts", "1")
    err = capsys.readouterr().err
    assert rc == 1
    assert RETRY_NOTE not in err
    assert not (out / "2026-W50.md").exists()


def test_max_attempts_below_one_is_rejected(repo, tmp_path, capsys):
    rc = main(["--repo", str(repo), "--max-attempts", "0", "--outline-only"])
    assert rc == 2


def test_success_first_time_does_not_retry(repo, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    router = ScriptedRouter()
    rc, out = _run(repo, tmp_path, router)
    err = capsys.readouterr().err
    assert rc == 0
    assert RETRY_NOTE not in err
    assert (out / "2026-W50.md").exists()


class _R:
    def __init__(self, text, tool_calls):
        self.text = text
        self.stats = {"tool_calls": tool_calls}


def test_refusal_detection_needs_guard_sentence_and_no_tool_calls():
    guard = ("openminion: I couldn't provide a grounded current general answer because Missing "
             "live-data evidence for a freshness-sensitive answer.. Please retry with live data.")
    assert is_live_data_refusal(_R(guard, 0))
    assert not is_live_data_refusal(_R(guard, 2))
    assert not is_live_data_refusal(_R("openminion: Saved 2026-W50.md", 0))
