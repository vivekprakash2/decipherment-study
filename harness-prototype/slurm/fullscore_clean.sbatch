#!/usr/bin/env bash
# Check of the full-file scoring path on the clean cell: train NeuroDecipher on the released small Ugaritic-Hebrew file, score on the
# full file (Luo et al. 2019, Section 5), 5 seeds, one per array task. No axis is applied. Nothing else should be rerun with this
# protocol before these five look right (see docs/RUNNING.md, "Training on the small file, scoring on the full file").
#
# Each task writes runs/fullscore/clean_seed<N>/ with
#     nd_eval.json          scored on the full file, with the splits train_cognate (221), train_other (154) and unseen (1,807)
#     nd_eval_train.json    the same model scored the old way (the 221 words, 4,103 candidates), to compare with the 5-seed repro
#     edit_eval.json        the edit-distance reference on the full file (CPU, a few minutes)
# Submit from the repo root, after scripts/prepare_data.sh:
#     mkdir -p runs/slurm && sbatch slurm/fullscore_clean.sbatch
# Summarize with: python3 scripts/summarize_fullscore.py runs/fullscore
# Settings as in slurm/pilot_axes.sbatch (account cse, partition coc-gpu, QOS coc-ice, A40, torch 1.12.1+cu113).
#SBATCH --job-name=nd-fullscore-clean
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=1-5
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

SEED="${SLURM_ARRAY_TASK_ID:?}"
DATA="${UGARITIC_DIR:-data/raw/ugaritic_hebrew}"
RUN="${SWEEP_BASE:-runs/fullscore}/clean_seed${SEED}"
for f in uga-heb.small.no_spe.cog uga-heb.no_spe.cog; do [[ -f "$DATA/$f" ]] || { echo "missing $DATA/$f (scripts/prepare_data.sh)" >&2; exit 1; }; done
RESULT="${RESULTS_BASE:-results/fullscore}/$(basename "$RUN")"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "seed $SEED is already in $RESULT, skipping"; exit 0; fi
if [[ "${FORCE:-0}" != "1" && -f "$RUN/result.json" ]]; then   # finished before results/ existed: publish it and stop
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" || true
  echo "seed $SEED is already done, skipping"; exit 0
fi

rm -rf "$RUN"
echo "seed $SEED on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"
$PY -m harness.cli corrupt --cog "$DATA/uga-heb.small.no_spe.cog" --score-cog "$DATA/uga-heb.no_spe.cog" \
  --lost uga-no_spe --known heb-no_spe --seed "$SEED" --out "$RUN"
$PY adapters/neurodecipher.py --run-dir "$RUN" --score-run-dir "$RUN/eval" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED"
$PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/nd_preds.tsv" --by-split --json > "$RUN/nd_eval.json"
$PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.train.tsv" --json > "$RUN/nd_eval_train.json"
$PY -m harness.cli baseline --run-dir "$RUN/eval" --method edit --pred-out "$RUN/edit_preds.tsv"
$PY -m harness.cli evaluate --run-dir "$RUN/eval" --pred "$RUN/edit_preds.tsv" --by-split --json > "$RUN/edit_eval.json"
$PY scripts/write_result_json.py "$RUN" uga_noisy clean clean none 0 "$SEED" "$SECONDS"
# Copy the small result files into results/ (committed; scripts/collect_results.py says which files). PUBLISH=0 leaves them in runs/ only.
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "seed $SEED finished after $SECONDS s"
