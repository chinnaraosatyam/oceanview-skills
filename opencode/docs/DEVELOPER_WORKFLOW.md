# Story Flow Developer Onboarding

This guide explains how a newly joined developer runs the OceanView Story Flow workflow from prerequisites through publishing a Jira story.

## Prerequisites

Install the following tools before the workflow:

- **OpenCode** — runs the Story Flow agents and slash commands.
- **Git** — manages branches, commits, pushes, and working-tree state.
- **Python 3** — runs `story_flow.py` and the test helper.
- **Task** — runs package lint, type-check, test, formatting, and coverage commands.
- **Terraform** — used for applicable `terraform fmt -check` validation.
- **RTK** (recommended) — compresses Git and shell output. Agents fall back to plain commands if RTK is unavailable.
- **Graphify** (optional) — builds a local code graph for faster repository navigation.
- **uv or pipx** — used only if the installer needs to install Graphify.
- **Atlassian CLI (`acli`)** — required for Jira planning context and posting approved Jira comments.

You also need:

- Access to the `oceanview_amazonconnect` GitHub repository.
- Permission to read and work with the relevant Jira project.
- Permission to create branches and draft pull requests.
- Git credentials that can fetch and push the repository.
- A GitHub personal access token for GitHub MCP operations.
- Atlassian access for Jira MCP operations.

## Authentication

Open OpenCode in the `oceanview_amazonconnect` repository and run:

```text
/mcps
```

Sign in to:

- `atlassian`
- `github`

Authenticate `acli` for the same Jira site, and verify it with `acli jira auth status` before posting a comment.

Set the GitHub token in your shell environment:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN="your-token"
```

Verify the setup:

```bash
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash -s -- --check
```

The check should report OpenCode, Git, Task, Terraform, Python, RTK, Graphify status, and MCP availability. Graphify and RTK may be optional, but install RTK where available because it reduces agent output size.

## Installation

### Where to run the setup commands

Run setup commands in a local terminal, not in the OpenCode chat prompt.

First change into the repository:

```bash
cd /absolute/path/to/oceanview_amazonconnect
```

For a typical workspace:

```bash
cd ~/projects/oceanview_amazonconnect
```

Verify that this is the repository root:

```bash
git rev-parse --show-toplevel
```

The printed path must end in `oceanview_amazonconnect`.

Do not run installer commands from `oceanview-skills` unless you are intentionally developing or updating the toolkit itself.

### Install or update the kit globally

```bash
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash
```

### Install only into one repository checkout

```bash
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash -s -- --repo /path/to/oceanview_amazonconnect
```

Do not overwrite existing local OpenCode configuration without review. Existing MCP configuration must explicitly include `atlassian` and `github`.

Run the setup check from the repository terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash -s -- --check
```

### Typical setup sequence

```bash
cd ~/projects/oceanview_amazonconnect
git status --short
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash
export GITHUB_PERSONAL_ACCESS_TOKEN="your-token"
opencode
```

After `opencode` starts, use the OpenCode prompt for MCP and Story Flow commands:

```text
/mcps
/story OCEAN-1234
```

Do not paste `/mcps` or `/story OCEAN-1234` into bash. Bash runs the installer and OpenCode process; slash commands run inside the OpenCode chat prompt.

## Start a Story

Open OpenCode from the repository root:

```bash
cd /path/to/oceanview_amazonconnect
opencode
```

For the normal workflow, run:

```text
/story OCEAN-1234
```

Replace `OCEAN-1234` with the Jira key or Jira URL.

Optional supported inputs include:

```text
/story OCEAN-1234 lite
/story OCEAN-1234 deep-review
/story OCEAN-1234 review-rounds=2
/story OCEAN-1234 release=v9
/story OCEAN-1234 REPO=/path/to/oceanview_amazonconnect
```

`lite` is for small, clear stories. It skips gap analysis and subtasks, limits the review loop to two rounds, and keeps the implementation questions and approval gates.

`deep-review` adds the optional step 8 review. Round 1 of step 10 is already a full local review, so deep review is normally unnecessary.

## The 13 Workflow Steps

### 1. Identify gaps

The helper fetches the story, parent chain and directly linked issues through `acli` into ignored `docs/<KEY>/jira-context.md`. The planner reads this snapshot and relevant code, then reports missing requirements, assumptions, risks, and unknowns. The snapshot omits comments and attachments. A fetch failure stops the step; answer blocking questions instead of assuming missing details.

### 2. Plan subtasks

The planner splits the story into ordered, independently deliverable subtasks when the story needs them. It produces product descriptions, technical notes, acceptance criteria, and a C4-level view of dependencies.

### 3. Create Jira subtasks

The workflow shows exact summaries and dependency links before writing. You must approve the create action. `story-jira` creates approved subtasks and links through Atlassian MCP and checks existing subtask summaries. The helper's subtask duplicate check covers its local ledger only; it is not a Jira-wide duplicate search.

### 4. Create the feature branch

`story_flow.py create-branch` fetches origin and selects the requested release or latest numeric `origin/release/vN` branch, then creates:

```text
feature/<JIRA-KEY>-<short-kebab-name>
```

The operation stops if the branch already exists or if the working tree has unrelated changes that have not been resolved.

### 5. Create the implementation plan

A planner creates a package-level implementation plan, references existing repository patterns, and asks every open technical question. It does not guess values that affect behavior or scope.

### 6. Approve the plan

Review the goal, success criteria, out-of-scope items, risks, and implementation steps. Choose confirm, edit, or cancel. Confirming creates the approved plan under `docs/plans/` and locks the scope for implementation.

### 7. Implement

The implementer follows only the approved plan. It edits source and tests, runs repository conventions, and reports touched packages and changed files. It never commits or pushes.

### 8. Optional deep review

This step runs only when `deep-review` is supplied or explicitly selected. It can review project and component interactions before scripted checks. Its findings are presented for you to choose what is fixed.

### 9. Scripted checks

Story Flow runs lint, type-check, tests, coverage, and applicable Terraform formatting without an AI model. If checks fail, a fix agent applies minimal changes and the scripted checks run again. You must explicitly accept any remaining failure as an open item before publishing.

### 10. Local review loop

The default loop has two rounds. Each round reviews the implementation and reports findings by severity. Concrete file/line findings are fixed by Sonnet. Opus is escalated only if the same finding fails twice. The loop ends at the first clean round or after the configured maximum.

### 11. Final checks and publishing approval

The workflow reruns checks for changed or stale packages. It then shows:

- Commit message
- Exact files to commit
- Target feature branch
- Draft PR title and body
- Final check results
- Review results
- Payload SHA-256

You must approve **Push and create draft PR** before commit or push occurs. The commit helper rejects unrelated staged files, changed approved file contents, protected branches, and HEADs that differ from the approved commit. The helper performs commit and push; `story-git` creates the draft PR through GitHub MCP. There is currently no `story_flow.py ship` or `gh pr create` replacement.

### 12. Post the Jira comment

After publishing, `jira-comment-draft` creates and saves a comment from recorded state. Review the exact text and hash, then approve it before `jira-comment-post` posts through `acli`. Missing information is marked as not recorded; the helper requires a recorded PR URL. Editing or regenerating different text invalidates the previous approval. If the remote comment check is inconclusive or a write times out, inspect Jira before any retry.

### 13. Wrap up

After recording step statuses, the workflow runs `story_flow.py finish --repo <REPO> --key <KEY> --write`. It prints the final Markdown report and saves the same text to `docs/<KEY>/final.md`. The report includes recorded state, PR URL, available check/review and ledger details, open items, and a next command when applicable.

## Phase Commands

A long story can optionally use separate sessions:

```text
/story-plan OCEAN-1234
/story-build OCEAN-1234
/story-ship OCEAN-1234
```

Use these only as three phases of the same story:

1. **Plan:** steps 1–6
2. **Build:** steps 7–10
3. **Ship:** steps 11–13

Run `/story` instead if you want the most straightforward single-session workflow.

Before moving to a new session, verify:

- The plan is approved.
- The feature branch is correct.
- `workflow-state.json` exists under `docs/<KEY>/`.
- No unrelated work will be committed.

## State and Working Files

Story state lives under:

```text
<repo>/docs/<KEY>/
```

Important files:

- `workflow-state.json` — canonical machine-readable state.
- `workflow-state.md` — generated status dashboard.
- `payloads/` — exact approval payload bytes.
- `approvals/` — hash-bound approval tokens.
- `execution-log.jsonl` — helper operations and outcomes.
- `handoff.md` / `final.md` — generated handoff and final reports.

The helper renders a Jira comment with `jira-comment-draft`, posts the approved comment through `acli`, and prints the final report with `finish`. Subtask creation remains an approval-gated MCP operation.

Do not edit `workflow-state.json`, payloads, approvals, or logs manually. Use `story_flow.py` to inspect or update state.

The directory is ignored and should not appear in the commit.

## Approval Gates

Approval is required for:

- Creating Jira subtasks.
- Confirming the implementation plan.
- Fix choices in an optional deep review.
- Committing and pushing.
- Creating or connecting a draft PR.
- Posting the Jira comment.

At a gate:

1. Read the displayed summary and exact changed files.
2. Check the payload hash.
3. Choose approve, edit, skip only if offered, or cancel.
4. Do not continue after editing a payload until it is saved and shown again.

Approval tokens expire after 30 minutes.

## Safety Rules

- Never commit or push outside the Story Flow publish command.
- Never amend, force-push, rebase, merge, or reset during the workflow.
- Never modify `main`, `master`, `develop`, or `release/*` directly.
- Never use `git add -f` or add secrets and environment files.
- Never change or weaken tests to make a failing check pass.
- Never transition, assign, edit, or delete existing Jira issues.
- Only post Jira comments through the approved helper command; never use `acli` for other Jira writes in Story Flow.
- Do not discard unrelated work. Stop and ask for the correct next action.

## Troubleshooting

### OpenCode cannot find the repository

Provide the repository explicitly:

```text
/story OCEAN-1234 REPO=/absolute/path/to/oceanview_amazonconnect
```

### Jira is not authenticated

Run `/mcps`, select `atlassian`, sign in, then restart the failed operation.

### GitHub PR is not available

Verify `GITHUB_PERSONAL_ACCESS_TOKEN` is set and that the GitHub MCP server is configured.

### A branch push is denied

Check that:

- The current branch matches the approved feature branch.
- The branch is not protected.
- HEAD is the approved commit.
- No unrelated file is already staged.
- The remote branch has not diverged.

Do not bypass the check. Resolve or explicitly accept the safety issue.

### RTK is missing

Agents continue with plain Git and shell commands. The first RTK warning is informational.

### Graphify is missing or fails

The workflow continues with normal grep and repository search. Reinstall Graphify only if the team wants code-graph navigation.

### Checks fail

Read the exact failing test or lint output, allow the fix agent to change only affected source/test files, and rerun the scripted checks. A failure may be accepted as an open item only through the user's approval.

### The workflow stops after a failed operation

Use the last handoff report or run:

```bash
python3 <story-flow>/story_flow.py next --repo /path/to/oceanview_amazonconnect --key OCEAN-1234
```

Choose retry, skip, or stop according to the CLI result. Never retry an operation blocked by the failure cap without a new decision.

## Recommended Daily Flow

1. Pull the latest base branch.
2. Open OpenCode in `oceanview_amazonconnect`.
3. Authenticate Atlassian and GitHub MCP servers.
4. Start `/story OCEAN-1234`.
5. Answer every gap and planning question.
6. Approve the implementation plan.
7. Let implementation and scripted checks complete.
8. Review findings and fixes.
9. Approve publishing only after final checks pass.
10. Approve the Jira comment.
11. Verify the PR and leave any open items documented.
