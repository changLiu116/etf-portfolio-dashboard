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
| `us-east-2` for the development table | The current AWS Free Plan project is assigned to that region. |
| Temporary AWS Console login credentials | Avoids long-lived access keys in source code or Git. |

The table currently uses `PORTFOLIO#default`; moving to generated portfolio
IDs and ownership checks belongs with portfolio and user account features.
