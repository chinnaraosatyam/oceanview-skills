#!/usr/bin/env bash
# Installs the OceanView OpenCode kit (Story Flow workflow, agents, commands, skills).
#
# Usage:
#   ./install.sh --global                      # for you, every project (~/.config/opencode)
#   ./install.sh --repo /path/to/oceanview_amazonconnect   # project-local (<repo>/.opencode)
#   ./install.sh --check                       # only verify prerequisites and MCP status
#   ./install.sh --uninstall                   # remove the kit from ~/.config/opencode
#   add --no-graphify to skip installing Graphify and building the code graph
#
# Existing files that differ are backed up as <file>.bak.<timestamp> before being replaced.
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TS="$(date +%Y%m%d%H%M%S)"
MODE=""
TARGET=""
NO_GRAPHIFY=0
GRAPHIFY_PKG="graphifyy[terraform]"   # official PyPI package (double y); terraform extra for .tf files

AGENTS=(story-flow story-jira story-git story-planner story-implementer subtask-planner code-review lambda-check ticket jira-subtask-writer)
COMMANDS=(story story-plan story-build story-ship ultracave ticket plan-ticket implement-ticket check code-review)
SKILLS=(ultracave caveman rtk oceanview-repo-rules c4-diagrams jira graphify)
TOOLS=(story-flow)   # deterministic helper CLIs, installed to <base>/tools/<name>

info() { printf '\033[1;34m[kit]\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m[ ok]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[fail]\033[0m %s\n' "$*" >&2; exit 1; }

usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --global) MODE=global; shift ;;
    --repo)   MODE=repo; TARGET="${2:-}"; shift 2 || usage 1 ;;
    --check)  MODE=check; shift ;;
    --uninstall) MODE=uninstall; shift ;;
    --no-graphify) NO_GRAPHIFY=1; shift ;;
    -h|--help) usage 0 ;;
    *) usage 1 ;;
  esac
done
[[ -n "$MODE" ]] || usage 1

check_prereqs() {
  info "Checking prerequisites"
  local missing=0
  for bin in opencode git task terraform python3 rtk; do
    if command -v "$bin" >/dev/null 2>&1; then ok "$bin found"; else warn "$bin not found"; missing=1; fi
  done
  [[ $missing -eq 0 ]] || warn "Install the missing tools before running /story (see docs/TEAM_SETUP.md)."
  if command -v graphify >/dev/null 2>&1; then ok "graphify found (optional code graph)"
  else warn "graphify not found (optional; Story Flow falls back to grep). Install: uv tool install \"$GRAPHIFY_PKG\""; fi
}

install_graphify() {
  [[ $NO_GRAPHIFY -eq 1 ]] && { info "Skipping graphify (--no-graphify)"; return; }
  if command -v graphify >/dev/null 2>&1; then ok "graphify already installed"; return; fi
  info "Installing graphify CLI ($GRAPHIFY_PKG) for the Story Flow code graph"
  if command -v uv >/dev/null 2>&1; then
    uv tool install "$GRAPHIFY_PKG" && ok "graphify installed with uv" \
      || { warn "uv tool install failed; Story Flow works without graphify."; return; }
  elif command -v pipx >/dev/null 2>&1; then
    pipx install "$GRAPHIFY_PKG" && ok "graphify installed with pipx" \
      || { warn "pipx install failed; Story Flow works without graphify."; return; }
  else
    warn "Neither uv nor pipx found. Install uv (curl -LsSf https://astral.sh/uv/install.sh | sh), then: uv tool install \"$GRAPHIFY_PKG\""
    return
  fi
  command -v graphify >/dev/null 2>&1 || warn "graphify is not on PATH yet. Run: uv tool update-shell (or pipx ensurepath), then open a new shell."
}

build_graph() { # repo root; best-effort, local code only
  local repo="$1" gitdir output
  [[ $NO_GRAPHIFY -eq 1 ]] && { info "Skipping code graph (--no-graphify)"; return 0; }
  if ! command -v graphify >/dev/null 2>&1; then
    warn "Graphify is not on PATH; Story Flow will use normal search until it is available."
    return 0
  fi
  if ! gitdir="$(git -C "$repo" rev-parse --absolute-git-dir 2>/dev/null)"; then
    warn "Cannot resolve the git directory; skipping code graph."
    return 0
  fi
  output="$gitdir/graphify"
  info "Building local code-only graph for $repo"
  if (cd "$repo" && graphify extract "$repo" --code-only --out "$output") && [[ -f "$output/graphify-out/graph.json" ]]; then
    ok "Code graph ready: $output/graphify-out/graph.json"
  else
    warn "Code graph build failed or produced no graph.json; Story Flow will retry or use normal search."
  fi
}

copy_file() { # src dst
  local src="$1" dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [[ -f "$dst" ]] && ! cmp -s "$src" "$dst"; then
    cp "$dst" "$dst.bak.$TS"
    warn "backed up $(basename "$dst") -> $(basename "$dst").bak.$TS"
  fi
  cp "$src" "$dst"
}

copy_dir() { # src dst
  local src="$1" dst="$2" f rel
  while IFS= read -r -d '' f; do
    rel="${f#"$src"/}"
    copy_file "$f" "$dst/$rel"
  done < <(find "$src" -type f ! -name '*:Zone.Identifier' ! -name '*.pyc' ! -path '*/__pycache__/*' -print0)
}

install_into() { # base dir
  local base="$1"
  info "Installing into $base"
  for a in "${AGENTS[@]}";   do [[ -f "$KIT_DIR/agents/$a.md"   ]] && copy_file "$KIT_DIR/agents/$a.md"   "$base/agents/$a.md"   || warn "agent $a missing in kit"; done
  for c in "${COMMANDS[@]}"; do [[ -f "$KIT_DIR/commands/$c.md" ]] && copy_file "$KIT_DIR/commands/$c.md" "$base/commands/$c.md" || warn "command $c missing in kit"; done
  for s in "${SKILLS[@]}";   do [[ -d "$KIT_DIR/skills/$s"      ]] && copy_dir  "$KIT_DIR/skills/$s"      "$base/skills/$s"      || warn "skill $s missing in kit"; done
  for t in "${TOOLS[@]}";    do [[ -d "$KIT_DIR/tools/$t"       ]] && copy_dir  "$KIT_DIR/tools/$t"       "$base/tools/$t"       || warn "tool $t missing in kit"; done
  chmod +x "$base/tools/story-flow/story_flow.py" 2>/dev/null || true
  [[ -d "$KIT_DIR/docs" ]] && copy_dir "$KIT_DIR/docs" "$base/docs"
  printf 'version=%s\ninstalled=%s\nsource=%s\n' "${KIT_VERSION:-local}" "$TS" "${KIT_SOURCE:-$KIT_DIR}" > "$base/.oceanview-kit"
  ok "Copied ${#AGENTS[@]} agents, ${#COMMANDS[@]} commands, ${#SKILLS[@]} skills, ${#TOOLS[@]} tools, docs"
}

has_mcp() { opencode mcp list 2>/dev/null | grep -qw "$1"; }

setup_mcp_global() {
  info "Configuring MCP servers (global)"
  if has_mcp atlassian; then ok "atlassian MCP already configured"
  else opencode mcp add atlassian --global --url https://mcp.atlassian.com/v2/mcp && ok "atlassian MCP added"; fi
  if has_mcp github; then ok "github MCP already configured"
  else
    opencode mcp add github --global --url https://api.githubcopilot.com/mcp/ \
      --header 'Authorization=Bearer {env:GITHUB_PERSONAL_ACCESS_TOKEN}' && ok "github MCP added"
  fi
}

write_repo_config() { # repo/.opencode
  local cfg="$1/opencode.jsonc"
  if [[ -f "$cfg" || -f "$1/opencode.json" ]]; then
    local existing="$1/opencode.jsonc"
    [[ -f "$existing" ]] || existing="$1/opencode.json"
    if grep -q 'atlassian' "$existing" && grep -q 'github' "$existing"; then
      ok "$existing already defines atlassian and github"
    else
      die "$existing exists but is missing atlassian/github MCP configuration"
    fi
    return
  fi
  cat > "$cfg" <<'JSON'
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      // Server names must stay "atlassian" and "github": agent permissions match atlassian_* and github_*.
      "atlassian": { "type": "remote", "url": "https://mcp.atlassian.com/v2/mcp" },
      "github": {
        "type": "remote",
        "url": "https://api.githubcopilot.com/mcp/",
        "headers": { "Authorization": "Bearer {env:GITHUB_PERSONAL_ACCESS_TOKEN}" }
      }
    }
  }
}
JSON
  ok "wrote $cfg"
}

mcp_status() {
  info "MCP status"
  (cd "${TARGET:-$PWD}" && opencode mcp list 2>&1) | grep -E 'atlassian|github' || warn "atlassian/github MCP not listed"
  [[ -n "${GITHUB_PERSONAL_ACCESS_TOKEN:-}" ]] && ok "GITHUB_PERSONAL_ACCESS_TOKEN is set" \
    || warn "GITHUB_PERSONAL_ACCESS_TOKEN is not set (needed for draft PRs). See docs/TEAM_SETUP.md."
}

uninstall_from() { # base dir
  local base="$1" a c s
  [[ -f "$base/.oceanview-kit" ]] || die "No OceanView kit found in $base"
  for a in "${AGENTS[@]}";   do rm -f "$base/agents/$a.md"; done
  for c in "${COMMANDS[@]}"; do rm -f "$base/commands/$c.md"; done
  for s in "${SKILLS[@]}";   do rm -rf "${base:?}/skills/$s"; done
  for t in "${TOOLS[@]}";    do rm -rf "${base:?}/tools/$t"; done
  rm -f "$base/docs/story-workflow.md" "$base/docs/story-workflow.html" "$base/docs/TEAM_SETUP.md" "$base/.oceanview-kit"
  ok "Removed the kit from $base. MCP servers were left configured."
}

if [[ "$MODE" == uninstall ]]; then
  uninstall_from "${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
  exit 0
fi

check_prereqs

case "$MODE" in
  global)
    install_into "${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
    setup_mcp_global
    install_graphify
    if [[ $NO_GRAPHIFY -eq 1 ]]; then
      info "Skipping code graph (--no-graphify)"
    elif GRAPH_REPO="$(git -C "$PWD" rev-parse --show-toplevel 2>/dev/null)" && [[ "$(basename "$GRAPH_REPO")" == "oceanview_amazonconnect" ]]; then
      build_graph "$GRAPH_REPO"
    else
      warn "Not inside an oceanview_amazonconnect checkout; install from that checkout to build its graph now. Story Flow will build it on its first run."
    fi
    ;;
  repo)
    [[ -n "$TARGET" && -d "$TARGET" ]] || die "--repo needs the path to a git checkout of oceanview_amazonconnect"
    TARGET="$(cd "$TARGET" && pwd -P)"
    REPO_TOP="$(git -C "$TARGET" rev-parse --show-toplevel 2>/dev/null)" || die "--repo needs the root of a git checkout"
    [[ "$TARGET" == "$(cd "$REPO_TOP" && pwd -P)" ]] || die "--repo must point to the checkout root, not a subdirectory"
    [[ "$(basename "$TARGET")" == "oceanview_amazonconnect" ]] || warn "repo folder is not named oceanview_amazonconnect"
    install_into "$TARGET/.opencode"
    write_repo_config "$TARGET/.opencode"
    install_graphify
    build_graph "$TARGET"
    ;;
  check) ;;
esac

mcp_status
cat <<'EOF'

Next steps:
  1. Open OpenCode inside your oceanview_amazonconnect checkout.
  2. Run /mcps, select "atlassian", and sign in (OAuth in the browser).
  3. Export GITHUB_PERSONAL_ACCESS_TOKEN in your shell profile (repo scope, SSO-authorised for otto-ec).
  4. Run: /story OCEAN-1234
EOF
