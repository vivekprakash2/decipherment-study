# Luo 2019 reproduction: unmodified `UgaHebSmallNoSpe`, 2026-10-23

Config and data exactly as released (`third_party/NeuroDecipher` @ 480bad2 plus the two patches in `patches/`). Trains on `uga-heb.small.no_spe.cog`
and scores the 221 cognate Ugaritic words of that same file against its 4,103 Hebrew words, with the code's own evaluator
(the paper tests on the full dataset, which this does not do). PACE-ICE, one A40 per run, Slurm array 6498222.

Final table at epoch 1500 (top-1 accuracy on 221 words):

| Seed | `mle` | `flow False` | `flow True` | Run time |
|---|---|---|---|---|
| 1 | 0.656 | 0.656 | 0.715 | 23 min 43 s |
| 2 | 0.548 | 0.548 | 0.588 | 23 min 49 s |
| 3 | 0.629 | 0.629 | 0.624 | 23 min 50 s |
| 4 | 0.697 | 0.697 | 0.751 | 23 min 28 s |
| 5 | 0.679 | 0.679 | 0.729 | 23 min 39 s |
| mean (sample std) | 0.642 (0.058) | 0.642 (0.058) | 0.681 (0.071) | |
| min to max | 0.548 to 0.697 | 0.548 to 0.697 | 0.588 to 0.751 | |
| 1234 (earlier single run, default seed) | 0.552 | 0.552 | 0.570 | |

Including seed 1234, six runs: `flow True` mean 0.663 (std 0.078), `mle` mean 0.627 (std 0.064).

Published (Luo et al. 2019, Table 2, noisy Ugaritic): 0.659. It lies inside the 95% interval of the five-seed mean for both
`mle` (0.570 to 0.714) and `flow True` (0.593 to 0.769). Which row the paper reports is not known.

Not settled: the paper's protocol (train on a 10% subset, test on the full file) has not been run. These are scores on the small file only.
