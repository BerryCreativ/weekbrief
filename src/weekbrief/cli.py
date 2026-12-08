"""Command line: python -m weekbrief --repo PATH"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import providers, store
from .agent import build_agent, run_once
from .tools import RunContext

# The runtime's freshness guard replaces a text answer with this sentence when the
# model answered at the entry step without calling a tool. It is the guard's own
# fixed wording (openminion 0.1.25), not model prose.
LIVE_DATA_REFUSAL = "Missing live-data evidence"


def make_approver(auto_yes: bool, log_path: Path | None, context: RunContext | None = None):
    def approve(*args) -> bool:
        # The runtime passes (tool name, details, reason). Show what will be written.
        name = args[0] if args else "?"
        details = args[1] if len(args) > 1 else {}
        reason = args[2] if len(args) > 2 else ""
        if log_path:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"tool": name, "details": details, "reason": reason}, default=str) + "\n")
        print(f"\nApproval needed: {name}", file=sys.stderr)
        if reason:
            print(f"  reason: {reason}", file=sys.stderr)
        body = (details or {}).get("markdown") if isinstance(details, dict) else None
        if body and context is not None and name == "save_update":
            try:
                text, notes = context.finish(body)
            except store.UpdateRejected as exc:
                print(f"  --- draft (will be refused) ---\n{body}\n  -------------", file=sys.stderr)
                print(f"  NOT SAVED: {exc}", file=sys.stderr)
            else:
                if text.strip() != body.strip():
                    print("  --- draft as written by the model ---\n" + body.rstrip()
                          + "\n  -------------", file=sys.stderr)
                print("  --- will be written ---\n" + text.rstrip() + "\n  -------------",
                      file=sys.stderr)
                for n in notes:
                    print(f"  note: {n}", file=sys.stderr)
        elif body:
            print("  --- draft ---\n" + body + "\n  -------------", file=sys.stderr)
        if auto_yes:
            print("  approved (--yes)", file=sys.stderr)
            return True
        answer = input("Write this file? [y/N] ").strip().lower()
        return answer in ("y", "yes")

    return approve


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="weekbrief", description="Draft a weekly update from git history.")
    p.add_argument("--repo", required=True, type=Path, help="local git repository to summarise")
    p.add_argument("--updates", type=Path, default=None, help="folder for saved updates (default: <repo>/UPDATES)")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--label", default=None, help="week label such as 2026-W50 (default: this week)")
    p.add_argument("--config", default=None, help="OpenMinion agents.json")
    p.add_argument("--session", default=None)
    p.add_argument("--yes", action="store_true", help="approve the save without asking (for scripted runs)")
    p.add_argument("--approval-log", type=Path, default=None, help="append each approval request as JSON")
    p.add_argument("--provider", choices=providers.PROVIDERS, default=None,
                   help="provider connection to use for this run (default: the config's own)")
    p.add_argument("--structure", choices=("git", "model"), default="git",
                   help="git: finish the draft from git history (grouped, every commit, correct "
                        "since-last-week line); model: save the draft as the model wrote it")
    p.add_argument("--max-attempts", type=int, default=3,
                   help="run the model again, up to this many attempts in total, when the "
                        "runtime refuses with its live-data (freshness) message because the "
                        "model answered without calling a tool (default: 3)")
    p.add_argument("--outline-only", action="store_true",
                   help="build the update from git history without calling a provider, show it, "
                        "and ask before saving")
    args = p.parse_args(argv)
    if args.max_attempts < 1:
        print("weekbrief: --max-attempts must be 1 or more", file=sys.stderr)
        return 2

    updates = args.updates or (args.repo / "UPDATES")
    label = args.label or store.week_label()
    ctx = RunContext(args.repo, updates, args.days, label, args.structure)

    if args.outline_only:
        return _outline_only(ctx, args.yes)

    config = args.config
    if args.provider:
        try:
            config = str(providers.config_for_provider(args.config, args.provider))
        except providers.ProviderNotConfigured as exc:
            print(f"weekbrief: {exc}", file=sys.stderr)
            return 2
    approve = make_approver(args.yes, args.approval_log, ctx)
    base_session = args.session or f"weekbrief-{Path(args.repo).resolve().name}"
    attempts = 0
    while True:
        attempts += 1
        # A fresh session per attempt, so a retry does not carry the refused turn along.
        session = base_session if attempts == 1 else f"{base_session}-attempt{attempts}"
        with build_agent(args.repo, updates, config, session, args.days, label,
                         structure=args.structure, context=ctx) as agent:
            result = run_once(agent, approve)
        if not is_live_data_refusal(result) or attempts >= args.max_attempts:
            break
        print(f"model answered without calling tools; retrying ({attempts + 1}/{args.max_attempts})",
              file=sys.stderr)
    print(result.text)
    print(f"[state={result.run_state} llm_calls={result.stats.get('llm_calls')} tool_calls={result.stats.get('tool_calls')}]", file=sys.stderr)
    if is_live_data_refusal(result):
        print(f"weekbrief: the runtime refused with its live-data message on all {attempts} "
              f"attempt(s); nothing was saved", file=sys.stderr)
        return 1
    return 0


def is_live_data_refusal(result) -> bool:
    """True when the runtime ended the turn with its freshness-guard refusal and no
    tool ran. Uses the guard's fixed sentence plus the run's tool-call count."""
    text = str(getattr(result, "text", "") or "")
    stats = getattr(result, "stats", None) or {}
    try:
        tool_calls = int(stats.get("tool_calls") or 0)
    except (TypeError, ValueError):
        tool_calls = 0
    return LIVE_DATA_REFUSAL in text and tool_calls == 0


def _outline_only(ctx: RunContext, auto_yes: bool) -> int:
    from . import outline

    text = outline.build_outline(ctx.commits(), ctx.previous(), ctx.label)
    print(text)
    if auto_yes:
        ok = True
    else:
        ok = input("Write this file? [y/N] ").strip().lower() in ("y", "yes")
    if not ok:
        print("Not saved.", file=sys.stderr)
        return 0
    path = store.write_update(ctx.updates_dir, ctx.label, text)
    print(f"Saved {path.name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
