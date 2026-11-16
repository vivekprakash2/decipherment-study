#!/usr/bin/env bash
# Copy the Ugaritic-Hebrew data from the pinned NeuroDecipher checkout into data/raw/ and verify checksums.
# Run scripts/fetch_third_party.sh first.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/third_party/NeuroDecipher/data"
DST="$ROOT/data/raw/ugaritic_hebrew"
mkdir -p "$DST"
for f in uga-heb.no_spe.cog uga-heb.small.no_spe.cog; do
  [[ -f "$SRC/$f" ]] || { echo "missing $SRC/$f. Run scripts/fetch_third_party.sh first." >&2; exit 1; }
  cp "$SRC/$f" "$DST/$f"
done
# The noiseless control: the small file with only its 221 true pairs.
python3 "$ROOT/scripts/make_pairs_only.py" --small "$DST/uga-heb.small.no_spe.cog" --out "$DST/uga-heb.small.pairs_only.cog"
cd "$ROOT/data"
if command -v sha256sum >/dev/null 2>&1; then sha256sum -c CHECKSUMS.sha256; else shasum -a 256 -c CHECKSUMS.sha256; fi
