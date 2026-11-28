#!/bin/bash
#SBATCH --job-name=length-challenge
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:18:00
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?study archive}
phase=${3:?sources, score, predict, evaluate or verify}
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$run/code"
case "$phase" in
    sources)
        sha256sum --quiet -c "$run/seals/sources.sha256"
        exec "$python" -B -m src.length_challenge_sources "$root" "$run/screen"
        ;;
    score|predict)
        sha256sum --quiet -c "$run/seals/scoring.sha256"
        if [[ "$phase" == predict ]]; then
            (cd "$run" && sha256sum --quiet -c seals/qualifications.sha256)
            exec "$python" -B -m src.length_challenge predict "$root" "$run" --gpu --exclude-pairs "$run/audit/source-exclusions.json"
        fi
        exec "$python" -B -m src.length_challenge score "$root" "$run" --gpu
        ;;
    evaluate|verify)
        (cd "$run" && sha256sum --quiet -c seals/pre-reading.sha256 -c seals/join.sha256)
        sha256sum --quiet -c "$run/seals/evaluation.sha256"
        exec "$python" -B -m src.length_challenge_evaluate "$phase" "$run"
        ;;
    *) exit 2 ;;
esac
