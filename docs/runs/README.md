# Recorded runs

All runs: openminion 0.1.25, local Ollama model (Qwen2.5 3B Instruct, 4-bit), CPU only (shared 8-core machine, no GPU), `weekbrief` 0.1.0 against `examples/make_sample_repo.sh` output (nine commits).

| File | What happened |
|---|---|
| `failed1_no_tool_calls_*` | Prompt only said "Write this week's update and save it." 3 model calls, 0 tool calls, reply was the single word "start". |
| `failed2_freshness_guard_*` | Prompt named the three tools in order but still said "this week's update". 4 model calls, 0 tool calls. The runtime answered that it could not give a grounded answer because live-data and exact-date evidence were missing: "this week" made it treat the request as a freshness-sensitive question. |
| `failed3_provider_timeout_*` | Tools were called, then the turn ended with `ProviderError: TIMEOUT` after 752 s. The Ollama connection written by `openminion setup` has `timeout_seconds: 60`, too short for CPU inference of a long prompt. |
| `run4_*` | Timeout raised to 900 s and the prompt reworded. Completed in 537 s: 8 model calls, 3 tool calls (`recent_commits`, `previous_update`, `save_update`). The approval callback received the draft; the run used `--yes`. `run4_saved_update.md` is the file that was written. |
| `run5_*` | Dec 8, after the review fixes (grouped `recent_commits` output with a draft to start from, finishing step before approval). Same 3B model, CPU, `--yes`, `--label 2026-W50`. Completed in 669 s: 10 model calls, 3 tool calls. The 3B model's own draft was grouped by kind (`##` title, `###` section headings) and its "Since last week" line was correct. The finishing step did not recognise those heading levels and copied them in as text, so the saved file (`run5_saved_update_as_written.md`) had six empty `###` headings above the correct grouped sections. That heading bug is fixed; `run5_finished_after_fix_offline.md` is the finishing step as it is now, applied offline to the same draft. No model run has been made since the heading fix. |
| `smoke_one_tool_turn_telemetry.txt` | Setup check before the weekbrief runs: one tool (`add`, 17 + 25 = 42). 7 model calls, 14,237 input tokens in total, 11:53 to 11:56 CT. Copied from the run's OpenMinion telemetry. |

The `*_time.txt` files and `failed2_freshness_guard_stderr.txt` hold the seconds and call counts quoted above.
