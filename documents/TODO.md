# TODO

## Next: Stage 5 ECR

- [ ] Design the `np` ECR repository and image tagging scheme.
- [ ] Push a verified backend image after reviewing AWS costs and permissions.
- [ ] Prepare `np` deployment configuration that injects `TWELVE_DATA_API_KEY`
      from Secrets Manager without storing its value in Git or the image.

## Completed: Stage 4 backend container

- [x] Add a Python 3.12 backend image and exclude secrets from its build context.
- [x] Build and run the image locally; verify `/health` and a holdings request.
- [x] Document the writable AWS login cache mount needed for token refresh.

## Phase 2: historical market data

- [ ] Define the daily history API response and date-range behavior.
- [ ] Add Twelve Data daily time-series retrieval and failure handling.
- [ ] Build one-week, one-month, six-month, one-year, and all-time views from
      the same daily series.
- [ ] Measure credit use before choosing a historical cache format.

## Later portfolio work

- [ ] Calculate values only where quantity and usable quotes exist.
- [ ] Add CAD/USD conversion only after selecting a reliable FX source.
- [ ] Decide how to handle Canadian market prices and chart coverage.

## Known follow-ups

- [ ] Introduce a portfolio metadata item when portfolio creation/settings are
      implemented.
- [ ] Design immutable transaction records before adding transaction history.
- [ ] Replace process-local provider credit limits before multiple workers use
      one Twelve Data key.
- [ ] Add exchange holidays and early closes to quote refresh decisions.
- [ ] Add authentication and portfolio ownership checks before multi-user use.
- [ ] Review market-data display and redistribution rights before serving users.
