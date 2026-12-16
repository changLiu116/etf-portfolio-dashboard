# Roadmap

| Stage | Goal | Status |
| --- | --- | --- |
| 1 | Local Python/FastAPI API, `/health`, and tests | Complete |
| 2 | DynamoDB model and holdings CRUD from a local API | Complete |
| 3 | Latest external market quotes | Complete |
| 4 | Containerize the backend and test locally | Complete |
| 5 | Push the backend image to an `np` Amazon ECR repository | Complete |
| 6 | Deploy the backend to `np` Amazon EKS, then compare with GKE | In progress: np backend deployed and verified; GKE comparison remains |
| 7 | Build the React/TypeScript/Vite frontend | Complete locally; np hosting, Cognito sign-in, private visitor portfolios, and cleanup prepared for review |
| 8 | CI/CD and production hardening | In progress: tag-push np Lambda rollout and prepared frontend publishing; production remains |

## Market data scope

Twelve Data Basic supplies the first US market integration. Latest quotes are
cached on demand in DynamoDB, separate from holding items. The current quote
workflow now reuses quotes for up to one hour and does not alias `NYSE ARCA`
to `NYSE` in provider requests. Daily historical prices for one week,
one month, six months, one year, and all time move to Phase 2. Portfolio
value and weight are calculated in the frontend only when every holding has a
usable quote and quantity in the same currency. Canadian quote coverage and
CAD/USD conversion remain later decisions.

Future extensions include ETF research resources, watchlists, transaction
history, CAD/USD display conversion,
alerts, and exploratory analytics. Their timing and detailed design remain open.

The `np` deployment comes before production. It will supply the same
`TWELVE_DATA_API_KEY` environment variable from AWS Secrets Manager at runtime
and use workload IAM credentials for its own DynamoDB table. The intended
promotion path is local development, then a verified `np.v*` tag deployment in np,
then a reviewed production deployment of the same image digest. Production
data, secrets, IAM, and deployment configuration will be separate.
