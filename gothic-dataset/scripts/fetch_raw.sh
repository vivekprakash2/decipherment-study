#!/usr/bin/env bash
# Download the raw inputs for the Gothic-Old Norse dataset into raw/ and verify them. Safe to re-run.
#
#   bash scripts/fetch_raw.sh
#
# Wiktionary extracts come from kaikki.org (made with Wiktextract; please cite Ylonen, LREC 2022). kaikki marks these
# per-language files as deprecated and says they will be removed, so raw.sha256 records what we downloaded on 2026-10-23.
# If a checksum no longer matches, kaikki has regenerated the file: results may differ, so note it before rebuilding.
# The Gothic text is UD Gothic-PROIEL (CC BY-NC-SA 3.0), pinned to one commit.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAW="$HERE/raw"
UD_URL="https://github.com/UniversalDependencies/UD_Gothic-PROIEL.git"
UD_COMMIT="0505b6a9164fa03f42f306e91fd20399168a9753"
mkdir -p "$RAW"

download() {  # download <local name> <url>
  if [[ -f "$RAW/$1" ]]; then echo "have $1"; else echo "downloading $1"; curl -sSL --fail -o "$RAW/$1" "$2"; fi
}
download kaikki-Gothic.jsonl        "https://kaikki.org/dictionary/Gothic/kaikki.org-dictionary-Gothic.jsonl"
download kaikki-ProtoGermanic.jsonl "https://kaikki.org/dictionary/Proto-Germanic/kaikki.org-dictionary-ProtoGermanic.jsonl"
download kaikki-OldNorse.jsonl      "https://kaikki.org/dictionary/Old%20Norse/kaikki.org-dictionary-OldNorse.jsonl"
download kaikki-OldEnglish.jsonl    "https://kaikki.org/dictionary/Old%20English/kaikki.org-dictionary-OldEnglish.jsonl"
# Only measure_latin.py reads the Proto-Indo-European extract (12.6 MB, downloaded 2026-11-14).
download kaikki-ProtoIndoEuropean.jsonl "https://kaikki.org/dictionary/Proto-Indo-European/kaikki.org-dictionary-ProtoIndoEuropean.jsonl"

if [[ ! -d "$RAW/UD_Gothic-PROIEL/.git" ]]; then
  git init -q "$RAW/UD_Gothic-PROIEL"
  git -C "$RAW/UD_Gothic-PROIEL" remote add origin "$UD_URL"
fi
if [[ "$(git -C "$RAW/UD_Gothic-PROIEL" rev-parse HEAD 2>/dev/null || true)" != "$UD_COMMIT" ]]; then
  echo "fetching UD_Gothic-PROIEL @ ${UD_COMMIT:0:8}"
  git -C "$RAW/UD_Gothic-PROIEL" fetch -q --depth 1 origin "$UD_COMMIT"
  git -C "$RAW/UD_Gothic-PROIEL" checkout -q -f --detach FETCH_HEAD
else
  echo "have UD_Gothic-PROIEL @ ${UD_COMMIT:0:8}"
fi

cd "$RAW"
# Strip carriage returns: on Windows, git may check raw.sha256 out with CRLF line endings, and the checker would then look for
# file names ending in \r and report every file as missing.
if command -v sha256sum >/dev/null 2>&1; then tr -d '\r' < "$HERE/raw.sha256" | sha256sum -c -; else tr -d '\r' < "$HERE/raw.sha256" | shasum -a 256 -c -; fi
