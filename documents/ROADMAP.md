# Roadmap

| Stage | Goal | Status |
| --- | --- | --- |
| 1 | Local Python/FastAPI API, `/health`, and tests | Complete |
| 2 | DynamoDB model and holdings CRUD from a local API | Complete |
| 3 | External market quotes, price history, and portfolio calculations | Next |
| 4 | Containerize the backend and test locally | Planned |
| 5 | Push the backend image to Amazon ECR | Planned |
| 6 | Deploy the backend to Amazon EKS and compare with GKE | Planned |
| 7 | Build the React/TypeScript/Vite frontend | Planned |
| 8 | CI/CD and production hardening | Planned |

## Stage 3 approach

First compare market-data providers for Canadian and US ETF coverage, quote
freshness, history, rate limits, licensing, and cost. Then implement one small
integration at a time: latest quote, history, and calculations. Do not store a
changing latest quote on the holding item.

Future extensions include ETF research resources, watchlists, transaction
history, portfolio metadata and user accounts, CAD/USD display conversion,
alerts, and exploratory analytics. Their timing and detailed design remain open.
