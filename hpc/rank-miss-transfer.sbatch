#!/bin/bash
#SBATCH --job-name=rank-miss-transfer
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:15:00
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?study directory}
phase=${3:?sources, predict, evaluate or verify}
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$run/code"
if [[ "$phase" == sources ]]; then
    sha256sum --quiet -c "$run/seals/sources.sha256"
    exec "$python" -B -m src.rank_miss_sources "$root" "$run"
fi
sha256sum --quiet -c "$run/seals/analysis.sha256"
case "$phase" in
    predict)
        exec "$python" -B -m src.rank_miss_transfer predict "$root" "$run" --gpu
        ;;
    evaluate)
        cd "$run"
        sha256sum --quiet -c seals/pre-reading.sha256
        sha256sum --quiet -c seals/join.sha256
        cd "$run/code"
        "$python" -B -m src.written_rhyme_readers "$run"
        "$python" -B -m src.rank_miss_transfer evaluate "$root" "$run" --gpu
        "$python" -B -m src.rank_miss_transfer evaluate "$root" "$run" --gpu --ratings ratings-second.json --output evaluation-second.json
        ;;
    verify)
        exec "$python" -B hpc/rank-miss-verify.py "$root" "$run"
        ;;
    *) exit 2 ;;
esac
