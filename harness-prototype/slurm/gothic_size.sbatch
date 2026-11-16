#!/usr/bin/env bash
# Gothic size sweep (the proposal's size axis, both definitions): NeuroDecipher with the published schedule, one run per array task.
# The run list is slurm/gothic_size_grid.tsv (made by scripts/make_gothic_size_grid.py): 80 runs.
#     tasks 0-19    noisy, thin the word list    (keep 50, 25, 10, 5% of the lost-side words, 5 seeds each)
#     tasks 20-39   noisy, thin the corpus text  (keep 50, 25, 10, 5% of the sentences, 5 seeds each)
#     tasks 40-59   noiseless, thin the word list
#     tasks 60-79   noiseless, thin the corpus text
# Every run trains on a thinned small file and is scored on the full noisy file (866 words, 4,637 candidates), as in
# slurm/zero_corruption.sbatch, and also scores the model the old way and the edit-distance reference. The zero-corruption runs of the same
# versions (got_noisy, got_noiseless) are the 100% level.
#
# Needs in data/raw/gothic/ (upload from gothic-dataset/out; data/raw/ is gitignored): got-non.lemma.noisy.cog,
# got-non.lemma.small_pairs_only.cog, got-non.lemma.full_noisy.cog and the folder size_text/ (40 files, for the text tasks).
# Submit from the repo root:
#     mkdir -p runs/slurm && sbatch slurm/gothic_size.sbatch
#     MAX_SEED=3 sbatch slurm/gothic_size.sbatch         # seeds 1-3 first (D24); tasks of higher seeds exit at once. Run seeds 4-5 later with MAX_SEED=5
# Summarize with: python3 scripts/summarize_gothic_size.py runs/gothic_size --zero runs/zero_corruption
# Without Slurm, inside a GPU session: SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=22 bash slurm/gothic_size.sbatch
# SKIP_NEUROD=1 runs only the setup and the reference; SKIP_EDIT=1 leaves the reference out; PYTHON, SWEEP_BASE, GOTHIC_DIR and GRID override paths.
# A run that is already done is skipped (FORCE=1 redoes it). About 20 minutes per task (fewer training words run faster), so 3 hours is generous.
#SBATCH --job-name=nd-gothic-size
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-79
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/gothic_size_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ VERSION METHOD LEVEL SEED TRAINFILE PARAMS <<< "$ROW"
if (( SEED > ${MAX_SEED:-5} )); then echo "task $TASK: seed $SEED is above MAX_SEED, skipping"; exit 0; fi

GOT="${GOTHIC_DIR:-data/raw/gothic}"
TRAIN="$GOT/$TRAINFILE"
FULL="$GOT/got-non.lemma.full_noisy.cog"
for f in "$TRAIN" "$FULL"; do [[ -f "$f" ]] || { echo "missing $f (see the header of this script)" >&2; exit 1; }; done
RUN="${SWEEP_BASE:-runs/gothic_size}/${VERSION}_${METHOD}_${LEVEL}_seed${SEED}"
RESULT="${RESULTS_BASE:-results/gothic_size}/$(basename "$RUN")"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "task $TASK: $RUN is already in $RESULT, skipping"; exit 0; fi
if [[ "${FORCE:-0}" != "1" && -f "$RUN/result.json" ]]; then   # finished before results/ existed: publish it and stop
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" || true
  echo "task $TASK: $RUN is already done, skipping"; exit 0
fi

APPLY=()
if [[ "$METHOD" == list ]]; then APPLY=(--apply size "$PARAMS"); fi   # the text files are already thinned
rm -rf "$RUN"
echo "task $TASK: $VERSION, thin the $METHOD to $LEVEL, seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.cli corrupt --cog "$TRAIN" --score-cog "$FULL" --lost got --known non ${APPLY[@]+"${APPLY[@]}"} --seed "$SEED" --out "$RUN"
if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --score-run-dir "$RUN/eval" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/nd_preds.tsv" --by-split --json > "$RUN/nd_eval.json"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.train.tsv" --json > "$RUN/nd_eval_train.json"
fi
if [[ "${SKIP_EDIT:-0}" != "1" ]]; then
  $PY -m harness.cli baseline --run-dir "$RUN/eval" --method edit --pred-out "$RUN/edit_preds.tsv"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/edit_preds.tsv" --by-split --json > "$RUN/edit_eval.json"
fi
# result.json in the format of scripts/summarize_sweep.py: one section per version and way of thinning (size = the word list, as in the Ugaritic
# size cells of slurm/d27_sweep.sbatch; size_text = the corpus text), one row per level.
if [[ "$METHOD" == list ]]; then AXIS=size; CELL="size_${LEVEL}"; else AXIS=size_text; CELL="size_text_${LEVEL}"; PARAMS="text_keep_fraction=$LEVEL"; fi
$PY scripts/write_result_json.py "$RUN" "got_${VERSION}" "$CELL" "$AXIS" "$PARAMS" "$LEVEL" "$SEED" "$SECONDS"
# Copy the small result files into results/ (committed; scripts/collect_results.py says which files). PUBLISH=0 leaves them in runs/ only.
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "task $TASK finished after $SECONDS s"
