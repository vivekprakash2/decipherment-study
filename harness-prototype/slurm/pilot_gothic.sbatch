#!/usr/bin/env bash
# Pilot: clean (no corruption) NeuroDecipher runs on the Gothic-Old Norse files, lemma level and stem level, 3 seeds each.
# Six tasks: 0-2 lemma seeds 1-3, 3-5 stem seeds 1-3. Each task: make a clean harness run directory, train NeuroDecipher
# with the published schedule (adapter, --preset paper), score it, and score an edit-distance reference.
#
# VARIANT picks the file (default noisy). VARIANT=pairs_only runs the noiseless diagnostic: only true pairs, no unpaired words,
# with --inc auto so that the cognate schedule reaches all pairs (the default of 50 per round would stop at 450 of 866).
# Results of a non-default variant go to runs/gothic_pilot_<variant>/ so they never mix with the noisy pilot.
#
# Needs these files in data/raw/gothic/ (upload them from the gothic-dataset folder; data/raw/ is gitignored):
#     got-non.lemma.noisy.cog  got-non.stem.noisy.cog  got-non.lemma.pairs_only.cog  got-non.stem.pairs_only.cog
# Submit from the repo root:
#     mkdir -p runs/slurm && sbatch slurm/pilot_gothic.sbatch
#     VARIANT=pairs_only sbatch slurm/pilot_gothic.sbatch
#     sbatch --gres=gpu:v100:1 slurm/pilot_gothic.sbatch        # another GPU type if the A40s are busy (A40, A100, V100 work)
# Or run one task inside a GPU session, without Slurm:
#     SLURM_SUBMIT_DIR=$PWD SLURM_ARRAY_TASK_ID=0 VARIANT=pairs_only bash slurm/pilot_gothic.sbatch
# Results: one line per method appended to <output folder>/results.tsv, details in <output folder>/<level>_seed<N>/.
# Set SKIP_NEUROD=1 to run only the setup and the edit-distance reference (works on a CPU node).
#
# Settings are those of the ICE jobs we used before (account cse, partition coc-gpu, QOS coc-ice). The noisy pilot took about
# 22 minutes per task; 3 hours is a generous limit.
#SBATCH --job-name=nd-gothic-pilot
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --array=0-5
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
source envs/activate.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded

LEVELS=(lemma lemma lemma stem stem stem)
SEEDS=(1 2 3 1 2 3)
TASK="${SLURM_ARRAY_TASK_ID:?}"
LEVEL="${LEVELS[$TASK]}"
SEED="${SEEDS[$TASK]}"
VARIANT="${VARIANT:-noisy}"
[[ "$VARIANT" == noisy || "$VARIANT" == pairs_only ]] || { echo "VARIANT must be noisy or pairs_only" >&2; exit 1; }
COG="data/raw/gothic/got-non.${LEVEL}.${VARIANT}.cog"
[[ -f "$COG" ]] || { echo "missing $COG: upload it to data/raw/gothic/ first" >&2; exit 1; }
INC_ARGS=()
BASE=runs/gothic_pilot
if [[ "$VARIANT" != noisy ]]; then INC_ARGS=(--inc auto); BASE="runs/gothic_pilot_${VARIANT}"; fi
RUN="$BASE/${LEVEL}_seed${SEED}"
mkdir -p "$BASE"
rm -rf "$RUN"
echo "task $TASK: $LEVEL level, $VARIANT, seed $SEED, on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo none)"

python -m harness.cli corrupt --cog "$COG" --lost got --known non --out "$RUN" --seed 0   # no axes: a clean run directory

if [[ "${SKIP_NEUROD:-0}" != "1" ]]; then
  python adapters/neurodecipher.py --run-dir "$RUN" --pred-out "$RUN/nd_preds.tsv" --preset paper --gpu 0 --seed "$SEED" ${INC_ARGS[@]+"${INC_ARGS[@]}"}
  python -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/nd_preds.tsv" --json > "$RUN/nd_eval.json"
fi
python -m harness.cli baseline --run-dir "$RUN" --method edit --pred-out "$RUN/edit_preds.tsv"
python -m harness.cli evaluate --run-dir "$RUN" --pred "$RUN/edit_preds.tsv" --json > "$RUN/edit_eval.json"

python - "$LEVEL" "$SEED" "$RUN" "$SECONDS" "$BASE" <<'PY'
import json, sys
from pathlib import Path
level, seed, run, seconds, base = sys.argv[1:]
run = Path(run)
def load(name):
    p = run / name
    return json.loads(p.read_text()) if p.exists() else None
rows = []
for method, name in (('neurodecipher', 'nd_eval.json'), ('edit_distance', 'edit_eval.json')):
    r = load(name)
    if r:
        rows.append('\t'.join([level, seed, method, str(r['n_scored']), f"{r['A@1']:.4f}", f"{r['A@10']:.4f}", f"{r['MRR']:.4f}",
                               f"{r['floor']['A@10']:.5f}", seconds]))
out = Path(base) / 'results.tsv'
if not out.exists():
    out.write_text('level\tseed\tmethod\tn_scored\tA@1\tA@10\tMRR\tchance_A@10\tseconds_so_far\n')
with out.open('a') as f:
    f.write('\n'.join(rows) + '\n')
print('\n'.join(rows))
PY
echo "task $TASK finished after $SECONDS s"
