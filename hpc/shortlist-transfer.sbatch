#!/bin/bash
#SBATCH --job-name=shortlist-transfer
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:18:00
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?private study}
phase=${3:?sources, predict, nominate, evaluate, or verify}
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$run/code"
case "$phase" in
    sources)
        sha256sum --quiet -c "$run/seals/sources.sha256"
        exec "$python" -B -m src.shortlist_sources "$root" "$run/screen"
        ;;
    predict)
        sha256sum --quiet -c "$run/seals/analysis.sha256"
        (cd "$run" && sha256sum --quiet -c seals/qualifications.sha256)
        exec "$python" -B -m src.shortlist_freeze predict "$root" "$run" --gpu --exclude-pairs "$run/audit/source-exclusions.json"
        ;;
    nominate)
        sha256sum --quiet -c "$run/seals/analysis.sha256"
        (cd "$run" && sha256sum --quiet -c seals/pre-nomination.sha256)
        exec "$python" -B -m src.shortlist_freeze nominate "$root" "$run"
        ;;
    evaluate|verify)
        sha256sum --quiet -c "$run/seals/evaluation.sha256"
        (cd "$run" && sha256sum --quiet -c seals/pre-reference.sha256 -c seals/join.sha256)
        exec "$python" -B -m src.shortlist_evaluate "$phase" "$run"
        ;;
    *) exit 2 ;;
esac
