#!/usr/bin/env bash
# Copy the running-text files the segmentation sweep reads into data/raw/text/ and check their checksums:
# Ugaritic (Copenhagen Ugaritic Corpus, matched to the cognate list) and the Gothic lemma text (UD Gothic-PROIEL).
#
#   cd harness-prototype && bash scripts/stage_text_inputs.sh
#   TEAM_REPO=~/scratch/decipherment-study bash scripts/stage_text_inputs.sh    # this folder is a separate clone of the harness
#   bash scripts/stage_text_inputs.sh --check                                    # only check the files already in data/raw/text
#
# TEAM_REPO is a clone of the team repo (default: the parent folder, where this folder sits next to ugaritic-corpus/ and gothic-dataset/).
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=data/raw/text
TEAM="${TEAM_REPO:-..}"
mkdir -p "$DEST"

if [ "${1:-}" != "--check" ]; then
  cp "$TEAM/ugaritic-corpus/out/uga_text.jsonl" "$DEST/uga_text.jsonl"
  cp "$TEAM/ugaritic-corpus/out/uga_text.known.txt" "$DEST/uga_text.known.txt"
  cp "$TEAM/gothic-dataset/out/got_text.lemma.jsonl" "$DEST/got_text.lemma.jsonl"
  cp "$TEAM/gothic-dataset/out/got_text.lemma.known.txt" "$DEST/got_text.lemma.known.txt"
fi

cd data
if command -v sha256sum >/dev/null; then sha256sum -c TEXT_CHECKSUMS.sha256; else shasum -a 256 -c TEXT_CHECKSUMS.sha256; fi
