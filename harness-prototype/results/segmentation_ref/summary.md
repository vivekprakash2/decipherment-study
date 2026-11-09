# Segmentation sweep: Ugaritic running text, edit-distance span matcher, 2026-11-09

First full run of the segmentation axis. It checks that the pipeline (text dataset, boundary corruption, span scorer, a method that reads unbroken
text) works end to end and shows what the axis does to a simple method. It is not one of the project's methods and not the final sweep.

**Data.** Copenhagen Ugaritic Corpus (CC BY-NC 4.0) matched to the Ugaritic words of the Snyder et al. cognate file by `ugaritic-corpus/scripts/build_text.py`:
7,465 lines in 334 tablet columns, 27,060 words, 11,409 scored words (gold Hebrew cognate, at least 2 letters). Known pool: 2,767 Hebrew gold cognates.

**Levels** (Luo et al. 2021's whitespace ratio, the fraction of word boundaries kept): 1.0 (zero corruption), 0.75, 0.5, 0.25, 0.0, and `seg_joined_0.0`, which
also removes the line breaks, so each tablet column is one unbroken string (the proposal's second step). This follows Luo, not the proposal's two steps, and the
report states that discrepancy.

**Method.** For every start position and every span of 2 to 8 letters, the nearest known words by edit distance, ranked by distance per letter with a small
bonus for longer spans. **Scoring** follows Luo et al.: a prediction counts if the word is a gold cognate and the span starts at the word's first letter and is a prefix of it.
A@1, A@10 and MRR over the 11,409 scored words. Mean ± 95% interval half-width over 3 seeds (sample standard deviation in brackets); chance A@10 is approximate (it ignores the span):

| cell | method | seeds | A@1 | A@10 | MRR | chance A@10 |
|---|---|---|---|---|---|---|
| seg_joined_0.0 | edit_span | 3 | 0.585 ± 0.000 (0.000) | 0.810 ± 0.000 (0.000) | 0.672 ± 0.000 (0.000) | 0.0048 |
| seg_ratio_0.0 | edit_span | 3 | 0.610 ± 0.000 (0.000) | 0.821 ± 0.000 (0.000) | 0.691 ± 0.000 (0.000) | 0.0048 |
| seg_ratio_0.25 | edit_span | 3 | 0.627 ± 0.001 (0.001) | 0.832 ± 0.001 (0.000) | 0.705 ± 0.001 (0.001) | 0.0048 |
| seg_ratio_0.5 | edit_span | 3 | 0.645 ± 0.001 (0.001) | 0.842 ± 0.001 (0.000) | 0.718 ± 0.000 (0.000) | 0.0048 |
| seg_ratio_0.75 | edit_span | 3 | 0.660 ± 0.002 (0.001) | 0.851 ± 0.000 (0.000) | 0.731 ± 0.001 (0.000) | 0.0048 |
| seg_ratio_1.0 | edit_span | 3 | 0.677 ± 0.000 (0.000) | 0.860 ± 0.000 (0.000) | 0.744 ± 0.000 (0.000) | 0.0048 |

**What it shows.** A@1 falls from 0.677 (words separated) to 0.610 (no spaces) and 0.585 (no spaces and no line breaks), and A@10 from 0.860 to 0.810. The drop is gradual and small.
This reference works on letters and does not need boundaries, so it is a lower bound on how much the axis can matter, not a prediction for NeuroDecipher, which cannot read
unbroken text at all, or for Luo's model, which was built for it.

**Caveats.**
- The intervals are almost zero because the matcher is deterministic and only the choice of boundaries changes with the seed. At ratio 1 and 0 nothing is random, so all seeds are identical.
- Matches are by spelling only: some of the 11,409 scored words may be homographs or fragments, and the seven open symbols of the transliteration mapping are not all pinned down.
- The known pool is noiseless (gold cognates only), like the Gothic files. The chance floor ignores the span condition.
