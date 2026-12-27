#!/bin/bash
#SBATCH --job-name=seven-reliability
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=01:00:00
set -euo pipefail
umask 077
run=${1:?sealed Gilbreth study directory}
wave=${2:?last fully graded enrollment wave}
root=${SHUNKOU_ROOT:-$(dirname "$(dirname "$run")")}
if [[ ! -d "$root/env" && -d "$(dirname "$root")/env" ]]; then
  root=$(dirname "$root")
fi
python="$root/env/stage4-py312-torch-2.7.1+cu126-13cbdafce108/bin/python"
cd "$run/code"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$python" - "$run" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys
run = Path(sys.argv[1])
seal = json.loads((run / 'inputs/packet-seal.json').read_bytes())
for name, expected in seal['input_sha256'].items():
    if sha256((run / name).read_bytes()).hexdigest() != expected:
        raise ValueError(f'Previously frozen input changed: {name}')
PY
"$python" -B -m src.seven_reliability_import "$run" --through-wave "$wave"
"$python" -B -m src.seven_reliability_import "$run" --through-wave "$wave" --verify-only
printf -v wave_name 'w%02d' "$wave"
out="$run/results/$wave_name"
"$python" -B -m src.seven_reliability "$out/ratings.tsv" "$out/reliability.json"
sha256sum "$out/ratings.tsv" "$out/reliability.json"
