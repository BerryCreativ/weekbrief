"""Provider switch: pick which OpenMinion provider connection a run uses.

weekbrief does not talk to any model service itself. It uses OpenMinion's provider
layer, which has a built-in `cortensor` provider (direct Cortensor Router) and a
`cortensor-portal` setup preset (hosted Portal, OpenAI-compatible). `--provider`
writes a derived copy of the OpenMinion config in which the chosen connection is the
default, and passes that copy to OpenMinion. The original config is not changed, and
weekbrief never reads or stores API keys: keys stay in the environment variable the
config names (for Cortensor, `CORTENSOR_API_KEY`).
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

PROVIDERS = ("ollama", "cortensor", "cortensor-portal")

# Connection ids that `openminion setup --provider <preset>` writes.
_CONNECTION_IDS = {
    "ollama": ("ollama",),
    "cortensor": ("cortensor", "cortensor-router"),
    "cortensor-portal": ("cortensor-portal",),
}
_RUNTIME_PROVIDER = {
    "ollama": "ollama",
    "cortensor": "cortensor",
    "cortensor-portal": "openai",
}


class ProviderNotConfigured(RuntimeError):
    """The chosen provider has no connection in the OpenMinion config."""


def find_config(config_path: str | None) -> Path | None:
    if config_path:
        return Path(config_path)
    home = os.environ.get("OPENMINION_HOME", "").strip()
    candidates = []
    if home:
        candidates.append(Path(home) / ".om" / "agents.json")
        candidates.append(Path(home) / "agents.json")
    candidates.append(Path.cwd() / ".om" / "agents.json")
    for c in candidates:
        if c.is_file():
            return c
    return None


def _agent_profile(data: dict) -> dict:
    agents = data.setdefault("agents", {})
    agent_id = data.get("default_agent") or next(iter(agents), "openminion")
    return agents.setdefault(agent_id, {})


def select_connection(data: dict, provider: str) -> str:
    """Mark the connection for `provider` as default. Returns its connection id."""
    profile = _agent_profile(data)
    connections = profile.setdefault("model_connections", {})
    wanted_ids = _CONNECTION_IDS[provider]
    runtime = _RUNTIME_PROVIDER[provider]
    chosen = None
    for cid in wanted_ids:
        if cid in connections:
            chosen = cid
            break
    if chosen is None:
        for cid, conn in connections.items():
            if str(conn.get("provider", "")).lower() == runtime and provider != "cortensor-portal":
                chosen = cid
                break
    if chosen is None and provider == "cortensor" and "cortensor" in data.get("providers", {}):
        # The provider block exists (OpenMinion ships defaults for it) but no connection
        # uses it yet. Add a connection that points at that block, without copying keys.
        model = str(data["providers"]["cortensor"].get("model") or "gpt-oss-20b")
        connections["cortensor"] = {
            "display_name": "Cortensor Router (direct)",
            "models": [model],
            "provider": "cortensor",
            "provider_config_overrides": {},
        }
        chosen = "cortensor"
    if chosen is None:
        raise ProviderNotConfigured(
            f"no {provider} connection in the OpenMinion config. Add one with "
            f"`openminion setup --provider {provider if provider != 'cortensor' else 'cortensor-router'}`."
        )
    for cid, conn in connections.items():
        conn["default"] = cid == chosen
    profile["provider"] = str(connections[chosen].get("provider") or runtime)
    overrides = dict(connections[chosen].get("provider_config_overrides", {}))
    models = connections[chosen].get("models") or []
    if models:
        overrides["model"] = models[0]
    profile["provider_config_overrides"] = overrides
    return chosen


def config_for_provider(config_path: str | None, provider: str) -> Path:
    if provider not in PROVIDERS:
        raise ValueError(f"provider must be one of {', '.join(PROVIDERS)}")
    src = find_config(config_path)
    if src is None or not src.is_file():
        raise ProviderNotConfigured(
            "no OpenMinion config found; pass --config or run `openminion setup` first"
        )
    data = json.loads(src.read_text(encoding="utf-8"))
    derived = copy.deepcopy(data)
    select_connection(derived, provider)
    # Beside the source, so OpenMinion resolves the same home folder for both.
    out = src.parent / f".weekbrief-{provider}-agents.json"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(derived, fh, indent=2)
    return out
