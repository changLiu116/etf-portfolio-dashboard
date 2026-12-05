# Roadmap

| Stage | Goal | Status |
| --- | --- | --- |
| 1 | Local Python/FastAPI API, `/health`, and tests | Complete |
| 2 | DynamoDB model and holdings CRUD from a local API | Complete |
| 3 | Latest external market quotes | Complete |
| 4 | Containerize the backend and test locally | Complete |
| 5 | Push the backend image to an `np` Amazon ECR repository | Complete |
| 6 | Deploy the backend to `np` Amazon EKS, then compare with GKE | Planned |
| 7 | Build the React/TypeScript/Vite frontend | Planned |
| 8 | CI/CD and production hardening | In progress: backend checks and `np` ECR publishing |

## Market data scope

Twelve Data Basic supplies the first US market integration. Latest quotes are
cached on demand in DynamoDB, separate from holding items. The current quote
workflow stays as it is during Stage 4. Daily historical prices for one week,
one month, six months, one year, and all time move to Phase 2. Portfolio
calculations, Canadian quote coverage, and CAD/USD conversion remain later
decisions.

Future extensions include ETF research resources, watchlists, transaction
history, portfolio metadata and user accounts, CAD/USD display conversion,
alerts, and exploratory analytics. Their timing and detailed design remain open.

The `np` deployment comes before production. It will supply the same
`TWELVE_DATA_API_KEY` environment variable from AWS Secrets Manager at runtime
and use workload IAM credentials for DynamoDB access. Production resources and
deployment configuration will be separate.
