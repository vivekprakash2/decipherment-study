# Running the sign-value and damage sweeps as a team

> **Current plan (2026-11-16): section 11.** The four of us split the 595 tasks that are left (the D27 sweeps, the Gothic size sweep and relatedness, without the deferred Gothic noisy rows) by seed. Sections 0 to 5 describe the 11/11 sweep, which is finished and not reported (D39).

Goal for 11/11: the sign-value and damage sweeps with NeuroDecipher on Ugaritic–Hebrew (3 seeds per cell), and the segmentation sweep (explained below). That is **87 runs**: tasks 9 to 29 (sign values) and
tasks 42 to 107 (damage) of `slurm/pilot_axes_grid.tsv`. Each run takes about 20 minutes alone on one GPU. The runs are independent, so we split them three ways by **seed**: every person runs one seed of every cell, on their own PACE-ICE account, and everyone commits the small
result files to this repo.

| Person | Seed | Runs | Slurm array |
|---|---|---|---|
| Ting-Ya | 1 | 29 | `9-29:3,42-107:3` |
| Colin | 2 | 29 | `10-29:3,43-107:3` |
| Soham | 3 | 29 | `11-29:3,44-107:3` |

Each share has 7 sign-value runs and 22 damage runs. The seed sets both the corruption and the model, so the three shares are three independent repeats of the whole sweep,
and the average and the 95% interval of each cell come from the three people's runs. Why by seed and not by axis:

- Any difference between people's setups (GPU type, node) lands on every cell equally, so it adds a little to the spread between seeds and can never look like a difference between levels.
- If one person is late or a run fails, every curve still has the other two seeds. Splitting by axis would leave a whole curve empty.
- Everyone sees all the cells early, so a problem with one kind of corruption shows up in all three shares at once.

Contiguous marked damage at 10, 20, 30, 50% and the clean score are already in `results/damage_pilot/`.

Segmentation is part of the 11/11 goal too, but not part of these GPU runs: NeuroDecipher reads lists of words and cannot read text with the spaces removed, so there is nothing for it to run.
The segmentation sweep was run with an edit-distance span matcher on Ugaritic running text (18 CPU runs, about 10 minutes in total; results and the script are in `results/segmentation_ref/`), and the report states that NeuroDecipher cannot take that input.
Only the Ugaritic–Hebrew data is needed for the runs below, and `envs/pace_setup.sh` prepares it. The size, relatedness (Gothic) and Finnish runs are not part of this goal.

## 0. Order of work

1. The smoke test (six tasks covering sign values and every damage pattern) passed on 2026-11-09, so you can submit as soon as your setup is done.
2. Everyone runs the **same code**. Before you submit, `git pull`, so you have the latest `main`. Each result records a code version (a hash of the harness, the adapter, the job script, the grid and the
   patches, so it is the same in any copy of the repo), the commit, the GPU and the run time. `scripts/sweep_status.py` warns when results come from different code versions.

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

## 2. Run your seed

From inside `harness-prototype/`, with the Slurm array of your seed from the table above (for example Colin, seed 2):

```bash
mkdir -p runs/slurm
sbatch --array=10-29:3,43-107:3 slurm/pilot_axes.sbatch
```

To check the array without submitting anything, add `--test-only` to the `sbatch` command (it should list 29 tasks). If your array stays pending (`squeue -u $USER` shows `PD`, reason `Priority`), see which GPU types are free with `sinfo -p coc-gpu -o "%N %G %t"` (`idle` nodes are free). On 2026-11-09 the A40s were busy while ten V100s were idle, so
`scancel` the pending array and submit it again with `--gres=gpu:v100:1`. Nothing is lost by cancelling an array that has not started.
The default GPU is an A40. If none is free, ask for another that works with our PyTorch (A100 or V100): `sbatch --gres=gpu:v100:1 --array=10-29:3,43-107:3 slurm/pilot_axes.sbatch`.
Do not use an L40S or H100. Check a first task before you queue the rest if you like (for seed 2, `--array=10`).

Time limits: every array task is its own job with its own allocation (3 hours in the script, a run takes about 20 minutes), so your share of 29 runs is not one long session and no
single limit applies to all of it. Do not run the tasks in a loop inside an OnDemand session: that session is killed at its own limit (2 hours by default) and takes everything started in it. How many tasks run at once depends on
how many GPUs you are allowed at the same time (`sacctmgr show qos coc-ice format=Name,MaxTRESPU,MaxJobsPU -P`); the rest wait in the queue. With 4 GPUs at once, 29 runs take about 2.5 hours; with 1, about 10 hours.
Do not start several runs on the same GPU: they slow each other down (four at once took about 100 minutes each in the damage pilot).

Watch it with `squeue -u $USER`. Each task writes its log to `runs/slurm/nd-axes-pilot_<jobid>_<task>.out` and its result to
`runs/pilot_axes/ugaritic_<cell>_seed<N>/result.json`.

## 3. Check what finished

```bash
python3 scripts/sweep_status.py --seed 2          # use your own seed
```

It lists the missing tasks and prints the `sbatch` line to rerun just those (a task can fail on a node problem or a timeout).

**If tasks were cut off:** a queued job keeps running when you close your terminal or browser; only a time limit or a node failure kills a task. A killed task has no result and
starts again from scratch (a run is not resumed halfway). Check that none of your tasks are still queued or running (`squeue -u $USER`), then submit the same command again:
runs that already have a result are skipped (the log says "already done, skipping"), and only the missing ones run. Never submit while the same tasks are still queued or running: two jobs would write the same run folder.
Set `FORCE=1` in front of the command to redo finished runs on purpose. If a task keeps failing, send the log file to Ting-Ya.

## 4. Put the results in the repo

Only the small `result.json` files go in the repo (about 1 KB each); checkpoints and predictions stay in `runs/`, which is not committed.

```bash
git checkout -b results-<your name>
python3 scripts/collect_results.py
git add results/pilot_axes
git commit -m "Add sweep results for seed 2"
git push -u origin results-<your name>
```

If `git push` is refused (no write access to the repo), pack the files instead and send them to Ting-Ya, who unpacks them into `results/pilot_axes`:

```bash
tar czf results-<your name>.tgz -C results/pilot_axes .      # send this file
# Ting-Ya: mkdir -p results/pilot_axes && tar xzf results-<name>.tgz -C results/pilot_axes
```

Otherwise open a pull request from your branch. Each run writes its own folder, so two people's results never touch the same file and the pull requests
merge without conflicts. Do not edit other files in the same pull request.

## Handing over unfinished runs

Every task is one independent run of about 20 minutes. A run is not resumed halfway: the job starts again from scratch, so nothing is lost or needed from the person who stops. What counts as done is a `result.json`
in `results/pilot_axes/`. To hand over what is left, the person who stops:

```bash
scancel -u $USER                                   # stop their queued and running tasks, so nobody runs the same task twice
python3 scripts/collect_results.py                 # then commit and push the finished results as in step 4
python3 scripts/sweep_status.py --seed 1           # use your own seed; it prints the missing tasks and an sbatch line
```

and sends the `resubmit:` line to the teammate. The teammate needs the repo and the environment (setup above), the same code version (see the order of work), and then:

```bash
git pull
python3 scripts/sweep_status.py --seed 1           # the same seed as the person who stopped; check the list matches
sbatch --array=<the missing tasks> slurm/pilot_axes.sbatch
```

The seed and the cell fully define a run, so the result is the same kind of result whoever runs it (each result records the GPU and the commit). The teammate collects and commits these results on their own branch.
Do not run a task that someone else is still running: both would write the same result file and the pull requests would conflict.

## Seeds 4 and 5 (extra repeats of the same sweep)

After the first three seeds, the cells whose 3-seed intervals are wide get two more repeats. `slurm/pilot_axes_seeds45_grid.tsv` has every sign-value and damage cell with seeds 4 and 5: **66 runs**, tasks 0 to 65, and it includes the contiguous marked cells at 10, 20, 30 and 50% that the damage pilot ran, so every cell ends with five seeds. It is a separate file, so the task numbers and run names of the first sweep stay as they are. Select it with `GRID`:

```bash
GRID=slurm/pilot_axes_seeds45_grid.tsv sbatch --gres=gpu:v100:1 --array=0-39 slurm/pilot_axes.sbatch
```

PACE-ICE allows 50 submitted jobs at once (each array task counts), so the 66 tasks go in two parts: `0-39` now, then `40-65` when the queue has room (`squeue -u $USER -h -r | wc -l` at most 24). Check progress and missing tasks with the same grid:

```bash
python3 scripts/sweep_status.py --grid slurm/pilot_axes_seeds45_grid.tsv --tasks 0-65
```

Collect and commit the results as in step 4. Do not edit the first grid: its checked-in copy is tested.

## 5. Aggregate (Ting-Ya, after the pull requests are merged)

```bash
git checkout main && git pull
python3 scripts/sweep_status.py                        # all 87 should be finished
python3 scripts/summarize_sweep.py results/damage_pilot/runs.tsv results/pilot_axes
python3 scripts/plot_sweep.py                          # figures into results/figures (needs matplotlib)
```

`summarize_sweep.py` prints one table per axis with the mean, the 95% confidence interval and the standard deviation over the seeds, and
`plot_sweep.py` writes the damage and sign-value figures (PNG and PDF) for the report.

## 6. Training on the small file, scoring on the full file (D27)

Where to run: you do not need an interactive session. Log in to a PACE login node (GT VPN and Duo; for example `login-phoenix.pace.gatech.edu`), use a clone of the team repo that has this branch or `main` after PR 15 is merged (not an older personal checkout), do the one-time setup of section 1 and `scripts/prepare_data.sh` once, and submit with `sbatch` from `harness-prototype/`. Slurm runs each task on a GPU node. Only the setup and the final summary run on the login node. Claude cannot log in to PACE from the desktop app, so a team member submits the jobs.

The sweeps above train and score on the small file. The paper's protocol trains on the small file and scores on the full file, and the team
decided (D27) to use it for every Ugaritic–Hebrew axis. The path is built and unit-tested without a GPU, and it passed its check on the cluster on 2026-11-15 (D40: five seeds on a V100, 1,544 to 1,638 s each, old-protocol A@1 0.636, full-file A@1 0.508).
The check, which needs no rerun unless the scoring code changes (five seeds, one GPU each, about 26 minutes per seed including scoring):

```bash
mkdir -p runs/slurm && sbatch slurm/fullscore_clean.sbatch
python3 scripts/summarize_fullscore.py runs/fullscore     # when all five are done
```

What to look for: the old-protocol score of the same models (`nd_eval_train.json`, 221 words against 4,103 candidates) should match the
earlier five-seed reproduction (0.642, sd 0.058), because training is unchanged. The full-file score will be lower, because the pool has
39,451 candidates instead of 4,103 and most scored words were never trained on; the three splits are reported separately for that reason.

By hand:

```bash
python -m harness.cli corrupt --cog data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog --score-cog data/raw/ugaritic_hebrew/uga-heb.no_spe.cog \
    --lost uga-no_spe --known heb-no_spe --apply damage rate=0.1,pattern=contiguous,marked=true --seed 1 --out runs/x
python adapters/neurodecipher.py --run-dir runs/x --score-run-dir runs/x/eval --pred-out runs/x/nd_preds.tsv --preset paper --gpu 0 --seed 1
python -m harness.cli evaluate --run-dir runs/x/eval --pred runs/x/nd_preds.tsv --by-split
```

`runs/x` is the training run (the small file, corrupted); `runs/x/eval` is the full file, corrupted the same way, with the full candidate pool and
`split.tsv`. Sign values and damage corrupt the full file once, so a word has the same corrupted form in training and in scoring; size thins the
training file only. The edit-distance reference needs the `editdistance` package (installed with NeuroDecipher): without it the full pool of
39,451 words takes hours. See `harness/fullfile.py` for the design.


## 7. Zero-corruption runs of the four versions

Sections 7 to 10 need Gothic files that are in `gothic-dataset/out` of the team repo (branch `gothic-running-text` until it is merged). One command copies all of them into `data/raw/gothic/` and checks 68 checksums: `bash scripts/stage_sweep_inputs.sh` (`TEAM_REPO=<clone of the team repo>` if this folder is a separate clone). The upload lists below say which files each section uses.

The starting point of every curve: Ugaritic–Hebrew and Gothic–Old Norse, each noisy and noiseless, 5 seeds each (20 tasks, about 20 to 25 minutes
each on an A40). Run `scripts/prepare_data.sh` first (it also writes the Ugaritic pairs-only file), and upload these files from `gothic-dataset/out`
to `data/raw/gothic/`: `got-non.lemma.noisy.cog`, `got-non.lemma.small_pairs_only.cog`, `got-non.lemma.full_noisy.cog` and, for the reference,
`got-non.lemma.pairs_only.cog`.

```bash
mkdir -p runs/slurm && sbatch slurm/zero_corruption.sbatch
sbatch --array=20-24 slurm/zero_corruption.sbatch      # the 866-pair Gothic reference
python3 scripts/summarize_zero_corruption.py runs/zero_corruption
```

Task numbers are `version * 5 + seed - 1` with the versions in the order Ugaritic noisy (0 to 4), Ugaritic noiseless (5 to 9), Gothic noisy (10 to 14),
Gothic noiseless (15 to 19) and the Gothic reference (20 to 24); `sbatch --array=10,15 ...` runs a subset. All four versions train on a small file and are
scored on the full file (section 6; for Gothic, `got-non.lemma.full_noisy.cog`), and also report the score the old way. Both noise versions of a
language are scored on the same file. The reference trains on all 866 Gothic pairs and is scored on the same file, as in the earlier pilots. Check the
first finished task of each version before trusting the rest. Run section 6's clean-cell check first: the Ugaritic noisy version here is the same run with
the same settings (seeds 1 to 5), so it repeats that check, and it uses the same code path.

## 8. Gothic size sweep (both definitions of size)

80 grid rows: noisy and noiseless, thinning the word list or the corpus text, keep 50, 25, 10 and 5%, seeds 1 to 5 (`slurm/gothic_size_grid.tsv`, made by
`scripts/make_gothic_size_grid.py`). Every run trains on a thinned small file and is scored on the full noisy file (866 words), as in section 7.
Upload to `data/raw/gothic/` from `gothic-dataset/out`: `got-non.lemma.noisy.cog`, `got-non.lemma.small_pairs_only.cog`,
`got-non.lemma.full_noisy.cog` and the folder `size_text/` (40 files for the text tasks; no UD corpus is needed on PACE).

```bash
mkdir -p runs/slurm && MAX_SEED=3 sbatch slurm/gothic_size.sbatch     # seeds 1 to 3 first
MAX_SEED=5 sbatch slurm/gothic_size.sbatch                            # then seeds 4 and 5 (finished runs are skipped)
python3 scripts/summarize_gothic_size.py runs/gothic_size --zero runs/zero_corruption
```

Tasks 0 to 19 are noisy with the word list thinned, 20 to 39 noisy with the text thinned, 40 to 59 and 60 to 79 the same for noiseless; within a cell the
seed changes fastest. The zero-corruption runs of section 7 (`got_noisy`, `got_noiseless`) are the 100% row. For a given seed and level the noisy and
noiseless text files keep the same sentences; the word-list version thins uniformly at random, so it keeps fewer pairs at the same level (about 125, 62,
25 and 12 of 250 at 50, 25, 10 and 5%, against about 201, 155, 101 and 71 for text). The Ugaritic–Hebrew size runs under D27 (train small, score full) are not
in this grid.

## 9. The sign-value, damage and size sweeps under D27, all four versions

The 11/11 sweep (section 4) trained and scored on the small file. This reruns its cells with the small file for training and the full file for scoring, for all
four versions (`slurm/d27_sweep_grid.tsv`, made by `scripts/make_d27_grid.py`): sign values (7 cells), damage (26 cells) and, for the two Ugaritic versions,
size (4 cells, the word list thinned), seeds 1 to 5. The Gothic size sweep (both ways of thinning) is section 8. There are 700 tasks in four blocks:
0 to 184 `uga_noisy`, 185 to 369 `uga_noiseless`, 370 to 534 `got_noisy`, 535 to 699 `got_noiseless`. At about 20 minutes a run, a block of 185 is about 62 GPU-hours
and all of it about 230 (our estimate).

```bash
mkdir -p runs/slurm
MAX_SEED=3 sbatch --array=0-184 slurm/d27_sweep.sbatch        # one version, seeds 1 to 3 first (D24)
MAX_SEED=5 sbatch --array=0-184 slurm/d27_sweep.sbatch        # then seeds 4 and 5; finished runs are skipped
python3 scripts/summarize_sweep.py runs/d27_sweep runs/zero_corruption
```

The default array is only the first block, so a plain `sbatch slurm/d27_sweep.sbatch` cannot start all 700 by mistake. Sign values and damage corrupt the full file once, so a
word has the same corrupted form in training and scoring; size thins the training file only (section 6). `summarize_sweep.py` prints one section per version and
axis, with the zero-corruption runs as the clean row; each `result.json` also holds the A@1 of every split and of the old protocol (`scripts/write_result_json.py`).
Run the PR 15 clean-cell check and the zero-corruption runs first. Not in this grid: relatedness and the Finnish control, whose files have no small and full
version, and segmentation.

## 10. Relatedness sweep and the Finnish control under D27

Gothic against Proto-Germanic, Old Norse, Old English and Finnish (the unrelated control), noisy and noiseless, seeds 1 to 5: 40 grid rows (`slurm/relatedness_grid.tsv`,
made by `scripts/make_relatedness_grid.py`). Every run trains on 250 of the 717 Gothic words that have a cognate in all three languages and is scored on all 717,
against a candidate pool of 4,232 words for every language (the training pool has 3,765), so the languages differ only in the known language. Upload the folder
`gothic-dataset/out/relatedness/` to PACE as `data/raw/gothic/relatedness/` (24 files, 1 MB).

```bash
mkdir -p runs/slurm && MAX_SEED=3 sbatch slurm/relatedness.sbatch     # seeds 1 to 3 first
MAX_SEED=5 sbatch slurm/relatedness.sbatch                            # then seeds 4 and 5
python3 scripts/summarize_sweep.py runs/relatedness
```

Tasks 0 to 19 are the noisy training file (Proto-Germanic 0 to 4, Old Norse 5 to 9, Old English 10 to 14, Finnish 15 to 19), 20 to 39 the noiseless one. The level in the
tables is the rank on the proposal's scale (Proto-Germanic 0, Old Norse 1, Old English 2, Finnish 4; Latin was dropped). The Finnish control has no gold: each seed has its
own random pairing, so the expected score is chance (about 1 over 4,232, A@10 about 0.002). The scored set is 717 words, not the 866 of the other Gothic runs, so the
Old Norse cell is a sibling of the Gothic zero-corruption runs, not the same run.

## 11. The remaining runs, split among the four of us (2026-11-16)

**What is done and what is left.** All runs below train on the small file and are scored on the full file (D27); only these are reported (D39).

| Sweep | Runs | Done | Left | Minutes per run (measured at zero corruption) | GPU-hours left |
|---|---|---|---|---|---|
| Clean-cell check (`fullscore`) | 5 | 5 | 0 | Ugaritic noisy 26 on a V100 | 0 |
| Zero corruption (`zero_corruption`) | 25 | 25 | 0 | see the next line | 0 |
| D27 sweep: sign values, damage, size (`d27_sweep`) | 535 | 0 | 535 | Ugaritic noisy 22, Ugaritic noiseless 9, Gothic noiseless 3 | about 104 |
| Gothic size (`gothic_size`), noiseless | 40 | 0 | 40 | at most 3 | about 2 |
| Relatedness and the Finnish control (`relatedness`), noiseless | 20 | 0 | 20 | at most 3 | about 1 |
| **Total** | **625** | **30** | **595** | | **about 107** |
| Deferred: Gothic noisy (D43) | 225 | 0 | 225 | 22 | about 82 |

The minutes are the zero-corruption run times of 2026-11-16 (A40 and V100), training plus scoring plus the edit-distance reference. Corrupted and thinned runs train on as many or fewer words, so the hours are an upper estimate. By version: Ugaritic noisy 68 GPU-hours, Ugaritic noiseless 28, Gothic noiseless 11. Gothic noisy (165 D27 rows, 40 size, 20 relatedness) is deferred (D43): it is below the edit-distance reference already at zero corruption (A@1 0.075 against 0.132), so its curves would start at the floor. `team_runs.py --include-deferred` brings it back, split the same way, without moving anyone's other runs.

**The split.** Each person runs one seed of every cell, and the seed-5 runs are dealt out in turn, so every share is 148 or 149 tasks and about 27 GPU-hours with the same mix of versions:

| Person | Seeds | D27 | Gothic size | Relatedness | Total |
|---|---|---|---|---|---|
| Ting-Ya (`tingya`) | 1, and a quarter of seed 5 | 134 | 10 | 5 | 149 tasks, about 27 GPU-hours |
| Vivek (`vivek`) | 2, and a quarter of seed 5 | 134 | 10 | 5 | 149 tasks, about 27 GPU-hours |
| Colin (`colin`) | 3, and a quarter of seed 5 | 134 | 10 | 5 | 149 tasks, about 27 GPU-hours |
| Soham (`soham`) | 4, and a quarter of seed 5 | 133 | 10 | 5 | 148 tasks, about 27 GPU-hours |

`python3 scripts/team_runs.py plan` prints this from the grids. Why by seed, as in section 0: a difference between people's GPUs lands on every cell alike, and if a share is late every curve still has the other seeds. How long a share takes depends on how many GPUs Slurm gives you at once (`sacctmgr show qos coc-ice format=Name,MaxTRESPU,MaxJobsPU -P`): with 4 at a time about 7 hours, with 2 about 14, with 1 about a day, plus queue waits.

Order within a share (`submit` does this for you): your own seed first, then your seed-5 runs; within each, Ugaritic noisy, Ugaritic noiseless, Gothic noiseless (and Gothic noisy last, if it is brought back).

### Steps for each person

Once, on a PACE login node (section 1 if you have no clone or environment yet; your clone needs push access to GitHub, for example an SSH key added to your account):

```bash
cd ~/scratch/decipherment-study && git checkout main && git pull
cd harness-prototype
source envs/activate.sh     # at the start of every PACE terminal
python -m pip install -r envs/requirements.txt     # adds rapidfuzz to an older environment (D46); nothing else changes
bash scripts/fetch_third_party.sh && bash scripts/prepare_data.sh && bash scripts/stage_sweep_inputs.sh     # the data; 68 checksums OK
python -m pytest -q
```

Submit your share (use your own name). It submits as many of your missing runs as the queue allows (PACE-ICE takes 50 jobs per person at once, and each array task counts), so run it again whenever tasks have finished, until `status` says nothing is missing:

```bash
python3 scripts/team_runs.py submit --person vivek --dry-run      # shows the sbatch commands
python3 scripts/team_runs.py submit --person vivek
python3 scripts/team_runs.py status --person vivek                # finished, in the queue, not submitted
```

If the A40s are busy (`sinfo -p coc-gpu -o "%N %G %t"`), add `--gres gpu:v100:1` (or an A100; not an L40S or H100). A task that fails or is cut off has no result and is submitted again by the next `submit`; one that keeps failing: send its log (`runs/slurm/*_<task>.out`) to Ting-Ya.

Push your results whenever some have finished (as often as you like; it commits only what is new):

```bash
bash scripts/push_results.sh
```

That is all. It first rescores the edit-distance reference of any finished run that was scored before D46 (`scripts/rescore_edit.py`, a few seconds a run on the CPU; NeuroDecipher's scores are not touched), then commits `results/` only (nothing else in your clone), pulls, and pushes to `main`. Every run has its own folder, so two people's pushes never touch the same file and cannot conflict. To go through a pull request instead: `BRANCH=results-<your name> bash scripts/push_results.sh`.

### Or let a keeper job do the rounds

Instead of coming back every few hours, start a small CPU job that does the rounds for you. Every 2 hours it pushes your finished results, queues
its own next round, and submits as many missing runs as fit. It stops once your whole share is in `results/` on main:

```bash
PERSON=vivek sbatch slurm/team_keeper.sbatch     # from harness-prototype/, after source envs/activate.sh; use your own name
squeue -u $USER -n nd-keeper                     # the next round, waiting for its start time
scancel -u $USER -n nd-keeper                    # stop it; the runs it submitted stay queued
```

It runs on `coc-cpu` (account `cse`, QOS `coc-ice`) and logs each round to `runs/slurm/nd-keeper_<job>.out`. It needs to push from a compute node
without a prompt, so your GitHub SSH key must have no passphrase (check with `ssh -o BatchMode=yes -T git@github.com`). `GRES=gpu:v100:1` sends
the runs to V100s; `EVERY=3hours` changes the interval. A run whose job has failed 3 times is not submitted again; `status` lists it with its last log. Fix the cause, delete its logs, and the next round retries it.

### Where the results go

Every job copies its small files into `results/<sweep>/<run name>/` when it finishes (`scripts/collect_results.py`); checkpoints and predictions stay in `runs/`, which is not committed.

```
results/
  zero_corruption/  uga_noisy_seed1/ ... got_pairs866_seed5/               the clean row of every curve (25)
  fullscore/        clean_seed1/ ... clean_seed5/                          the D40 check (the same setting as zero_corruption uga_noisy)
  d27_sweep/        <version>_<cell>_seed<N>/, e.g. uga_noisy_contiguous_marked_0.1_seed3/   (700)
  gothic_size/      <noisy|noiseless>_<list|text>_<level>_seed<N>/        (80)
  relatedness/      rel_<noisy|noiseless>_known_<pgmc|non|ang|fin>_seed<N>/ (40)
each run folder:
  result.json         version, cell, axis, level, seed, the scores of both methods (A@1 per split, old protocol), seconds, GPU, code version
  nd_eval.json, edit_eval.json, nd_eval_train.json, manifest.json     the full evaluation (A@1, A@10, MRR per split; corruption applied)
  words.tsv.gz        one line per scored word: split, original and corrupted form, gold, rank and top candidate of both methods
```

A run's folder name is set by its cell and seed, so the same run always lands in the same folder and different runs never share one. A job skips a run whose result is already in `results/` (yours or one you pulled), and a result is never overwritten by a different one unless `FORCE=1` is set. A folder without `result.json` is incomplete (result.json is written last). About 10 to 40 KB per run, about 20 MB for all 850.

Each result records `code_version`, a hash of the committed harness, adapter, patches, job scripts and grids, and the third-party commits. It does not change when results or documents are committed, so everyone who pulled `main` after this change runs the same version; `team_runs.py status` warns if a share mixes versions (`-edited` means local changes to the code).

### Ting-Ya, once: the 30 tasks already done

The zero-corruption and clean-cell runs are in `runs/` of the PACE clone that ran them. After pulling this change there:

```bash
source envs/activate.sh
bash scripts/push_results.sh
```

It rescores their edit-distance reference with Levenshtein distance (D46), copies all 30 into `results/zero_corruption/` and `results/fullscore/`, and pushes them. The reference numbers in D40 and D41 then change and are updated from these results.

### Analysis and figures (anyone, from a clone with the results pulled)

```bash
git pull
python3 scripts/team_runs.py status                       # everyone's shares
python3 scripts/results_table.py                          # runs/tables/all_runs.csv: one row per run and method
python3 scripts/summarize_zero_corruption.py results/zero_corruption
python3 scripts/summarize_sweep.py results/d27_sweep results/zero_corruption
python3 scripts/summarize_gothic_size.py results/gothic_size --zero results/zero_corruption
python3 scripts/summarize_sweep.py results/relatedness
```

`all_runs.csv` has one row per run and method (NeuroDecipher, edit distance) with version, language, noise, known language, axis, cell, level, seed, A@1, A@10 and MRR overall and per split, the old-protocol score, the chance floor, run time, GPU and code version, so a curve is a filter and a group-by. The zero-corruption rows (axis `clean`, level 0) are the left end of every curve; leave `fullscore` out of curves (it repeats `zero_corruption` uga_noisy). Per-word results: `pandas.read_csv('results/d27_sweep/<run>/words.tsv.gz', sep='\t')`.
