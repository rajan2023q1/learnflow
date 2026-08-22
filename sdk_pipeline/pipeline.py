#!/usr/bin/env python3
"""Drive UC-2 through the AI-SDLC phases with the Antigravity SDK.

Session 4 demo. One SDK agent per SDLC phase, each scoped to the narrowest tool
set that can do its job, with a human gate between phases.

    export GEMINI_API_KEY=...
    python pipeline.py --list                 # show the phases
    python pipeline.py                        # run all, gated
    python pipeline.py --from testing         # resume mid-pipeline
    python pipeline.py --only review          # one phase (this is the CI job)
    python pipeline.py --yes                  # no gates (CI)

Verified against google-antigravity==0.1.10 on 8 Aug 2026.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

try:
    from google.antigravity import Agent, CapabilitiesConfig, LocalAgentConfig
    from google.antigravity.hooks import policy
except ImportError:
    sys.exit(
        "google-antigravity is not installed.\n"
        "  pip install google-antigravity==0.1.10"
    )

from phases import BASE_INSTRUCTIONS, COVERAGE, PHASES

DEFAULT_REPO = os.environ.get("LEARNFLOW_REPO", "/home/rajan/demos/learnflow")

# ANSI, kept minimal so it reads well on a projector.
BOLD, DIM, GREEN, RED, YELLOW, CYAN, RESET = (
    "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[36m", "\033[0m",
)


def rule(char: str = "─") -> str:
    return char * 72


def banner(phase, idx: int, total: int) -> None:
    print(f"\n{CYAN}{rule('━')}{RESET}")
    print(f"{BOLD}  SDLC phase {phase.sdlc}  ·  {phase.title}{RESET}")
    print(f"{DIM}  pipeline step {idx}/{total}   key: {phase.key}{RESET}")
    tools = ", ".join(t.value if hasattr(t, "value") else str(t) for t in phase.tools)
    print(f"{DIM}  tools granted: {tools}{RESET}")
    print(f"{CYAN}{rule('━')}{RESET}\n")


def gate(phase) -> bool:
    """The human checkpoint. This is the point of the whole design."""
    try:
        answer = input(
            f"\n{YELLOW}▶ Run phase '{phase.key}' ({phase.title})? "
            f"[Y]es / [s]kip / [q]uit: {RESET}"
        ).strip().lower()
    except EOFError:
        return True
    if answer in ("q", "quit"):
        print("Stopped by trainer.")
        raise SystemExit(0)
    return answer not in ("s", "skip")


def check_artifacts(repo: Path, phase) -> None:
    for rel in phase.artifacts:
        path = repo / rel
        if path.exists() and path.stat().st_size > 0:
            print(f"  {GREEN}✓{RESET} artifact {rel} ({path.stat().st_size:,} bytes)")
        else:
            print(f"  {RED}✗{RESET} artifact MISSING or empty: {rel}")


def run_verify(repo: Path, phase) -> None:
    if not phase.verify:
        return
    print(f"\n{DIM}  verify: {phase.verify}{RESET}")
    result = subprocess.run(
        phase.verify, shell=True, cwd=repo, capture_output=True, text=True
    )
    tail = (result.stdout + result.stderr).strip().splitlines()[-6:]
    for line in tail:
        print(f"    {DIM}{line}{RESET}")
    mark = f"{GREEN}✓ verify passed{RESET}" if result.returncode == 0 else (
        f"{RED}✗ verify FAILED (exit {result.returncode}){RESET}"
    )
    print(f"  {mark}")


def build_config(phase, repo: Path, agents_md: str, model: str | None):
    """One agent per phase, scoped to the least privilege that does the job."""
    instructions = "\n\n".join(
        part
        for part in (BASE_INSTRUCTIONS, phase.instructions, agents_md)
        if part and part.strip()
    )
    kwargs = dict(
        system_instructions=instructions,
        workspaces=[str(repo)],
        capabilities=CapabilitiesConfig(enabled_tools=list(phase.tools)),
        # Containment: the agent cannot touch anything outside the repo.
        #
        # workspace_only() is FAIL-CLOSED — it adds path restrictions but denies
        # every tool that no rule explicitly allows, so on its own it blocks even
        # create_file inside the workspace ("No policy rule matched tool
        # 'create_file'; denied (fail-closed)"). The catch-all allow() must come
        # AFTER it: the workspace path denials still win, the rest is permitted.
        # Verified 8 Aug 2026 — writing to /tmp is refused, writing in-repo works.
        policies=policy.workspace_only([str(repo)]) + [policy.allow("*")],
    )
    if phase.schema is not None:
        kwargs["response_schema"] = phase.schema
    if model:
        kwargs["model"] = model
    return LocalAgentConfig(**kwargs)


async def run_phase(phase, repo: Path, agents_md: str, model: str | None) -> bool:
    config = build_config(phase, repo, agents_md, model)
    started = time.monotonic()
    async with Agent(config) as agent:
        response = await agent.chat(phase.prompt)
        text = await response.text()

    print(text.strip() or "(no text returned)")

    # Show what it actually did — the tool calls are the interesting part.
    # NB: ChatResponse.tool_calls is an ASYNC GENERATOR in 0.1.10, not a list.
    calls = []
    stream = getattr(response, "tool_calls", None)
    if stream is not None:
        try:
            if hasattr(stream, "__aiter__"):
                async for call in stream:
                    calls.append(call)
            else:
                calls = list(stream)
        except Exception:
            calls = []
    if calls:
        names: dict[str, int] = {}
        for call in calls:
            name = getattr(call, "name", None) or str(call)
            names[name] = names.get(name, 0) + 1
        summary = "  ".join(f"{k}×{v}" for k, v in sorted(names.items()))
        print(f"\n{DIM}  tool calls: {summary}{RESET}")

    # structured_output is a coroutine METHOD in 0.1.10 — only meaningful when a
    # response_schema was set, so don't touch it otherwise.
    structured = None
    if phase.schema is not None:
        try:
            raw = response.structured_output
            structured = await raw() if callable(raw) else raw
        except Exception as exc:
            print(f"{DIM}  (structured output unavailable: {exc}){RESET}")
    if structured is not None:
        print(f"\n{BOLD}  structured output:{RESET}")
        findings = getattr(structured, "findings", None)
        if findings is not None:
            print(f"    verdict: {getattr(structured, 'verdict', '?')}")
            for f in findings:
                print(f"    [{f.severity}] {f.file}:{f.line} — {f.summary}")
        else:
            print(f"    {structured}")

    print(f"\n{DIM}  elapsed: {time.monotonic() - started:.1f}s{RESET}")
    check_artifacts(repo, phase)
    run_verify(repo, phase)
    return True


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO, help="LearnFlow repo path")
    parser.add_argument("--from", dest="start", help="resume from this phase key")
    parser.add_argument("--only", help="run just this phase key")
    parser.add_argument("--yes", action="store_true", help="no gates (CI mode)")
    parser.add_argument("--list", action="store_true", help="list phases and exit")
    parser.add_argument("--model", default=None, help="override the model")
    args = parser.parse_args()

    if args.list:
        print(f"\n{BOLD}UC-2 through the nine AI-SDLC phases{RESET}\n")
        for p in PHASES:
            tools = len(p.tools)
            print(f"  {p.sdlc}  {p.key:<14} {p.title:<34} {DIM}{tools} tools{RESET}")
        print(f"\n{BOLD}Coverage{RESET}\n{COVERAGE}")
        return 0

    if not os.environ.get("GEMINI_API_KEY"):
        print(f"{RED}GEMINI_API_KEY is not set.{RESET}")
        print("  export GEMINI_API_KEY=...   (the SDK needs it; the CLI has no equivalent)")
        return 2

    repo = Path(args.repo).expanduser().resolve()
    if not (repo / "AGENTS.md").exists():
        print(f"{RED}No AGENTS.md at {repo} — is that the LearnFlow repo?{RESET}")
        return 2
    agents_md = (
        "The project's own rules for AI agents follow. Obey them exactly.\n\n"
        + (repo / "AGENTS.md").read_text()
    )

    selected = list(PHASES)
    if args.only:
        selected = [p for p in PHASES if p.key == args.only]
        if not selected:
            print(f"{RED}Unknown phase '{args.only}'. Try --list.{RESET}")
            return 2
    elif args.start:
        keys = [p.key for p in PHASES]
        if args.start not in keys:
            print(f"{RED}Unknown phase '{args.start}'. Try --list.{RESET}")
            return 2
        selected = PHASES[keys.index(args.start):]

    print(f"{BOLD}LearnFlow UC-2 · Antigravity SDK pipeline{RESET}")
    print(f"{DIM}repo: {repo}{RESET}")
    print(f"{DIM}phases: {' → '.join(p.key for p in selected)}{RESET}")

    failures: list[str] = []
    for idx, phase in enumerate(selected, start=1):
        banner(phase, idx, len(selected))
        if not args.yes and not gate(phase):
            print(f"{DIM}  skipped.{RESET}")
            continue
        try:
            await run_phase(phase, repo, agents_md, args.model)
        except Exception as exc:  # keep the demo alive; resume with --from
            failures.append(phase.key)
            print(f"\n{RED}  phase '{phase.key}' raised: {type(exc).__name__}: {exc}{RESET}")
            print(f"{YELLOW}  resume with:  python pipeline.py --from {phase.key}{RESET}")
            if args.yes:
                return 1

    print(f"\n{CYAN}{rule('━')}{RESET}")
    if failures:
        print(f"{RED}completed with failures: {', '.join(failures)}{RESET}")
        return 1
    print(f"{GREEN}pipeline complete.{RESET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
