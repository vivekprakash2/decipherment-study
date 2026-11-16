#!/usr/bin/env bash
# All-axes pilot sweep (every axis a method can run today), NeuroDecipher with the published schedule. One run per array task.
# This is the old protocol (train and score the small file); the 11/11 sweep was run with it. The rerun under D27 (train small, score full,
# four versions) is slurm/d27_sweep.sbatch, and relatedness with the Finnish control (tasks 0-8 and 108-110 here, never run) is slurm/relatedness.sbatch.
# The run list is slurm/pilot_axes_grid.tsv (made by scripts/make_pilot_grid.py): 111 runs, 3 seeds per cell.
#     tasks 0-8     relatedness on Gothic: Proto-Germanic, Old Norse, Old English (one cognate per Gothic word, 717 words)
#     tasks 9-29    sign values on Ugaritic-Hebrew: bijective 100%; many-to-one and one-to-many at 25, 50, 75%
#     tasks 30-41   size on Ugaritic-Hebrew: keep 50, 25, 10, 5% of the words
#     tasks 42-107  damage on Ugaritic-Hebrew: contiguous marked 5, 15%, and the other five variants (contiguous, uniform, edge; marked and
#                   unmarked) at 10, 20, 30, 50%. Contiguous marked at 10-50% is the damage pilot.
#     tasks 108-110 the unrelated control: Finnish words with a random pairing to the Gothic words (no gold), one pairing per seed
# Each task: make a run directory (apply the axis, if any), train NeuroDecipher through the adapter, score it, and score an
# edit-distance reference. Gothic runs pass --inc auto, because 717 cognates need a faster cognate schedule than the default.
#
# Run scripts/stage_pilot_inputs.sh to copy the Gothic and Finnish files (team repo layout). Needs data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog (see docs/PACE.md) and, for tasks 0-8, the three Gothic files in
# data/raw/gothic/ (got-pgmc|non|ang.common.single.pairs_only.cog, and for tasks 108-110 got-fin.control.seed1|2|3.cog; docs/PACE.md has the checksums). Submit from the repo root:
#     mkdir -p runs/slurm && sbatch --gres=gpu:v100:1 slurm/pilot_axes.sbatch       # A40, A100 and V100 work
#     sbatch --array=0-8 slurm/pilot_axes.sbatch                                      # only some tasks
# Or run one task inside a GPU session, without Slurm:
#     SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=3 bash slurm/pilot_axes.sbatch
# Results: <base>/<dataset>_<cell>_seed<N>/result.json. Summarize together with the damage pilot:
#     python3 scripts/summarize_sweep.py runs/damage_pilot runs/pilot_axes
# Set SKIP_NEUROD=1 to run only the setup and the edit-distance reference (works on a CPU node or a laptop).
# Set PYTHON=python3 where `python` is not the project python; SWEEP_BASE, GOTHIC_DIR, UGARITIC_DIR and GRID override paths.
#
# Settings are those of the ICE jobs we used before (account cse, partition coc-gpu, QOS coc-ice). Ugaritic runs take about 20
# minutes alone on one GPU, Gothic runs about 10 minutes, so 3 hours is a generous limit.
#SBATCH --job-name=nd-axes-pilot
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-110
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

TASK="${SLURM_ARRAY_TASK_ID:?}"
GRID="${GRID:-slurm/pilot_axes_grid.tsv}"
ROW=$(awk -F'\t' -v t="$TASK" 'NR > 1 && $1 == t' "$GRID")
[[ -n "$ROW" ]] || { echo "task $TASK is not in $GRID" >&2; exit 1; }
IFS=$'\t' read -r _ DATASET CELL AXIS PARAMS LEVEL SEED COGFILE LOST KNOWN INC <<< "$ROW"

BASE="${SWEEP_BASE:-runs/pilot_axes}"
RUN="$BASE/${DATASET}_${CELL}_seed${SEED}"
# Submitting the same array again is safe: a run that already has a NeuroDecipher result is skipped (set FORCE=1 to redo it).
# A run that was cut off has no result.json and starts again from scratch. Do not resubmit while the same tasks are still queued or running.
if [[ "${FORCE:-0}" != "1" && "${SKIP_NEUROD:-0}" != "1" && -f "$RUN/result.json" ]] && grep -q '"neurodecipher"' "$RUN/result.json"; then
  echo "task $TASK: $DATASET $CELL seed $SEED is already done, skipping"
  exit 0
fi

case "$DATASET" in
  ugaritic) COG="${UGARITIC_DIR:-data/raw/ugaritic_hebrew}/$COGFILE" ;;
  gothic)   COG="${GOTHIC_DIR:-data/raw/gothic}/$COGFILE" ;;
  *) echo "unknown dataset $DATASET" >&2; exit 1 ;;
esac
[[ -f "$COG" ]] || { echo "missing $COG (see docs/PACE.md)" >&2; exit 1; }

APPLY=()
case "$AXIS" in
  sign_values|damage|size) APPLY=(--apply "$AXIS" "$PARAMS") ;;
  relatedness) ;;   # no corruption: the known-language file is the variable
  *) echo "unknown axis $AXIS" >&2; exit 1 ;;
esac
INC_ARGS=()
if [[ "$INC" != "50" ]]; then INC_ARGS=(--inc "$INC"); fi

mkdir -p "$BASE"
rm -rf "$RUN"
echo "task $TASK: $DATASET $CELL ($AXIS $PARAMS), seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.cli corrupt --cog "$COG" --lost "$LOST" --known "$KNOWN" ${APPLY[@]+"${APPLY[@]}"} --seed "$SEED" --out "$RUN"

if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED" ${INC_ARGS[@]+"${INC_ARGS[@]}"}
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --json > "$RUN/nd_eval.json"
fi
$PY -m harness.cli baseline --run-dir "$RUN" --method edit --pred-out "$RUN/edit_preds.tsv"
$PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --json > "$RUN/edit_eval.json"

GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || true)
CODE_COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
# A version of the code that depends on its content, not on the commit, so a copy of the code in another repo gives the same value.
# It covers the harness, the adapter, this script and the grid, the patches and the pinned third-party commits; "-edited" means local changes.
CODE_VERSION=$( (git rev-parse HEAD:./harness HEAD:./adapters HEAD:./patches HEAD:./slurm/pilot_axes.sbatch HEAD:./slurm/pilot_axes_grid.tsv \
  HEAD:./third_party/MANIFEST.tsv 2>/dev/null | git hash-object --stdin | cut -c1-8) || echo unknown)
if ! git diff --quiet HEAD -- harness adapters patches slurm third_party/MANIFEST.tsv 2>/dev/null; then CODE_VERSION="${CODE_VERSION}-edited"; fi
$PY - "$DATASET" "$CELL" "$AXIS" "$PARAMS" "$LEVEL" "$SEED" "$RUN" "$SECONDS" "${GPU_NAME:-none}" "$CODE_COMMIT" "$CODE_VERSION" <<'PY'
import json, sys
from pathlib import Path
dataset, cell, axis, params, level, seed, run, seconds, gpu, commit, version = sys.argv[1:]
run = Path(run)
manifest = json.loads((run / 'manifest.json').read_text())
result = {'dataset': dataset, 'cell': cell, 'axis': axis, 'params': params, 'level': float(level), 'seed': int(seed),
          'seconds': int(seconds), 'gpu': gpu, 'code_commit': commit, 'code_version': version, 'corruption': manifest.get('axes', []), 'methods': {}}
for method, name in (('neurodecipher', 'nd_eval.json'), ('edit_distance', 'edit_eval.json')):
    p = run / name
    if p.exists():
        r = json.loads(p.read_text())
        result['methods'][method] = {k: r[k] for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')}
        result['methods'][method]['floor_A@10'] = r['floor']['A@10']
(run / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({k: v for k, v in result.items() if k != 'corruption'}))
PY
echo "task $TASK finished after $SECONDS s"
