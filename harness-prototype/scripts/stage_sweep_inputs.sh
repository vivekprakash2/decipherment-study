#!/usr/bin/env bash
# Copy the Gothic files that the train-small, score-full sweeps need into data/raw/gothic/ and check their checksums:
# the four cognate files (noisy, small pairs-only, full noisy, and the 866-pair reference), size_text/ (40 files of the Gothic size sweep) and
# relatedness/ (24 files of the relatedness sweep). The Ugaritic files come from scripts/prepare_data.sh.
#
#   cd harness-prototype && bash scripts/stage_sweep_inputs.sh
#   TEAM_REPO=~/scratch/decipherment-study bash scripts/stage_sweep_inputs.sh    # this folder is a separate clone of the harness
#   bash scripts/stage_sweep_inputs.sh --check                                    # only check the files already in data/raw/gothic
#
# TEAM_REPO is a clone of the team repo (default: the parent folder, where this folder sits next to gothic-dataset/). The files are read from
# $TEAM_REPO/gothic-dataset/out, so the pull request that adds them (gothic-running-text) must be merged or checked out there.
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=data/raw/gothic
TEAM="${TEAM_REPO:-..}"
SRC="$TEAM/gothic-dataset/out"
mkdir -p "$DEST/size_text" "$DEST/relatedness"

if [ "${1:-}" != "--check" ]; then
  [ -d "$SRC/size_text" ] && [ -d "$SRC/relatedness" ] || { echo "missing $SRC/size_text or $SRC/relatedness (check out or merge the gothic-running-text branch of the team repo)" >&2; exit 1; }
  for f in got-non.lemma.noisy.cog got-non.lemma.small_pairs_only.cog got-non.lemma.full_noisy.cog got-non.lemma.pairs_only.cog; do
    cp "$SRC/$f" "$DEST/$f"
  done
  cp "$SRC"/size_text/*.cog "$DEST/size_text/"
  cp "$SRC"/relatedness/*.cog "$DEST/relatedness/"
fi

cd data
if command -v sha256sum >/dev/null; then sha256sum -c GOTHIC_SWEEP_CHECKSUMS.sha256; else shasum -a 256 -c GOTHIC_SWEEP_CHECKSUMS.sha256; fi
