# Roadmap

| Stage | Goal | Status |
| --- | --- | --- |
| 1 | Local Python/FastAPI API, `/health`, and tests | Complete |
| 2 | DynamoDB model and holdings CRUD from a local API | Complete |
| 3 | External market quotes, price history, and portfolio calculations | In progress: latest quotes complete; daily history and calculations next |
| 4 | Containerize the backend and test locally | Planned |
| 5 | Push the backend image to Amazon ECR | Planned |
| 6 | Deploy the backend to Amazon EKS and compare with GKE | Planned |
| 7 | Build the React/TypeScript/Vite frontend | Planned |
| 8 | CI/CD and production hardening | Planned |

## Stage 3 approach

Twelve Data Basic supplies the first US market integration. Latest quotes are
cached on demand in DynamoDB, separate from holding items. Next, add daily
historical prices for one week, one month, six months, one year, and all time.
Then add portfolio calculations only where quantity and usable quotes exist.
Canadian quote coverage and CAD/USD conversion remain later decisions.

Future extensions include ETF research resources, watchlists, transaction
history, portfolio metadata and user accounts, CAD/USD display conversion,
alerts, and exploratory analytics. Their timing and detailed design remain open.
