# gothic-dataset

Builds a Gothic–Old Norse cognate dataset in NeuroDecipher `.cog` format (tab-separated, one language per column, `_` for no word, `|` between several words in one cell) for the CS 7650 Group 23 decipherment study. The authors of Luo et al. 2021 never released their Gothic data, so this rebuilds the same kind of data from public sources. It is not Luo's data and cannot reproduce his numbers.

## Run it

```bash
bash scripts/fetch_raw.sh                       # downloads about 300 MB into raw/ and verifies raw.sha256 (raw/ is gitignored)
python3 scripts/build_lemma.py --pairs 250 --seed 0     # lemma-level files
python3 scripts/build_stem.py --seed 0                   # stem-level files, from the same words
python3 scripts/evaluate_stemmers.py                     # checks the stemmers against attested inflected forms
python3 scripts/build_relatedness.py --seed 0         # Old Norse, Old English and Proto-Germanic files on one common set of Gothic words
python3 scripts/build_full_noisy.py --raw raw         # the full noisy file and the small pairs-only file (train small, score full)
python3 scripts/build_relatedness_full.py --raw raw --finnish-raw ../finnish-control/raw   # relatedness files for train small, score full (needs the noisy-relatedness inputs above)
python3 scripts/build_relatedness_noisy.py --seed 0   # the same relatedness files with unpaired (noise) words added
python3 scripts/build_text.py --raw raw                 # running text for the segmentation axis
python3 scripts/audit_cog.py out/got-non.lemma.noisy.cog --provenance out/got-non.lemma.provenance.tsv
python3 -m pytest -q tests                      # needs pytest
```

Standard library only (except pytest for the tests). Parameters: `--pairs` (pairs in the noisy file), `--seed`, `--min-len`, and the paired fractions used for the noise (default: those of the small Ugaritic file, so a bigger file can be regenerated later by changing `--pairs`).

## What it builds (`out/`)

| File | Contents |
|---|---|
| `got-non.lemma.noisy.cog` | 250 pairs plus unpaired words, about the same size as the small Ugaritic file |
| `got-non.lemma.pairs_only.cog` | Every available pair, no noise (the noiseless setting) |
| `got-non.lemma.provenance.tsv` | Per word: paired or noise, proper-noun flag, part of speech, Proto-Germanic ancestors, corpus count |
| `got-non.lemma.spotcheck.tsv` | 50 random pairs to check by hand, with a column to mark correct (y/n) |
| `got-non.lemma.manifest.json` | Parameters, counts and input checksums |
| `gothic_not_in_ud.tsv` | Paired Gothic words that Wiktionary lists but the corpus lacks |
| `got-non.stem.noisy.cog`, `got-non.stem.pairs_only.cog` | The same words replaced by their stems (words with the same stem merge into one row) |
| `got-non.stem.provenance.tsv`, `got-non.stem.manifest.json` | For each stem, the lemmas it came from; counts and the stemmer rules |
| `stemmer_eval.md` | How well the stemmers match attested inflected forms |
| `AUDIT_*.md` | Output of `audit_cog.py` |
| `got-{non,ang,pgmc}.common.pairs_only.cog` | The relatedness files: the same 717 Gothic words against Old Norse, Old English and Proto-Germanic (noiseless) |
| `got-{non,ang,pgmc}.common.single.pairs_only.cog` | The same rows with one randomly chosen cognate per Gothic word, so the known vocabularies are about equal (688, 697 and 705 words) |
| `relatedness/got-<lang>.rel.{full_noisy,noisy,small_pairs_only}.cog` (`<lang>` = pgmc, non, ang; fin has `.seed1` to `.seed5`), `relatedness/relatedness.manifest.json` | The relatedness axis under train small, score full (see below) |
| `got-non.lemma.full_noisy.cog`, `got-non.lemma.small_pairs_only.cog`, `got-non.lemma.full_noisy.manifest.json` | The scoring file and the noiseless training file for the train-small, score-full protocol (see below) |
| `got-{non,ang,pgmc}.common.noisy.cog`, `got-common.noisy.manifest.json` | The noisy relatedness files (see below) |
| `got_text.jsonl`, `got_text.known.txt`, `got_text.manifest.json`, `text_report.md` | The running-text dataset for the segmentation axis (see below) |
| `spotcheck/<name>.tsv` | One person's share of the 50-word gold check, to fill in (see below) |
| `got-common.provenance.tsv`, `got-common.spotcheck.tsv`, `got-common.manifest.json` | Part of speech and cognate counts per Gothic word; 50 random words with their cognates in all three languages, to check by hand; parameters, counts and the input checksum |

Use it with the harness as `--lost got --known non`.

## Checking the gold by hand

The cognates were built automatically, so the study's claim that evaluation is exact rests on them being right. `out/got-common.spotcheck.tsv` has 50 random
Gothic words with their Old Norse, Old English and Proto-Germanic cognates. `scripts/spotcheck.py split` shares the rows out in blocks, one file per person in
`out/spotcheck/` (Vivek: all 50 rows). Open your file and fill in `correct (y/n/?)` and `note` for every row, following the steps in
`python3 scripts/spotcheck.py --help` (search the word on en.wiktionary.org, read the etymology, put y if every listed form comes from the same root). Commit only your
own file, on your own branch, and open a pull request. `python3 scripts/spotcheck.py summarize` adds up everyone's answers. If more than 10% of the checked words are wrong,
the filters are tightened and the files rebuilt. The sample is drawn from the 717 words of the relatedness files, so it does not cover the other 149 words of the 866-pair Old Norse file.

## Rules (decided 2026-10-23)

- Cognates: a Gothic word and an Old Norse word in the same Proto-Germanic descendants tree on Wiktionary.
- Gothic words must be lemmas of UD Gothic-PROIEL, in its plain letters (thorn, hwair, no macrons). Old Norse keeps Wiktionary's spelling, lowercased.
- Dropped: runic and multi-word forms, descendants tagged borrowed, learned borrowing or calque, words shorter than 3 letters.
- Every listed Old Norse form counts as a cognate. Only exact duplicates are removed. Proper nouns are kept and flagged.
- Noise words are taken only from words with no known cognate in Wiktionary's trees, and Old Norse noise comes only from dictionary entries (not inflected forms or alternative spellings).

## Stem-level version

`scripts/stemmers.py` has simple suffix-stripping rules for Gothic and Old Norse (never leaving fewer than 3 letters), and
`scripts/build_stem.py` applies them to every word of the lemma-level files. Words with the same stem merge, and a noise
word whose stem equals a paired word's stem is dropped. `scripts/evaluate_stemmers.py` checks the rules against the longest
prefix shared by a lemma and its attested forms (Gothic corpus tokens, Old Norse inflected-form entries): the rule stem
matches for about 77% of Gothic and 80% of Old Norse nouns and adjectives, against 18% and 26% with no stemming. That check
covers nouns and adjectives only (strong verbs change their vowels, so the verb endings are untested), and it counts a
vowel as part of the stem whenever every case form keeps it. Treat the stems as a rough approximation, not as linguistics.
Luo's stemmer code was read as a reference only (it has no license), and no code is copied.

## Relatedness files

`scripts/build_relatedness.py` changes the known language and keeps the Gothic side fixed, for the relatedness axis. Only Gothic words with a cognate in all three known languages are used (717 words), so every file has the same Gothic words in the same row order, and only the known language differs. The cognates come from the same Proto-Germanic descendants trees as before; for Proto-Germanic as the known language the cognate is the tree's headword. The files are noiseless only, and the script reads only the Proto-Germanic extract and the UD corpus.

| File | Known words | Symbols | Cognates per Gothic word (mean) |
|---|---|---|---|
| `got-non.common.pairs_only.cog` (Old Norse) | 924 | 41 | 1.35 |
| `got-ang.common.pairs_only.cog` (Old English) | 1,487 | 36 | 2.13 |
| `got-pgmc.common.pairs_only.cog` (Proto-Germanic) | 724 | 30 | 1.03 |

Things to state when using them:
- The three known vocabularies differ in size and in how many spellings each Gothic word has. Luo 2021 chose roughly equal numbers of known stems for its closeness experiments; these files are not equalized, so a difference between languages also reflects vocabulary size and ambiguity.
- Spelling follows Wiktionary, lowercased: Old English keeps macrons and dotted consonants (57% of its words contain a letter outside a-z), Proto-Germanic keeps its macrons. `--strip-marks` removes all combining marks on every language.
- Equalized files: Luo 2021 matched the number of known stems across languages so that vocabulary size does not drive the difference. The `*.common.single.pairs_only.cog` files do the same by keeping one randomly chosen cognate per Gothic word (seeded), which gives known vocabularies of 688 (Old Norse), 697 (Old English) and 705 (Proto-Germanic) words. The chance floor for A@10 is about 0.0145 in both versions, so the unequalized files are already comparable on chance, but they differ in how many spellings count as a hit. A hit in the single files means that one cognate, which is stricter than the other files.
- The Old Norse file is a subset of `got-non.lemma.pairs_only.cog` (866 pairs) with identical cognates.
- Latin is not built. `scripts/measure_latin.py` (reads the Proto-Indo-European extract) measured what it would cost; see "Latin" below. The unrelated Finnish control (no cognates, so it needs its own scoring rule) is built separately in `finnish-control/`.

### Train small, score full (decided 2026-11-14)

Ugaritic-Hebrew trains on a small file and is scored on the full file (D27). Gothic follows the same protocol with the files `scripts/build_full_noisy.py` writes next to the earlier ones:

| Role | File | Contents |
|---|---|---|
| Training, noisy | `got-non.lemma.noisy.cog` | 250 pairs, 581 Gothic and 3,544 Old Norse unpaired words |
| Training, noiseless | `got-non.lemma.small_pairs_only.cog` | the same 250 pairs, nothing else (342 Old Norse words) |
| Scoring (both) | `got-non.lemma.full_noisy.cog` | all 866 pairs, 2,014 Gothic and 3,544 Old Norse unpaired words (6,424 rows) |

The full file holds every row of the small file, with the same cognates. The paired share of its Gothic side is 30.1%, that of the small Ugaritic file. Both noise versions are scored on the same file, so only the training noise differs. Things to state when using it:
- **Only the known-side noise matters for the score.** The queries are the 866 words with a cognate; the unpaired Gothic words of the scoring file are never scored, so adding Gothic noise there (raising the paired share to 30%) only makes the file look like the small Ugaritic file. What changes the score is the number of distractor candidates on the Old Norse side.
- **Old Norse noise is capped.** The small file already uses all 3,544 dictionary entries that no tree links to Gothic, so the full file adds none: 1,093 paired of 4,637 known words (24%), against 7% for Ugaritic. The scoring pool is 4,637 words against 3,886 in training (1.2 times), where Ugaritic's is about 10 times.
- **29% of the scored words are in the training file with their cognate** (250 of 866; Ugaritic: 221 of 2,182, 10%). The splits are 250 `train_cognate` and 616 `unseen`; there is no `train_other`, because the noise words are truly unpaired.
- **The 250 pairs are one fixed random draw**, as the Ugaritic small file is.
- **Noiseless training on 250 pairs scores lower than the 866-pair pilot** (A@1 0.53). Training size, not noise, is the difference; `got-non.lemma.pairs_only.cog` stays as that reference.

### Relatedness under train small, score full

`scripts/build_relatedness_full.py` gives the relatedness axis (Proto-Germanic, Old Norse, Old English and the Finnish control) the roles of the other Gothic versions, on the 717 Gothic words with a cognate in all three languages. Files are in `out/relatedness/`, named `got-<lang>.rel.<role>.cog`:

| Role | File | Contents |
|---|---|---|
| Scoring (both noise versions) | `full_noisy` | 717 pairs, 1,668 Gothic noise words, 3,515 to 3,544 known noise words |
| Training, noisy | `noisy` | 250 of the 717 pairs, 581 Gothic noise words, 3,515 to 3,524 known noise words |
| Training, noiseless | `small_pairs_only` | the same 250 pairs |

- **Gold** is one cognate per Gothic word (the equalised `common.single` files), so known vocabularies are about equal (688, 697 and 705 distinct words). For Finnish there is no gold: each Gothic word is paired with a random Finnish word, one pairing per seed (`.seed1` to `.seed5`; seeds 1 to 3 are the pairings of `finnish-control/`), and the expected score is chance.
- **Equal candidate pools.** The scoring file has 4,232 known words for every language and the training file 3,765, set by the smallest pool of unpaired Old Norse dictionary entries (3,544). The training noise words are a subset of the scoring noise words. The Gothic side (250 words, 581 noise words) is that of `got-<lang>.common.noisy.cog`; the scoring file adds Gothic noise until the paired share is 30% (the small Ugaritic file's).
- **Caveats.** The scored set is 717 words, not the 866 of the other Gothic files, so the Old Norse cell is a sibling of the zero-corruption Gothic runs, not the same run. The splits are 250 `train_cognate` and 467 `unseen`. The Finnish noise words are UD Finnish-TDT lemmas that are not Germanic loans, beyond the 717 partners.

### Thinning by corpus size

`scripts/thin_by_text.py` is the proposal's size axis: keep a fraction of the UD sentences and only the training words whose lemma occurs in them. Frequent words survive and rare ones vanish, so it is gentler than the harness's word-list size axis (`--apply size keep_fraction=...`), which drops word types uniformly. Measured on the noisy training file, seed 1: keeping 50, 25, 10 and 5% of the sentences keeps 191, 148, 101 and 64 of the 250 pairs (word-list thinning at the same levels keeps about 125, 62, 25 and 12). The Old Norse vocabulary stays complete, as in the word-list version, so a pair that loses its Gothic word leaves its Old Norse words as unpaired known words. Only the training file is thinned; the scoring file stays the full file. Use it as `corrupt --cog <thinned> --score-cog out/got-non.lemma.full_noisy.cog`. `scripts/make_text_size_files.py` writes the files of the size sweep: noisy and noiseless, 50/25/10/5%, seeds 1 to 5 (40 files in `out/size_text/`, summary in `summary.tsv`). For one seed and level the two versions keep the same sentences, hence the same pairs. Mean pairs kept over the five seeds: about 201, 155, 101 and 71 of 250.

### Latin (measured, not built)

`scripts/measure_latin.py` links a Gothic word to Latin words through the Proto-Indo-European extract (kaikki-ProtoIndoEuropean.jsonl, 12.6 MB; a PIE entry that lists a Proto-Germanic headword of the Gothic word's tree and a Latin descendant). Result in `out/latin_shrink.md`: **177 of the 717 common words (25%) have a Latin cognate**, so adding Latin to the common set would shrink every relatedness file to 177 words, too few for the 250-pair noisy files. Latin cognates are root-level (mean 2.6 and up to 11 per word, for example `aljan` gets `alimentum, almus, altus, alvus`), so the gold is looser than in the other languages. An alternative that keeps 717 words for the three Germanic files: run Latin only on its 177-word subset, with the other languages restricted to the same 177 words for the comparison.

### Noisy relatedness files

`scripts/build_relatedness_noisy.py` adds the unpaired words of a noisy setting to the relatedness files, so that a noisy relatedness curve can sit next to the noiseless one. Every file has the same 250 Gothic words with cognates (a seeded sample of the 717 common words) and the same 581 Gothic noise words, so the Gothic side is identical and only the known language differs. Known-language noise is dictionary entries of that language (not inflected forms or alternative spellings) that sit in no tree with a Gothic word; for Proto-Germanic these are reconstructed headwords without a Gothic descendant. The paired share of each side is that of the small Ugaritic file (221 of 735 lost words, 303 of 4,103 known words).

| File | Rows | Paired | Gothic only | Known only | Known words paired |
|---|---|---|---|---|---|
| `got-non.common.noisy.cog` (Old Norse) | 4,375 | 250 | 581 | 3,544 | 330 |
| `got-ang.common.noisy.cog` (Old English) | 7,829 | 250 | 581 | 6,998 | 558 |
| `got-pgmc.common.noisy.cog` (Proto-Germanic) | 4,054 | 250 | 581 | 3,223 | 257 |

Things to state when using them:
- Known vocabularies are not equalized, as in the noiseless files: the same paired share gives Old English about twice as many known words as Proto-Germanic. A difference between languages therefore also reflects vocabulary size.
- Old Norse hits the end of its noise pool (4,139 wanted, 3,544 exist), so its paired share is 8.5% instead of 7.4%. `got-common.noisy.manifest.json` records wanted and used counts.
- These are not the same rows as `got-non.lemma.noisy.cog`: that file samples its 250 pairs from all 866 pairs, these from the 717 words that have a cognate in all three languages.
- The Finnish control has no noisy version (it has no gold, so it is scored at chance).

## Running text (segmentation axis)

`scripts/build_text.py` turns UD Gothic-PROIEL into the format that `harness/text.py` reads (the same as `ugaritic-corpus/out/uga_text.jsonl`): 5,401 sentences in 154 chapters, 55,336 words, written in the plain letters of the cognate files. Each word with a Gothic lemma in `got-non.lemma.pairs_only.cog` carries that lemma's Old Norse cognates as gold (20,363 tokens, 3,207 word types, 866 lemmas). The known pool is the 1,093 Old Norse words of the pairs file.

**Which file to use (decided 2026-11-14):** `got_text.lemma.jsonl` (with `got_text.lemma.known.txt`) is the primary file for the segmentation curve: only tokens written exactly as their lemma are scored (5,099 tokens, 455 types), so segmentation is the only thing that changes. `got_text.jsonl` scores every token whose lemma has cognates and is the harder secondary result. Both hold the same text and differ only in which words carry gold. `python3 scripts/build_text.py --raw raw --score lemma --name got_text.lemma` rebuilds the first.

Things to state when using it:
- **Inflected forms.** Gold follows the lemma, so a token such as `qam` is scored against the Old Norse cognates of `qiman`. Only 25% of the scored tokens are written exactly as their lemma. `--score lemma` scores only those (5,099 tokens, 455 types) and is the primary variant (see above); the default is `all`. Neither matches Luo et al. (2021), who work with stems of inflected running text; the stemmers in `scripts/stemmers.py` are not applied here.
- **Not Luo's data.** It is the same kind of data (Gothic Bible text against a cognate vocabulary), built from public sources.
- **Numerals and abbreviations.** A few tokens are letters standing for numbers (for example `·ib·`, twelve); they keep their letters and have no gold. The corpus has no punctuation tokens.
- **Noiseless pool.** The known side holds only true cognates, like the Ugaritic text dataset, so a score is not comparable with the noisy word-list pilots.

## Sources and licenses

Wiktionary data via kaikki.org (Wiktextract; cite Ylonen, LREC 2022; content CC BY-SA). kaikki marks the per-language files deprecated, so `raw.sha256` records what was used. UD Gothic-PROIEL is CC BY-NC-SA 3.0, pinned to commit 0505b6a. Luo's `xib` code was read as a reference only and has no license, so none of it is copied.
