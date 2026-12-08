# Cortensor integration

## Status: switch built and tested offline; no live Cortensor run

weekbrief uses OpenMinion's provider layer. OpenMinion 0.1.25 includes a `cortensor`
provider for a direct Cortensor Router connection (completions API,
`POST .../api/v2/completions`, body fields include `prompt` and `session_id`) and a
`cortensor-portal` setup preset for the hosted Portal (OpenAI-compatible,
`https://api.cortensor.app/v1`). weekbrief adds a `--provider` switch on top:

```
python -m weekbrief --repo <path> --provider ollama
python -m weekbrief --repo <path> --provider cortensor          # direct Cortensor Router
python -m weekbrief --repo <path> --provider cortensor-portal   # hosted Portal
```

`--provider` writes a derived copy of the OpenMinion config next to the original
(`.weekbrief-<provider>-agents.json`, mode 0600, git-ignored) in which the chosen
connection is the default. The original config is not changed. weekbrief never reads
or stores API keys; the key stays in the environment variable the config names
(`CORTENSOR_API_KEY` for Cortensor).

What was tested, and what was not. The direct Router path (`--provider cortensor`) was
run end to end, but only against a local stand-in. The Portal path (`--provider
cortensor-portal`) was tested for selection only: the tests check that weekbrief picks a
configured Portal connection as the default in the derived config, and that it refuses with
a setup hint when none is configured. No request was ever sent to Portal, so that path has
never been run.

`tests/test_provider_switch.py` runs the real OpenMinion runtime and
its real `cortensor` provider against a local stand-in router
(`tests/mock_cortensor_router.py`). The stand-in checks the request shape OpenMinion
sends and replies in OpenMinion's text tool-call format. The three weekbrief tools
ran in order, the approval gate ran, and the saved update was grouped by kind with
the correct "Since last week" line. The stand-in is a script, not Cortensor, so this
says nothing about Cortensor's output quality or speed. In that test the runtime's
closing check did not accept the scripted reply and repeated the turn several times
(5 approval prompts, 37 provider calls) before stopping; the saved file was the same
each time.

## Why there is no live Cortensor run

Both Cortensor paths need something we do not have and cannot get at $0 without a sign-up:

| Path | What it needs | Source |
|---|---|---|
| Hosted Portal | A Portal account (sign-in) and a Portal API key. The hackathon says Portal is optional and access is limited. | Cortensor Portal docs; Hackathon #5 docs ("Portal is optional for qualification while access and capacity are limited") |
| Direct Router | A running Cortensor Router node (`cortensord`, IPFS, node keys) and a session created in the Cortensor Dashboard. The installation docs say a node's address must be whitelisted by Cortensor. | Router Node Setup; Installation & Setup |
