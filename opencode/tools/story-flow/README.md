# story-flow helper CLI

`story_flow.py` is the deterministic, AI-free half of the `/story` workflow. The
`story-flow` agent calls it for every mechanical step and keeps the model only
for planning, questions, implementation, and reviews. Python 3.11+ standard
library only; no network calls except read-only GitHub REST GETs
(`GITHUB_PERSONAL_ACCESS_TOKEN`) and the `git`/`acli` binaries.

Every command prints one JSON object. Exit codes: `0` ok, `1` operation failed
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
| `workflow-state.md` | Rendered view of the state; never edit by hand |
| `payloads/<kind>.payload` | Exact bytes shown to the user at a gate (`subtasks`, `publish`, `jira-comment`) |
| `approvals/<kind>.json` | Approval token bound to the payload SHA-256, expires after 30 min |
| `execution-log.jsonl` | One line per CLI call (tokens are never logged) |
| `handoff.md` / `final.md` | Reports from `report --write` |

## Commands

```bash
SF="python3 <path>/story_flow.py"; S="--repo $REPO --key OCEAN-1234"

$SF parse /story OCEAN -1234 lite from=5       # normalised command
$SF resolve-repo [--repo PATH]                 # repo + OWNER/NAME (exit 3: ask)
$SF branch-name --key OCEAN-1234 --summary "Add callback option to the queue flow"
$SF init $S [--lite]                           # story dir, .gitignore, state
$SF next $S [--from N|--only N] [--deep-review]
$SF state $S set-step --step 4 --status done --model <m> --output <link>
$SF state $S set --field feature_branch=... --field packages=a,b --field session.planner=ses_...
$SF state $S add-review --round 1 --findings 1/2/0 --fixed 3 --checks pass --report <path>
$SF state $S add-open-item --text "..."
$SF fingerprint --repo $REPO --package <pkg>
$SF checks $S needed | record --result pass|fail|accepted [--package p]
$SF cache stamp|check --repo $REPO --cache <dir> [--package p]
$SF preflight $S --check git --check jira --check github [--write]
$SF dup-check $S --kind branch --branch <name> | --kind pr | --kind jira-comment | --kind subtasks
#   subtasks: local ledger only (scope=local-ledger-only, remote_checked=false); no Jira query.
$SF payload $S save --kind publish --file <file>   # prints sha256
$SF approve $S --kind publish --sha256 <hash shown at the gate>   # prints token
$SF publish $S commit --token <t>; $SF publish $S push --token <t>
$SF op $S begin|done|fail --kind publish --op pr --token <t> [--ref URL] [--error MSG]
$SF jira-comment-acli $S --token <t>          # approved fallback only
$SF report $S --kind handoff|final [--write]
```

### Publish payload (`--kind publish`)

```json
{"commit": {"message": "OCEAN-1234: ...", "files": ["lambdas/..."]},
 "push": {"branch": "feature/OCEAN-1234-..."},
 "pr": {"title": "OCEAN-1234: ...", "base": "release/v9", "body": "...", "draft": true}}
```

## Safety rules

- A write runs only with a token from `approve`, which is issued only when the
  hash shown to the user equals the saved payload hash. Re-saving a different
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
  comments go through the Atlassian MCP; `jira-comment-acli` is an approved
  fallback that first checks for an identical existing comment.

## Tests

```bash
python3 -m unittest discover -s opencode/tools/story-flow/tests -v
```

Tests build throwaway git repositories (with a bare `origin`) in a temp dir.
