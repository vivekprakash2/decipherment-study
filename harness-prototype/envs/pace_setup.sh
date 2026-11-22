#!/usr/bin/env bash
# One-time (and re-runnable) setup of the project environment on PACE-ICE. Run from the repo root on a login node:
#     bash envs/pace_setup.sh
# Reuses an existing env at $CS7650_ENV (default ~/scratch/nd/env) if present.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export CS7650_ENV="${CS7650_ENV:-$HOME/scratch/nd/env}"
module load anaconda3/2023.03 2>/dev/null || true

if [[ ! -x "$CS7650_ENV/bin/python" ]]; then
  echo "creating env at $CS7650_ENV"
  mkdir -p "$(dirname "$CS7650_ENV")"
  conda create -y -p "$CS7650_ENV" python=3.10
fi
source "$ROOT/envs/activate.sh"
[[ "$(command -v python)" == "$CS7650_ENV/bin/python" ]] || { echo "env python not first on PATH, stopping" >&2; exit 1; }

python -m pip install --upgrade pip
if ! python -c "import torch; assert torch.__version__.startswith('1.12.1+cu113')" 2>/dev/null; then
  # The default Linux wheel is built for CUDA 10.2, which does not support the A40. Use a CUDA 11 build.
  python -m pip install --no-cache-dir torch==1.12.1+cu113 --extra-index-url https://download.pytorch.org/whl/cu113
fi
python -m pip install -r "$ROOT/envs/requirements.txt"

bash "$ROOT/scripts/fetch_third_party.sh"
TP="$ROOT/third_party/NeuroDecipher"
python -m pip install --no-build-isolation -e "$TP/editdistance"
python -m pip install -e "$TP/arglib"
python -m pip install -e "$TP/dev_misc"
python -m pip install -e "$TP"
python -m pip install --no-build-isolation -e "$ROOT"
bash "$ROOT/scripts/prepare_data.sh"

python - <<'PY'
import torch, nd, arglib, dev_misc, editdistance, harness, rapidfuzz
from ortools.graph import pywrapgraph
from torch.utils.tensorboard import SummaryWriter
print('imports ok, torch', torch.__version__, 'cuda available:', torch.cuda.is_available())
PY
echo "done. Next: python -m pytest -q   (and docs/PACE.md)"
