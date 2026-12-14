#!/usr/bin/env bash
# One-line installer for the OceanView OpenCode kit (Story Flow workflow).
#
#   curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash
#
# Run the same line again to update. Extra flags are passed to opencode/install.sh:
#   curl -fsSL .../install.sh | bash -s -- --check
#   curl -fsSL .../install.sh | bash -s -- --uninstall
#   curl -fsSL .../install.sh | bash -s -- --repo /path/to/oceanview_amazonconnect
#
# Environment overrides: KIT_REPO (owner/name), KIT_REF (branch or tag).
set -euo pipefail

KIT_REPO="${KIT_REPO:-chinnaraosatyam/oceanview-skills}"
KIT_REF="${KIT_REF:-main}"
ARGS=("$@")
[[ ${#ARGS[@]} -gt 0 ]] || ARGS=(--global)

for bin in curl tar; do
  command -v "$bin" >/dev/null 2>&1 || { echo "[fail] $bin is required" >&2; exit 1; }
done
command -v opencode >/dev/null 2>&1 || {
  echo "[fail] OpenCode is not installed. Install it first: https://opencode.ai/docs/" >&2
  exit 1
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "[kit] Resolving $KIT_REPO@$KIT_REF"
SHA="$(curl -fsSL "https://api.github.com/repos/$KIT_REPO/commits/$KIT_REF" | python3 -c 'import json,sys; print(json.load(sys.stdin)["sha"])' 2>/dev/null)" || {
  echo "[fail] Cannot resolve immutable commit for $KIT_REPO@$KIT_REF" >&2; exit 1;
}
echo "[kit] Downloading $KIT_REPO@$SHA"
curl -fsSL "https://codeload.github.com/$KIT_REPO/tar.gz/$SHA" | tar -xz -C "$TMP"
KIT_DIR="$(find "$TMP" -mindepth 2 -maxdepth 2 -type d -name opencode | head -n1)"
[[ -n "$KIT_DIR" && -f "$KIT_DIR/install.sh" ]] || { echo "[fail] opencode/install.sh not found in download" >&2; exit 1; }

export KIT_VERSION="${KIT_REF}@${SHA}"
export KIT_SOURCE="https://github.com/$KIT_REPO"

bash "$KIT_DIR/install.sh" "${ARGS[@]}"
