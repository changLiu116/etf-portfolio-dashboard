# Test reports and coverage

From the repository root, install the backend development dependencies and
run the report script:

```bash
cd backend && .venv/bin/python -m pip install -e '.[dev]' && cd ..
bash scripts/test_coverage.sh
```

The script runs the backend pytest suite and the np deployment-tool unittest
suites. Coverage includes Python application code and np deployment tools,
with branch measurement enabled. Generated files stay out of Git:

| File | Use |
| --- | --- |
| `test-reports/coverage-summary.txt` | Coverage totals and missing lines |
| `test-reports/htmlcov/index.html` | Browsable source coverage |
| `test-reports/coverage.xml` | Machine-readable coverage |
| `test-reports/backend-junit.xml` | Backend test results |
| `test-reports/eks-tools.txt`, `lambda-tools.txt`, `web-tools.txt` | Deployment-tool and website release-gate test results |

The `np.v*` release workflow uploads these files as the
`np-python-coverage` GitHub Actions artifact for 30 days and writes the
coverage table to that workflow run's summary. A local worktree
may include uncommitted Python files, so its percentage may differ from the
report produced from the release commit. Coverage measures executed code
paths; it does not establish live AWS, Cognito, or browser correctness.

The frontend currently has a TypeScript check and production build through
`cd frontend && npm run build`. It has no automated component or browser tests,
so there is no frontend coverage percentage yet.
