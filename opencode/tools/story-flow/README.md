# story-flow helper CLI

`story_flow.py` is the deterministic helper for the `/story` workflow. The
`story-flow` agent calls it for checks, state, approvals, Git operations, comment
drafting, and reports. The current workflow still uses agents for planning,
implementation, reviews, and some external writes. It uses Python 3.11+ standard
library only, with read-only GitHub REST GETs (`GITHUB_PERSONAL_ACCESS_TOKEN`)
and the `git`/`acli` binaries.

Commands print one JSON object, except that successful `finish` prints Markdown
directly. Errors from `finish` still print JSON. Exit codes: `0` ok, `1` operation failed
(see `class`, `retry_allowed`), `2` usage or validation error, `3` the user must
decide (ask with the `question` tool), `4` blocked by a safety rule.

## Install and refresh

The kit installer copies this folder to `<base>/tools/story-flow/`:

```bash
./opencode/install.sh --global            # ~/.config/opencode/tools/story-flow
./opencode/install.sh --repo /path/to/oceanview_amazonconnect   # <repo>/.opencode/tools/story-flow
```

Run the same command again to refresh the installed copy (changed files are
backed up as `*.bak.<timestamp>`). The agent looks for the CLI in
`$REPO/.opencode/tools/story-flow/story_flow.py` first, then
`${XDG_CONFIG_HOME:-$HOME/.config}/opencode/tools/story-flow/story_flow.py`.

## Files (all under `REPO/docs/<KEY>/`, ignored by its `.gitignore` of `*`)

| File | Purpose |
|---|---|
| `workflow-state.json` | Canonical state (validated on every read, written atomically under a lock) |
| `workflow-state.md` | Generated status dashboard with progress, steps, checks, reviews, and open items; never edit by hand |
| `payloads/<kind>.payload` | Exact bytes shown to the user at a gate (`subtasks`, `publish`, `jira-comment`) |
| `approvals/<kind>.json` | Approval token bound to the payload SHA-256, expires after 30 min |
| `execution-log.jsonl` | One line per CLI call (tokens are never logged) |
| `handoff.md` / `final.md` | Reports saved by `report --write` or `finish --write` |

If `workflow-state.md` exists without `workflow-state.json`, `init` stops rather
than overwriting the existing Markdown. Preserve the old state and decide how to
resume; it is not automatically migrated.

## Commands

```bash
SF="python3 <path>/story_flow.py"; S="--repo $REPO --key OCEAN-1234"

$SF parse /story OCEAN -1234 lite from=5       # normalised command
$SF resolve-repo [--repo PATH]                 # repo + OWNER/NAME (exit 3: ask)
$SF branch-name --key OCEAN-1234 --summary "Add callback option to the queue flow"
$SF init $S [--lite]                           # story dir, .gitignore, state
$SF create-branch $S --summary "Add callback option" [--release v9]  # fetch, check, create, record
$SF next $S [--from N|--only N] [--deep-review]
$SF state $S set-step --step 4 --status done --model <m> --output <link>
$SF state $S set --field feature_branch=... --field packages=a,b --field session.planner=ses_...
$SF state $S add-review --round 1 --findings 1/2/0 --fixed 3 --checks pass --report <path>
$SF state $S add-open-item --text "..."
$SF fingerprint --repo $REPO --package <pkg>
$SF checks $S needed                              # packages without a fresh pass
$SF checks $S run [--package p]                   # run checks, record results; no AI
$SF fingerprint --repo $REPO --package p          # capture BEFORE external checks
$SF checks $S record --package p --result pass --before <fingerprint>
$SF checks $S record --package p --result fail|accepted
$SF cache stamp|check --repo $REPO --cache <dir> [--package p]
$SF preflight $S --check git --check jira --check github [--write]
$SF dup-check $S --kind branch --branch <name> | --kind pr | --kind jira-comment | --kind subtasks
#   subtasks: local ledger only (scope=local-ledger-only, remote_checked=false); no Jira query.
$SF payload $S save --kind publish --file <file>   # prints sha256
$SF approve $S --kind publish --sha256 <hash shown at the gate>   # prints token
$SF publish $S commit --token <t>; $SF publish $S push --token <t>
$SF op $S begin|done|fail --kind publish --op pr --token <t> [--ref URL] [--error MSG]
$SF jira-comment-draft $S                     # render and save exact text for the approval gate
$SF approve $S --kind jira-comment --sha256 <hash shown at the gate>
$SF jira-comment-post $S --token <t>           # post approved comment using acli
$SF report $S --kind handoff|final [--write]  # JSON containing Markdown
$SF finish $S [--write]                       # final Markdown on stdout
```

### Feature branch creation

`create-branch` requires an initialized story and a clean working tree. It fetches
and prunes origin's tracking refs, chooses the highest numeric `release/vN` (or
the requested `--release`), checks local and remote branch duplicates, and
creates a non-tracking feature branch. It records branch, base, and release in
the story state. A dirty tree, missing release, or duplicate requires a user
decision; it never switches to an existing branch. If interrupted after Git
creates the branch but before state is saved, inspect both before continuing.

### Automated package checks

`checks run` runs each selected package's Taskfile `lint`, `type-check` and
`test`, followed by `terraform fmt -check` when the package Terraform directory
exists. It returns compact JSON with failing output (last 4,000 characters),
and captures a test summary when available. It makes no source fixes. For
fixable lint, type-check, or test failures, send the relevant diagnostics to
`story-implementer` in `mode=fix`, then rerun the affected package's checks.
Limit repairs to three attempts per check. Missing prerequisites and timeouts
require a user decision, not a source fix; Terraform formatting is
verification-only. A command that cannot start fails its check and skips later
checks for that package. Taskfiles may install development dependencies and
write coverage artifacts. Checks run sequentially and can take up to 20 minutes
each. Missing packages or Taskfiles fail rather than being treated as passing;
non-Lambda changes require separate appropriate checks. The standalone `/check`
workflow is unchanged.

A pass is cached only if the fingerprint is unchanged from before to after the
checks. It includes the package, all `common_*` and `service_*` packages, the
package Terraform directory, `ruff.toml`, and `pytest.toml`, including
untracked files. Generated coverage/cache files are excluded. Symlinks in those
inputs are rejected rather than silently skipped. An accepted failure remains an
open item and is never reused as a pass. Existing fingerprints are invalidated
by this version. For external checks, capture `fingerprint` immediately before
the check and provide its value as `--before`; if files change, rerun.

### Jira comment draft

`jira-comment-draft` requires a recorded PR URL and renders the comment from the
canonical JSON state, including the recorded branch, subtask operation reference,
checks, reviews, and open items. It saves the exact text as the `jira-comment`
payload and returns the body and SHA-256 for the user to review. It does not
post to Jira. Replacing a different payload invalidates its prior approval; edits
must be saved and approved again using the normal payload protocol. Missing
information is marked as not recorded, never inferred. After approval,
`jira-comment-post` requires an authenticated `acli` and verifies the approved
payload. It uses a paginated JSON comment lookup, compares complete plain-text
bodies, persists an in-progress ledger entry before posting, and stops if the
lookup or comparison is inconclusive. A failed or timed-out create has an
uncertain outcome: inspect Jira before deciding how to proceed. Unsupported rich
comments block posting rather than risking a false duplicate decision. The legacy
`jira-comment-acli` command uses the same guarded path.

### Publish payload (`--kind publish`)

```json
{"commit": {"message": "OCEAN-1234: ...", "files": ["lambdas/..."]},
 "push": {"branch": "feature/OCEAN-1234-..."},
 "pr": {"title": "OCEAN-1234: ...", "base": "release/v9", "body": "...", "draft": true}}
```

## Phase commands

Use separate sessions to reduce orchestrator context:

- `/story-plan OCEAN-1234` — steps 1-6
- `/story-build OCEAN-1234` — steps 7-10
- `/story-ship OCEAN-1234` — steps 11-13

The canonical `workflow-state.json` and generated handoff file preserve the approved plan, branch, packages, checks, reviews, and remaining operations. A resumed phase must verify the repository, branch, and working tree before continuing.

The default review loop is 2 rounds. Review fixes prefer Sonnet for concrete file/line findings. Opus is used only after repeated failure on the same finding. Explicit `review-rounds=3` or `review-rounds=4` retains more rounds.

## Safety rules

- Gated commit, push, and Jira/GitHub writes require a token from `approve`,
  which is issued only when the hash shown to the user equals the saved payload
  hash. Local branch creation, state, and report writes are not approval-gated.
  Re-saving a different
  payload deletes the approval. Editing the payload file after saving blocks
  every write (hash mismatch). Tokens expire after 30 minutes.
- Operation ledger: `publish.commit` -> `publish.push` -> `publish.pr` and
  `jira-comment.comment` run in order and once per payload hash. Re-running a
  done operation returns `skip`; a partial publish resumes at the first missing
  operation. An existing commit with the approved message, or a remote branch
  already at `HEAD`, is adopted instead of written again.
- Commit: only the approved files, never `docs/<KEY>/`, only on the approved
  feature branch, never `--amend`/`--no-verify`. Push: `git push -u origin
  <branch>`, never force; a diverged remote is a `conflict` failure.
- Failures are classified `auth`, `conflict`, `transient`, `validation`,
  `unknown`. Only `transient`/`unknown` allow a retry; two identical failures in
  a row block the operation until the user decides.
- Never merges, rebases, transitions, assigns, or edits Jira issues. Jira
  comments are posted through the approval-gated `jira-comment-post` command.
- Direct `acli` subtask creation and a `gh`-based `ship` helper are not
  implemented. The `/story-ship` phase command is separate.

## Tests

```bash
python3 -m unittest discover -s opencode/tools/story-flow/tests -v
```

Tests build throwaway git repositories (with a bare `origin`) in a temp dir.
