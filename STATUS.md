# Project Status – weekbrief

**Maintainer:** Berry Creative LLC
**Current Version:** v0.1.0
**Status:** Active

## Current State

- Runs end to end with openminion 0.1.25 and a local model.
- 77 offline tests pass.
- `--provider` switch for Ollama, Cortensor Router and Cortensor Portal. The Cortensor Router path is tested against a local stand-in router only; no live Cortensor run (see docs/CORTENSOR.md).

## Next Steps

- Pull merged pull request titles through a read-only tool (needs network access and a token).
- Try a hosted model through Portal when access is available.

## Known Issues

- Small local models need several tries to cite commit ids correctly; the draft check catches this.
- A turn on a CPU-only machine takes minutes (see docs/WHAT_WE_LEARNED.md).
