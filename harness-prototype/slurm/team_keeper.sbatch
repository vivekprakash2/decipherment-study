#!/usr/bin/env bash
# Keeps one person's share going without an open session. Each round pushes finished results (scripts/push_results.sh), queues the next round
# to start EVERY later, and submits as many missing runs as the queue allows (scripts/team_runs.py submit). It stops once every run of the share
# is in results/ and pushed, or after MAX_ROUNDS rounds.
#     PERSON=tingya sbatch slurm/team_keeper.sbatch       # start it, from harness-prototype/ on PACE, after `source envs/activate.sh`
#     squeue -u $USER -n nd-keeper                         # the next round, waiting for its start time
#     scancel -u $USER -n nd-keeper                        # stop it (the runs it submitted stay in the queue)
# Each round writes runs/slurm/nd-keeper_<job>.out. Settings: EVERY (default 2hours, in sbatch --begin's now+ form), GRES (another GPU type for the
# runs, e.g. gpu:v100:1), MAX_ROUNDS (default 48, about 4 days). The keeper job counts as one job of the 50-job limit, the waiting next round as
# another, so up to 48 runs are queued at once. Pushing needs a GitHub SSH key that works without a prompt on a compute node, as push_results.sh does.
# A run whose job failed 3 times is not submitted again (team_runs.py status lists it with its last log); the keeper stops when only such runs
# are left.
#SBATCH --job-name=nd-keeper
#SBATCH --account=cse
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:30:00
#SBATCH --output=runs/slurm/%x_%j.out

set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit this script with sbatch from harness-prototype/}"
: "${PERSON:?set PERSON to your name in scripts/team_runs.py (tingya, vivek, colin, soham)}"
if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi
PY="${PYTHON:-python}"
ROUND="${ROUND:-1}"
echo "keeper round $ROUND for $PERSON on $(hostname), $(date)"

bash scripts/push_results.sh || echo "push failed; the next round tries again"

left=$($PY scripts/team_runs.py left --person "$PERSON")
if [[ "$left" == "0" ]]; then
  echo "every run of $PERSON's share is in results/ and pushed; the keeper stops"
  exit 0
fi
if [[ "$($PY scripts/team_runs.py left --person "$PERSON" --active)" == "0" ]]; then
  echo "$left runs are not done, and each failed 3 times; the keeper stops. See them with: python3 scripts/team_runs.py status --person $PERSON"
  exit 0
fi
if (( ROUND >= ${MAX_ROUNDS:-48} )); then
  echo "MAX_ROUNDS reached with $left runs left; start the keeper again to go on"
  exit 0
fi
# Queue the next round before submitting, so submit counts it, and only if no other round is waiting (a second keeper started by mistake).
waiting=$(squeue -u "$USER" -n nd-keeper -h -t PENDING -o %i | grep -v "^${SLURM_JOB_ID:-none}$" | wc -l)
if (( waiting == 0 )); then
  sbatch --begin="now+${EVERY:-2hours}" --partition="${SLURM_JOB_PARTITION:-coc-cpu}" \
    --export=ALL,PERSON="$PERSON",ROUND=$((ROUND + 1)) slurm/team_keeper.sbatch
else
  echo "another keeper round is already waiting; not queueing a second one"
fi

$PY scripts/team_runs.py submit --person "$PERSON" ${GRES:+--gres "$GRES"} || echo "submit failed; the next round tries again"
$PY scripts/team_runs.py status --person "$PERSON"
echo "$left runs of the share were not in results/ at the start of this round"
