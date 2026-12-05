# Requirements

## Purpose

Provide a dashboard where users can follow ETFs and stocks of interest,
visualize their holdings, and understand how their investments are performing.
The application brings market data, portfolio information, and research
resources together to support informed monitoring and analysis.

## Product goals

- Maintain ETF holdings and monitor ETFs of interest.
- Display current and historical market data, with source, timestamp, currency,
  and delay information when available.
- Offer daily price charts for the last week, month, six months, year, and all
  available history. Finer intraday charts are a later option.
- Show useful ETF research resources and, later, portfolio performance and
  analysis.
- Support CAD and USD holdings; add a display-currency toggle later.
- Keep quantity and account optional so a watched ETF need not reveal position
  details. Average cost is also optional.
- Allow future user accounts and multiple portfolios without identifying users
  by holding ID.

## Development constraints

- Frontend: React, TypeScript, and Vite; backend: Python and FastAPI.
- Use DynamoDB for persisted holdings in the current stage.
- Keep frontend and backend in one repository, in separate directories when the
  frontend stage begins.
- Implement only the requested stage. Add infrastructure and abstractions when
  needed.
- Keep secrets and private portfolio data out of Git.
- Treat price predictions as a later exploratory feature, not an initial
  requirement or investment recommendation.
