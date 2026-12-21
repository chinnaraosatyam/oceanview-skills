# Team Setup: OceanView OpenCode Kit (Story Flow)

This guide sets up the Story Flow workflow (`/story OCEAN-1234`) and its agents, commands, and skills. Allow extra time for dependency installation, sign-in, and the initial code graph.

## 1. Before you run `install.sh`

### Required for the installer

- Use a Linux, macOS, or WSL terminal with Bash and permission to write to the chosen OpenCode configuration directory.
- Install OpenCode and verify `opencode --version`. The online installer also needs `curl`, `tar`, `find`, `mktemp`, and network access to GitHub. Review the installer and select a trusted version before running downloaded code.
- For a project-local install or an install-time graph, have a local Git checkout of `oceanview_amazonconnect` and Git on `PATH`. Use the checkout root with `--repo`. A global install builds a graph only when launched inside a checkout whose root directory is named `oceanview_amazonconnect`; use `--repo` for a differently named worktree.
- To let the installer install optional Graphify automatically, have `uv` or `pipx` available and network access to the package index. Alternatively install the official `graphifyy` CLI beforehand. `--no-graphify` skips both installation and graph building.

### Required before running a story

| Requirement | Verify / purpose |
|---|---|
| Git and a local `oceanview_amazonconnect` clone | From the checkout: `git --version` and `git ls-remote origin`. SSH or HTTPS access must allow the intended branch operations. |
| Python 3.11+ | `python3 --version`; required by the Story Flow helper CLI. Follow the project runtime requirements for Lambda development. |
| go-task, Terraform and Poetry | Run `task --version`, `terraform version`, and `poetry --version`; needed for package checks and dependencies. |
| GitHub Copilot access | Sign in and check `/models` in OpenCode. Required models are listed below. |
| Jira access | Access to `otto-eg.atlassian.net`; authenticate both the `atlassian` MCP and `acli` for approval-gated comments (section 4). |
| GitHub access and fine-grained PAT | Repository access plus the permissions in section 4 are needed for GitHub MCP and draft PRs. Never commit the token. |

Models used by the configured workflow: `claude-sonnet-5.5` (planning, coding, and routine fixes), `claude-opus-5.5` (exceptional fix escalation), `gpt-6.2-sol`, `mai-code-2` (reviews and orchestration), `claude-haiku-5.5`, `mai-code-2-flash`, and `gpt-6-luna` (mechanical steps). If a model is unavailable, the workflow asks for an alternative. Optional: [RTK](https://github.com/rtk-ai/rtk) compresses command output; the workflow falls back to plain commands when it is missing.

[Graphify](https://github.com/Graphify-Labs/graphify) is optional. Its local code-only graph helps agents locate code and dependencies; it does not replace source review. The installer can install the official `graphifyy[terraform]` package with `uv` or `pipx`. If unavailable or a graph build fails, Story Flow falls back to normal search.


## 2. Install with one command

To build the initial graph during a global install, first enter the project checkout, then run:

```bash
cd /path/to/oceanview_amazonconnect
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash
```

A global install from elsewhere still installs the kit, but skips the graph; Story Flow attempts to build it when a story starts. To install into a specific checkout and build its graph, use the `--repo` option in section 3.

On Windows, download [`install-wsl.cmd`](https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install-wsl.cmd) and double-click it. It runs the same command inside WSL.

The installer does the following:
1. Downloads the latest kit from GitHub. You do not need git or SSH for this.
2. Copies the agents, commands, skills, helper CLI, and docs to `~/.config/opencode/` and records the installed version in `.oceanview-kit`. Existing files that differ are backed up as `*.bak.<timestamp>`.
3. Adds the `atlassian` and `github` MCP servers to your global OpenCode config, unless they are already configured.
4. Checks the required tools and reports anything that is missing.
5. Installs the `graphify` CLI (`uv tool install "graphifyy[terraform]"`, or `pipx`) unless it is already installed or you pass `--no-graphify`.
6. If a target checkout is known and Graphify is on `PATH`, builds its code-only graph under `<absolute-git-dir>/graphify/graphify-out/graph.json`. This includes Git worktrees. A missing CLI or failed graph build produces a warning and does not fail installation; no graph is built with `--no-graphify`.

The graph can take time to build. Code-only extraction runs locally without a model; it does not index Jira or non-code documents. Story Flow refreshes the graph at the start of a run and after implementation, and falls back to search if it is unavailable.

## 3. Other install options

| Goal | Command |
|---|---|
| Update to the latest version | Run the same install command again. |
| Check the tools, MCP servers, and token only | `curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh \| bash -s -- --check` |
| Install into one repository checkout (`<repo>/.opencode/`) | `curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh \| bash -s -- --repo /path/to/oceanview_amazonconnect` |
| Pin a branch or tag | `curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh \| KIT_REF=v1.0.0 bash` |
| Uninstall (MCP servers stay configured) | `curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh \| bash -s -- --uninstall` |
| Install from a local clone | `git clone https://github.com/chinnaraosatyam/oceanview-skills && oceanview-skills/opencode/install.sh --global` |
| Install without graphify | `curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh \| bash -s -- --global --no-graphify` |

> **Note.** The MCP servers must be named exactly `atlassian` and `github`. The agent permissions match `atlassian_*` and `github_*`.

> **Note.** With `--repo`, existing project configuration is left unchanged. If the installer creates project configuration, its `github` entry takes precedence over a global entry for that checkout; set the token from section 4.

## 4. Sign in to the MCP servers

**Atlassian (Jira).** Step 1 planning context and approved comments use `acli`; subtask creation and other Jira reads may use Atlassian MCP (OAuth). Install `acli`, authenticate it for the same Jira site, and check `acli jira auth status` before starting a story.
1. Open OpenCode inside your `oceanview_amazonconnect` checkout.
2. Run `/mcps`, select `atlassian`, and sign in in the browser.
3. Check that `opencode mcp list` shows `✓ atlassian connected`.

**GitHub (draft PRs).** The current workflow uses GitHub MCP for PR creation. The proposed `gh`-based helper is not implemented, so installing `gh` is not a replacement for MCP configuration.
1. Create a fine-grained PAT at GitHub → Settings → Developer settings → Personal access tokens. Give it access to `otto-ec/oceanview_amazonconnect` with **Contents: Read and write** and **Pull requests: Read and write**. If the organisation uses SAML SSO, authorise the token for `otto-ec`.
2. Add it to your shell profile (`~/.bashrc` or `~/.zshrc`). Do not commit it:
   ```bash
   export GITHUB_PERSONAL_ACCESS_TOKEN="github_pat_..."
   ```
3. Open a new terminal and check that `opencode mcp list` shows `✓ github connected`.

## 5. Run it

```bash
cd /path/to/oceanview_amazonconnect
opencode
```

```
/story OCEAN-1234
```

Other commands: `/story OCEAN-1234 from=7` (resume), `only=9` (checks only), `release=v9`, and `REPO=/other/path/oceanview_amazonconnect`. Each run records canonical state in `docs/<KEY>/workflow-state.json` and generates `workflow-state.md` as a status dashboard. Do not edit the generated Markdown by hand. Existing Markdown-only state is not automatically migrated or overwritten; the helper stops so you can preserve it and decide how to resume.

The visual guide to all 13 steps is in `docs/story-workflow.html`. Open it in a browser.

## 6. Updating the kit

- **Teammates:** run the install command again. Changed files are backed up as `*.bak.<timestamp>`.
- **Maintainers:** change files under `opencode/` in the `oceanview-skills` repository and merge to `main`. The next install run picks up the change.

OpenCode reloads agents, commands, and skills automatically when the files change, so you do not need to restart it.

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `/story` is not listed | Check that `~/.config/opencode/commands/story.md` exists, then run `/reload`. |
| `atlassian` shows "needs authentication" | Run `/mcps`, select `atlassian`, and sign in again. |
| `github failed: Authorization header is badly formatted` | `GITHUB_PERSONAL_ACCESS_TOKEN` is not set in the shell that started OpenCode. Export it, then run `/reload`. |
| `github` fails with HTTP 401 or 403 | The token has expired, lacks the scopes above, or is not SSO-authorised for `otto-ec`. |
| A model is not available | Enable it in your Copilot settings, or change it in the model table in `agents/story-flow.md`. |
| "REPO not found" | Pass `REPO=/path/to/oceanview_amazonconnect`, or start OpenCode inside the repository. |
| `task`/`terraform` errors in steps 9-11 | Install the tools and the package dependencies (Poetry), as described in `docs/LAMBDA_DEVELOPMENT.md` in the repository. |
| `graphify not installed` warning | Optional. Run `uv tool install "graphifyy[terraform]"` (then `uv tool update-shell` if `graphify` is not on `PATH`). The workflow works without it. |

## What gets installed

| Type | Items |
|---|---|
| Agents | `story-flow` (orchestrator), `story-jira`, `story-git`, `story-planner`, `story-implementer`, `subtask-planner`, `code-review`, `lambda-check`, `ticket`, `jira-subtask-writer` |
| Commands | `/story`, `/ultracave`, `/ticket`, `/plan-ticket`, `/implement-ticket`, `/check`, `/code-review` |
| Skills | `ultracave`, `caveman`, `rtk`, `oceanview-repo-rules`, `c4-diagrams`, `jira`, `graphify` |
| Tools | `story-flow` (`story_flow.py`); the `graphify` CLI via `uv`/`pipx` (optional) |
| Docs | `story-workflow.md`, `story-workflow.html`, `DEVELOPER_WORKFLOW.md`, `DEVELOPER_WORKFLOW.html`, `TEAM_SETUP.md` |
