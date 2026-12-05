# Decisions

This file records accepted choices and their reasons. Revisit a decision when
new requirements change its assumptions.

| Decision | Reason |
| --- | --- |
| Learn in stages, with explanation before major new technology | The project is for hands-on learning as well as a working product. |
| React/TypeScript/Vite frontend and Python/FastAPI backend | Matches existing frontend experience while making Python the backend learning focus. |
| DynamoDB for holdings | Provides practical NoSQL and AWS data-modeling experience. |
| Generated UUID for each holding | Account, ticker, and exchange can change without changing holding identity. |
| Portfolio PK plus holding-prefixed SK | Lists holdings efficiently and leaves room for other portfolio item types. |
| Optional quantity, account, and average cost | Supports monitoring without disclosing or entering a full position. |
| Separate portfolio metadata item later | Portfolio-wide name, owner, and base currency should have one source of truth. |
| Market quotes separate from holdings | A changing quote needs a timestamp, source, currency, and delay status. |
| Twelve Data Basic for the first US quote integration | It supplies US-listed ETF and stock prices within the free allowance; Canadian prices remain deferred. |
| On-demand quote refresh with a shared DynamoDB cache | Portfolio reads reuse one quote per ticker and exchange; stale quotes remain available when refresh fails. |
| Keep `TWELVE_DATA_API_KEY` in every environment | Local development reads it from the ignored environment file; AWS deployments will supply the same variable from Secrets Manager at runtime. |
| Holding uniqueness marker in the portfolio partition | A deterministic key and conditional transaction prevent duplicate holdings in one account while keeping the holding UUID stable. |
| Daily-close charts first | The requested date ranges can share one daily series; minute-level charts are deferred. |
| Defer historical prices to Phase 2 | Finish the current latest-quote integration and proceed to backend containerization. |
| `us-east-2` for the development table | The current AWS Free Plan project is assigned to that region. |
| Private `np` ECR repository with immutable commit tags | Keeps the first AWS image separate from production and makes deployed artifacts identifiable. |
| Build and publish `np` images only from `np.v*` GitHub Releases | PRs run Python tests; building an image and publishing it remain explicit release actions. GitHub OIDC will grant short-lived, tag-scoped credentials without storing an AWS access key in GitHub. |
| Temporary AWS Console login credentials | Avoids long-lived access keys in source code or Git. |

The table currently uses `PORTFOLIO#default`; moving to generated portfolio
IDs and ownership checks belongs with portfolio and user account features.
