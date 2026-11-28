#!/bin/bash
#SBATCH --job-name=rank-replication
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:12:00
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?study directory}
phase=${3:?sources, predict, evaluate or verify}
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$run/code"
case "$phase" in
    sources)
        sha256sum --quiet -c "$run/seals/sources.sha256"
        exec "$python" -B -m src.within_work_replication_sources "$root" "$run"
        ;;
    predict)
        sha256sum --quiet -c "$run/seals/analysis.sha256"
        exec "$python" -B -m src.within_work_replication "$root" "$run" --gpu
        ;;
    evaluate|verify)
        exec bash hpc/within-work-rank.sbatch "$root" "$run" "$phase"
        ;;
    *) exit 2 ;;
esac
