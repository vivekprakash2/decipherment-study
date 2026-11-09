#!/usr/bin/env bash
# Run the published small Ugaritic-Hebrew config (UgaHebSmallNoSpe) unmodified, several seeds at once on one GPU,
# then summarize the final tables. Use it to measure the seed-to-seed spread of the reproduction.
#
#     source envs/activate.sh
#     nohup bash scripts/run_nd_unmodified_seeds.sh > runs/repro_driver.out 2>&1 &     # default seeds 1 2 3 4 5
#     bash scripts/run_nd_unmodified_seeds.sh 11 12 13                                   # or choose seeds
#
# Needs a GPU session. Each run writes its log to runs/repro_unmodified/seed_<N>.out. Training state goes under
# third_party/NeuroDecipher/log/, because the config's data path is relative to that directory.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/runs/repro_unmodified"
mkdir -p "$OUT"
SEEDS=("$@")
[[ ${#SEEDS[@]} -eq 0 ]] && SEEDS=(1 2 3 4 5)

export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1   # the flow solver is single-threaded; avoid oversubscribing the cores
cd "$ROOT/third_party/NeuroDecipher"
for s in "${SEEDS[@]}"; do
  echo "starting seed $s"
  nohup python nd/main.py --config UgaHebSmallNoSpe --gpu 0 --seed "$s" > "$OUT/seed_$s.out" 2>&1 &
  sleep 3   # NeuroDecipher names its log directory by the second, so stagger the starts
done
wait
python "$ROOT/scripts/summarize_nd_logs.py" "$OUT"/seed_*.out --published 65.9
