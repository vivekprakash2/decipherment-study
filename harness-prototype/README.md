# Corruption harness prototype (pilot runs only)

> **Prototype. Not part of the final project delivery.** This folder is an early version of the corruption harness, written so the team could run the first pilot experiments: the Luo 2019 reproduction, a Gothic pilot and a damage-axis pilot sweep. It is separate from the team's own sweep framework, which may replace it or reuse parts of it. Nothing here is frozen: the scoring conventions, the severity levels and the zero-corruption protocol are still open decisions.

Code for CS 7650 Group 23, "What Actually Breaks Decipherment? A Controlled Corruption Study of Cognate-Based Decipherment Methods" ([proposal](docs/proposal.pdf)). We corrupt the lost-language side of already-read language pairs along independent axes and measure how decipherment accuracy degrades.

**Start with [docs/STATUS.md](docs/STATUS.md).** It lists what we depend on, what is missing, and the open decisions.

## Layout

| Path | What |
|---|---|
| `harness/` | Corruption axes (sign values, damage, size), run directories, and scoring (A@1, A@10, MRR, chance floor). Standard library only. |
| `adapters/` | Glue that runs a method on a harness run directory and writes ranked predictions. Currently NeuroDecipher. |
| `scripts/` | `fetch_third_party.sh`, `prepare_data.sh`, `audit_data.py`, `sweep_demo.py`, `run_nd_unmodified_seeds.sh`, `summarize_nd_logs.py` |
| `tests/` | `python -m pytest -q` (24 tests; the real-data test skips until the data is prepared) |
| `third_party/` | Pinned upstream repos, fetched by script and not committed. `MANIFEST.tsv` records the commits. |
| `patches/` | Our two small patches to upstream code, applied by the fetch script. |
| `data/` | `CHECKSUMS.sha256` is tracked. The data itself is copied in by script. |
| `envs/` | Environment pins and PACE-ICE setup. |
| `slurm/` | Slurm job scripts for PACE-ICE: the 5-seed reproduction array, the Gothic pilot and the damage-axis pilot sweep. |
| `docs/` | `STATUS.md`, `DATA.md`, `PACE.md`, `proposal.pdf` |
| `results/` | Summaries of the pilot runs: `luo2019_repro_unmodified/` and `damage_pilot/`. |
| `runs/` | Experiment outputs. Not committed. |

## Quick start (laptop, no GPU needed for the harness)

```bash
bash scripts/fetch_third_party.sh   # clones the pinned repos into third_party/ and applies patches
bash scripts/prepare_data.sh        # copies and verifies the Ugaritic-Hebrew data
python3 -m pytest -q
python3 scripts/sweep_demo.py       # damage sweep with a stand-in edit-distance predictor (about a minute)
```

Running NeuroDecipher itself is meant for PACE-ICE: see [docs/PACE.md](docs/PACE.md).

## Harness in one example

```bash
python3 -m harness.cli corrupt --cog data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog \
    --lost uga-no_spe --known heb-no_spe \
    --apply sign_values mode=many_to_one,fraction=0.2 --apply damage rate=0.3,pattern=edge,marked=true \
    --seed 0 --out runs/example
python3 -m harness.cli baseline --run-dir runs/example --method edit --pred-out runs/example/edit.tsv
python3 -m harness.cli evaluate --run-dir runs/example --pred runs/example/edit.tsv
```

Axes run in the order given. A run directory holds `corrupted.cog`, `items.tsv`, `dropped.tsv`, `known_vocab.txt` and `manifest.json`. Predictions are TSV: `<item id> TAB candidate1 TAB candidate2 ...`, best first.

Scoring conventions (open for team review, see STATUS.md): only lost words with a gold cognate are scored; words erased by damage count as misses; words removed by subsampling are not scored; a hit means any gold cognate appears.
