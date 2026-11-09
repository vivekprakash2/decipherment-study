#!/usr/bin/env bash
# Fetch the third-party repos listed in third_party/MANIFEST.tsv at their pinned commits, then apply our patches.
# Safe to re-run. Needs network access to GitHub. Works on macOS and Linux.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TP="$ROOT/third_party"

while IFS=$'\t' read -r name url sha subs note; do
  [[ -z "${name:-}" || "$name" == \#* ]] && continue
  dir="$TP/$name"
  if [[ ! -d "$dir/.git" ]]; then
    git init -q "$dir"
    git -C "$dir" remote add origin "$url"
  fi
  if [[ "$(git -C "$dir" rev-parse HEAD 2>/dev/null || true)" != "$sha" ]]; then
    echo "fetching $name @ ${sha:0:8}"
    git -C "$dir" fetch -q --depth 1 origin "$sha"
    git -C "$dir" checkout -q -f --detach FETCH_HEAD
  else
    echo "$name already at ${sha:0:8}"
  fi
  if [[ "$subs" == "yes" ]]; then
    git -C "$dir" submodule update -q --init --depth 1
  fi
done < "$TP/MANIFEST.tsv"

apply_patch() {  # apply_patch <repo dir> <patch file>
  if git -C "$1" apply -R --check "$2" 2>/dev/null; then
    echo "patch already applied: $(basename "$2")"
  else
    git -C "$1" apply "$2"
    echo "applied patch: $(basename "$2")"
  fi
}
apply_patch "$TP/NeuroDecipher" "$ROOT/patches/neurodecipher-cpu-lengths.patch"
apply_patch "$TP/NeuroDecipher/dev_misc" "$ROOT/patches/dev_misc-lazy-tensorflow.patch"
