#!/bin/bash
#SBATCH --job-name=seven-pool
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=01:00:00
set -euo pipefail
umask 077
out=${1:?combined output directory}
initial=${2:?initial sealed archive}
shift 2
frames=(--include "$initial" 1)
while (( $# >= 2 )); do
  frames+=(--include "$1" "$2")
  shift 2
done
(( $# == 0 )) || { echo "Each extra frame needs a wave number" >&2; exit 2; }
root=$(dirname "$(dirname "$initial")")
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
cd "$initial/code"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$python" -B -m src.seven_reliability_combine "$out" "${frames[@]}"
"$python" -B -m src.seven_reliability_combine "$out" "${frames[@]}" --verify-only
"$python" -B -m src.seven_reliability_sessions "$out/session-identities.json" "${frames[@]}"
sha256sum "$out/ratings.tsv" "$out/reliability.json" "$out/combined-receipt.json" "$out/session-identities.json"
