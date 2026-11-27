#!/usr/bin/env bash
# Commit your finished results and push them to main. Run from harness-prototype/ on PACE, whenever some of your runs have finished.
#
#   bash scripts/push_results.sh                 # commit results/ and push to main
#   BRANCH=results-vivek bash scripts/push_results.sh   # push to a branch of your own instead (then open a pull request)
#   BASE=segmentation BRANCH=segmentation bash scripts/push_results.sh   # stay on this branch; do not land it on main
#
# Only results/ is committed, whatever else is changed in your clone. Every run has its own folder, so nobody else's push touches your files
# and the rebase before the push cannot conflict. It is safe to run again: it commits only what is new.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -f envs/activate.sh ]]; then source envs/activate.sh; fi   # the per-word tables use the harness, as in the job scripts
${PYTHON:-python} scripts/rescore_edit.py --all      # runs scored with the old edit distance (substitution = 2) get Levenshtein (D46)
${PYTHON:-python} scripts/collect_results.py --all   # anything finished but not copied into results/ yet
git add results/
if git diff --cached --quiet -- results/; then echo "no new results to commit"; exit 0; fi
n=$(git diff --cached --name-only --diff-filter=AM -- results/ | grep -c '/result.json$' || true)
git commit -m "Add ${n} run results from ${USER}" -- results/
git pull --rebase --autostash origin "${BASE:-main}"
git push origin "HEAD:${BRANCH:-main}"
echo "pushed ${n} results to ${BRANCH:-main}"
