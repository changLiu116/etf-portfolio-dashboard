# Architecture

## Current system

The local FastAPI backend exposes `/health` and holdings CRUD. Routes validate
requests with Pydantic and call a repository that uses boto3 to access the
development DynamoDB table in `us-east-2`. Tests replace the repository for API
tests and mock boto3 for serialization tests. The frontend and market-data
integration have not been implemented.

## DynamoDB table

`etf-portfolio-dashboard-dev` has a string partition key `PK`, string sort
key `SK`, and on-demand billing. A current holding uses:

```text
PK = PORTFOLIO#default
SK = HOLDING#<generated-holding-uuid>
```

The holding item contains `entity_type`, `holding_id`, ticker, exchange,
currency, creation/update timestamps, and optional account, quantity, and
average cost. Numeric position values use Python `Decimal` and DynamoDB
Number attributes. Omitted optional attributes are not persisted.

Listing uses a query for the portfolio PK and `HOLDING#` SK prefix. Individual
reads use the exact PK and SK. The API currently gets the portfolio ID from
configuration; there is no user authentication yet.

## Future portfolio metadata

Keep a separate item for portfolio-wide attributes when portfolio creation or
user accounts are built:

```text
PK = PORTFOLIO#<portfolio-uuid>
SK = METADATA
```

It may hold the owner user ID, name, base currency, status, and timestamps.
Holdings share the portfolio PK and use `HOLDING#<uuid>` sort keys. User,
portfolio, and holding IDs identify different entities. Ownership must be
checked by the backend when authentication is introduced. The metadata item is
a design decision, not an item currently created by the API.

## Future transactions and market data

Transactions should be separate historical items referencing stable holding
IDs. Their exact keys and access patterns will be decided when transaction
history is implemented. Latest market prices belong to a provider response
with price, currency, timestamp, source, and delay status. Portfolio values are
calculated in the backend from stored quantities, quotes, and FX rates; missing
quantity must not silently count as zero.
