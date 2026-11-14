> Exported from Notion on 2026-11-14 (last edited 2026-11-09). Source of truth is now this file.

# Gothic dataset build log

> Log of how we build the Gothic–Old Norse dataset for Tier 2 (second language pair, relatedness axis, Finnish control, Gothic running text). Owner: Ting Ya. Started 2026-10-23. Numbers marked preliminary come from a rough cleaning pass and will change when the real build script exists.

## Why we are building it

Luo et al. 2021 built Gothic data (Wulfila Gothic text plus Old Norse, Old English and Proto-Germanic vocabularies from Wiktionary) but never released it. Our proposal needs Gothic–Old Norse cognate pairs for a second language pair, Gothic running text for the segmentation axis, and several known languages for the relatedness axis. So we rebuild the same kind of data from public sources. It will not be Luo's exact data, so it cannot reproduce his numbers.

## Sources and downloads

All downloads are on Ting Ya's Mac only, in a gitignored folder (`data/raw/gothic/` of the harness repo). Nothing is in any GitHub repo. GitHub rejects files over 100 MB and the Old English file is 140.6 MB, so the raw files stay out of git. We commit the download script, the checksums and the small processed files instead.

| File | Source URL | Size | Entries | SHA-256 |
| --- | --- | --- | --- | --- |
| `kaikki-Gothic.jsonl` | [kaikki.org/dictionary/Gothic/kaikki.org-dictionary-Gothic.jsonl](http://kaikki.org/dictionary/Gothic/kaikki.org-dictionary-Gothic.jsonl) | 47.4 MB | 23,034 | `7bf4dabb64823a9859bf030ca145bb897d3269a4e9b0ed41fb91ce9e34dd6181` |
| `kaikki-ProtoGermanic.jsonl` | [kaikki.org/dictionary/Proto-Germanic/kaikki.org-dictionary-ProtoGermanic.jsonl](http://kaikki.org/dictionary/Proto-Germanic/kaikki.org-dictionary-ProtoGermanic.jsonl) | 67.8 MB | 5,764 | `e668b7d28cd26fb2a18daa175391209f7666388a748ba3af7e8fabdb2d16ffc6` |
| `kaikki-OldNorse.jsonl` | [kaikki.org/dictionary/Old%20Norse/kaikki.org-dictionary-OldNorse.jsonl](http://kaikki.org/dictionary/Old%20Norse/kaikki.org-dictionary-OldNorse.jsonl) | 39.0 MB | 11,403 | `ae321810b0daf994440f326be4869d35e5c35e6039c78f53c8078af7695c08c8` |
| `kaikki-OldEnglish.jsonl` | [kaikki.org/dictionary/Old%20English/kaikki.org-dictionary-OldEnglish.jsonl](http://kaikki.org/dictionary/Old%20English/kaikki.org-dictionary-OldEnglish.jsonl) | 140.6 MB | 68,904 | `85f434083f6e36bb3c5659c8d7c31701f9ce5a20bacd6bbdf7bc51c72ce09cd7` |

These are Wiktionary dictionary data, produced with Wiktextract. kaikki marks these per-language files as deprecated and says they will be removed, which is why we keep checksummed copies. Downloaded 2026-10-23. UD Gothic-PROIEL was downloaded on 2026-10-23 (5.9 MB, commit 0505b6a9164fa03f42f306e91fd20399168a9753, see the second-round decisions below). Gothic text source: UD Gothic-PROIEL (GitHub UniversalDependencies/UD\_Gothic-PROIEL, pinned commit 0505b6a, Gothic text with lemmas) and later Latin and Finnish wordlists.

Licenses and citations: Wiktionary content is CC BY-SA. kaikki asks that academic use cite Ylonen, Wiktextract (LREC 2022). UD Gothic-PROIEL is CC BY-NC-SA 3.0, fine for a class project.

## What we verified (2026-10-23)

- The extracts contain a `descendants` field: 5,561 of the 5,764 Proto-Germanic entries have it, as nested family trees with the language code and word of each descendant.
- Walking those trees: 1,238 Proto-Germanic words have both a Gothic and an Old Norse descendant, 1,421 have Gothic and Old English, and 1,061 have all three. About 2,082 distinct Gothic words and 5,286 Old Norse words appear across the sets.
- Gothic headwords are in Gothic script, with a Latin romanization form on nearly all of them (11,559 of 11,665).

## How we build the file

Target format: a NeuroDecipher `.cog` file, tab-separated, one language per column, `_` for no word, `|` between several words in one cell.

1. Pull cognate sets: for each Proto-Germanic entry, walk its descendants tree and collect its Gothic and Old Norse words.
2. Clean the Gothic: convert Gothic script to Latin letters using the romanization forms, lowercase.
3. Clean the Old Norse: keep Latin-letter single words only. Drop runic forms, multi-word entries and affixes.
4. Drop loans: exclude descendant nodes tagged as borrowed, learned borrowing or calque.
5. Write pair rows: one row per Gothic word, with its Old Norse cognates joined by `|`. A word in several sets gets its cognates merged.
6. Add noise rows: Gothic and Old Norse words with no partner, to mimic the Ugaritic noisy file. Make a noisy file and a pairs-only file.
7. Fix the size so the word-pair matrix stays near the small Ugaritic file (see below).
8. Audit with the same script as the Ugaritic data and write up the results.
9. Later: Gothic running text for the segmentation axis, and Latin and Finnish wordlists.

## Preliminary numbers (rough cleaning, will change)

- Gothic words with at least one Old Norse cognate: 1,039. Old Norse words in those pairs: 1,260. Word-pair links: 1,532. Old Norse descendant nodes skipped as borrowed: 250.
- Old Norse cognates per Gothic word: 762 have one, 202 two, 42 three, 13 four, 7 five, and 12 words have 12 or more. The 12-or-more group needs inspection (probably one or two Proto-Germanic sets with many listed forms).
- Unpaired words available: 10,260 Gothic lemmas and 8,994 Old Norse lemmas.
- Symbols: Gothic 24 (with my simple letter map, so slightly more once long vowels are distinguished). Old Norse 41, including about 15 non a-z letters, and 51.7% of paired Old Norse words contain at least one.
- Mean word length: Gothic 6.0, Old Norse 4.7, against 3.8 for Ugaritic.
- For comparison, the small Ugaritic file has 221 pairs, 735 Ugaritic words (30% paired), 4,103 Hebrew words, and a 3.0 million word-pair matrix.

Noisy file size options, keeping Ugaritic's noise ratios (30% of the lost-language words paired, about 7% of the known-language words):

| Pairs | Gothic words | Old Norse words | Matrix | Versus small Ugaritic |
| --- | --- | --- | --- | --- |
| 250 | 831 | 3,385 | 2.8 million | 0.9x |
| 500 | 1,663 | 6,771 | 11.3 million | 3.7x |
| 1,000 | 3,326 | 13,541 (only about 10,250 exist) | 45 million | 15x |

## Why we did not download the full Wiktionary dump

The raw Wiktextract dump covers every language: 3.1 GB compressed and 26.6 GB uncompressed. The laptop has 245 GB free, so storage is not the obstacle. We skip it because the per-language files already hold what we need, the dump would mean a 3 GB download plus streaming through 26.6 GB for no new fields, and the raw file would only matter if the deprecated files turned out to miss something (for example richer etymology templates). If that happens, filter it as a stream and keep only the languages we use.

## Decisions made (2026-10-23)

- **Build both a lemma-level and a stem-level version** and run the clean baseline on each.
- **Spelling:** keep Wiktionary's own spellings as the primary version (Old Norse in its normalized orthography with accents, Gothic in Latin romanization with macrons), and also pilot a stripped version.
- **Noisy file:** about 250 pairs with Ugaritic-like noise ratios for the sweeps, plus a pairs-only file of 1,000 or more pairs. The build script takes the pair count, noise ratios and a random seed as parameters, so a larger file can be regenerated from the same raw data when there is time. A sweep run on one file size has to be rerun on another, so the size gets frozen before the main sweeps.

## Decisions made, second round (2026-10-23)

Evidence first. UD Gothic-PROIEL (downloaded, 5.9 MB, pinned commit 0505b6a): 55,336 tokens and 3,311 distinct lemmas, written in plain letters (thorn and hwair, no macrons) with hyphens marking prefix boundaries. Of the 1,039 Gothic words that Wiktionary pairs with Old Norse, 825 (79%, a lower bound because spellings do not match perfectly) appear as UD lemmas, and those lemmas cover 55% of all UD tokens. The corpus offers 2,486 lemmas without an Old Norse partner as noise candidates. Only 76 paired Gothic words have 3 or fewer letters (18 are two-letter function words such as af, at, ik), the median length is about 6, only 2% of pairs are identical in both languages, and the 825 are mostly nouns (343), verbs (280) and adjectives (107).

- **Gothic words: corpus lemmas only.** Only Gothic words that appear as lemmas in UD Gothic-PROIEL, so the word list matches the running text used for the segmentation axis and the noise words are real corpus words. About 825 pairs remain, over three times the 250 we need.
- **Gothic spelling: the corpus's plain letters** (thorn, hwair, no macrons). Wiktionary is used only to decide which words pair up. This revises the earlier choice to keep Wiktionary spellings, for the Gothic side only. Old Norse keeps Wiktionary's normalized spellings, lowercased.
- **Old Norse variants and inflected forms: keep all** as valid cognates (a hit if any is found, as in the Ugaritic scoring). Remove only exact duplicates.
- **Minimum word length: 3 letters.** Drops 18 two-letter function words.
- **Defaults proposed, not yet challenged:** keep all parts of speech but drop affixes and multi-word entries, and record the part of speech in a side file. One fixed random sample of pairs with a recorded seed and Ugaritic-like noise ratios (about 830 Gothic words and 3,400 Old Norse words for 250 pairs), noise words sampled uniformly from the pools. The user spot-checks 50 random pairs, and if more than about 10% are wrong the filters get tightened. Scripts live in a standalone folder that gets copied into the team repo, with small processed `.cog` files.
- **Still to do, not choices:** match UD and Wiktionary spellings (hyphens, asterisks, accents), and check whether the 214 paired words not found in UD are true absences or spelling mismatches.

## Stem-level: what exists and what we write

- Luo's `xib-dev` checkout has rule-based suffix strippers for Proto-Germanic, Old English and Old Norse (`scripts/stemmer_FH.py`). The Old Norse one removes endings from a list under conditions and reduces double n, l and b. The repo has no license, so we treat it as a reference and write our own.
- Luo's Gothic stems came from a separate Gothic morphology module (`xib/gomorph.py`, 1,093 lines, based on Wulfila's Gomorph notes), which is not a small script.
- Plan: write simple rule-based strippers for Gothic and Old Norse and check a sample by hand. Estimate 1 to 2 days.

## Design options and reasoning (from the first discussion)

- **Lemma-level or stem-level.** Lemma is the dictionary form (Gothic dags, Old Norse dagr). A stem strips the inflectional ending (dag in both). Luo 2021 matched stems. Proposal: start with lemma-level, which uses the data as it is. Pilot the clean baseline, and only build a stem or suffix-stripped variant if the lemma baseline is too low to measure degradation.
- **Keep Old Norse accents or strip them.** About half the paired Old Norse words carry non a-z letters. Proposal: keep Wiktionary's spellings as the primary version, and pilot a stripped version.
- **Noisy file size.** Proposal: about 250 pairs with Ugaritic-like noise ratios for the sweeps, so a run costs about what a Ugaritic run does, plus the 1,000-plus-pair pairs-only file for the easy case.
- Details on how to decide each are in the chat notes that led to this page. The deciding checks are baseline accuracy (not near 100% and not near chance), run cost, and comparability with the Ugaritic results.

## Build results: lemma-level (2026-10-23)

The numbers in the "Preliminary numbers" section above are superseded by these.

**Where it lives.** A standalone folder `gothic-dataset/` next to the harness repo, with `scripts/fetch_raw.sh` (download plus checksum check), `scripts/build_lemma.py` (parameters: pairs, seed, minimum length, noise ratios), `scripts/audit_cog.py`, six tests, and `out/` with the results. The raw downloads were moved into its gitignored `raw/` folder. Nothing is uploaded anywhere yet.

**Two bugs found and fixed while building.**

- UD Gothic-PROIEL marks restored lemmas with a trailing star (aigan\*, magan\*, skulan\*). Stripping only a leading star wrongly rejected 233 real lemmas. Fixed: 9 rejected, 3,294 usable lemmas.
- The Old Norse extract has 11,403 entries, but only about 4,800 are dictionary entries: 6,366 are inflected forms and 265 are alternative spellings. Noise words are now drawn only from dictionary entries, so they look like the paired words.

**What came out.**

- Pairs available: 866 Gothic words with at least one Old Norse cognate in the corpus (the pairs-only file has 866 rows and 1,093 Old Norse words).
- Noisy file: 4,375 rows. 250 pairs, 831 Gothic words (30.1% paired, the same as the small Ugaritic file), 3,886 Old Norse words (342 paired, 8.8%, against 7.4% for Hebrew). Word-pair matrix 3.23 million against 3.02 million for the small Ugaritic file, so a run should cost about the same.
- The Old Norse noise pool held only 3,544 dictionary words, fewer than the 4,289 the Ugaritic ratio asked for, so the script used all of them. That is why 8.8% is paired instead of 7.4%.
- Symbols: Gothic 25, Old Norse 45. About 51% of Old Norse words contain a letter outside a-z.
- Word length (median): Gothic 7, Old Norse 5, against 4 for Ugaritic. Longer words will make the damage axis behave differently from Ugaritic.
- Cognates per paired Gothic word: 176 have one, 59 two, 9 three, 4 four, 2 five.
- 135 paired Gothic words that Wiktionary lists are not in the corpus and are left out. The nearest corpus lemmas do not show a systematic spelling mismatch (for example Wiktionary has ainahs and the corpus lemma is ainaha).

**Observations to watch.**

- Proper nouns are 12 of 342 paired Old Norse words (3.5%) but 371 of 3,544 noise words (10.5%), so names are over-represented in the noise. Gothic is similar (1 name among the pairs, 63 among the noise words). We could sample the noise with the same name share.
- Some gold pairs are loose. A compound can be paired with a simple word through a shared Proto-Germanic ancestor (aihwatundi with eor and jor, through ehwaz). The 50-pair spot-check will show how common this is.

**Still to do.** Your 50-pair spot-check (`out/got-non.lemma.spotcheck.tsv`, mark y or n in the last column). The stem-level version. The Gothic running-text corpus. A pilot clean NeuroDecipher run on the file. Uploading the folder to the team repo.

## Build results: stem-level (2026-10-23)

Built from the lemma-level files, so both versions use exactly the same words.

**The stemmers.** `scripts/stemmers.py` has simple suffix-stripping rules, written from the grammar of each language and never leaving fewer than 3 letters. Gothic strips -jan, -nan, -eis, -ei, -us, -is, -an, -on, -a, -i, -u and -s. Old Norse strips -ill, -ja, -a, -i, -u and -r, and reduces a doubled final ll, nn, ss or rr when nothing else was stripped (steinn gives stein, gamall gives gamal). The rules were written without copying Luo's code, which has no license.

**How we checked them.** For nouns and adjectives, the longest prefix shared by a lemma and all its attested inflected forms approximates the stem. Gothic forms come from the corpus tokens, Old Norse forms from the inflected-form entries in the Wiktionary extract.

- Gothic: the rule stem matches for 76.9% of 589 lemmas, against 17.8% with no stemming.
- Old Norse: 80.5% of 282 lemmas, against 25.9% with no stemming.
- Removing a rule one at a time showed every ending helps except Gothic -o, which hurts: in weak feminine nouns (aglo, aglons) every case form keeps the o, so it belongs to the stem. We dropped it from the Gothic rules and added Old Norse -ill (mikill, lítill).
- Limits: only nouns and adjectives are checked (strong verbs change their vowels, so the verb endings are untested), and 180 Old Norse lemmas had to be left out because umlaut leaves their forms with no shared prefix. The check also counts a vowel as part of the stem whenever every case form keeps it, so it is a rough guide, not ground truth. Typical misses: Gothic nouns in -þs where þ alternates with d, and Old Norse words whose final r belongs to the stem (angr, naðr).

**What came out** (`build_stem.py`; 11 tests across the folder pass).

- Noisy file: the 250 pairs merge into 238 stem rows. 798 Gothic stems (29.8% paired) and 3,537 Old Norse stems (321 paired, 9.1%). Matrix 2.82 million, against 3.23 million for the lemma-level file and 3.02 million for the small Ugaritic file. 12 Gothic and 73 Old Norse noise words were dropped because their stem equals a paired stem, and 9 and 255 as repeats.
- Pairs-only file: 866 lemma pairs become 787 stem rows, with 1,010 Old Norse stems.
- Word length (median): Gothic 6, Old Norse 5, shorter than the lemma versions (7 and 5) but still longer than Ugaritic (4).
- Sample pairs look plausible (laþon and laða give laþ and lað; hauhs and hár give hauh and hár). Some are visibly crude: Old Norse digr loses its r and becomes dig while the Gothic stem is digr.

**Next.** Run the clean NeuroDecipher baseline on both noisy files and compare, which is the check that decides whether stems are worth the extra rules.

## Pilot: clean NeuroDecipher on the noisy files (ran 2026-10-23, results read 2026-10-26)

Six Slurm tasks (`slurm/pilot_gothic.sbatch` in the harness repo): lemma-level and stem-level noisy files, 3 seeds each, no corruption, the published schedule through our adapter, scored by the harness (top-k by the model's own likelihood over the whole Old Norse word list). An edit-distance ranking is scored too as a reference.

| Level | Seed | A@1 | A@10 | MRR |
| --- | --- | --- | --- | --- |
| lemma | 1 | 0.084 | 0.216 | 0.125 |
| lemma | 2 | 0.048 | 0.156 | 0.077 |
| lemma | 3 | 0.064 | 0.180 | 0.096 |
| lemma | mean (std) | 0.065 (0.018) | 0.184 (0.030) | 0.099 (0.024) |
| stem | 1 | 0.029 | 0.126 | 0.055 |
| stem | 2 | 0.050 | 0.181 | 0.087 |
| stem | 3 | 0.071 | 0.248 | 0.126 |
| stem | mean (std) | 0.050 (0.021) | 0.185 (0.061) | 0.089 (0.036) |
| edit distance, lemma |  | 0.156 | 0.388 | 0.220 |
| edit distance, stem |  | 0.181 | 0.416 | 0.243 |
| chance floor |  | 0.0004 | 0.0036 (lemma) and 0.0039 (stem) | 0.001 |

**What it says.**

- NeuroDecipher is learning: A@10 is about 50 times chance. But it is well below the naive edit-distance ranking (A@10 0.18 against 0.39 to 0.42). That is the opposite of Ugaritic, where edit distance was about as good as NeuroDecipher's top-1 (0.68 against 0.64), because Ugaritic and Hebrew are transliterated into nearly the same letters. Gothic and Old Norse differ systematically, so edit distance is not a ceiling here.
- Lemma versus stem makes no clear difference for NeuroDecipher: A@10 0.184 against 0.185, and the three-seed spread (0.03 to 0.06) is larger than any gap. Edit distance does gain a little from stems (0.388 to 0.416), as expected.
- Run time: 1,244 to 1,352 seconds per task including setup and scoring, about 22 minutes. Gothic words are longer than Ugaritic ones, but runs cost the same as the Ugaritic runs (23.7 minutes). So about 100 runs is still about 37 to 40 GPU-hours. An earlier guess that the adapter might be faster than the unmodified config because it evaluates only once turned out wrong.
- This confirms the adapter works end to end on GPU jobs.

**Caveats.** Three seeds per level. The scores use the harness's likelihood ranking, not the code's flow rows. The gold pairs have not been spot-checked yet, and some are loose (compounds paired with simple words through a shared ancestor).

**Possible next steps.** (1) The 50-pair spot-check, to see whether gold errors cap the score. (2) Run the pairs-only noiseless files as a diagnostic: is it the noise or the language pair? The adapter's cognate schedule adds 50 per round, so for 866 pairs it needs an inc setting (a small change) or the schedule stops at 450. (3) Build a Gothic to Proto-Germanic pair, which Luo 2021 found easier than Old Norse and which has cleaner gold, since the Proto-Germanic word is the common ancestor itself. (4) Tune NeuroDecipher for this pair, keeping the settings fixed across corruption levels. (5) Decide at the team meeting whether Gothic and Old Norse is usable as the second pair.

## Noiseless diagnostic: the same pilot on the pairs-only files (2026-10-26)

Only true pairs, no unpaired words: 866 pairs at lemma level (1,093 Old Norse words) and 787 at stem level (1,010 Old Norse words). One seed each, run inside a V100 session, with the cognate schedule set so all pairs are trusted from round 6 (`--inc auto`, 174 per round for lemma and 158 for stem, confirmed in the logs; the default of 50 would have stopped at 450). About 15.5 minutes per run with two sharing the GPU.

| Level | Method | A@1 | A@10 | MRR |
| --- | --- | --- | --- | --- |
| lemma | NeuroDecipher | 0.534 | 0.655 | 0.572 |
| lemma | edit distance | 0.264 | 0.566 | 0.355 |
| stem | NeuroDecipher | 0.407 | 0.602 | 0.470 |
| stem | edit distance | 0.283 | 0.565 | 0.362 |
| chance A@10 |  |  | about 0.012 to 0.014 |  |

**What it says.**

- Noise is the main problem. Without the unpaired words NeuroDecipher's A@1 goes from 0.065 to 0.534 at lemma level, and its A@10 from 0.18 to 0.65. Unlike in the noisy files, it now clearly beats the naive edit-distance ranking (A@1 0.53 against 0.26), so it is learning real sound correspondences between Gothic and Old Norse.
- The comparison is not like for like. The candidate list is about 1,100 words instead of 3,900, the scored set is 866 words instead of 250, and every Old Norse word has a Gothic partner. Some of the jump is an easier task. But an eightfold rise in A@1 is far beyond what the shorter list alone would give.
- The same ratio of unpaired words (30% of Gothic words, 9% of Old Norse words paired) cost Ugaritic much less: its noisy score was 0.64 top-1. Gothic and Old Norse is a more distant pair with longer words (Gothic median 7 letters against 4), and even the edit-distance reference falls from 0.26 to 0.16 in the noisy files.
- Lemma beat stem here (A@1 0.53 against 0.41), while the noisy pilot showed no difference. With one seed each this is not settled, but both runs point the same way: the stemmers are not helping, and may hurt where they cut words wrongly.

**Options this opens.** (1) Use the noiseless pair for the Gothic sweeps, which leaves room to degrade from 0.53. (2) Build files with an intermediate share of unpaired words (the build script takes the paired fractions as parameters) and use one that lands in a measurable range. (3) Run seeds 2 and 3 to confirm lemma versus stem. (4) The Proto-Germanic option and the 50-pair spot-check are still open, but are less urgent now that the pairs are clearly learnable.

## Noiseless diagnostic: three seeds (2026-10-26)

Seeds 2 and 3 were added for both levels (four runs at once on one V100, about 32 minutes for the four, so roughly 8 GPU-minutes per run).

| Level | Metric | Seed 1 | Seed 2 | Seed 3 | Mean (std) |
| --- | --- | --- | --- | --- | --- |
| lemma | A@1 | 0.534 | 0.520 | 0.535 | **0.529** (0.008) |
| lemma | A@10 | 0.655 | 0.632 | 0.658 | 0.648 (0.014) |
| lemma | MRR | 0.572 | 0.553 | 0.572 | 0.566 (0.011) |
| stem | A@1 | 0.407 | 0.377 | 0.410 | **0.398** (0.018) |
| stem | A@10 | 0.602 | 0.572 | 0.576 | 0.583 (0.017) |
| stem | MRR | 0.470 | 0.438 | 0.463 | 0.457 (0.017) |

Edit-distance reference (deterministic): lemma A@1 0.264, A@10 0.566; stem A@1 0.283, A@10 0.565. Chance A@10 is about 0.012 to 0.014.

**What it says.**

- **Lemma beats stem, clearly.** A@1 0.529 against 0.398 and A@10 0.648 against 0.583. The gaps are many times the seed spread (the standard error of the A@10 difference is about 0.013 against a gap of 0.065). So the stemmers hurt NeuroDecipher here, and the stem-level version can drop out as the main file. Likely cause: stripping cuts some words wrongly and merges rows, and NeuroDecipher already sees inflection through the characters.
- **The noiseless setting is stable.** Seed spread is 0.008 to 0.018, against 0.06 to 0.07 for noisy Ugaritic. With three seeds a lemma cell's mean has a 95% interval of about plus or minus 0.02 (A@1) to 0.04 (A@10), so cells that differ by about 0.05 to 0.08 can be told apart. That makes this file a more sensitive instrument for the degradation sweeps than the noisy Ugaritic file, where about 0.12 was needed.
- **NeuroDecipher clearly beats naive matching here** (A@1 0.53 against 0.26, A@10 0.65 against 0.57), unlike in the noisy files.

**Caveat for the report.** The Gothic file is noiseless while the Ugaritic file is noisy, so the pair and the noise level are confounded when comparing the two. An intermediate share of unpaired words would separate them.

## Comparison with Luo et al. 2021 (2026-10-29)

Read from the paper's data section and appendix A.2 (the paper text, not the repos).

**What matches.** The known vocabulary for Proto-Germanic, Old Norse and Old English comes from the descendant trees in Wiktionary, the same source and the same cognate rule we use. The Gothic side is Bible text (Wulfila corpus); ours is the UD Gothic-PROIEL Bible lemmas.

|  | Luo 2021 | Ours |
| --- | --- | --- |
| Gothic side | Wulfila running text, 40,518 unsegmented tokens | Dictionary lemmas from UD Gothic-PROIEL |
| Matching level | Stems on both sides (hand-built stemmers: Gothic from Gomorph documentation, others from Wikipedia grammar) | Lemmas; stems as a secondary version with rough rules |
| Minimum word length | 4 letters | 3 letters |
| Old Norse vocabulary | 529 words (7,883 to 11,067 token matches across the three known languages) | 1,093 (noiseless), 3,886 (noisy) |
| Metric | P@10, correct only if the stem and the span are right | Whole-word A@1 and A@10 |
| Reporting | Best of 5 random runs | Mean of 3 seeds |
| Gothic to Old Norse | Luo 2019 code 0.543, new model 0.558 (P@10, full segmentation); new model 0.213 with no whitespace | Noiseless lemma A@10 0.648, noisy lemma 0.184 |

**What it says.**

- The source and the cognate rule are the same, so the data is the same kind. The numbers are not comparable (different data, level, minimum length, metric and reporting), and being in the same range as the noiseless file is a sanity check only.
- Luo's known vocabulary is made only of stems that matched Gothic, so it has almost no unpaired words. That is closer to our noiseless file than to our noisy one, which supports using the noiseless file as the Gothic primary.
- Lowercasing, dropping runic and multi-word forms, dropping borrowed-tagged descendants, keeping all Old Norse variants and flagging names are our choices. The paper does not describe them.
- Open from this: minimum length 3 against Luo's 4 (count the pairs lost at 4 before deciding), and Luo works on stems, so expect the question why our primary is lemma-level (answer: lemma beat stem in our pilot, with our rough stemmer).
- Luo's relatedness result (Proto-Germanic easiest, Old Norse harder, Old English hardest, P@10 for the new model 0.865, 0.558, 0.472) is the pattern the relatedness axis should show with our own files.

Team repo check (2026-10-29): `vivekprakash2/decipherment-study` has one branch. Its `main` is a copy of Luo's NeuroDecipher (commit 480bad2), pushed by ColinVu on 2026-10-28 over the earlier README-only commit. No harness, no Gothic files, no issues or pull requests.

Meeting note for the team: Meeting note: Gothic dataset build (child page of Project Notes).

## Relatedness files (2026-11-08)

`scripts/build_relatedness.py` (local `gothic-dataset/` folder, not yet pushed) keeps the Gothic side fixed and changes the known language, for the relatedness axis. Only Gothic words with a cognate in all three known languages are used, so every file has the same Gothic words in the same row order.

| File | Gothic words | Known words | Symbols | Cognates per Gothic word |
| --- | --- | --- | --- | --- |
| Old Norse | 717 | 924 | 41 | 1.35 |
| Old English | 717 | 1,487 | 36 | 2.13 |
| Proto-Germanic | 717 | 724 | 30 | 1.03 |

- The Old Norse file is a subset of the 866-pair file with identical cognates. All pairs per language before the common-set filter: Old Norse 866, Old English 1,068, Proto-Germanic 1,378.
- Cognates come from the same Proto-Germanic descendants trees; for Proto-Germanic as the known language the cognate is the tree headword. Noiseless only. The script reads only the Proto-Germanic extract and UD Gothic-PROIEL.
- Spelling follows Wiktionary, lowercased: Old English keeps macrons and dotted consonants (57% of its words have a letter outside a-z). An option strips all combining marks.
- Caveat: vocabulary size and ambiguity differ between the three known languages (not equalized, unlike Luo 2021, who matched the number of known stems). A difference between languages in the relatedness curves also reflects that.
- Not built: Latin (needs the Proto-Indo-European extract, a new download) and the Finnish control (needs a scoring rule). 4 new tests, 15 pass in total. 50-word spot-check sheet with all three languages: `out/got-common.spotcheck.tsv`.

## Open issues

- Inspected the Gothic words with many Old Norse cognates: they are inflected forms and spelling variants, not unrelated words (Proto-Germanic sa lists sa, thann, theim, theira and so on for 12 forms; thiudiskaz lists 7 spellings of the same adjective; fedurtehun lists 5 spellings of fourteen). Decide how to treat them: keep all as valid cognates (a hit if any is found, as in the Ugaritic scoring), or collapse variants to one form per Gothic word.
- Check the borrowed-word filter by reading a sample of pairs by hand.
- (Superseded: Gothic now uses the corpus's plain letters.) Gothic romanization: use the forms Wiktionary gives (they mark long e and o) instead of my simple letter map.
- Rare Old Norse symbols (such as variants of r and a few ligatures) should be normalized or filtered.
- **Proper nouns: keep them, but flag them.** Checked 2026-10-23: only 17 of 1,263 Old Norse words in Gothic-linked sets are proper nouns (1.3%), and only 8 Gothic words are paired exclusively with names, so dropping them barely changes the size. We keep them and record an is-name flag in a side file, so results can be reported with and without names. In the literature names are treated as a special subset: Luo 2019 has a names-only Linear B variant, and Luo 2021 evaluates Iberian on personal names, the only part with ground truth.
- Decide where the build scripts live: a standalone folder that Ting Ya uploads to the team repo, apart from the harness repo.

## Log

### 2026-10-23

- Confirmed the kaikki extracts exist and checked their sizes with HEAD requests, then downloaded the four files (about 295 MB) after the go-ahead.
- Verified the descendants field and counted cognate sets (above).
- Estimated pair counts, symbol inventories and noisy-file sizes (above).
- Checked the raw dump size and the laptop's free disk space.
- Built the stem-level version from the lemma-level files, with rule-based stemmers checked against attested inflected forms (Gothic 76.9% match, Old Norse 80.5%; see Build results: stem-level).
- Built the lemma-level dataset (see Build results above): scripts, tests, a noisy file with 250 pairs and a pairs-only file with 866. Fixed two bugs found along the way.
- Decisions: build lemma-level and stem-level versions, keep Wiktionary spellings, about 250 pairs for the noisy file (details above). Looked at Luo's stemmer code: it has Proto-Germanic, Old English and Old Norse suffix rules but no Gothic stemmer, and no license.

### 2026-10-29

- Read Luo 2021's data section and appendix A.2 and compared it with our build (see Comparison with Luo et al. 2021).
- Wrote the team meeting note for the Gothic dataset (decisions needed, pilot results, interface for Colin).
- Checked the team repo: nothing of ours in it yet.

### 2026-11-06

- Pushed the Gothic build to the team repo as branch `gothic-dataset` and opened [pull request 1](https://github.com/vivekprakash2/decipherment-study/pull/1): new folder `gothic-dataset/` only (scripts, 11 tests, the four `.cog` files with checksums, provenance, manifests, audits, spot-check sheet). Raw downloads and the harness are not included. The root `.gitignore` of that repo ignores `data/*`, so the files live under `gothic-dataset/out/`.
- Progress report is now due 2026-11-13, in-class attendance mandatory 2026-11-11 (from the group chat).
