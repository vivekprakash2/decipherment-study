#!/usr/bin/env bash
# Relatedness sweep under the train-small, score-full protocol: Gothic against Proto-Germanic, Old Norse, Old English and the unrelated Finnish
# control, noisy and noiseless, seeds 1 to 5. NeuroDecipher with the published schedule, one run per array task. The run list is
# slurm/relatedness_grid.tsv (made by scripts/make_relatedness_grid.py): 40 runs.
#     tasks 0-19    noisy training file:     Proto-Germanic 0-4, Old Norse 5-9, Old English 10-14, Finnish 15-19
#     tasks 20-39   noiseless training file: the same order
# Each run trains on 250 of the 717 Gothic words with a cognate in every language and is scored on all 717 against a candidate pool that has the
# same size for every language (4,232 words; the training pool has 3,765), with the splits train_cognate and unseen, and also scores the model
# the old way and the edit-distance reference. Finnish has no gold (a random pairing per seed), so its expected score is chance.
#
# Needs in data/raw/gothic/ (upload the folder gothic-dataset/out/relatedness/ as data/raw/gothic/relatedness/; data/raw/ is gitignored).
# Submit from the repo root, after the clean-cell check:
#     mkdir -p runs/slurm && sbatch slurm/relatedness.sbatch
#     MAX_SEED=3 sbatch slurm/relatedness.sbatch          # seeds 1-3 first (D24); seeds 4-5 later with MAX_SEED=5
# Summarize with: python3 scripts/summarize_sweep.py runs/relatedness
# Without Slurm, inside a GPU session: SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=7 bash slurm/relatedness.sbatch
# SKIP_NEUROD=1 runs only the setup and the reference; SKIP_EDIT=1 leaves the reference out; PYTHON, SWEEP_BASE, GOTHIC_DIR and GRID override paths.
# A run that is already done is skipped (FORCE=1 redoes it). Settings as in slurm/zero_corruption.sbatch.
#SBATCH --job-name=nd-relatedness
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-39
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/relatedness_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ VERSION KNOWN LEVEL SEED TRAINFILE FULLFILE <<< "$ROW"
if (( SEED > ${MAX_SEED:-5} )); then echo "task $TASK: seed $SEED is above MAX_SEED, skipping"; exit 0; fi

GOT="${GOTHIC_DIR:-data/raw/gothic}"
TRAIN="$GOT/$TRAINFILE"; FULL="$GOT/$FULLFILE"
for f in "$TRAIN" "$FULL"; do [[ -f "$f" ]] || { echo "missing $f (see the header of this script)" >&2; exit 1; }; done
CELL="known_${KNOWN}"
RUN="${SWEEP_BASE:-runs/relatedness}/rel_${VERSION}_${CELL}_seed${SEED}"
RESULT="${RESULTS_BASE:-results/relatedness}/$(basename "$RUN")"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "task $TASK: $RUN is already in $RESULT, skipping"; exit 0; fi
if [[ "${FORCE:-0}" != "1" && -f "$RUN/result.json" ]]; then   # finished before results/ existed: publish it and stop
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" || true
  echo "task $TASK: $RUN is already done, skipping"; exit 0
fi

rm -rf "$RUN"
echo "task $TASK: $VERSION, known language $KNOWN, seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.cli corrupt --cog "$TRAIN" --score-cog "$FULL" --lost got --known "$KNOWN" --seed "$SEED" --out "$RUN"   # no axis: the known language is the variable
if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --score-run-dir "$RUN/eval" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/nd_preds.tsv" --by-split --json > "$RUN/nd_eval.json"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.train.tsv" --json > "$RUN/nd_eval_train.json"
fi
if [[ "${SKIP_EDIT:-0}" != "1" ]]; then
  $PY -m harness.cli baseline --run-dir "$RUN/eval" --method edit --pred-out "$RUN/edit_preds.tsv"
  $PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/edit_preds.tsv" --by-split --json > "$RUN/edit_eval.json"
fi
# result.json in the format of scripts/summarize_sweep.py: one section per noise version, one row per known language.
$PY scripts/write_result_json.py "$RUN" "rel_${VERSION}" "$CELL" relatedness "known=$KNOWN" "$LEVEL" "$SEED" "$SECONDS"
# Copy the small result files into results/ (committed; scripts/collect_results.py says which files). PUBLISH=0 leaves them in runs/ only.
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "task $TASK finished after $SECONDS s"
