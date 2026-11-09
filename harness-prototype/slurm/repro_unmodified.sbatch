#!/usr/bin/env bash
# Run the published small Ugaritic-Hebrew config (UgaHebSmallNoSpe) unmodified, one seed per Slurm job, on one A40 each.
# Each seed is its own job, so nothing dies with an interactive session. Submit from the repo root:
#
#     mkdir -p runs/slurm
#     sbatch slurm/repro_unmodified.sbatch               # seeds 1-5
#     sbatch --array=6-10 slurm/repro_unmodified.sbatch  # other seeds
#
# Then: squeue -u $USER, and when all are done:
#     python3 scripts/summarize_nd_logs.py runs/repro_unmodified/seed_*.out --published 65.9
#
# Settings come from a running OnDemand job on ICE (QOS coc-ice, account cse, partition coc-gpu, gres gpu:a40:1).
# We request an A40 because torch 1.12.1+cu113 supports it. The L40S nodes need a newer CUDA build.
# One run alone took about 0.7 s per epoch early on, so 1500 epochs should be well inside the 2 hour limit.
#SBATCH --job-name=nd-repro
#SBATCH --account=cse
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --array=1-5
#SBATCH --output=runs/slurm/%x_%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from the repo root}"
ROOT="$PWD"
source envs/activate.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded

SEED="${SLURM_ARRAY_TASK_ID}"
OUT="$ROOT/runs/repro_unmodified"
mkdir -p "$OUT"
echo "seed $SEED on $(hostname), GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"

# The config's data path is relative to the NeuroDecipher directory, so run from there.
cd third_party/NeuroDecipher
python nd/main.py --config UgaHebSmallNoSpe --gpu 0 --seed "$SEED" > "$OUT/seed_$SEED.out" 2>&1
echo "seed $SEED finished"
