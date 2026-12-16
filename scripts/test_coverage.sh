#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

coverage_python=python
if [[ -x backend/.venv/bin/python ]]; then
  coverage_python=backend/.venv/bin/python
fi

mkdir -p test-reports
"$coverage_python" -m coverage erase
"$coverage_python" -m coverage run -m pytest -q backend/tests --junitxml=test-reports/backend-junit.xml
"$coverage_python" -m coverage run --append -m unittest discover -s infrastructure/aws/np/eks -p 'test_*.py' 2>&1 | tee test-reports/eks-tools.txt
"$coverage_python" -m coverage run --append -m unittest discover -s infrastructure/aws/np/lambda_api -p 'test_*.py' 2>&1 | tee test-reports/lambda-tools.txt
"$coverage_python" -m coverage run --append -m unittest discover -s infrastructure/aws/np/web -p 'test_*.py' 2>&1 | tee test-reports/web-tools.txt
"$coverage_python" -m coverage report -m | tee test-reports/coverage-summary.txt
"$coverage_python" -m coverage xml -o test-reports/coverage.xml
"$coverage_python" -m coverage html -d test-reports/htmlcov
