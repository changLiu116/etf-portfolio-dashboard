# TODO

## Next: Stage 3 planning

- [ ] Gather representative CAD-listed and USD-listed ETF tickers.
- [ ] Compare market-data providers, including real-time versus delayed quotes,
      Canadian coverage, historical data, free limits, and cost.
- [ ] Choose a provider and define the quote response and failure behavior.
- [ ] Decide which data needs persistence versus retrieval or calculation.

## After the Stage 3 design is agreed

- [ ] Add provider credentials through local environment configuration, never Git.
- [ ] Implement latest quotes and historical prices in small increments.
- [ ] Calculate values only where quantity and usable quotes exist.
- [ ] Add CAD/USD conversion only after selecting a reliable FX source.

## Known follow-ups

- [ ] Introduce a portfolio metadata item when portfolio creation/settings are
      implemented.
- [ ] Design immutable transaction records before adding transaction history.
- [ ] Revisit holding list pagination when the collection can exceed one
      DynamoDB query page.
- [ ] Revisit holding update concurrency and delete behavior before multi-user
      use or transaction history.
