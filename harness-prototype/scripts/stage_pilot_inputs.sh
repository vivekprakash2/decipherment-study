#!/usr/bin/env bash
# Copy the cognate files that tasks 0-8 and 108-110 of the all-axes pilot grid need into data/raw/gothic/ and check their checksums.
#
#   cd harness-prototype && git fetch origin && bash scripts/stage_pilot_inputs.sh
#   TEAM_REPO=~/scratch/decipherment-study bash scripts/stage_pilot_inputs.sh   # this folder is a separate clone of the harness
#   bash scripts/stage_pilot_inputs.sh --check                                   # only check files already in data/raw/gothic
#
# TEAM_REPO is a clone of the team repo (default: the parent folder, where this folder sits next to gothic-dataset/ and
# finnish-control/). The Gothic files are read from $TEAM_REPO/gothic-dataset/out when that folder exists, else from the
# origin/gothic-dataset branch of that clone.
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=data/raw/gothic
mkdir -p "$DEST"
TEAM="${TEAM_REPO:-..}"

copy_inputs() {
  for f in got-pgmc.common.single.pairs_only.cog got-non.common.single.pairs_only.cog got-ang.common.single.pairs_only.cog; do
    if [ -f "$TEAM/gothic-dataset/out/$f" ]; then
      cp "$TEAM/gothic-dataset/out/$f" "$DEST/$f"
    else
      git -C "$TEAM" show "origin/gothic-dataset:gothic-dataset/out/$f" > "$DEST/$f"
    fi
  done
  for seed in 1 2 3; do
    f="got-fin.control.seed$seed.cog"
    [ -f "$TEAM/finnish-control/out/$f" ] || { echo "missing $TEAM/finnish-control/out/$f (check out the harness-prototype branch of the team repo)" >&2; exit 1; }
    cp "$TEAM/finnish-control/out/$f" "$DEST/$f"
  done
}
[ "${1:-}" = "--check" ] || copy_inputs

cd "$DEST"
cat > SHA256SUMS.pilot <<'EOF'
98296d6c49604291333bf3676cf06958646d923ffb309e2845b5bd2697ac9bb4  got-ang.common.single.pairs_only.cog
b15aff826eed424ae32c35f6dd6a928b7b7a9ce9911ddecc273adcf8a735289d  got-non.common.single.pairs_only.cog
67fc805be5fbd072c7dec5d9cfa57b99ac17ef8bb9da051355b2064b305af338  got-pgmc.common.single.pairs_only.cog
8a7b71a050bba8a6cbb7fa86d1d2a26df5524caa9c5feb6557e61fcd9b6ac1f4  got-fin.control.seed1.cog
12fc0817a6434931aa8ce2c5a361930f78b95742f3084d8b0461d6a11374c33d  got-fin.control.seed2.cog
526d0ee84eafc298a4274db331ec6221323fd16bd9445c72d839334810e3f8e5  got-fin.control.seed3.cog
EOF
if command -v sha256sum >/dev/null; then sha256sum -c SHA256SUMS.pilot; else shasum -a 256 -c SHA256SUMS.pilot; fi
