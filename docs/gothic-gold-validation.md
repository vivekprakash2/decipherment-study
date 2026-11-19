# Validating the Gothic gold pairs

How we checked that the Gothic–Old Norse cognate pairs used for scoring are right, what we found, and what the report should say. Done 2026-11-16 to 2026-11-18 (Vivek); the decision is D45 in `docs/DECISIONS.md`.

## Why this was needed

Every Gothic run is scored against a list of correct answers: for each Gothic word, the Old Norse words that count as its cognates. Unlike the Ugaritic–Hebrew data, which comes from published work, this list was built automatically (`gothic-dataset/scripts/build_lemma.py`) from Wiktionary. The proposal says evaluation is exact because the answers are known, which holds only if the automatic list is right. D6 set the rule: check the pairs by hand, and if more than 10% are wrong, tighten the build and rebuild the files.

## How the gold was built

The source is the kaikki.org extract of Wiktionary's Proto-Germanic entries (`raw/kaikki-ProtoGermanic.jsonl`). Each entry has a tree of descendants: the word in Gothic, Old Norse, Old English and so on. For every tree, the build:

1. collects every Gothic form and every Old Norse form found **anywhere** in the tree, at any depth;
2. keeps the Gothic forms that are lemmas of the UD Gothic corpus, and drops Old Norse forms tagged as borrowed;
3. pairs every Gothic form with every Old Norse form, and merges the lists when a Gothic word appears in more than one tree.

The scoring file is `gothic-dataset/out/got-non.lemma.full_noisy.cog`: 866 Gothic words with their Old Norse answers (D27). The relatedness files use a subset of 717 of these words.

Step 1 is where errors come from. A Wiktionary page marks some descendants with symbols the build ignores:

| On the page | Meaning |
|---|---|
| plain line | inherited: the same word passed down |
| ⇒ | derived: a new word built from it (prefix, suffix, compound) |
| >? or ⇒? | uncertain link |
| `*word` | reconstructed, not attested |
| "(in X)" | the word survives only inside the compound X |

## The rules for judging a pair

A pair is right if every listed Old Norse form comes from the same root as the Gothic word. Specifically:

| Case | Verdict | Example |
|---|---|---|
| Inherited (plain line), including spelling and dialect variants | right | raihts → réttr; riht, reht… |
| Prefixed form (ga-, ana-, un-) | right | gawigan → vega |
| Same root, different part of speech | right | ƕassaba (adverb) → hvass |
| Suffix added or noun class changed | right | lustus → losti |
| Uncertain link (>? or ⇒?) | wrong | gaman → man |
| Compound paired with a simple word, or a word it does not match | wrong | siukei → barnsýki; manaseþs → sáð |
| Different word or different etymology | wrong | uhtwo → óttask |

The first four "right" rules and the uncertain-link rule are judgment calls for the team to confirm. Each wrong pair is also one of two kinds:

- **only**: no correct answer is left, so the word cannot be scored fairly;
- **extra**: a correct answer remains, so the word is scored a little too generously.

A Gothic form differing from Wiktionary only by macrons (aljanon / aljanōn) is the same word: the data drops macrons on purpose.

## The three checks

### 1. Random sample of 50 relatedness words

- **What:** 50 Gothic words drawn at random from the 717 relatedness words (`gothic-dataset/out/got-common.spotcheck.tsv`). Every Old Norse, Old English and Proto-Germanic form in each row was checked on the Wiktionary pages.
- **Result** (`out/spotcheck/vivek.tsv`, `out/spotcheck/SUMMARY.md`): **3 of 50 wrong (6%)**, with a 95% interval of about 2 to 16%.
  - gaman: uncertain link, extra
  - manaseþs: compound, only
  - ruma: compound Rúmaborg, extra
- **Why it matters:** it is the only check that can find errors of any kind, including ones the extract hides. It is small, though, and it samples the relatedness files, not the scoring file.

### 2. Script count over all 866 scored pairs

- **What:** `gothic-dataset/scripts/count_gold_flags.py` rebuilds the gold with the build's own code. It keeps the marks the extract records:
  - `uncertain` for >?;
  - "reshaped by analogy or addition of morphemes" for ⇒;
  - nesting under a form of the same language.

  It reproduces all 866 scored pairs with identical answers, and lists every pair with a marked answer.
- **Result** (`out/gold_flags.md`, `out/gold_flags.tsv`): **44 pairs flagged** (26 with every answer flagged, 18 with some), plus 78 where only the Gothic word is derived (mostly prefixed forms, which are right).
- **Limits:** a flag is not a verdict. The extract also drops "(in X)" compounds and some ⇒ marks, so the script cannot see errors like manaseþs. It flagged 2 of the 3 wrong rows in check 1.

### 3. Hand check of all 44 flagged pairs

- **What:** every flagged pair checked on Wiktionary (`out/spotcheck-flagged/flagged.tsv`). Because it covers all pairs of these kinds, it is an exact count, not an estimate.
- **Result** (`out/spotcheck-flagged/SUMMARY.md`): **19 of 866 scored pairs wrong (2.2%)**: 14 "only", 5 "extra".

  | Cause | Wrong |
  |---|---|
  | uncertain link | 12 |
  | compound paired with a word that does not match it | 6 |
  | error in Wiktionary itself (óttask "to fear", per Cleasby & Vigfusson) | 1 |

- **Borderline rows:** airis → áðr and gahait → heit look like real cognates; they are wrong only under the strict uncertain-link rule. Without that rule the count is 17 (2.0%).
- **False alarms:** seiþus and auhns were flagged but are plain descendants.

## Other findings

- **The extracts changed after the build.** kaikki regenerated four of the five extracts after the 2026-10-23 download, so their checksums no longer match `gothic-dataset/raw.sha256`. Rebuilding the gold from the new copies gives exactly the same 866 pairs and answers, so this does not affect any result.
- **Wiktionary has changed too.** Pages are edited over time. One answer (aigan → eigna) is in the extract but not on today's page. When a form is missing from today's page, note it rather than marking the pair wrong.
- **`fetch_raw.sh` on Windows.** The checksum check failed on every file because git checks out `raw.sha256` with Windows line endings. The script now strips them. Run it from Git Bash; in PowerShell, `bash` starts WSL.

## Decision

The error rate is below the 10% threshold of D6, so **the files are not rebuilt** and the runs in progress stand (D45). The cause is known and mechanical (`build_lemma.walk()` reads derived and uncertain entries). If the data is ever rebuilt, limiting the walk to inherited entries would remove most of these errors.

## What the report should say

- The gold is **cognates according to Wiktionary's descendant trees**, built automatically. It is not checked against the scholarly literature as a whole.
- **2.2% of the scored pairs are wrong** (exact count of the kinds the extract marks), and a random sample of 50 found 6%. The true rate is somewhat above 2.2% because the extract hides compounds like manaseþs.
- The errors are mostly uncertain links and compounds. Most leave the word with no correct answer, which lowers every method's score on those words equally, so drops measured from each method's own zero-corruption score are little affected.

## Files

| File | Contents |
|---|---|
| `gothic-dataset/out/spotcheck/vivek.tsv`, `SUMMARY.md` | Check 1: verdicts and notes, summary |
| `gothic-dataset/scripts/count_gold_flags.py`, `tests/test_count_gold_flags.py` | Check 2: the script and its tests |
| `gothic-dataset/out/gold_flags.md`, `gold_flags.tsv` | Check 2: report and per-pair table |
| `gothic-dataset/out/spotcheck-flagged/flagged.tsv`, `SUMMARY.md`, `README.md` | Check 3: verdicts and notes, summary, instructions |
| `docs/DECISIONS.md` | D6 (the rule), D45 (the result and decision) |

## How to repeat it

```
cd gothic-dataset
bash scripts/fetch_raw.sh                      # Git Bash; downloads raw/ (about 300 MB)
python scripts/count_gold_flags.py --write     # check 2: writes out/gold_flags.md and .tsv
python scripts/spotcheck.py summarize          # check 1 summary
```

Not done, and optional: a random sample of all 866 scored pairs (`out/got-non.lemma.spotcheck.tsv`; a model-written first pass of it is in commit `ed4f192`, `out/spotcheck-draft/lemma866.draft.tsv`). It would measure the hidden "(in X)" errors on the scoring file itself rather than on the 717.
