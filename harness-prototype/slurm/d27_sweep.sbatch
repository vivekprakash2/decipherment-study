#!/usr/bin/env bash
# The sign-value, damage and size sweeps of all four versions (Ugaritic-Hebrew and Gothic-Old Norse, noisy and noiseless), trained on the small
# file and scored on the full file (D27, and the same protocol for Gothic since 2026-11-15). NeuroDecipher with the published schedule, one run
# per array task, seeds 1 to 5. The run list is slurm/d27_sweep_grid.tsv (made by scripts/make_d27_grid.py): 700 runs in four blocks.
#     tasks 0-184     uga_noisy      sign values 0-34, damage 35-164, size 165-184
#     tasks 185-369   uga_noiseless  the same
#     tasks 370-534   got_noisy       sign values 370-404, damage 405-534 (the Gothic size sweep is slurm/gothic_size.sbatch)
#     tasks 535-699   got_noiseless  the same
# Each task: corrupt the small file and the full file with the same axis, train through the adapter, score on the full file (with the splits
# train_cognate, train_other, unseen), score the same model the old way, and score the edit-distance reference. The zero-corruption runs
# (slurm/zero_corruption.sbatch) are the "clean" cell of each section.
#
# The default array below is the first block only. Submit the others on purpose, by version:
#     mkdir -p runs/slurm && sbatch slurm/d27_sweep.sbatch                        # uga_noisy, 185 runs
#     sbatch --array=185-369 slurm/d27_sweep.sbatch                               # uga_noiseless
#     MAX_SEED=3 sbatch --array=0-184 slurm/d27_sweep.sbatch                      # seeds 1-3 first (D24); seeds 4-5 later with MAX_SEED=5
# At about 20 minutes a run, a block of 185 is about 62 GPU-hours and all 700 runs about 230 (our estimate; Gothic runs may be shorter).
# Needs data/raw/ugaritic_hebrew/ (scripts/prepare_data.sh) and data/raw/gothic/ with got-non.lemma.noisy.cog, got-non.lemma.small_pairs_only.cog and
# got-non.lemma.full_noisy.cog. Run the PR 15 clean-cell check and the zero-corruption runs first.
# Summarize with: python3 scripts/summarize_sweep.py runs/d27_sweep runs/zero_corruption
# Without Slurm, inside a GPU session: SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=40 bash slurm/d27_sweep.sbatch
# SKIP_NEUROD=1 runs only the setup and the reference; SKIP_EDIT=1 leaves the reference out; PYTHON, SWEEP_BASE, UGARITIC_DIR, GOTHIC_DIR and GRID
# override paths. A run that is already done is skipped (FORCE=1 redoes it).
#
# Settings as in slurm/zero_corruption.sbatch.
#SBATCH --job-name=nd-d27-sweep
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-184
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/d27_sweep_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ VERSION CELL AXIS PARAMS LEVEL SEED DATADIR TRAINFILE FULLFILE LOST KNOWN <<< "$ROW"
if (( SEED > ${MAX_SEED:-5} )); then echo "task $TASK: seed $SEED is above MAX_SEED, skipping"; exit 0; fi

case "$DATADIR" in
  ugaritic) DIR="${UGARITIC_DIR:-data/raw/ugaritic_hebrew}" ;;
  gothic)   DIR="${GOTHIC_DIR:-data/raw/gothic}" ;;
  *) echo "unknown data directory $DATADIR" >&2; exit 1 ;;
esac
TRAIN="$DIR/$TRAINFILE"; FULL="$DIR/$FULLFILE"
for f in "$TRAIN" "$FULL"; do [[ -f "$f" ]] || { echo "missing $f (see the header of this script)" >&2; exit 1; }; done
RUN="${SWEEP_BASE:-runs/d27_sweep}/${VERSION}_${CELL}_seed${SEED}"
RESULT="${RESULTS_BASE:-results/d27_sweep}/$(basename "$RUN")"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "task $TASK: $RUN is already in $RESULT, skipping"; exit 0; fi
if [[ "${FORCE:-0}" != "1" && -f "$RUN/result.json" ]]; then   # finished before results/ existed: publish it and stop
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" || true
  echo "task $TASK: $RUN is already done, skipping"; exit 0
fi

rm -rf "$RUN"
echo "task $TASK: $VERSION $CELL ($AXIS $PARAMS), seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.cli corrupt --cog "$TRAIN" --score-cog "$FULL" --lost "$LOST" --known "$KNOWN" --apply "$AXIS" "$PARAMS" --seed "$SEED" --out "$RUN"
if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --score-run-dir "$RUN/eval" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/nd_preds.tsv" --by-split --json > "$RUN/nd_eval.json"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.train.tsv" --json > "$RUN/nd_eval_train.json"
fi
if [[ "${SKIP_EDIT:-0}" != "1" ]]; then
  $PY -m harness.cli baseline --run-dir "$RUN/eval" --method edit --pred-out "$RUN/edit_preds.tsv"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/edit_preds.tsv" --by-split --json > "$RUN/edit_eval.json"
fi
$PY scripts/write_result_json.py "$RUN" "$VERSION" "$CELL" "$AXIS" "$PARAMS" "$LEVEL" "$SEED" "$SECONDS"
# Copy the small result files into results/ (committed; scripts/collect_results.py says which files). PUBLISH=0 leaves them in runs/ only.
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "task $TASK finished after $SECONDS s"
