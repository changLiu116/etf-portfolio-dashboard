# TODO

## Next: Stage 3 daily price history

- [ ] Define the daily history API response and date-range behavior.
- [ ] Add Twelve Data daily time-series retrieval and failure handling.
- [ ] Build one-week, one-month, six-month, one-year, and all-time views from
      the same daily series.
- [ ] Measure credit use before choosing a historical cache format.

## Remaining Stage 3 work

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
