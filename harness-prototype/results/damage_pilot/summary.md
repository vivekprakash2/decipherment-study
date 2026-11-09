# Damage-axis pilot sweep: Ugaritic-Hebrew, NeuroDecipher, 2026-11-09

Pilot run for the proposal's Week 10 ("pilot one full axis sweep; calibrate severity levels"). It is a pilot: it checks that the
harness gives sensible degradation curves and shows where the severity levels should go. It is not the final sweep.

**Setup.** `uga-heb.small.no_spe.cog` (221 scored Ugaritic words, 4,103 Hebrew candidates). Clean data, and contiguous damage with
lacunae marked (`damage rate=R,pattern=contiguous,marked=true`) at R = 0.1, 0.2, 0.3 and 0.5. Three seeds per cell; the seed sets both
the corruption and the model. NeuroDecipher with the published schedule (`--preset paper`, ranking by the model's own likelihood),
scored by the harness (words erased by damage count as misses). The edit-distance row is a no-training reference predictor, not
the proposal's non-neural baseline. Script: `slurm/pilot_damage.sbatch` (code at commit 50c860d); PACE-ICE, Slurm array plus four
runs started by hand. Per-run numbers: `runs.tsv`. Mean (sample standard deviation) over 3 seeds; chance A@10 is 0.0034:

| Damage | Method | A@1 | A@10 | MRR |
|---|---|---|---|---|
| none | neurodecipher | 0.636 (0.038) | 0.808 (0.007) | 0.692 (0.026) |
| none | edit_distance | 0.679 (0.000) | 0.891 (0.000) | 0.748 (0.000) |
| 10% | neurodecipher | 0.421 (0.020) | 0.633 (0.040) | 0.484 (0.026) |
| 10% | edit_distance | 0.591 (0.015) | 0.816 (0.023) | 0.666 (0.007) |
| 20% | neurodecipher | 0.056 (0.030) | 0.178 (0.060) | 0.085 (0.037) |
| 20% | edit_distance | 0.520 (0.009) | 0.744 (0.007) | 0.595 (0.006) |
| 30% | neurodecipher | 0.008 (0.007) | 0.048 (0.030) | 0.016 (0.012) |
| 30% | edit_distance | 0.419 (0.016) | 0.682 (0.010) | 0.510 (0.010) |
| 50% | neurodecipher | 0.006 (0.005) | 0.032 (0.018) | 0.011 (0.002) |
| 50% | edit_distance | 0.208 (0.016) | 0.540 (0.005) | 0.308 (0.012) |

**What it shows.**
- The clean NeuroDecipher score (A@1 0.64) matches the Luo 2019 reproduction (`../luo2019_repro_unmodified/summary.md`), so the pipeline is consistent.
- NeuroDecipher drops sharply between 10% and 20% damage (A@1 0.42 to 0.06, A@10 0.63 to 0.18) and is close to chance from 30%.
  The edit-distance reference declines gradually (A@10 0.89 to 0.54 over the same range).
- The seed spread is small next to the gaps between levels, so 3 seeds are enough to see this cliff.

**95% confidence intervals.** Same runs, as mean ± half-width of the 95% Student t interval over the 3 seeds, with the sample standard deviation in
brackets (`python3 scripts/summarize_sweep.py results/damage_pilot/runs.tsv`). With 3 seeds the interval is 2.5 standard deviations either side, so it is wide.
The drop of NeuroDecipher between 10% and 20% damage is clear (A@1 0.421 ± 0.049 against 0.056 ± 0.075); the differences between 20%, 30% and 50% are not.

| cell | method | seeds | A@1 | A@10 | MRR | chance A@10 |
|---|---|---|---|---|---|---|
| clean | neurodecipher | 3 | 0.636 ± 0.094 (0.038) | 0.808 ± 0.017 (0.007) | 0.692 ± 0.065 (0.026) | 0.0034 |
| clean | edit_distance | 3 | 0.679 ± 0.000 (0.000) | 0.891 ± 0.000 (0.000) | 0.748 ± 0.000 (0.000) | 0.0034 |
| contiguous_marked_0.1 | neurodecipher | 3 | 0.421 ± 0.049 (0.020) | 0.633 ± 0.100 (0.040) | 0.484 ± 0.065 (0.026) | 0.0034 |
| contiguous_marked_0.1 | edit_distance | 3 | 0.591 ± 0.036 (0.015) | 0.816 ± 0.058 (0.023) | 0.666 ± 0.017 (0.007) | 0.0034 |
| contiguous_marked_0.2 | neurodecipher | 3 | 0.056 ± 0.075 (0.030) | 0.178 ± 0.148 (0.060) | 0.085 ± 0.092 (0.037) | 0.0034 |
| contiguous_marked_0.2 | edit_distance | 3 | 0.520 ± 0.022 (0.009) | 0.744 ± 0.017 (0.007) | 0.595 ± 0.016 (0.006) | 0.0034 |
| contiguous_marked_0.3 | neurodecipher | 3 | 0.008 ± 0.017 (0.007) | 0.048 ± 0.075 (0.030) | 0.016 ± 0.031 (0.012) | 0.0034 |
| contiguous_marked_0.3 | edit_distance | 3 | 0.419 ± 0.040 (0.016) | 0.682 ± 0.026 (0.010) | 0.510 ± 0.026 (0.010) | 0.0034 |
| contiguous_marked_0.5 | neurodecipher | 3 | 0.006 ± 0.013 (0.005) | 0.032 ± 0.045 (0.018) | 0.011 ± 0.005 (0.002) | 0.0034 |
| contiguous_marked_0.5 | edit_distance | 3 | 0.208 ± 0.040 (0.016) | 0.540 ± 0.013 (0.005) | 0.308 ± 0.029 (0.012) | 0.0034 |

**Caveats.**
- One damage variant (contiguous, lacunae marked), one dataset, 3 seeds per cell.
- The cause of the cliff is not investigated. It may be training failing to find the alignment, not a gradual loss of information.
- `seconds` in `runs.tsv` is the time of the whole task. The four seed-1 runs (clean, 0.1, 0.3, 0.5) trained at the same time on one
  V100 and took about 5,950 s each; the other runs ran alone on their own GPU and took 1,000 to 1,200 s. Do not use the seed-1 times as a per-run cost.
  The GPU type of the array tasks was not recorded.

**Level change for the next sweep.** 30% and 50% are at the floor and add nothing. Proposed: add 5% and 15%, and the unmarked variant at 10% and 20%.
