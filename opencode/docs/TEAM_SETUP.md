# Team Setup: OceanView OpenCode Kit (Story Flow)

This guide sets up the Story Flow workflow (`/story OCEAN-1234`) and its agents, commands, and skills on a new machine. It takes about 10 minutes.

## 1. Prerequisites

| Tool | Why | Check |
|---|---|---|
| OpenCode v2.3+ | Runs the agents | `opencode --version` |
| GitHub Copilot subscription with access to the models below | Every step runs on a `github-copilot/*` model | `/models` in OpenCode |
| Git with SSH access to `otto-ec/oceanview_amazonconnect` | Branch and push | `git ls-remote origin` |
| A local clone named `oceanview_amazonconnect` (any path) | The agents find the repository by its name | — |
| `task` (go-task), `terraform`, `python3`, Poetry | Lint, type check, tests, `terraform fmt` | `task --version` |
| Jira account on `otto-eg.atlassian.net` | Atlassian MCP sign-in | — |
| GitHub personal access token (PAT) | GitHub MCP server for draft PRs | see step 4 |
| `uv` or `pipx` (optional) | The installer uses it to install the `graphify` code-graph CLI | `uv --version` |

Models used, which must be enabled for your Copilot seat: `claude-opus-5.5` (planning and coding), `claude-sonnet-5.5`, `gpt-6.2-sol`, and `mai-code-2` (analysis, reviews, checks, orchestration), `claude-haiku-5.5`, `mai-code-2-flash`, and `gpt-6-luna` (mechanical steps). Optional: install [RTK](https://github.com/rtk-ai/rtk) for compact shell output; the `rtk` skill falls back to plain commands when it is missing. If a model is missing, the workflow asks which model to use instead. You can also change the model table in `agents/story-flow.md`.

Optional: [Graphify](https://github.com/Graphify-Labs/graphify) (PyPI `graphifyy`, command `graphify`) builds a local, code-only graph of the repository so agents look up definitions, callers, and impact instead of reading many files. The installer installs it with `uv` or `pipx`; without it the workflow falls back to `grep`.

## 2. Install with one command

Run this in a terminal (Linux, macOS, or WSL):

```bash
curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash
```

On Windows, download [`install-wsl.cmd`](https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install-wsl.cmd) and double-click it. It runs the same command inside WSL.

The installer does the following:
1. Downloads the latest kit from GitHub. You do not need git or SSH for this.
2. Copies the agents, commands, skills, and docs to `~/.config/opencode/`. Existing files that differ are backed up as `*.bak.<timestamp>`.
3. Adds the `atlassian` and `github` MCP servers to your global OpenCode config, unless they are already configured.
4. Checks the required tools and reports anything that is missing.
5. Installs the `graphify` CLI (`uv tool install "graphifyy[terraform]"`, or `pipx`) unless it is already installed or you pass `--no-graphify`.
6. Records the installed version in `~/.config/opencode/.oceanview-kit`.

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

> **Note.** If you use `--repo`, the project config is loaded after your global config, so its `github` entry replaces any personal `github` MCP setup. Set the token from step 4 and it works the same way.

## 4. Sign in to the MCP servers

**Atlassian (Jira).** The workflow writes through the Atlassian MCP server (OAuth). `acli` is optional: the Story Flow CLI uses it only for read-only checks and an explicitly approved comment fallback.
1. Open OpenCode inside your `oceanview_amazonconnect` checkout.
2. Run `/mcps`, select `atlassian`, and sign in in the browser.
3. Check that `opencode mcp list` shows `✓ atlassian connected`.

**GitHub (draft PRs).**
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

Other commands: `/story OCEAN-1234 from=7` (resume), `only=9` (checks only), `release=v9`, and `REPO=/other/path/oceanview_amazonconnect`. Each run records its progress in `docs/<KEY>/workflow-state.md` inside the repository.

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
| Docs | `story-workflow.md`, `story-workflow.html`, `TEAM_SETUP.md` |
