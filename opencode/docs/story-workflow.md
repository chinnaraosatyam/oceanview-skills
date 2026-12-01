# Story Flow: 13-Step Jira Story Workflow

This workflow takes one Jira story in `oceanview_amazonconnect` from gap analysis to a reviewed draft pull request and a comment on the story. A primary orchestrator agent, `story-flow`, hands each step to a specialised subagent, and each step runs on its own model. Jira is accessed only through the Atlassian MCP server, and GitHub only through the GitHub MCP server.

```
/story OCEAN-1234 [REPO=<path>] [from=<n>] [only=<n>] [release=vN] [review-rounds=4]
```

A visual version of this guide is in [`story-workflow.html`](./story-workflow.html). Open it in a browser.

## Flow

```mermaid
flowchart TD
    START([/story OCEAN-xxxx]):::start --> S1

    subgraph DISCOVER[" 1 · Discover "]
        S1["1 · Identify gaps<br/><small>subtask-planner · gemini-4-argon</small>"]
        Q1{{"Ask user<br/>every gap"}}:::ask
        S2["2 · Plan subtasks [A]→[B]→[C]<br/><small>subtask-planner · claude-sonnet-5.5</small>"]
        G3{{"⛔ Create in Jira?"}}:::gate
        S3["3 · Create subtasks + Blocks links<br/><small>story-jira · claude-haiku-5.5</small>"]
        S1 --> Q1 --> S2 --> G3 -->|Create| S3
    end

    subgraph PREPARE[" 2 · Prepare "]
        G4{{"⛔ Confirm branch name"}}:::gate
        S4["4 · feature/OCEAN-xxxx-name<br/>from latest origin/release/vN<br/><small>story-git · mai-code-2-flash</small>"]
        S5["5 · Plan the story<br/><small>story-planner · kimi-k3</small>"]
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
        S7["7 · Implement<br/><small>story-implementer · claude-opus-5.5</small>"]
        S8["8 · Review vs project + components<br/><small>code-review L3 · gpt-6.1-sol</small>"]
        S7 --> S8
    end

    subgraph SHIP[" 4 · Ship "]
        G9{{"⛔ Push + draft PR?"}}:::gate
        S9["9 · Commit, push, draft PR → release/vN<br/><small>story-git · gpt-6-luna</small>"]
        S10["10 · Format · lint · type-check · tests · terraform fmt<br/><small>lambda-check · gpt-5.3-codex</small>"]
        G9 --> S9 --> S10
    end

    subgraph HARDEN[" 5 · Harden "]
        S11["11 · Review round r of 4<br/><small>code-review · gpt-6.1-terra</small>"]
        F11{{"Bugs / errors?"}}:::ask
        FX["Fix → re-check → push<br/><small>story-implementer · claude-opus-5.5</small>"]
        S11 --> F11
        F11 -->|yes| FX --> S11
    end

    subgraph CLOSE[" 6 · Close "]
        G12{{"⛔ Post comment?"}}:::gate
        S12["12 · Comment PR link on story<br/><small>story-jira · gemini-3.8-flash</small>"]
        S13["13 · Wrap-up report<br/><small>story-flow · mai-code-2</small>"]
        G12 --> S12 --> S13
    end

    S3 --> G4
    G3 -->|Skip| G4
    S6 --> S7
    S8 -->|fix chosen findings| S7
    S8 --> G9
    S10 --> S11
    F11 -->|"no / 4 rounds done"| G12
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
| 1 | Discover | Identify gaps in the story | `subtask-planner` (`mode=gaps`) | `gemini-4-argon` | `docs/<KEY>/gaps.md` | Questions |
| 2 | Discover | Plan the subtask split (`[A]`→`[B]`→`[C]`, C4 diagram) | `subtask-planner` | `claude-sonnet-5.5` | `docs/<KEY>/plan.md`, `subtasks/*.md` | — |
| 3 | Discover | Create subtasks and Blocks links in Jira | `story-jira` | `claude-haiku-5.5` | Subtask keys | ⛔ Create in Jira |
| 4 | Prepare | Create `feature/OCEAN-xxxx-name` from the latest `origin/release/vN` | `story-git` | `mai-code-2-flash` | Feature branch | ⛔ Confirm name |
| 5 | Prepare | Plan the story and ask every open question | `story-planner` | `kimi-k3` | Draft plan and questions | Questions |
| 6 | Prepare | Confirm and save the plan | `story-flow` | `mai-code-2` | `docs/plans/<KEY>-plan.md` | ⛔ Confirm |
| 7 | Build | Implement the plan with tests | `story-implementer` | `claude-opus-5.5` | Code and tests | — |
| 8 | Build | Review against the project and its components (level 3) | `code-review` | `gpt-6.1-sol` | `docs/reports/*.html` | Pick fixes |
| 9 | Ship | Commit, push, and open a draft PR to `release/vN` | `story-git` | `gpt-6-luna` | PR URL | ⛔ Push + PR |
| 10 | Ship | Format, lint, type check, tests, and `terraform fmt` | `lambda-check` | `gpt-5.3-codex` | Checks table | — |
| 11 | Harden | Review loop of 4 rounds: review, fix, re-check, push | `code-review` + `story-implementer` | `gpt-6.1-terra` / `claude-opus-5.5` | Round table | — |
| 12 | Close | Comment the PR link on the story | `story-jira` | `gemini-3.8-flash` | Jira comment | ⛔ Post |
| 13 | Close | Wrap-up report and final state | `story-flow` | `mai-code-2` | `docs/<KEY>/workflow-state.md` | — |

## Step details

1. **Identify gaps.** The planner reads the story, its epic, and every linked story through the Atlassian MCP server, then scans the repository. It lists gaps, risks, and assumptions. You answer each one; nothing is assumed.
2. **Plan subtasks.** The planner splits the story into ordered, independently deliverable subtasks. Each subtask has a product description, a tech spec, a pattern reference, and acceptance criteria. The plan includes a C4 diagram, and duplicates of existing subtasks are flagged.
3. **Create subtasks.** You see the exact summaries, links, parent, and issue type. Only after you choose **Create in Jira** are the subtasks created, linked, and verified. Subtasks that already exist are skipped.
4. **Feature branch.** You confirm the name `feature/OCEAN-xxxx-short-name`. The base is the highest `origin/release/vN`, compared numerically. The step stops if there are uncommitted changes or the branch already exists.
5. **Plan the story.** The planner follows the repository instructions and workflows, and every step references an existing pattern. Every unconfirmed value becomes a question with concrete options. The loop repeats until no questions remain open.
6. **Confirm and save.** You review the goal, success criteria, out-of-scope items, risks, and steps, then choose **Confirm**, **Edit**, or **Cancel**. The approved plan is saved with checkboxes.
7. **Implement.** The implementer works step by step, using the repository workflows and instructions. It adds tests and formats each touched package. It never commits or pushes.
8. **Review against the project.** A level-3 local review checks the touched packages, their Terraform, and shared code against the release branch. You pick which findings are fixed.
9. **Push and draft PR.** You approve the commit message and files. The branch is then pushed, and a draft PR is created with the repository's PR template.
10. **Basic checks.** Each touched package goes through format, lint, type check, tests (with coverage), and `terraform fmt -check`. Minimal fixes are pushed automatically.
11. **Review loop (4 rounds).** Each round reviews the branch, fixes bugs and errors, re-checks, and pushes. The loop stops early after two clean rounds in a row.
12. **Jira comment.** You approve the comment text before it is posted. It contains the PR link, branch, subtasks, check and review summary, and open items.
13. **Wrap-up.** The orchestrator prints the final state table, the PR URL, the subtask keys, the check and review tables, any open items, and the next command.

## Run and resume

| Command | Effect |
|---|---|
| `/story OCEAN-1234` | Runs all 13 steps, or resumes from the last unfinished step. |
| `/story OCEAN-1234 from=7` | Resumes at step 7. |
| `/story OCEAN-1234 only=10` | Runs only step 10. |
| `/story OCEAN-1234 release=v9` | Forces the base release branch. |
| `/story OCEAN-1234 REPO=/any/path/oceanview_amazonconnect` | Sets the repository path. The name is fixed, but the path is generic. |
| `/ultracave` | Turns on the ultra-caveman chat voice in any session. |

## Safety rules

- Jira is accessed only through the Atlassian MCP server, never `acli`. Sign in via `/mcps` → `atlassian`.
- GitHub is accessed only through the GitHub MCP server, never `gh`.
- Force-push, merge, rebase, `terraform apply`, and AWS calls are blocked by agent permissions.
- Existing Jira issues are never edited, transitioned, assigned, or deleted.
- If a step fails, the workflow stops, records the error in the state file, and asks **Retry**, **Skip**, or **Stop**.
- Chat uses `ultracave` to save tokens. Files, commits, PRs, and Jira text are always in normal prose.

## Files

| Location | Purpose |
|---|---|
| `.opencode/commands/story.md` | `/story` command |
| `.opencode/agents/story-flow.md` | Orchestrator, which also runs steps 6 and 13 |
| `.opencode/agents/subtask-planner.md` | Steps 1–2 |
| `.opencode/agents/story-jira.md` | Steps 3 and 12 |
| `.opencode/agents/story-git.md` | Steps 4 and 9, plus pushing fixes |
| `.opencode/agents/story-planner.md` | Step 5 |
| `.opencode/agents/story-implementer.md` | Step 7 and the fixes in steps 8 and 11 |
| `.opencode/agents/code-review.md` | Steps 8 and 11 |
| `.opencode/agents/lambda-check.md` | Step 10 |
| `.opencode/skills/ultracave/SKILL.md` | Token-saving chat voice |
