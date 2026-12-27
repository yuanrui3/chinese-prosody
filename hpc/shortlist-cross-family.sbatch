#!/bin/bash
#SBATCH --job-name=shortlist-cross-family
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:03:00
set -euo pipefail
umask 077
archive=${1:?original study directory}
run=${2:?new cross-family study directory}
root=$(dirname "$(dirname "$archive")")
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
cd "$run"
sha256sum --quiet -c seals/pre-grading.sha256 -c seals/cross-family-code.sha256
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd code
"$python" -B -m src.shortlist_cross_submission import "$archive" "$run"
"$python" -B -m src.shortlist_cross_family "$archive" "$run"
"$python" -B -m src.shortlist_cross_submission verify "$archive" "$run"
sha256sum "$run/results/cross-family.json" "$run/results/cross-family-verification.json"
