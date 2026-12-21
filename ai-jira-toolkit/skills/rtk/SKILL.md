---
name: rtk
description: >
  Token-saving shell output with RTK (Rust Token Killer). Prefix shell commands
  with `rtk` (git, pytest, ruff, mypy, terraform, ls, grep, find) so the agent
  reads compact output: failures only, short diffs, grouped lint errors. Use in
  every story-flow agent that runs shell commands, or when asked for "rtk".
---

# rtk

RTK is a CLI proxy that compresses command output before the agent reads it (typically 60-90% fewer tokens). Exit codes pass through unchanged, and RTK never prints more than the original command.

## Check once per session

Run `rtk --version` once.
- Works: use `rtk` for every supported command below.
- `command not found`: run the plain command without `rtk` for the rest of the session. Mention it once in the final report: `rtk not installed (curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh, then rtk init -g --opencode)`. Never install it yourself.
- If the OpenCode plugin is already active (`rtk init -g --opencode`), commands are rewritten automatically; prefixing is still harmless.

## Usage

Prefix the command with `rtk`; arguments stay the same.

| Instead of | Run |
|---|---|
| `git status --short` | `rtk git status --short` |
| `git diff origin/release/v9...HEAD` | `rtk git diff origin/release/v9...HEAD` |
| `git log --oneline -20` | `rtk git log --oneline -20` |
| `git add <files>` / `git commit -m "<msg>"` / `git push -u origin <branch>` | `rtk git add <files>` / `rtk git commit -m "<msg>"` / `rtk git push -u origin <branch>` |
| `task --taskfile lambdas/packages/<name>/Taskfile.yaml test` | `rtk task --taskfile lambdas/packages/<name>/Taskfile.yaml test` |
| `pytest`, `ruff check`, `mypy` | `rtk pytest`, `rtk ruff check`, `rtk mypy` |
| `terraform -chdir=terraform/resources fmt -check -recursive` | `rtk terraform -chdir=terraform/resources fmt -check -recursive` |
| `ls`, `find`, `grep`, `rg` | `rtk ls`, `rtk find`, `rtk grep`, `rtk rg` |

## Rules

1. Never use `rtk bypass`. When compressed output hides something you need (full diff hunk, full stack trace, complete test log), run the plain command without `rtk`, scoped as narrowly as possible (one file, one test, `-n` limit).
2. RTK changes only what you read, never what you write. Commit messages, PR bodies, Jira text, plans, and reports stay complete.
3. Copy failures, file paths, line numbers, and error lines verbatim from RTK output into reports.
4. Agent permissions still apply. `rtk <cmd>` is allowed only where `<cmd>` is allowed; never use `rtk` to run something your permissions deny.
5. Use the built-in read, grep, and glob tools for files when they fit; `rtk` is for shell commands.
6. Do not run `rtk gain`, `rtk init`, `rtk pipeline`, `rtk telemetry`, or `rtk llm-proxy` unless the user asks.
