# Running the sign-value and damage sweeps as a team

Goal for 11/11: NeuroDecipher on Ugaritic–Hebrew, sign values and damage, 3 seeds per cell. That is **87 runs**: tasks 9 to 29 (sign values) and
tasks 42 to 107 (damage) of `slurm/pilot_axes_grid.tsv`. Each run takes about 20 minutes alone on one GPU. The runs are independent, so we split
the task numbers between us, each person runs a slice on their own PACE-ICE account, and everyone commits the small result files to this repo.

| Slice | Tasks | Runs | What it is | Who |
|---|---|---|---|---|
| 1 | 9-29 | 21 | Sign values: bijective control; many-to-one and one-to-many at 25, 50, 75% of the signs | Letitia |
| 2 | 42-63 | 22 | Damage: contiguous marked 5, 15%; contiguous unmarked; uniform marked (first part) | Soham |
| 3 | 64-85 | 22 | Damage: uniform marked (rest); uniform unmarked; edge marked (first part) | Letitia |
| 4 | 86-107 | 22 | Damage: edge marked (rest); edge unmarked | Colin |

The slices are equal in size, so one cell's three seeds may be split between two people; that does not matter, every run is independent.
Contiguous marked damage at 10, 20, 30, 50% and the clean score are already in `results/damage_pilot/`.

Only the Ugaritic–Hebrew data is needed, and `envs/pace_setup.sh` prepares it. The Gothic and Finnish runs are not part of this goal.

## 0. Order of work

1. Do the one-time setup below while Letitia runs a smoke test (six tasks, about 30 minutes) on the new corruptions, which have not run with NeuroDecipher yet.
2. Letitia posts in the group chat that the smoke test passed, with the commit to use. Only then submit your slice. If it fails, she fixes the code first, so nobody wastes GPU time.
3. Everyone runs the **same commit**. Before you submit, `git pull` and check `git log -1 --format=%h` matches the one posted. Each result records its commit, GPU and run time, and
   `scripts/sweep_status.py` warns when results come from different versions.

## 1. One-time setup (about 30 to 60 minutes, on a login node)

```bash
git clone git@github.com:vivekprakash2/decipherment-study.git ~/scratch/decipherment-study
cd ~/scratch/decipherment-study/harness-prototype
bash envs/pace_setup.sh
python -m pytest -q
```

All tests should pass (one test skips if the data is not prepared). `docs/PACE.md` explains the environment and what to do if a step fails.
Scratch is shared with your other work, so check `pace-quota` first; the environment and the third-party code take a few GB.

The job script asks for account `cse`, partition `coc-gpu` and QOS `coc-ice`. Check that your account has them:

```bash
sacctmgr show assoc user=$USER format=account,partition,qos -P
```

If yours differ, add `--account=... --partition=... --qos=...` to the `sbatch` commands below (flags on the command line override the script).

## 2. Run your slice

From inside `harness-prototype/`, with your task numbers (for example slice 3):

```bash
mkdir -p runs/slurm
sbatch --array=64-85 slurm/pilot_axes.sbatch
```

The default GPU is an A40. If none is free, ask for another that works with our PyTorch (A100 or V100): `sbatch --gres=gpu:v100:1 --array=64-85 slurm/pilot_axes.sbatch`.
Do not use an L40S or H100. Check a first task before you queue the rest if you like (`--array=64`).

Watch it with `squeue -u $USER`. Each task writes its log to `runs/slurm/nd-axes-pilot_<jobid>_<task>.out` and its result to
`runs/pilot_axes/ugaritic_<cell>_seed<N>/result.json`.

## 3. Check what finished

```bash
python3 scripts/sweep_status.py --tasks 64-85
```

It lists the missing tasks and prints the `sbatch` line to rerun just those (a task can fail on a node problem or a timeout; rerunning is safe,
the run folder is rebuilt from scratch). If a task keeps failing, send the log file to Letitia.

## 4. Put the results in the repo

Only the small `result.json` files go in the repo (about 1 KB each); checkpoints and predictions stay in `runs/`, which is not committed.

```bash
git checkout -b results-<your name>
python3 scripts/collect_results.py
git add results/pilot_axes
git commit -m "Add sweep results for tasks 64-85"
git push -u origin results-<your name>
```

If `git push` is refused (no write access to the repo), pack the files instead and send them to Letitia, who unpacks them into `results/pilot_axes`:

```bash
tar czf results-<your name>.tgz -C results/pilot_axes .      # send this file
# Letitia: mkdir -p results/pilot_axes && tar xzf results-<name>.tgz -C results/pilot_axes
```

Otherwise open a pull request from your branch. Each run writes its own folder, so two people's results never touch the same file and the pull requests
merge without conflicts. Do not edit other files in the same pull request.

## 5. Aggregate (Letitia, after the pull requests are merged)

```bash
git checkout main && git pull
python3 scripts/sweep_status.py                        # all 87 should be finished
python3 scripts/summarize_sweep.py results/damage_pilot/runs.tsv results/pilot_axes
python3 scripts/plot_sweep.py                          # figures into results/figures (needs matplotlib)
```

`summarize_sweep.py` prints one table per axis with the mean, the 95% confidence interval and the standard deviation over the 3 seeds, and
`plot_sweep.py` writes the damage and sign-value figures (PNG and PDF) for the report.
