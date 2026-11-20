#!/usr/bin/env bash
# Zero-corruption runs of the four versions (language pair x noise), 5 seeds each: the starting point of every curve.
#
#   task / 5   version        training file                                scored on
#   0          uga_noisy      uga-heb.small.no_spe.cog (221 pairs + noise)   the full file (2,182 words, 39,451 candidates)
#   1          uga_noiseless  uga-heb.small.pairs_only.cog (221 pairs)       the full file
#   2          got_noisy      got-non.lemma.noisy.cog (250 pairs + noise)    got-non.lemma.full_noisy.cog (866 words, 4,637 candidates)
#   3          got_noiseless  got-non.lemma.small_pairs_only.cog (250 pairs) the full noisy file
#   4          got_pairs866   got-non.lemma.pairs_only.cog (866 pairs)       the same file (reference, not part of the default array)
#   task % 5 + 1 is the seed. The default array is tasks 0-19; the reference is `--array=20-24`. Lemma level for both pairs.
#
# All four versions train on a small file and are scored on the full file (D27 for Ugaritic, decided 2026-11-14 for Gothic), with the
# splits train_cognate, train_other and unseen in <run>/eval, and both noise versions of a language share one scoring file, so only the
# training noise differs. Each also reports the score the old way (the training words, the training pool) so the earlier five-seed
# Ugaritic reproduction (0.642, sd 0.058) can be compared. got_pairs866 is the earlier Gothic setup (train on all 866 pairs and score the
# same file): it shows what the larger training set is worth, since the noiseless 250-pair version scores lower than it.
#
# Every task also scores the edit-distance reference. On the Ugaritic full file that needs the C package `editdistance` (pure Python
# takes hours on a 39,451-word pool); set SKIP_EDIT=1 to leave it out.
#
# Needs data/raw/ugaritic_hebrew/ (scripts/prepare_data.sh, which also writes the pairs-only file) and, in data/raw/gothic/, from
# gothic-dataset/out (data/raw/ is gitignored): got-non.lemma.noisy.cog, got-non.lemma.small_pairs_only.cog, got-non.lemma.full_noisy.cog
# and, for the reference, got-non.lemma.pairs_only.cog.
# Submit from the repo root, after scripts/prepare_data.sh:
#     mkdir -p runs/slurm && sbatch slurm/zero_corruption.sbatch
#     sbatch --array=2,3,7,8 slurm/zero_corruption.sbatch        # some tasks only (version index * 5 + seed - 1)
# Summarize with: python3 scripts/summarize_zero_corruption.py runs/zero_corruption
# Without Slurm, inside a GPU session: SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=7 bash slurm/zero_corruption.sbatch
# SKIP_NEUROD=1 runs only the setup and the reference (a CPU check of the file paths).
#
# Settings as in slurm/fullscore_clean.sbatch (account cse, partition coc-gpu, QOS coc-ice, A40, torch 1.12.1+cu113). About 20 to 25
# minutes per task on the small files; the 866-pair Gothic file may take longer, so the limit is generous.
#SBATCH --job-name=nd-zero-corruption
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-19   # 20-24 is the got_pairs866 reference
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

VERSIONS=(uga_noisy uga_noiseless got_noisy got_noiseless got_pairs866)
TASK="${SLURM_ARRAY_TASK_ID:?}"
VERSION="${VERSIONS[$((TASK / 5))]:?task out of range (0-24)}"
SEED=$((TASK % 5 + 1))
UGA="${UGARITIC_DIR:-data/raw/ugaritic_hebrew}"
GOT="${GOTHIC_DIR:-data/raw/gothic}"
RUN="${SWEEP_BASE:-runs/zero_corruption}/${VERSION}_seed${SEED}"

need() { [[ -f "$1" ]] || { echo "missing $1 (see the header of this script)" >&2; exit 1; }; }
INC_ARGS=()
case "$VERSION" in
  uga_noisy)     TRAIN="$UGA/uga-heb.small.no_spe.cog";      FULL="$UGA/uga-heb.no_spe.cog"; LOST=uga-no_spe; KNOWN=heb-no_spe ;;
  uga_noiseless) TRAIN="$UGA/uga-heb.small.pairs_only.cog";  FULL="$UGA/uga-heb.no_spe.cog"; LOST=uga-no_spe; KNOWN=heb-no_spe ;;
  got_noisy)     TRAIN="$GOT/got-non.lemma.noisy.cog";            FULL="$GOT/got-non.lemma.full_noisy.cog"; LOST=got; KNOWN=non ;;
  got_noiseless) TRAIN="$GOT/got-non.lemma.small_pairs_only.cog"; FULL="$GOT/got-non.lemma.full_noisy.cog"; LOST=got; KNOWN=non ;;
  got_pairs866)  TRAIN="$GOT/got-non.lemma.pairs_only.cog";       FULL=""; LOST=got; KNOWN=non; INC_ARGS=(--inc auto) ;;  # all 866 pairs must be trusted
esac
need "$TRAIN"; [[ -z "$FULL" ]] || need "$FULL"
RESULT="${RESULTS_BASE:-results/zero_corruption}/$(basename "$RUN")"
if [[ "${FORCE:-0}" != "1" && -f "$RESULT/result.json" ]]; then echo "$VERSION seed $SEED is already in $RESULT, skipping"; exit 0; fi
if [[ "${FORCE:-0}" != "1" && -f "$RUN/result.json" ]]; then   # finished before results/ existed: publish it and stop
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" || true
  echo "$VERSION seed $SEED is already done, skipping"; exit 0
fi

rm -rf "$RUN"
echo "task $TASK: $VERSION, seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"
if [[ -n "$FULL" ]]; then
  # Train on the small file, score on the full file. No axis is applied, so the seed only fixes the model.
  $PY -m harness.cli corrupt --cog "$TRAIN" --score-cog "$FULL" --lost "$LOST" --known "$KNOWN" --seed "$SEED" --out "$RUN"
  EVAL="$RUN/eval"
  if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
    $PY adapters/neurodecipher.py --run-dir "$RUN" --score-run-dir "$EVAL" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED" ${INC_ARGS[@]+"${INC_ARGS[@]}"}
    $PY -m harness.cli evaluate --run-dir "$EVAL" --pred "$RUN/nd_preds.tsv" --by-split --json > "$RUN/nd_eval.json"
    $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.train.tsv" --json > "$RUN/nd_eval_train.json"
  fi
  EVAL_ARGS=(--by-split)
else
  $PY -m harness.cli corrupt --cog "$TRAIN" --lost "$LOST" --known "$KNOWN" --seed 0 --out "$RUN"   # no axes: a clean run directory
  EVAL="$RUN"
  if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
    $PY adapters/neurodecipher.py --run-dir "$RUN" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED" ${INC_ARGS[@]+"${INC_ARGS[@]}"}
    $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --json > "$RUN/nd_eval.json"
  fi
  EVAL_ARGS=()
fi
if [[ "${SKIP_EDIT:-0}" != "1" ]]; then
  $PY -m harness.cli baseline --run-dir "$EVAL" --method edit --pred-out "$RUN/edit_preds.tsv"
  $PY -m harness.cli evaluate --run-dir "$EVAL" --pred "$RUN/edit_preds.tsv" ${EVAL_ARGS[@]+"${EVAL_ARGS[@]}"} --json > "$RUN/edit_eval.json"
fi
# result.json in the format of scripts/summarize_sweep.py: the "clean" cell of the version, the reference row of its sweep tables.
$PY scripts/write_result_json.py "$RUN" "$VERSION" clean clean none 0 "$SEED" "$SECONDS"
# Copy the small result files into results/ (committed; scripts/collect_results.py says which files). PUBLISH=0 leaves them in runs/ only.
if [[ "${SKIP_NEUROD:-0}" != "1" && "${PUBLISH:-1}" == "1" ]]; then
  $PY scripts/collect_results.py --run "$RUN" --dest "$(dirname "$RESULT")" $([[ "${FORCE:-0}" == "1" ]] && echo --force)
fi
echo "$VERSION seed $SEED finished after $SECONDS s"
