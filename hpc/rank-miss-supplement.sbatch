#!/bin/bash
#SBATCH --job-name=rank-miss-supp
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:12:00
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?study directory}
phase=${3:?predict or evaluate}
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$run/code"
cd "$run/code"
sha256sum --quiet -c "$run/seals/supplement.sha256"
case "$phase" in
    predict)
        "$python" -B -m src.rank_miss_transfer retrospective "$root" "$run"
        "$python" -B -m src.rank_miss_boundary predict "$root" "$run"
        cd "$run"
        sha256sum results/{boundary-forecasts,boundary-discovery,forecasts}.json inputs/reading.json seals/supplement.sha256 > seals/boundary-pre-join.sha256
        ;;
    evaluate)
        cd "$run"
        sha256sum --quiet -c seals/boundary-pre-join.sha256
        sha256sum --quiet -c seals/join.sha256
        cd "$run/code"
        "$python" -B -m src.rank_miss_boundary evaluate "$root" "$run" --gpu
        "$python" -B hpc/rank-miss-sensitivity.py "$run"
        ;;
    *) exit 2 ;;
esac
