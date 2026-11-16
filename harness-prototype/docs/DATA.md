# Data

Raw data is copied by `scripts/prepare_data.sh` from the pinned NeuroDecipher checkout into `data/raw/ugaritic_hebrew/`, and checked against `data/CHECKSUMS.sha256`. It is not committed. The upstream repo declares no license, so check before redistributing anything publicly.

Source of the Ugaritic–Hebrew files: Snyder, Barzilay and Knight (2010), via `j-luo93/NeuroDecipher`. The `no_spe` files have the morphological marker symbols removed.

## Format

NeuroDecipher `.cog`: tab-separated, one language per column, one cognate set per row, a header row (`uga-no_spe`, `heb-no_spe`). `_` means no word in that language, `|` separates several words in one cell. Latin transliteration in plain ASCII, with no non-ASCII characters, BOM, stray whitespace or empty cells.

## Audit (reproduce with `python scripts/audit_data.py data/raw/ugaritic_hebrew/uga-heb.no_spe.cog data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog`)

| | Paper (Luo 2019, Table 1) | `uga-heb.no_spe.cog` | `uga-heb.small.no_spe.cog` |
|---|---|---|---|
| Cognate rows | 2,214 | 2,214 | 221 |
| Ugaritic tokens | 7,353 | 7,267 (7,235 types) | 735 |
| Hebrew tokens | 41,263 | 39,635 (39,451 types) | 4,105 (4,103 types) |
| Symbols, Ugaritic / Hebrew | 30 / 23 | 30 / 23 | 30 / 23 |

- **Token counts are 1.2% (Ugaritic) and 3.9% (Hebrew) below the paper's.** Plausibly the `no_spe` cleanup, unconfirmed.
- **Scored items are fewer than cognate rows.** 32 Ugaritic words occur in two rows, so the full file has 2,182 distinct Ugaritic words with a cognate. The harness merges their gold sets and scores 2,182 items, not 2,214.
- **About 24% of cognate rows have two or more Hebrew cognates** (up to six), so a hit means any one of them.
- **Both files are word lists, not running text.** The segmentation axis cannot use them. The full file is sorted alphabetically by Ugaritic word.
- **The small file is a random 10.3% sample** with the same share of non-cognates (69.9% vs 69.5%). All 221 of its cognate rows appear verbatim in the full file. Its other rows do not: **154 of its 514 "non-cognate" Ugaritic words have a Hebrew cognate in the full file** (the partner was not sampled), and 264 of its "unpaired" Hebrew words are paired in the full file. The 221 gold items are unaffected, but the small file's noise is not purely non-cognates.
- **Candidate pool differs 10x** (4,103 vs 39,451 Hebrew words), so chance floors differ too.
- **Noiseless control.** `scripts/make_pairs_only.py` (run by `scripts/prepare_data.sh`) writes `uga-heb.small.pairs_only.cog`: the small file with only its 221 cognate rows, so 221 Ugaritic words and 303 Hebrew words and no unpaired words. Trained on it and scored on the full file (`corrupt --cog <it> --score-cog <full>`), the splits are 221 `train_cognate`, 0 `train_other` and 1,961 `unseen` (the 154 unpaired words of the small file are never seen). It is the Ugaritic counterpart of the Gothic pairs-only files. Not run yet.
- **Word length** (Ugaritic cognate words): median 4, mean 3.8, 7% have 2 or fewer characters, 36% have 3 or fewer.
- **Damage on short words.** At 50% unmarked deletion, uniform damage erases 8.8% of scored words outright and leaves 37% with one character or none. Contiguous and edge damage erase under 0.2% and leave about 21% with one character or none. Mean characters left is the same (about 1.9), so the uniform-vs-contiguous contrast is partly an erasure-rate contrast.

## Other `.cog` data available in the repos

- `third_party/NeuroDecipher/data`: Linear B–Greek (919 pairs, plus a names-only variant), Linear B and Minoan raw lists.
- `third_party/CSA_OptMatcher/data`: Ugaritic–Hebrew noiseless and noisy variants, Linear B–Greek, Cypriot–Greek, Luvian–Hittite, Phoenician–Ugaritic. The noisy Ugaritic file is built differently from Luo's (2,214 cognates plus about 1,100 unpaired words per side).
