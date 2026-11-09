# Source this at the start of every PACE-ICE terminal (login node, OnDemand terminal, or sbatch script):
#     source envs/activate.sh
# `source activate <env>` did not put the env first on PATH on PACE-ICE, so this sets PATH directly.
export CS7650_ENV="${CS7650_ENV:-$HOME/scratch/nd/env}"
module load anaconda3/2023.03 2>/dev/null || true
export PATH="$CS7650_ENV/bin:$PATH"
hash -r
# Keep pip and conda caches out of the 30 GB home quota.
export PIP_CACHE_DIR="$HOME/scratch/.cache/pip"
export CONDA_PKGS_DIRS="$HOME/scratch/.cache/conda_pkgs"
mkdir -p "$PIP_CACHE_DIR" "$CONDA_PKGS_DIRS"
if [[ "$(command -v python)" != "$CS7650_ENV/bin/python" ]]; then
  echo "WARNING: python is $(command -v python), expected $CS7650_ENV/bin/python" >&2
fi
