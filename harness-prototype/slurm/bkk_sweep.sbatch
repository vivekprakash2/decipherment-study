#!/usr/bin/env bash
# The BK&K MATCHER baseline (adapters/bkk_matcher.py) on the Ugaritic noiseless cells of our sweeps, on CPU: one run per array task, the rows of
# slurm/bkk_grid.tsv (scripts/make_bkk_grid.py; 190 runs, Ugaritic noiseless only). Each row is the twin of a NeuroDecipher run: the same files, corruption and seed, so
# `harness.cli corrupt` makes the same run directory, and the result goes to results/bkk/<NeuroDecipher sweep>/<NeuroDecipher run name>/.
#
#     python3 scripts/bkk_runs.py submit            # what is missing, as many tasks as the queue allows (run again when tasks finish)
#     python3 scripts/bkk_runs.py status
#     sbatch --array=0-4 slurm/bkk_sweep.sbatch     # by hand: the five zero-corruption runs
#
# Restarts and the ranking run in parallel on the job's CPUs (--workers = SLURM_CPUS_PER_TASK); the result does not depend on the number of CPUs.
# A run whose result is already in results/bkk/ is skipped (FORCE=1 redoes it). Why only Ugaritic noiseless: scripts/make_bkk_grid.py.
# Without Slurm: SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=0 SLURM_CPUS_PER_TASK=4 bash slurm/bkk_sweep.sbatch
#SBATCH --job-name=bkk-sweep
#SBATCH --account=cse
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --array=0-4
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from harness-prototype/}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1   # parallel over restarts, not inside numpy
PY="${PYTHON:-python}"

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/bkk_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ SWEEP NAME VERSION CELL AXIS PARAMS LEVEL SEED TRAIN FULL LOST KNOWN APPLY RESTARTS <<< "$ROW"
for f in "$TRAIN" "$FULL"; do [[ -f "$f" ]] || { echo "missing $f (bash scripts/prepare_data.sh && bash scripts/stage_sweep_inputs.sh)" >&2; exit 1; }; done

RUN="${SWEEP_BASE:-runs/bkk}/$SWEEP/$NAME"
RESULT="${RESULTS_BASE:-results/bkk}/$SWEEP/$NAME"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "task $TASK: $RESULT exists, skipping"; exit 0; fi
APPLY_ARGS=()
if [[ "$APPLY" != "-" ]]; then APPLY_ARGS=(--apply "$APPLY" "$PARAMS"); fi
rm -rf "$RUN"
echo "task $TASK: $SWEEP $NAME ($AXIS $PARAMS), seed $SEED, $RESTARTS restarts, on $(hostname) with ${SLURM_CPUS_PER_TASK:-1} CPUs"

$PY -m harness.cli corrupt --cog "$TRAIN" --score-cog "$FULL" --lost "$LOST" --known "$KNOWN" ${APPLY_ARGS[@]+"${APPLY_ARGS[@]}"} --seed "$SEED" --out "$RUN"
$PY adapters/bkk_matcher.py --run-dir "$RUN" --score-run-dir "$RUN/eval" --pred-out "$RUN/bkk_preds.tsv" --restarts "$RESTARTS" --seed "$SEED" \
  --workers "${SLURM_CPUS_PER_TASK:-1}"
$PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/bkk_preds.tsv" --by-split --json > "$RUN/bkk_eval.json"
$PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/bkk_preds.train.tsv" --json > "$RUN/bkk_eval_train.json"
$PY scripts/write_bkk_result.py "$RUN" "$RESULT" "$SWEEP" "$NAME" "$VERSION" "$CELL" "$AXIS" "$PARAMS" "$LEVEL" "$SEED" "$SECONDS" \
  $([[ "${FORCE:-0}" == "1" ]] && echo --force)
echo "task $TASK finished after $SECONDS s"
