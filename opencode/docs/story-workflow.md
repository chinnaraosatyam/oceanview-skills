# Story Flow: 13-Step Jira Story Workflow

This workflow takes one Jira story in `oceanview_amazonconnect` from gap analysis to a reviewed draft pull request and a comment on the story. The `story-flow` orchestrator uses the deterministic helper for mechanical work and delegates planning, implementation, review, and some external writes. Jira subtasks use Atlassian MCP, approved Jira comments use `acli`, and draft PR creation uses GitHub MCP. The helper also uses Git and read-only GitHub REST checks.

```
/story OCEAN-1234 [REPO=<path>] [from=<n>] [only=<n>] [release=vN] [review-rounds=2]

Phase commands:
/story-plan OCEAN-1234   # steps 1-6
/story-build OCEAN-1234  # steps 7-10
/story-ship OCEAN-1234   # steps 11-13
```

A visual version of this guide is in [`story-workflow.html`](./story-workflow.html). Open it in a browser. For a first-time setup and step-by-step developer walkthrough, see [`DEVELOPER_WORKFLOW.md`](./DEVELOPER_WORKFLOW.md) ([HTML](./DEVELOPER_WORKFLOW.html)).

## Flow

```mermaid
flowchart TD
    START([/story OCEAN-xxxx]):::start --> S1

    subgraph DISCOVER[" 1 · Discover "]
        S1["1 · Identify gaps<br/><small>subtask-planner · claude-sonnet-5.5</small>"]
        Q1{{"Ask user<br/>every gap"}}:::ask
        S2["2 · Plan subtasks [A]→[B]→[C]<br/><small>subtask-planner · claude-sonnet-5.5</small>"]
        G3{{"⛔ Create in Jira?"}}:::gate
        S3["3 · Create subtasks + Blocks links<br/><small>story-jira · claude-haiku-5.5</small>"]
        S1 --> Q1 --> S2 --> G3 -->|Create| S3
    end

    subgraph PREPARE[" 2 · Prepare "]
        G4["Auto name: feature/OCEAN-xxxx-small-description"]
        S4["4 · Create branch<br/>from latest origin/release/vN<br/><small>story_flow.py · no AI</small>"]
        S5["5 · Plan the story<br/><small>story-planner · claude-sonnet-5.5</small>"]
        Q5{{"Open questions?"}}:::ask
        G6{{"⛔ Confirm plan"}}:::gate
        S6["6 · Save docs/plans/KEY-plan.md<br/><small>story-flow · mai-code-2</small>"]
        G4 --> S4 --> S5 --> Q5
        Q5 -->|yes: ask user| S5
        Q5 -->|none| G6
        G6 -->|Edit| S5
        G6 -->|Confirm| S6
    end

    subgraph BUILD[" 3 · Build "]
        S7["7 · Implement<br/><small>story-implementer · claude-sonnet-5.5</small>"]
        S8["8 · Optional deep review (deep-review flag)<br/><small>code-review L3 · gpt-6.2-sol</small>"]
        S7 --> S8
    end

    subgraph HARDEN[" 4 · Harden (local, nothing pushed) "]
        S9["9 · Checks: lint · type-check · tests · terraform fmt<br/><small>story_flow.py · no AI</small>"]
        S10["10 · Local review round r of 2 (default)<br/><small>code-review · gpt-6.2-sol</small>"]
        F10{{"Bugs / errors?"}}:::ask
        FX["Fix → re-run lint + tests<br/><small>story-implementer · claude-sonnet-5.5<br/>Opus escalation only after two failures<br/>story_flow.py checks · no AI</small>"]
        S9 --> S10 --> F10
        F10 -->|yes| FX --> S10
    end

    subgraph SHIP[" 5 · Ship "]
        S11a["11 · Final checks: lint · type-check · tests · terraform fmt<br/><small>story_flow.py · no AI</small>"]
        G11{{"⛔ All green → push + draft PR?"}}:::gate
        S11["11 · Commit, push, draft PR → release/vN<br/><small>story_flow.py commit/push (no AI) · story-git PR · mai-code-2-flash</small>"]
        S11a --> G11 --> S11
    end

    subgraph CLOSE[" 6 · Close "]
        G12{{"⛔ Post comment?"}}:::gate
        S12["12 · Draft and post approved Jira comment<br/><small>story_flow.py + acli · no AI writer</small>"]
        S13["13 · Wrap-up report<br/><small>story_flow.py finish · no AI rendering</small>"]
        G12 --> S12 --> S13
    end

    S3 --> G4
    G3 -->|Skip| G4
    S6 --> S7
    S8 -.->|fix chosen findings| S7
    S8 --> S9
    S7 -.->|default: skip step 8| S9
    F10 -->|"no / 2 rounds done"| S11a
    S11 --> G12
    S13 --> DONE([Done]):::start

    classDef gate fill:#fff7d6,stroke:#ffab00,color:#974f0c,font-weight:bold
    classDef ask fill:#e9f2ff,stroke:#0052cc,color:#0747a6
    classDef start fill:#0052cc,stroke:#0052cc,color:#fff
    style DISCOVER fill:#f0f6ff,stroke:#0052cc
    style PREPARE fill:#f4f1ff,stroke:#6554c0
    style BUILD fill:#eefbf4,stroke:#00875a
    style SHIP fill:#fff6ea,stroke:#ff8b00
    style HARDEN fill:#fff0ec,stroke:#de350b
    style CLOSE fill:#ebfbfd,stroke:#00a3bf
```

Legend: ⛔ marks a gate, where the workflow waits for your explicit approval. Blue diamonds are question loops, where the workflow asks you instead of assuming.

## Steps

| # | Phase | Step | Agent | Model | Output | Gate |
|---|---|---|---|---|---|---|
| 1 | Discover | Identify gaps in the story | `subtask-planner` (`mode=gaps`) | `claude-sonnet-5.5` | `docs/<KEY>/gaps.md` | Questions |
| 2 | Discover | Plan the subtask split (`[A]`→`[B]`→`[C]`, C4 diagram) | `subtask-planner` | `claude-sonnet-5.5` | `docs/<KEY>/plan.md`, `subtasks/*.md` | — |
| 3 | Discover | Create subtasks and Blocks links in Jira | `story-jira` | `claude-haiku-5.5` | Subtask keys | ⛔ Create in Jira |
| 4 | Prepare | Create `feature/<KEY>-small-description` (named automatically) from the latest `origin/release/vN` | `story_flow.py` | None | Feature branch | — |
| 5 | Prepare | Plan the story from the existing gap/subtask context; ask every open question once | Reused `subtask-planner`, or `story-planner` if unavailable | `claude-sonnet-5.5` | Draft plan and questions | Questions |
| 6 | Prepare | Confirm and save the plan | `story-flow` | `mai-code-2` | `docs/plans/<KEY>-plan.md` | ⛔ Confirm |
| 7 | Build | Implement the plan with tests | `story-implementer` | `claude-sonnet-5.5` | Code and tests | — |
| 8 | Build | Optional deep review, only with `deep-review` (skipped by default; round 1 of step 10 is the full review) | `code-review` | `gpt-6.2-sol` | `docs/reports/*.html` | Pick fixes |
| 9 | Harden | **Lint, type check, tests (coverage), and `terraform fmt -check`** | CLI; `story-implementer` for fixable failures | None / `claude-sonnet-5.5` | Checks table | Must pass or accepted |
| 10 | Harden | Local review loop: review, fix, **rerun checks** (2 rounds default) | `code-review` + `story-implementer` + CLI | `gpt-6.2-sol` / `claude-sonnet-5.5` | Round table | — |
| 11 | Ship | **Final checks**, then commit, push, and open a draft PR to `release/vN` | CLI + `story-git` | None / `mai-code-2-flash` | PR URL | ⛔ Push + PR |
| 12 | Close | Draft and post the approved comment | `story_flow.py` + `acli` | None for drafting or posting | Jira comment | ⛔ Post |
| 13 | Close | Render the final report | `story_flow.py` + orchestrator | None for report rendering | `docs/<KEY>/final.md` | — |

## Where tests and lint run

| Step | What runs | Agent |
|---|---|---|
| 7 | `task ... format` for each touched package (formatting only) | `story-implementer` |
| 9 | Lint, type check, tests with coverage, and applicable `terraform fmt -check` | CLI; `story-implementer` only for fixable failures |
| 10 | The same checks for every package changed by a review fix | CLI; `story-implementer` only for fixable failures |
| 11 | Recheck packages without a fresh pass before publishing | CLI; `story-implementer` only for fixable failures |

Nothing reaches GitHub until step 11, after the review loop and the final checks pass.

## Token saving

| Measure | Effect |
|---|---|
| Start `/story` in a new session; the workflow offers a new session after steps 6 and 10 | Every model call re-sends the whole session, so a short session is cheaper |
| Right-sized models with reasoning effort (`#low` for Jira and git) | Reasoning tokens are billed as output; scripted checks do not invoke a model |
| `oceanview-repo-rules` skill (about 3k tokens) instead of all instruction files (about 25k tokens) | Smaller context in every planner, implementer, and reviewer call |
| Steps 1-2, step-5 questions, fixes, and review rounds reuse their subagent session | Jira, code, and rules are read once |
| Review rounds 2+ check only the files the fixes changed; the loop ends at the first clean round | Fewer and smaller review calls |
| Final checks skip packages unchanged since their last passing check | No duplicate test runs |
| `steps` limit on every subagent; batched tool calls | Caps runaway loops and turns |
| Step 8 deep review off by default (`deep-review` turns it on) | Round 1 of the review loop is the full review, so one full review is saved |
| `lite` mode | Skips analysis and subtasks and caps the review loop at 2 rounds for small stories |
| `ultracave` voice, `rtk` shell output | Shorter output and command output |
| Local code graph (`graphify`, code-only) | Planners, implementer, and reviewers look up definitions, callers, impact, and tests with one command instead of grepping and reading many files |

## Code graph (graphify)

The kit installer can install the [Graphify](https://github.com/Graphify-Labs/graphify) CLI (`uv tool install "graphifyy[terraform]"`; skip installation and graph building with `--no-graphify`). It builds an initial graph for a `--repo` install, or a global install started inside a checkout named `oceanview_amazonconnect`. Otherwise it warns and the first story attempts the build. At the start of each run, and again after step 7, the orchestrator runs:

```bash
graphify extract <REPO> --code-only --out <absolute-git-dir>/graphify
```

`<absolute-git-dir>` is from `git rev-parse --absolute-git-dir`, so this also works in a Git worktree.

- **Local only.** `--code-only` uses tree-sitter parsing. No model is called and no code leaves the machine.
- **Never committed.** The graph lives under `<absolute-git-dir>/graphify/graphify-out/graph.json`, so the repository needs no `.gitignore` change.
- **Incremental.** Later runs re-parse only the files that changed.
- **Read-only for subagents.** `subtask-planner`, `story-planner`, `story-implementer`, and `code-review` receive `graph=<path>` and use the `graphify` skill's read commands (`def`, `callers`, `affected`, `tests`, `importers`, `outline`, `path`, `explain`, `query`). They cannot build, install, or hook graphify.
- **Optional.** If graphify is missing or the build fails, the workflow warns once and continues with `grep` and `explore`.

## Model sizing

- **Large** (`claude-opus-5.5`): exceptional fix escalation after Sonnet fails twice on the same finding.
- **Medium** (`claude-sonnet-5.5`, `gpt-6.2-sol`, `mai-code-2`): planning, implementation, routine fixes, code reviews, checks, and the orchestrator.
- **Small** (`claude-haiku-5.5`, `mai-code-2-flash`, `gpt-6-luna`): Jira writes, git, the PR, and `explore` searches.

Steps 1 and 2 run in the same planner session, so the story, linked issues, and code are read only once.

Reviews run on GPT models and implementation on Claude, so the reviewer does not share the implementer's blind spots.

## Step details

1. **Identify gaps.** `story_flow.py jira-context` uses `acli` to save a compact, ignored snapshot of the story, parent chain and directly linked issues. The planner reads that snapshot rather than calling Atlassian MCP, then scans the repository. It identifies gaps and missing snapshot data; you answer blocking questions. A fetch failure stops the step rather than reusing stale data.
2. **Plan subtasks.** In the same session as step 1 (nothing is fetched twice), the planner splits the story into ordered, independently deliverable subtasks. Each subtask has a product description, a tech spec, a pattern reference, and acceptance criteria. The plan includes a C4 diagram, and duplicates of existing subtasks are flagged.
3. **Create subtasks.** You see the exact summaries, links, parent, and issue type. Only after you choose **Create in Jira** are the subtasks created, linked, and verified. Subtasks that already exist are skipped.
4. **Feature branch.** `story_flow.py create-branch` checks the worktree, fetches origin, selects the requested or highest numeric `origin/release/vN`, checks local and remote duplicates, creates a non-tracking branch, and records the result in state. The name uses up to five non-filler summary words, lowercase kebab-case, max 50 characters. Example: "Add callback option to the queue flow" -> `feature/OCEAN-1234-add-callback-option-queue-flow`. Dirty trees, missing releases, and duplicates stop for a user decision; existing branches are not automatically adopted.
5. **Plan the story.** The planner follows the repository instructions and workflows, and every step references an existing pattern. Every unconfirmed value becomes a question with concrete options. The loop repeats until no questions remain open.
6. **Confirm and save.** You review the goal, success criteria, out-of-scope items, risks, and steps, then choose **Confirm**, **Edit**, or **Cancel**. The approved plan is saved with checkboxes.
7. **Implement.** The implementer works step by step, using the repository workflows and instructions. It adds tests and formats each touched package. It never commits or pushes.
8. **Optional deep review.** Skipped by default, because round 1 of the review loop (step 10) is already a full level-3 review. Add `deep-review` to run it before the checks; you then pick which findings are fixed.
9. **Checks.** The CLI runs lint, type check, tests (with coverage), and applicable `terraform fmt -check` for each touched package, sequentially and without an AI call. Fixable Python check failures go to `story-implementer` with the relevant diagnostics, followed by another scripted run (at most three repairs per check). Missing prerequisites and timeouts require a user decision; Terraform formatting remains verification-only. The workflow does not continue until all checks pass, unless you accept a failure as an open item.
10. **Review loop (up to 2 rounds by default, local).** Round 1 is the full level-3 review of all local changes against the release branch. Later rounds continue the same reviewer session and re-review only the files the fixes changed. After each fix, lint and tests run again for the affected packages. Concrete file/line findings are fixed by Sonnet; Opus is used only after repeated failure on the same finding. Nothing is committed or pushed. The loop ends at the first clean round.
11. **Final checks, push, and draft PR.** Lint, type check, tests, and `terraform fmt -check` run one last time for every package that changed since its last passing check. Only when they pass do you see the commit message, files, checks table, review table, and payload hash for approval. The CLI then commits and pushes (never force), and `story-git` creates the draft PR from the same hashed payload with the repository's PR template.
12. **Jira comment.** `story_flow.py jira-comment-draft` renders and saves the comment from recorded state, including the PR link, branch, subtask reference, checks, reviews, and open items. After you approve the exact text and hash, `jira-comment-post` checks the remote comments and posts using `acli`. Missing information is marked as not recorded. An inconclusive lookup or uncertain write stops for human inspection.
13. **Wrap-up.** After recording the actual step statuses, the orchestrator runs `story_flow.py finish --repo <REPO> --key <KEY> --write` and presents its Markdown directly. It includes the state, PR URL, recorded subtask keys, available check and review tables, open items, and a next command when work remains. The same report is saved to `docs/<KEY>/final.md`.

## Run and resume

| Command | Effect |
|---|---|
| `/story OCEAN-1234` | Runs all 13 steps, or resumes from the last unfinished step. |
| `/story-plan OCEAN-1234` | Runs steps 1-6 in a focused planning session. |
| `/story-build OCEAN-1234` | Runs steps 7-10 in a focused implementation/review session. |
| `/story-ship OCEAN-1234` | Runs steps 11-13 in a focused publishing/wrap-up session. |
| `/story OCEAN-1234 lite` | Small, clear stories: skips steps 1-3, max 2 review rounds. Questions and approvals stay. |
| `/story OCEAN-1234 deep-review` | Adds the separate step 8 deep review before the checks. |
| `/story OCEAN-1234 from=7` | Resumes at step 7 (for example in a new session after step 6). |
| `/story OCEAN-1234 only=9` | Runs only the checks (lint, type check, tests). |
| `/story OCEAN-1234 release=v9` | Forces the base release branch. |
| `/story OCEAN-1234 REPO=/any/path/oceanview_amazonconnect` | Sets the repository path. The name is fixed, but the path is generic. |
| `/ultracave` | Turns on the ultra-caveman chat voice in any session. |

## Deterministic CLI and AI boundaries

`story_flow.py` (installed to `<base>/tools/story-flow/`, standard-library Python, no LLM calls) handles the mechanical tasks listed below. Agents still handle judgment, implementation, reviews, and the existing MCP write transports.

| Done by the CLI (no AI) | Done by AI agents |
|---|---|
| Parse `/story` input, resolve REPO and `OWNER/NAME`, fetch Jira planning context through `acli` | Gap analysis and subtask plan (`subtask-planner`) |
| Create `docs/<KEY>/` and its `.gitignore` | Implementation plan and questions (`story-planner`) |
| Init, validate, and update `workflow-state.json` (atomic, locked); render `workflow-state.md` | Approval gates and questions to you (`story-flow`) |
| Pick the resume step (`next`) | Code changes and fixes (`story-implementer`) |
| Branch naming and creation (`branch-name`, `create-branch`) | Reviews (`code-review`) |
| Package checks, fingerprints, which checks must rerun, cache freshness | Minimal fixes for actionable check failures (`story-implementer`) |
| Render and post approved comment using `acli`; save exact payloads and issue approval tokens | Jira subtasks via Atlassian MCP (`story-jira`) |
| Read-only preflight for git, Jira (`acli`), GitHub | Draft PR via GitHub MCP (`story-git action=pr`) |
| Duplicate checks, operation ledger, commit and push | |
| Failure classification, two-identical-failure cap, execution log, handoff/final reports | |

Duplicate detection scope: `branch` checks local and remote git, `pr` reads open PRs through the GitHub REST API, `jira-comment` checks the ledger and, when `acli` is available, the story's comments. `subtasks` checks the **local ledger only** and does not query Jira; `story-jira` separately skips summaries that already exist on the story.

**Not implemented:** deterministic `acli` subtask creation and a `gh`-based `story_flow.py ship` command. `/story-ship` is an OpenCode phase command, not the proposed helper command. The existing MCP subtask and PR writers and approval gates remain in use. Graphify queries are read-only and agents must not read or grep `graph.json`; an automatically generated `graph-slice.txt` is not currently provided. Token-saving percentages for these proposed changes have not been measured.

Write protocol: preflight -> save and show the exact payload -> approve its hash -> the operation runs through the ledger. Subtask and PR subagents verify the saved payload before writing. For comments, `jira-comment-post` verifies approval, checks comments, and records an in-progress operation before posting; uncertain outcomes require human inspection and must not be blindly retried. Approval tokens expire after 30 minutes.

## Safety rules

- Step 1 Jira context and approved comments use `acli`; subtask creation and other Jira reads may use Atlassian MCP. Authenticate both before starting the workflow. An inconclusive comment lookup or uncertain write stops for human inspection.
- GitHub writes go through the GitHub MCP server (PR) or the CLI's approved `git push`, never `gh`. The CLI reads GitHub only with REST GET requests.
- Force-push, merge, rebase, `terraform apply`, and AWS calls are blocked by agent permissions and by the CLI.
- Existing Jira issues are never edited, transitioned, assigned, or deleted.
- If a step fails, the workflow stops, records the error in the state file, and asks **Retry**, **Skip**, or **Stop**.
- Chat uses `ultracave` to save tokens. Files, commits, PRs, and Jira text are always in normal prose.
- Shell commands use the `rtk` skill (RTK CLI) to compress command output. Without RTK installed, agents run the plain commands. `rtk bypass` is blocked.
- `docs/<KEY>/` is a local working folder. The CLI writes `docs/<KEY>/.gitignore` containing `*`, so nothing in it (state, payloads, approvals, execution log) is committed.

## Files

| Location | Purpose |
|---|---|
| `.opencode/commands/story.md` | `/story` full-flow and resume command |
| `.opencode/commands/story-plan.md` | `/story-plan` steps 1-6 |
| `.opencode/commands/story-build.md` | `/story-build` steps 7-10 |
| `.opencode/commands/story-ship.md` | `/story-ship` steps 11-13 |
| `.opencode/tools/story-flow/story_flow.py` | Deterministic helper CLI (see its `README.md`) |
| `docs/<KEY>/workflow-state.json` | Canonical state; `workflow-state.md` is a generated status dashboard with progress, steps, checks, reviews, and open items. Do not edit the Markdown by hand. |
| `docs/<KEY>/jira-context.md` | Timestamped, ignored Jira snapshot for the planner; contains sensitive source data and omits comments and attachments. |
| `docs/<KEY>/payloads/`, `approvals/`, `execution-log.jsonl` | Exact gate payloads, hash-bound approvals, CLI call log |
| `.opencode/agents/story-flow.md` | Orchestrator, which also runs steps 6 and 13 |
| `.opencode/agents/subtask-planner.md` | Steps 1–2 |
| `.opencode/agents/story-jira.md` | Steps 3 and 12 |
| `.opencode/agents/story-git.md` | Draft PR creation in step 11 |
| `.opencode/agents/story-planner.md` | Step 5 |
| `.opencode/agents/story-implementer.md` | Step 7 and the fixes in steps 8 and 11 |
| `.opencode/agents/code-review.md` | Steps 8 and 11 |
| `.opencode/agents/lambda-check.md` | Standalone `/check` workflow |
| `.opencode/skills/ultracave/SKILL.md` | Token-saving chat voice |
| `.opencode/skills/rtk/SKILL.md` | Token-saving shell output via RTK (`rtk git diff`, `rtk task ... test`) |
| `.opencode/skills/graphify/SKILL.md` | Read-only code graph lookups (`graphify def/callers/affected/tests --graph <path>`) |
| `<absolute-git-dir>/graphify/graphify-out/graph.json` | Local code graph built by the installer or orchestrator (never committed) |
