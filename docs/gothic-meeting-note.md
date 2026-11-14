> Exported from Notion on 2026-11-14 (last edited 2026-10-29). Source of truth is now this file.

# Meeting note: Gothic dataset build

> We rebuilt a Gothic–Old Norse cognate dataset from Wiktionary. NeuroDecipher learns it when the word lists hold only cognates (top-10 accuracy 0.65) but nearly fails when unpaired words are mixed in (0.18). The team needs to pick which Gothic file the sweeps use (section 6).

Prepared 2026-10-29 by Letitia. Full decision log and numbers: Gothic dataset build log (child page of Project Notes).

## 1. Why we need Gothic

- Ugaritic–Hebrew is one language pair with one relative. Tier 2 of the proposal needs a second pair, a relatedness axis (known language closer or farther from the lost one) and a segmentation axis (needs running text).
- Luo et al. 2021 built Gothic–Old Norse data, but our check of the repos found no Gothic data in them. Asking the authors was judged unrealistic, so we rebuilt the same kind of data from public sources. **It is not Luo's data and cannot reproduce his numbers.**

## 2. How we built it

| Step | What we did |
| --- | --- |
| Sources | Wiktionary dictionary data via [kaikki.org](http://kaikki.org) (Gothic, Proto-Germanic, Old Norse, Old English; about 295 MB), and UD Gothic-PROIEL (Gothic Bible with lemmas, 55,336 tokens, pinned to commit 0505b6a) |
| Cognate rule | A Gothic word and an Old Norse word in the same Proto-Germanic descendants tree on Wiktionary are cognates |
| Gothic side | Only lemmas that occur in the UD corpus, written in its plain letters (þ, ƕ, no macrons) |
| Old Norse side | Wiktionary spelling, lowercased. Dropped: runic forms, multi-word entries, descendants tagged borrowed, learned borrowing or calque (250 skipped), words under 3 letters. Every listed Old Norse form counts as a cognate |
| Noise (noisy file only) | Unpaired words drawn only from words with no known cognate, in the same proportions as the small Ugaritic file |
| Stem version | Same words run through simple suffix-stripping rules (right for about 77% of Gothic and 80% of Old Norse nouns and adjectives) |

## 3. What we have now

All in the standalone `gothic-dataset/` folder on Letitia's laptop and, for the four `.cog` files, on PACE in `~/scratch/cs7650-decipher/data/raw/gothic/`. **Nothing is in the team repo yet.**

| File | Size |
| --- | --- |
| Lemma, noiseless | 866 pairs; 1,093 Old Norse words |
| Lemma, noisy | 250 pairs; 831 Gothic words (30.1% paired); 3,886 Old Norse words (8.8% paired) |
| Stem, noiseless / noisy | 787 rows / 238 pair rows |
| Also | provenance table, 50-pair spot-check sheet, manifests, audits, 11 passing tests |

## 4. Pilot results (NeuroDecipher, no corruption, mean of 3 seeds)

| File | NeuroDecipher A@1 / A@10 | Edit-distance reference A@1 / A@10 |
| --- | --- | --- |
| Lemma, noisy | 0.065 / 0.184 | 0.156 / 0.388 |
| Stem, noisy | 0.050 / 0.185 | 0.181 / 0.416 |
| Lemma, noiseless | **0.529 / 0.648** | 0.264 / 0.566 |
| Stem, noiseless | 0.398 / 0.583 | 0.283 / 0.565 |

A@k = share of Gothic words whose correct Old Norse cognate is in the model's top k. Chance for A@10 is about 1.2–1.4%. The edit-distance reference needs no training.

- The pair is learnable. The unpaired words are what make the noisy file too hard: there, plain edit distance beats NeuroDecipher.
- Lemma beats stem, so stem-level can be dropped.
- Noiseless Gothic has a small seed spread (sd 0.008–0.018), so it separates methods well. Noisy Ugaritic does not (sd about 0.06–0.07).
- Cost: about 22 GPU-minutes per noisy run, about 8 per noiseless run.

## 5. How it compares with Luo et al. 2021

The paper's appendix (A.2) builds the known vocabulary from Wiktionary descendant trees, so our source matches. The rest differs:

|  | Luo 2021 | Ours |
| --- | --- | --- |
| Gothic side | Wulfila running text, 40,518 unsegmented tokens | Dictionary lemmas from the UD Gothic Bible corpus |
| Matching level | Stems on both sides | Lemmas (stems as a secondary version) |
| Minimum word length | 4 letters | 3 letters |
| Old Norse vocabulary | 529 words | 1,093 (noiseless), 3,886 (noisy) |
| Metric | P@10 on stem plus span | Whole-word A@1 and A@10 |
| Reporting | Best of 5 runs | Mean of 3 seeds |
| Gothic–Old Norse result | Luo 2019 code 0.543; their new model 0.558 (P@10) | Noiseless lemma 0.648 (A@10) |

Their known vocabulary is made only of stems that matched Gothic, so it holds few unpaired words. That resembles our noiseless file more than our noisy one. The two sets of numbers are not comparable; being in the same range is a sanity check only. The paper does not say how it handled lowercasing, borrowings or spelling variants, so those choices in our table are ours.

## 6. Decisions we need from the team

| # | Decision | Options and recommendation |
| --- | --- | --- |
| 1 | Which Gothic file do the sweeps use? | **Recommend** noiseless lemma (866 pairs) as primary. Optional: an intermediate-noise file (60–80% paired) as a check, needing about 9 calibration runs (about 75 GPU-minutes). Reject the 250-pair noisy file (near the floor). The write-up must say Gothic is noiseless and Ugaritic is noisy |
| 2 | Check the gold pairs | 50 random pairs in the spot-check sheet; split about 12 per person. If more than about 10% are wrong, tighten the filters (for example direct inheritance only) |
| 3 | Drop stem-level? | Recommend yes for runs (lemma wins and our stemmer is rough); keep the files. Luo works on stems, so expect the question |
| 4 | Minimum word length 3 or 4? | Luo uses 4. Count the pairs lost at 4 before deciding |
| 5 | Relatedness files | Build Old English and Proto-Germanic on one common set of Gothic words (725 words have both Old Norse and Old English cognates). Latin needs another download (the Proto-Indo-European extract). A Finnish control has no cognates, so it needs its own scoring rule |
| 6 | Segmentation axis | Needs running text, a rule for scoring unsegmented output, and a method that accepts it. NeuroDecipher is expected to fail there, so this probably means the LLM arm |
| 7 | Where Gothic material goes | Which folder in the team repo, and who uploads. Letitia uploads only Gothic dataset-building files |
| 8 | Owners | Non-neural baseline and LLM arm are unassigned |

## 7. For Colin (sweep framework)

- Language names for the harness: `--lost got --known non`. For more than about 450 cognates pass `--inc auto` to the NeuroDecipher adapter, otherwise it trusts at most 450 pairs.
- The pilot used no corruption axes. Sign-value, damage and size corruptions have not been run on Gothic yet.
- The team repo's `main` is currently a copy of Luo's NeuroDecipher (pushed 2026-10-28); the harness and adapter are in `Letitia-Chang/cs7650-decipher`.

## 8. Caveats

- [kaikki.org](http://kaikki.org) marks its per-language files as deprecated, so we keep SHA-256 checksums of what we used.
- The gold spot-check is not done yet.
- Pilot numbers are 3 seeds per cell.
