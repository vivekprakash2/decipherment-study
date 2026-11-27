#!/usr/bin/env bash
# Segmentation sweep: remove a fraction of the word boundaries and give the merged chunks to NeuroDecipher as a word list
# (harness/text_wordlist.py). One run per array task, the rows of slurm/segmentation_grid.tsv (scripts/make_segmentation_grid.py):
# 80 runs, seed changing fastest. Tasks 0-24 are Ugaritic at every whitespace ratio; tasks 25-29 are Gothic fully segmented
# (the all-chunk floor). Tasks 30-54 and 55-79 are the gold-chunk versions (uga_text_gold, got_text_lemma_gold): training keeps
# only chunk types that contain a cognate. Task 0 is Ugaritic fully segmented, seed 1; task 20 is Ugaritic with no spaces, seed 1.
# The level that also removes line breaks is not run (chunks of thousands of characters); it is reported as a cell the method fails.
#
# Each task trains on the chunks and scores the same file (there is no separate full file for running text). NeuroDecipher is told
# how many chunk types still contain a cognate, and --inc auto sizes the schedule to that number. Both methods are scored twice over
# every gold token: chunk-initial (the headline; a token counts only when it starts its chunk) and any position. The edit-distance
# reference is scored the same way. The word-list score of the chunk types is kept too (nd_eval_types.json, edit_eval_types.json).
#
# Submit with the runner, which sends seeds 1-3 first and leaves 4 and 5 for later (nothing is rebuilt to add them):
#     bash scripts/stage_text_inputs.sh
#     python3 scripts/segmentation_runs.py status
#     python3 scripts/segmentation_runs.py submit --dry-run
#     python3 scripts/segmentation_runs.py submit
#     python3 scripts/segmentation_runs.py submit --max-seed 5     # the two seeds held back, once 1-3 look right
# A bare sbatch runs only tasks 0-2 (Ugaritic, all spaces kept, seeds 1-3), so it cannot start the whole sweep by accident.
# Smoke test, inside a GPU session, from harness-prototype/ (PUBLISH is forced off, so it never lands in results/):
#     PRESET=smoke SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=0 bash slurm/segmentation.sbatch
#     PRESET=smoke SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=20 bash slurm/segmentation.sbatch
# SKIP_NEUROD=1 runs the setup and the reference; SKIP_EDIT=1 leaves the reference out. PRESET defaults to paper; anything else
# (quick, smoke) sets PUBLISH=0. PYTHON, SWEEP_BASE, RESULTS_BASE, TEXT_DIR and GRID override paths. MAX_SEED skips higher seeds
# (default 5; the runner passes the seed cap it was given). A run already in results/segmentation/ is skipped (FORCE=1 redoes it).
# Needs the four text files in data/raw/text/ (bash scripts/stage_text_inputs.sh). Four hours is a guess: the chunk lists are larger
# than the word-list sweeps, so check the smoke run before submitting the grid.
#SBATCH --job-name=nd-segmentation
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --array=0-2
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from harness-prototype/}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"
PRESET="${PRESET:-paper}"
if [[ "$PRESET" != "paper" ]]; then PUBLISH=0; fi   # a smoke or quick run must not land in results/

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/segmentation_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ VERSION CELL RATIO LEVEL SEED TEXT KNOWN_FILE MAX_CHARS <<< "$ROW"
if (( SEED > ${MAX_SEED:-5} )); then echo "task $TASK: seed $SEED is above MAX_SEED, skipping"; exit 0; fi

case "$VERSION" in
  uga_text|uga_text_gold) LOST=uga; KNOWN_LANG=heb ;;
  got_text_lemma|got_text_lemma_gold) LOST=got; KNOWN_LANG=non ;;
  *) echo "unknown version $VERSION" >&2; exit 1 ;;
esac
GOLD=()
if [[ "$VERSION" == *_gold ]]; then GOLD=(--gold-chunks-only); fi
if [[ -n "${TEXT_DIR:-}" ]]; then
  TEXT="${TEXT_DIR}/$(basename "$TEXT")"
  KNOWN_FILE="${TEXT_DIR}/$(basename "$KNOWN_FILE")"
fi
for f in "$TEXT" "$KNOWN_FILE"; do [[ -f "$f" ]] || { echo "missing $f (bash scripts/stage_text_inputs.sh)" >&2; exit 1; }; done

NAME="${VERSION}_${CELL}_seed${SEED}"
RUN="${SWEEP_BASE:-runs/segmentation}/$NAME"
RESULT="${RESULTS_BASE:-results/segmentation}/$NAME"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "task $TASK: $RUN is already in $RESULT, skipping"; exit 0; fi

rm -rf "$RUN"
echo "task $TASK: $NAME (ratio $RATIO, max_chunk_chars $MAX_CHARS, preset $PRESET), on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.text_wordlist build --text "$TEXT" --known-vocab "$KNOWN_FILE" --lost "$LOST" --known "$KNOWN_LANG" \
  --ratio "$RATIO" --seed "$SEED" --max-chunk-chars "$MAX_CHARS" ${GOLD+"${GOLD[@]}"} --out "$RUN"
if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --pred-out "$RUN/nd_preds.tsv" --preset "$PRESET" --inc auto --gpu 0 --seed "$SEED"
  $PY -m harness.text_wordlist score --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --rule initial --json > "$RUN/nd_eval.json"
  $PY -m harness.text_wordlist score --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --rule any --json > "$RUN/nd_eval_any.json"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --json > "$RUN/nd_eval_types.json"
fi
if [[ "${SKIP_EDIT:-0}" != "1" ]]; then
  $PY -m harness.cli baseline --run-dir "$RUN" --method edit --pred-out "$RUN/edit_preds.tsv" --seed "$SEED"
  $PY -m harness.text_wordlist score --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --rule initial --json > "$RUN/edit_eval.json"
  $PY -m harness.text_wordlist score --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --rule any --json > "$RUN/edit_eval_any.json"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --json > "$RUN/edit_eval_types.json"
fi
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/write_segmentation_result.py "$RUN" "$RESULT" "$VERSION" "$CELL" "ratio=$RATIO" "$LEVEL" "$SEED" "$SECONDS" \
    $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "task $TASK finished after $SECONDS s"
