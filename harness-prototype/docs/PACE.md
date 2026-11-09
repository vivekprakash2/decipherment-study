# Running on PACE-ICE

Work flow: edit and test code on a laptop, push to the private GitHub repo, `git pull` on PACE, run, copy results back. Nothing here has been run from a fresh clone on PACE yet. The first run of `envs/pace_setup.sh` is the test.

## Facts about the account

- Home is 30 GB, scratch is 300 GB, and `~/scratch` is a symlink to `/storage/ice1/...`. Check usage with `pace-quota`. Scratch was at about 84% when we last looked, so keep large files out of it.
- Use scratch for the repo, env and runs. PACE may purge scratch after inactivity (check the PACE docs for the current policy). The env is rebuildable. Commit anything you cannot regenerate.
- `source activate <env>` did not put the env's `python` first on PATH. `envs/activate.sh` fixes PATH directly.
- The default Linux PyTorch wheel is built for CUDA 10.2 and does not support the A40. We use `torch==1.12.1+cu113`.
- NeuroDecipher was written for PyTorch 1.3. We carry two patches in `patches/`, applied by `scripts/fetch_third_party.sh`: CPU `lengths` for `pack_padded_sequence`, and a lazy `tensorflow` import in `dev_misc`.

## First-time setup

1. Get the private repo onto PACE. PACE needs GitHub credentials, and the simplest is a read-only deploy key (no password or token typed on the cluster).
   On PACE, create a key and print the public half:
   ```bash
   ssh-keygen -t ed25519 -C "pace-ice cs7650" -f ~/.ssh/id_ed25519_cs7650 -N ""
   cat ~/.ssh/id_ed25519_cs7650.pub
   ```
   In the GitHub web UI open the repo, Settings, Deploy keys, Add deploy key. Paste the line, and leave "Allow write access" unchecked. Back on PACE:
   ```bash
   printf 'Host github.com\n  IdentityFile ~/.ssh/id_ed25519_cs7650\n  IdentitiesOnly yes\n' >> ~/.ssh/config
   chmod 600 ~/.ssh/config
   ssh -T git@github.com
   ```
   The last command should say you authenticated but GitHub gives no shell access. Then clone:
   ```bash
   cd ~/scratch
   git clone git@github.com:Letitia-Chang/cs7650-decipher.git
   cd cs7650-decipher
   ```
   Teammates use their own GitHub accounts: add them as collaborators on the repo, and each makes their own key on their own PACE account. A deploy key is per repo, so a second repo needs a second key.
2. Build or reuse the environment (reuses `~/scratch/nd/env` if it exists; override with `CS7650_ENV`):
   ```bash
   bash envs/pace_setup.sh
   ```
3. Check:
   ```bash
   source envs/activate.sh
   python -m pytest -q
   ```
4. Save the exact versions the cluster resolved, and commit that file, since `cvxopt`, `cython` and others were unpinned:
   ```bash
   pip freeze > envs/freeze-pace.txt
   ```

## Every session

```bash
cd ~/scratch/cs7650-decipher
source envs/activate.sh
git pull
```

For GPU work, request an interactive session in OnDemand with 1 A40, 8 cores and a **low memory per core (4 GB is plenty; the form multiplies it by cores)**. A 2-hour session fits a timing test. Real runs should go through `sbatch` as a job array, one seed per task. We have not written those scripts yet, because the Slurm GPU directive for ICE needs to be confirmed against the PACE docs first.

## Run the harness and NeuroDecipher

```bash
python -m harness.cli corrupt --cog data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog \
    --lost uga-no_spe --known heb-no_spe \
    --apply damage rate=0.3,pattern=contiguous,marked=false --seed 0 --out runs/d30
python adapters/neurodecipher.py --run-dir runs/d30 --pred-out runs/d30/nd_preds.tsv --preset quick --gpu 0
python -m harness.cli evaluate --run-dir runs/d30 --pred runs/d30/nd_preds.tsv
```

The adapter deletes NeuroDecipher's checkpoint (`saved.*`) when it finishes, because each one holds the whole lost x known flow matrix and a sweep of about 100 runs would fill scratch. Pass `--keep-checkpoint` to keep it.

Presets: `paper` is the published small config (10 rounds of 150 epochs), `quick` is 3 rounds of 10 epochs, `smoke` is 2 rounds of 2 epochs and checks plumbing only.

The unmodified published config (from the NeuroDecipher checkout, because its data path is relative):

```bash
cd third_party/NeuroDecipher
python nd/main.py --config UgaHebSmallNoSpe --gpu 0
```

## Slurm settings for ICE

Read from a running OnDemand GPU job (`scontrol show job <id>`, `sinfo -p coc-gpu`):

- Account `cse`, partition `coc-gpu`, QOS `coc-ice`. The partition's maximum run time is 16 hours.
- GPU types on the partition: a100, rtx_6000, a40, v100, l40s, mi210. We request `gpu:a40:1`, because `torch 1.12.1+cu113` supports the A40. The L40S needs a newer CUDA build.
- The OnDemand form's default is 2 hours, and the session is killed at that limit, taking everything started in it. The first 5-seed attempt was cut off this way after about an hour, at epoch 650 to 680 of 1500. Use Slurm batch jobs for anything long.

## Reproduction run: seed-to-seed spread of the published config

One Slurm job per seed, each on its own A40. From the repo root on PACE:

```bash
cd ~/scratch/cs7650-decipher
git pull
mkdir -p runs/slurm
sbatch slurm/repro_unmodified.sbatch
```

That submits seeds 1 to 5 as a job array. Check on them and summarize with:

```bash
squeue -u $USER
tail -n 3 runs/repro_unmodified/seed_1.out
python3 scripts/summarize_nd_logs.py runs/repro_unmodified/seed_*.out --published 65.9
```

Use `scancel <jobid>` to stop one. A seed that has not reached epoch 1500 is flagged UNFINISHED in the summary. Each task's Slurm output (the GPU name and start/finish lines) is in `runs/slurm/`.

Alternative inside an interactive GPU session: `scripts/run_nd_unmodified_seeds.sh` runs several seeds at once on one GPU. Running five at once gave no speedup (about 1.1 s per epoch in total, against 0.7 s for one alone), and the session limit kills them, so prefer the Slurm script.

The first run (seed 1234, 57.0%) and the interrupted 5-seed attempt (interim `flow True` 0.51 to 0.78 at epoch about 660) are not part of the final set.

## Gothic pilot: clean NeuroDecipher on the Gothic-Old Norse files

Six Slurm tasks: lemma-level and stem-level noisy files, 3 seeds each, no corruption. Each task trains NeuroDecipher with the
published schedule through the adapter, scores it, and also scores an edit-distance reference. The files come from the
separate `gothic-dataset` folder (not in this repo), so upload them first. Easiest is OnDemand: Files, then
`scratch/cs7650-decipher/data/raw`, New Directory `gothic`, open it, Upload both files. Then check them:

```bash
cd ~/scratch/cs7650-decipher/data/raw/gothic
sha256sum -c <<'EOF'
708856b0ef3b53e9950fd0b30710f705ff5a2bdb2394aab5c2285587ca0668e3  got-non.lemma.noisy.cog
1b67342f080eb8bb5c09d13ae058bb2d5655cf93ffd7ab1787028b3333431edf  got-non.stem.noisy.cog
EOF
```

Then submit from the repo root (`git pull` first to get the script):

```bash
cd ~/scratch/cs7650-decipher
git pull
mkdir -p runs/slurm
sbatch slurm/pilot_gothic.sbatch
```

Results are appended to `runs/gothic_pilot/results.tsv`, one line per task and method. If the A40s are busy, add
`--gres=gpu:v100:1` (or `a100`) before the script name. The lemma-level edit-distance reference scores A@1 0.156 and A@10 0.388,
the stem-level 0.181 and 0.416, from a laptop run of the CPU steps (`SKIP_NEUROD=1`). The adapter's GPU path had not been
confirmed on a GPU job before this pilot, so check the first finished task's output file in `runs/slurm/` before trusting
the rest.

### Noiseless diagnostic: the same pilot on the pairs-only files

Is the low Gothic score caused by the unpaired words (the noise) or by the language pair? The pairs-only files hold only true
pairs: 866 at lemma level and 787 at stem level, with 1,093 and 1,010 Old Norse words. Upload these two files too, into
`data/raw/gothic/`, and check them:

```bash
cd ~/scratch/cs7650-decipher/data/raw/gothic
sha256sum -c <<'EOF'
dbb55572415e8cb9c70953aae75584f224e5a60ea7e1927585fb391a84610ee1  got-non.lemma.pairs_only.cog
845d1776deaa9d3dc9fa081e0006d9526eb084514b0d4e5c185428820ade38ce  got-non.stem.pairs_only.cog
EOF
```

Then, after `git pull`, run the six tasks as a batch (results go to `runs/gothic_pilot_pairs_only/results.tsv`, separate from the noisy pilot):

```bash
cd ~/scratch/cs7650-decipher
VARIANT=pairs_only sbatch --gres=gpu:v100:1 slurm/pilot_gothic.sbatch
```

or run two tasks inside a GPU session (task 0 is lemma seed 1, task 3 is stem seed 1):

```bash
export SLURM_SUBMIT_DIR=$PWD
nohup env SLURM_ARRAY_TASK_ID=0 VARIANT=pairs_only bash slurm/pilot_gothic.sbatch > runs/slurm/diag_lemma_seed1.out 2>&1 &
nohup env SLURM_ARRAY_TASK_ID=3 VARIANT=pairs_only bash slurm/pilot_gothic.sbatch > runs/slurm/diag_stem_seed1.out 2>&1 &
```

These runs pass `--inc auto` to the adapter. NeuroDecipher trusts `min((round - 1) * inc, number of cognates)` pairs in each
round, so the default `--inc 50` over 10 rounds tops out at 450 pairs and would never use all 866. With `auto`, all pairs are
trusted from round 6, the same shape as the published 221-cognate run. The adapter warns if a chosen `--inc` falls short.

The edit-distance reference on these files (laptop run, CPU steps only): lemma A@1 0.264, A@10 0.566; stem A@1 0.283, A@10 0.565.
These cover more pairs and a shorter candidate list (about 1,000 Old Norse words instead of 3,900), so they are not comparable to
the noisy numbers.

## Damage-axis pilot sweep (Ugaritic-Hebrew)

`slurm/pilot_damage.sbatch` runs one cell per array task: tasks 0-2 are clean (seeds 1-3), tasks 3-14 are contiguous damage with marked
lacunae at rates 0.1, 0.2, 0.3 and 0.5 (3 seeds each), so the default array `0-14` is the 15-run pilot. `VARIANT_SET=all` with
`--array=0-50` adds the other three damage variants. From the repo root, after `git pull`:

```bash
mkdir -p runs/slurm && sbatch --gres=gpu:v100:1 slurm/pilot_damage.sbatch
```

A run takes about 20 minutes alone on one GPU. Four runs sharing one V100 took about 100 minutes each, so run them as separate
array tasks. Without Slurm, inside a GPU session: `SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=3 bash slurm/pilot_damage.sbatch`.
Each task writes `runs/damage_pilot/<cell>_seed<N>/result.json`. Summarize with:

```bash
python3 scripts/summarize_sweep.py runs/damage_pilot
```

The 2026-11-09 results are in `results/damage_pilot/`. torch 1.12.1+cu113 runs on A40, A100 and V100; the L40S needs a newer build.

## All-axes pilot sweep (sign values, size, damage, relatedness)

`slurm/pilot_axes.sbatch` runs 111 NeuroDecipher runs, one per array task, from the checked-in list `slurm/pilot_axes_grid.tsv`
(made by `scripts/make_pilot_grid.py`; 3 seeds per cell, the seed sets both the corruption and the model):

| Tasks | Axis and dataset | Cells |
|---|---|---|
| 0-8 | Relatedness, Gothic | Proto-Germanic, Old Norse, Old English (the same 717 Gothic words, one cognate each) |
| 9-29 | Sign values, Ugaritic-Hebrew | bijective 100%; many-to-one and one-to-many at 25, 50, 75% of the signs |
| 30-41 | Size, Ugaritic-Hebrew | keep 50, 25, 10, 5% of the words (the proposal's levels) |
| 42-107 | Damage, Ugaritic-Hebrew | contiguous marked 5, 15%; contiguous unmarked, uniform marked, uniform unmarked, edge marked, edge unmarked at 10, 20, 30, 50% |
| 108-110 | Relatedness control, Gothic | Finnish: the same 717 Gothic words paired at random with 717 Finnish words (no gold), one pairing per seed, so the expected score is chance |


To run the sign-value and damage tasks (9-29, 42-107) as a team, see `docs/RUNNING.md`. The clean Ugaritic cell and contiguous-marked damage at 10, 20, 30 and 50% come from the damage pilot. Segmentation is not in this grid (see below).
Tasks 0-8 need three Gothic files from the `gothic-dataset` folder (`out/got-pgmc|non|ang.common.single.pairs_only.cog`), and tasks 108-110 need three
Finnish control files from the `finnish-control` folder (`out/got-fin.control.seed1|2|3.cog`). A script copies them into `data/raw/gothic/` and
checks their checksums. If this folder is a clone of the team repo (`harness-prototype/` next to `gothic-dataset/` and `finnish-control/`):

```bash
cd ~/scratch/decipherment-study && git fetch origin && git checkout harness-prototype && git pull
cd harness-prototype && bash scripts/stage_pilot_inputs.sh
```

If you work in a separate clone of the harness (for example `~/scratch/cs7650-decipher`), also clone the team repo once and point the script at it:

```bash
git clone git@github.com:vivekprakash2/decipherment-study.git ~/scratch/decipherment-study   # the team repo is private
cd ~/scratch/decipherment-study && git checkout harness-prototype
cd ~/scratch/cs7650-decipher && git pull
TEAM_REPO=~/scratch/decipherment-study bash scripts/stage_pilot_inputs.sh
```

If the clone is refused, upload the six files from your laptop in OnDemand (Files, `scratch/cs7650-decipher/data/raw`, New Directory `gothic`, Upload) and run
`bash scripts/stage_pilot_inputs.sh --check`.

Then, from the repo root after `git pull`:

```bash
mkdir -p runs/slurm && sbatch --gres=gpu:v100:1 slurm/pilot_axes.sbatch
```

Use `--array=...` to submit only some tasks. Each task writes `runs/pilot_axes/<dataset>_<cell>_seed<N>/result.json`. Summarize together with the
damage pilot:

```bash
python3 scripts/summarize_sweep.py runs/damage_pilot runs/pilot_axes
```

Gothic runs take about 10 minutes and Ugaritic runs about 20 minutes on one GPU, so the whole grid is about 36 GPU-hours (the 5% size cells score only 10 to 20 words and will be noisy).

## Segmentation sweep (Ugaritic running text, reference method)

Segmentation works on running text and has its own commands (`corrupt-text`, `baseline-text`, `evaluate-text`; code in `harness/text.py`,
`harness/evaluate_text.py`, `harness/text_baselines.py`). The text dataset is built from the Copenhagen Ugaritic Corpus (CC BY-NC 4.0) and the
Ugaritic-Hebrew cognate file by `ugaritic-corpus/scripts/build_text.py`: 7,465 lines in 334 tablet columns, 27,060 words, 11,409 scored words.
The levels follow Luo et al. (2021): the fraction of word boundaries kept is 1 (zero corruption), 0.75, 0.5, 0.25 and 0, plus an extra level that also
removes the line breaks. The method is an edit-distance span matcher, a stand-in, because NeuroDecipher cannot read unbroken text.

```bash
pip install rapidfuzz   # optional, much faster
python3 scripts/segmentation_ref_sweep.py --text ../ugaritic-corpus/out/uga_text.jsonl --known ../ugaritic-corpus/out/uga_text.known.txt --out results/segmentation_ref --seeds 1 2 3
python3 scripts/summarize_sweep.py results/segmentation_ref/runs.tsv
```

The two data files are in `ugaritic-corpus/out/` (`uga_text.jsonl`, `uga_text.known.txt`; in the team repo, next to this folder). Results of the first full run are in `results/segmentation_ref/`.

## Clean up the earlier ad-hoc setup on PACE (after the new setup works)

The first session installed NeuroDecipher by hand into `~/scratch/nd/NeuroDecipher` and made an env at `~/scratch/nd/env`. The new setup reuses that env but reinstalls the packages from `third_party/`, so the old clone can go. Do these in order, and only after `bash envs/pace_setup.sh` and `python -m pytest -q` pass:

```bash
mkdir -p ~/scratch/old-nd-test
cp ~/scratch/nd/small_gpu_full.out ~/scratch/old-nd-test/
du -sh ~/scratch/nd/NeuroDecipher
rm -rf ~/scratch/nd/NeuroDecipher
```

Then see what else is using scratch, without deleting anything you do not recognize:

```bash
du -sh ~/scratch/* ~/scratch/.cache 2>/dev/null | sort -h | tail
```
