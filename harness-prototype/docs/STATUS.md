# Project status and dependency audit

Last updated 2026-10-22. Proposal: [proposal.pdf](proposal.pdf). The timeline puts this date in Week 7 (Progress Report due Nov 28, Week 12).

## What we depend on, and where each stands

| Dependency | Status | Where |
|---|---|---|
| Luo 2019 code (NeuroDecipher) and Ugaritic–Hebrew data | Available. Runs on a PACE-ICE A40 at about 0.7 s per epoch. **Not yet reproduced** (see below). | `third_party/NeuroDecipher` |
| Luo 2021 training code | A research snapshot, never cleaned up. Training code is in `xib` branch `tacl`, Gothic data-preparation code in branch `dev`. **No data.** Unverified that it runs. | `third_party/xib-tacl`, `third_party/xib-dev` |
| Luo 2021 release repo | Only pretrained phonological embeddings, an IPA composer, and Iberian data. Its issue #1 ("When can we expect the code to be shared?") has been open since March 2021. | `third_party/DecipherUnsegmented` |
| Gothic–Old Norse (and Proto-Germanic, Old English) cognate data | **Not released anywhere we found.** Public ingredients exist (below). | to be built |
| Berg-Kirkpatrick & Klein 2011 baseline | No code found. A 2025 paper released a related non-neural matcher with data in the same `.cog` format. It is "inspired by" B-K&K, not a reimplementation. GPL-3.0. Needs the author's `EditDistanceWild` package, tested on Python 3.7 and PyTorch 1.10.2. | `third_party/CSA_OptMatcher` |
| LLM arm | No repo needed. | |

"Not found" means we checked the repos, all seven `xib` branches, the ACL Anthology page (no attachments), the Hugging Face aggregation described below, and web searches. We cannot prove nobody has a private copy.

## Where the Luo 2019 reproduction stands

**Update 2026-10-23: five seeds finished.** Unmodified `UgaHebSmallNoSpe`, one A40 per seed, about 23.7 minutes each (Slurm). Top-1 on the 221 words of the small file, at epoch 1500:

| | `mle` | `flow True` |
|---|---|---|
| Seeds 1 to 5 | 0.656, 0.548, 0.629, 0.697, 0.679 | 0.715, 0.588, 0.624, 0.751, 0.729 |
| Mean (sample std) | 0.642 (0.058) | 0.681 (0.071) |
| Earlier single run, seed 1234 | 0.552 | 0.570 |

The published 65.9% lies inside the 95% interval of the five-seed mean for both rows, so **under the released protocol the result is reproduced within seed variation**, and the earlier 57.0% was an unlucky seed. Details in `results/luo2019_repro_unmodified/summary.md`. Still open: the paper's own protocol (train on the 10% subset, test on the full file), and which score row the paper reports.

Seed spread matters for the sweeps: with a standard deviation of about 0.06 to 0.07, a mean over 5 seeds has a 95% interval of about plus or minus 0.07 to 0.09, so two cells need to differ by roughly 0.12 or more to be told apart. Ten seeds per cell would roughly halve the interval at twice the cost.

Earlier notes, written before the five seeds finished:


One unmodified run of `UgaHebSmallNoSpe` (seed 1234, A40) scored **57.0%** top-1 (flow with edit; 55.2% for `mle`), scored on the 221 cognates of the small file. The paper reports **65.9%** for the noisy Ugaritic setting. Not yet a reproduction, for these reasons:

- **Different test set.** The paper (Section 5) trains on a random 10% subset and tests on the full dataset. The released config trains and scores on the 10% subset only. The repo's evaluator cannot score on the full file as shipped.
- **One seed.** The method has local optima. Berg-Kirkpatrick & Klein 2013 and Tamburini 2025 both note that published numbers may be best-of-many-restarts.
- **Oracle input.** The method is told the number of cognates (`num_cognates`). Tamburini 2025 reproduced NeuroCipher with that input removed and reports 90.4% noiseless and 87.6% noisy on *his own* noisy construction (2,214 cognates plus about 1,100 unpaired words per side, far less noise than Luo's), so his numbers are not comparable to 65.9% either.

Next: the paper-protocol evaluation (train on the small file, score on the full file), then decide the protocol we call "zero corruption" and state it in the report.

## What blocks what

| Missing piece | Blocks |
|---|---|
| Reproduced Luo 2019 ceiling | Everything. Every curve is bounded by it. |
| Gothic–Old Norse word-type pairs | Tier 2 (second language pair), the relatedness axis, the Finnish control, and the second-pair replication. |
| Gothic running text | The segmentation axis. Ugaritic–Hebrew is a word list, so that axis cannot use it. Gothic text is public (Wulfila, UD Gothic-PROIEL). |
| A non-neural baseline | Tier 2 comparisons. |
| Luo 2021 code | **Nothing in the proposal as written.** The proposal's methods are Luo 2019, Berg-Kirkpatrick & Klein, and LLMs. Luo 2021 supplies data, not a method under test. |

**An inconsistency in the proposal to raise with the team.** The Core tier says "Ugaritic–Hebrew, four axes". On Ugaritic–Hebrew only three axes are runnable: sign values, damage, and corpus size (the second half of axis 4). Segmentation needs running text, and relatedness needs other known languages with gold cognates. Ugaritic has none in our data. Both belong to Tier 2 on Gothic.

## Can we build the Gothic data ourselves?

Our estimate, not a measurement: **yes, about 2–4 days for one person** for lemma-level Gothic–Old Norse–Old English pairs plus a Gothic running-text corpus. It will not be Luo's exact data, so it cannot reproduce his numbers. It is the same kind of data, which is what Tier 2 needs.

Public ingredients:
- **Gothic text with lemmas:** [UD Gothic-PROIEL](https://github.com/UniversalDependencies/UD_Gothic-PROIEL) (Wulfila New Testament, CoNLL-U, CC BY-NC-SA 3.0). A Wulfila corpus copy is also in the Hugging Face dataset `Nacryos/ancient-scripts-datasets` under `data/gothic` (a third-party aggregation, CC BY-SA 4.0). It has no Proto-Germanic, Old Norse or Old English vocabulary.
- **Known-language vocabularies:** Luo 2021, Appendix A.2, built them from Wiktionary descendant trees (613 Proto-Germanic, 529 Old Norse and 627 Old English stems of at least four characters). Wiktionary extracts are on kaikki.org: Gothic 45.2 MB, Proto-Germanic 64.7 MB JSONL. **Those per-language files are marked deprecated and "will be removed", so download and archive them early.**
- **Prior code:** `third_party/xib-dev` (`xib/gothic`, `xib/data_prepare`, `scripts/stemmer.py`) shows how Luo's pipeline organized this. It depends on tools we may not have (CLTK, Gomorph).

Unverified: that the kaikki extracts include the `descendants` field we would need. Download Gothic and Proto-Germanic first and check.

## Open decisions for the team

1. Which protocol defines "zero corruption" for Ugaritic–Hebrew: small file only, or train small and test on the full file?
2. Scoring conventions (see `harness` and `docs/DATA.md`): only items with a gold cognate are scored, erased words count as misses, a hit means any gold cognate.
3. Report the oracle `num_cognates` input, or follow Tamburini and remove it?
4. Non-neural baseline: use CSA_OptMatcher in place of Berg-Kirkpatrick & Klein, or reimplement B-K&K (a simple matching objective, small enough to write ourselves)?
5. Move segmentation and relatedness to Tier 2 and Gothic, per the inconsistency above.
