"""Provider switch and the Cortensor Router path, tested against a local stand-in router."""

import json
import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from mock_cortensor_router import ScriptedRouter, start  # noqa: E402

from weekbrief import providers

BASE = {
    "default_agent": "openminion",
    "agents": {"openminion": {
        "provider": "ollama",
        "model_connections": {"ollama": {"default": True, "provider": "ollama", "models": ["qwen25-3b"]}},
    }},
    "providers": {"cortensor": {"model": "gpt-oss-20b",
                                "base_url": "http://127.0.0.1:8080/api/v2/completions"}},
}


def write_cfg(tmp_path: Path, data=BASE) -> Path:
    d = tmp_path / ".om"
    d.mkdir()
    p = d / "agents.json"
    p.write_text(json.dumps(data))
    return p


def test_switch_to_cortensor_marks_it_default_and_keeps_source(tmp_path):
    src = write_cfg(tmp_path)
    before = src.read_text()
    out = providers.config_for_provider(str(src), "cortensor")
    assert src.read_text() == before
    d = json.loads(out.read_text())
    conns = d["agents"]["openminion"]["model_connections"]
    assert conns["cortensor"]["default"] is True
    assert conns["ollama"]["default"] is False
    assert d["agents"]["openminion"]["provider"] == "cortensor"
    assert out.parent == src.parent
    assert stat.S_IMODE(out.stat().st_mode) == 0o600


def test_portal_without_connection_is_refused_with_setup_hint(tmp_path):
    src = write_cfg(tmp_path)
    with pytest.raises(providers.ProviderNotConfigured, match="cortensor-portal"):
        providers.config_for_provider(str(src), "cortensor-portal")


def test_portal_connection_is_selected_when_present(tmp_path):
    data = json.loads(json.dumps(BASE))
    data["agents"]["openminion"]["model_connections"]["cortensor-portal"] = {
        "provider": "openai", "models": ["oss-20b"],
        "provider_config_overrides": {"base_url": "https://api.cortensor.app/v1"}}
    src = write_cfg(tmp_path, data)
    out = providers.config_for_provider(str(src), "cortensor-portal")
    d = json.loads(out.read_text())
    assert d["agents"]["openminion"]["model_connections"]["cortensor-portal"]["default"] is True
    assert d["agents"]["openminion"]["provider"] == "openai"


def test_unknown_provider_rejected(tmp_path):
    with pytest.raises(ValueError):
        providers.config_for_provider(str(write_cfg(tmp_path)), "nope")


def test_end_to_end_through_openminion_cortensor_provider(repo, tmp_path, monkeypatch):
    monkeypatch.delenv("CORTENSOR_API_KEY", raising=False)
    router = ScriptedRouter()
    srv, url = start(router)
    try:
        data = json.loads(json.dumps(BASE))
        data["providers"]["cortensor"]["base_url"] = url
        data["providers"]["cortensor"]["result_wait_interval_seconds"] = 0
        src = write_cfg(tmp_path, data)
        derived = providers.config_for_provider(str(src), "cortensor")
        from weekbrief.cli import main
        out = tmp_path / "UPDATES"
        rc = main(["--repo", str(repo), "--updates", str(out), "--label", "2026-W50",
                   "--config", str(derived), "--yes"])
    finally:
        srv.shutdown()
    assert rc == 0
    assert router.requests, "the stand-in router received no request"
    assert all("session_id" in q and "prompt" in q for q in router.requests)
    assert all("authorization" not in h for h in router.headers)
    saved = (out / "2026-W50.md").read_text()
    assert saved.startswith("# Weekly update 2026-W50")
    assert "## Since last week" in saved
    assert "This is the first saved update" in saved
