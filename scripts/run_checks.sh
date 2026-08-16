#!/usr/bin/env bash
# Local CI gate: mirrors .github/workflows/ci.yml for running without GitHub.
# Usage: bash scripts/run_checks.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== [1/5] Unit tests (offline) =="
python -m unittest discover -s tests -v

echo "== [2/5] Mock end-to-end pipeline =="
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --output output --provider mock

echo "== [3/5] Mock pipeline + validation gate =="
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --output output --provider mock --validate

echo "== [4/5] Secrets scan =="
python scripts/check_secrets.py

echo "== [5/5] Repackage + verify ZIP =="
python package_submission.py
python - <<'EOF'
import zipfile, sys
z = zipfile.ZipFile("output/praphul_ragampeta_genar_challenge.zip")
bad = [n for n in z.namelist() if n == ".env" or ".env/" in n or "data/" in n or "REVIEW" in n]
print("ZIP contents:", len(z.namelist()), "files")
if bad:
    print("ZIP LEAK:", bad); sys.exit(1)
print("ZIP hygiene: PASS")
EOF

echo "ALL CHECKS PASSED"