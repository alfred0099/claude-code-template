#!/usr/bin/env bash
# Pull template-owned files (listed in .claude/template-manifest.txt) into this project.
# Leaves changes unstaged so you can review them with `git diff` before committing.
#
# .claude/settings.json is merged, not replaced: the template's hooks and deny/ask rules are
# added and the project's own keys (allow rules, plugins, env) are kept. See scripts/merge_settings.py.
#
# SYNC_EXCLUDE="path other/path" leaves those manifest paths out, e.g. the decision gate workflow
# in a repo that doesn't use decision records yet.
set -eu
repo="${TEMPLATE_REPO:-https://github.com/alfred0099/claude-code-template}"
ref="${1:-main}"
exclude=" ${SYNC_EXCLUDE:-} "
root=$(git rev-parse --show-toplevel)
cd "$root"
git fetch --depth 1 "$repo" "$ref"
manifest=$(git show FETCH_HEAD:.claude/template-manifest.txt)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo "$manifest" | grep -vE '^\s*(#|$)' | while read -r path; do
  if [[ "$exclude" == *" $path "* ]]; then
    echo "skipped $path"
    continue
  fi
  if ! git cat-file -e "FETCH_HEAD:$path" 2>/dev/null; then
    echo "missing in template: $path"
    continue
  fi
  if [[ "$path" == ".claude/settings.json" ]]; then
    git show "FETCH_HEAD:$path" > "$tmp/settings.json"
    git show "FETCH_HEAD:scripts/merge_settings.py" > "$tmp/merge_settings.py"
    python3 -I "$tmp/merge_settings.py" "$tmp/settings.json" "$path"
    continue
  fi
  git checkout FETCH_HEAD -- "$path"
  git restore --staged -- "$path"
  echo "synced  $path"
done
git status --short
