# Product goals and boundaries

Foliolo helps users follow ETFs and stocks, organize them into portfolios,
see the latest available market prices, and understand positions when they
choose to enter quantities. It should make portfolio monitoring clear without
requiring a user to disclose position size.

## Supported or implemented locally

- Portfolio and holdings views in a React/TypeScript frontend with the approved
  Foliolo design.
- Python/FastAPI holdings CRUD backed by DynamoDB, with generated holding IDs
  and transactionally enforced holding uniqueness.
- Twelve Data latest quotes for supported US listings, a one-hour on-demand
  cache during market hours, quote status and timestamps. Provider coverage is
  limited; a cached or delayed quote must not be labeled real-time.
- Optional quantity and average cost; portfolio value and holding allocation
  only when the required quantities and usable same-currency quotes exist.
- Local portfolio CRUD, Cognito authentication, private visitor Demo data,
  visitor limits, and expiry logic are merged to `main`. They still need np
  end-to-end verification with real Cognito identities.
- The backend runs in np EKS. Lambda/API Gateway and the website/Cognito
  infrastructure are prepared on the W2 branch but are not yet live.

## Near-term outcomes

1. Preserve the accepted local account, portfolio, and visitor flow and verify
   it with real np identities.
2. Move the np API from EKS to Lambda, publish the approved frontend through a
   protected np website, and verify browser-to-API connectivity,
   authentication, ownership, and cleanup. Retire EKS only after cutover.
3. Add daily historical price charts with clear source, range, currency, and
   update information after a cost and data-model review.
4. Design and validate a separate production environment and a controlled
   promotion path from np.

## Boundaries and non-goals for the current roadmap

- No brokerage or Coinbase account import yet; holdings are entered manually.
- No minute-level charts, forecasts, or investment recommendations.
- No fabricated returns, instrument names, portfolio values, or market data.
- No CAD market quote or currency conversion promise until a suitable data
  provider and FX policy are selected.
- No public production launch until security, cost, access, and manual
  acceptance gates pass.

Detailed product requirements remain in [documents/REQUIREMENTS.md](documents/REQUIREMENTS.md).
Architectural decisions remain in [documents/DECISIONS.md](documents/DECISIONS.md).
