#!/usr/bin/env bash
# Pilot sweep: the damage axis on Ugaritic-Hebrew (small file), NeuroDecipher with the published schedule.
# Each task: make a corrupted run directory, train NeuroDecipher through the adapter, score it, and score an edit-distance
# reference. One seed is both the corruption seed and the model seed.
#
# Task layout (the default array 0-14 is the reduced pilot, 15 runs):
#     0-2    clean (no corruption), seeds 1-3
#     3-14   first variant (contiguous damage, lacunae marked): rates 0.1, 0.2, 0.3, 0.5 x seeds 1-3
#     15-26  contiguous damage, lacunae unmarked   |  27-38 uniform damage, marked  |  39-50 uniform damage, unmarked
# For the full axis (51 runs): VARIANT_SET=all sbatch --array=0-50 slurm/pilot_damage.sbatch
#
# Submit from the repo root:
#     mkdir -p runs/slurm && sbatch --gres=gpu:v100:1 slurm/pilot_damage.sbatch       # A40, A100 and V100 work
#     sbatch --array=1,2,4-8 slurm/pilot_damage.sbatch                                  # only some tasks
# Or run one task inside a GPU session, without Slurm:
#     SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=3 bash slurm/pilot_damage.sbatch
# Results: <base>/<cell>_seed<N>/result.json per task. Summarize with:
#     python3 scripts/summarize_sweep.py runs/damage_pilot
# Set SKIP_NEUROD=1 to run only the setup and the edit-distance reference (works on a CPU node or a laptop).
# Set PYTHON=python3 where `python` is not the project python.
#
# Settings are those of the ICE jobs we used before (account cse, partition coc-gpu, QOS coc-ice). A run takes about 25 to 30
# minutes alone on one GPU, so 3 hours is a generous limit.
#SBATCH --job-name=nd-damage-pilot
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-14
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
[[ -f envs/activate.sh ]] && source envs/activate.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded
PY="${PYTHON:-python}"

SEEDS=(1 2 3)
RATES=(0.1 0.2 0.3 0.5)
VARIANTS=(contiguous:true contiguous:false uniform:true uniform:false)   # pattern:marked
TASK="${SLURM_ARRAY_TASK_ID:?}"
BASE="${SWEEP_BASE:-runs/damage_pilot}"
COG=data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog
[[ -f "$COG" ]] || { echo "missing $COG (see docs/PACE.md)" >&2; exit 1; }

APPLY=()
if (( TASK < 3 )); then
  CELL=clean; RATE=0; SEED=${SEEDS[$TASK]}
else
  J=$(( TASK - 3 ))
  SEED=${SEEDS[$(( J % 3 ))]}
  RATE=${RATES[$(( (J / 3) % 4 ))]}
  V=$(( J / 12 ))
  (( V < ${#VARIANTS[@]} )) || { echo "task $TASK is out of range (0-50)" >&2; exit 1; }
  if [[ "${VARIANT_SET:-one}" != all && $V -gt 0 ]]; then echo "task $TASK needs VARIANT_SET=all" >&2; exit 1; fi
  PATTERN=${VARIANTS[$V]%%:*}; MARKED=${VARIANTS[$V]##*:}
  CELL="${PATTERN}_$([[ $MARKED == true ]] && echo marked || echo unmarked)_${RATE}"
  APPLY=(--apply damage "rate=${RATE},pattern=${PATTERN},marked=${MARKED}")
fi
RUN="$BASE/${CELL}_seed${SEED}"
mkdir -p "$BASE"
rm -rf "$RUN"
echo "task $TASK: cell $CELL, seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

$PY -m harness.cli corrupt --cog "$COG" --lost uga-no_spe --known heb-no_spe ${APPLY[@]+"${APPLY[@]}"} --seed "$SEED" --out "$RUN"

if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  $PY adapters/neurodecipher.py --run-dir "$RUN" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED"
  $PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --json > "$RUN/nd_eval.json"
fi
$PY -m harness.cli baseline --run-dir "$RUN" --method edit --pred-out "$RUN/edit_preds.tsv"
$PY -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --json > "$RUN/edit_eval.json"

$PY - "$CELL" "$RATE" "$SEED" "$RUN" "$SECONDS" <<'PY'
import json, sys
from pathlib import Path
cell, rate, seed, run, seconds = sys.argv[1:]
run = Path(run)
result = {'cell': cell, 'rate': float(rate), 'seed': int(seed), 'seconds': int(seconds), 'methods': {}}
for method, name in (('neurodecipher', 'nd_eval.json'), ('edit_distance', 'edit_eval.json')):
    p = run / name
    if p.exists():
        r = json.loads(p.read_text())
        result['methods'][method] = {k: r[k] for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')}
        result['methods'][method]['floor_A@10'] = r['floor']['A@10']
(run / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
PY
echo "task $TASK finished after $SECONDS s"
