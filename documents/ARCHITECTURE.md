# Architecture

## Current system

The local FastAPI backend exposes `/health` and holdings CRUD. Routes validate
requests with Pydantic and use boto3 repositories to access the development
DynamoDB table in `us-east-2`. `GET /holdings` also combines stored holdings
with cached or newly fetched Twelve Data quotes. Other holding endpoints return
stored holding data only. The frontend has not been implemented.

## DynamoDB table

`etf-portfolio-dashboard-dev` is currently the project's only DynamoDB table.
It has a string partition key `PK`, string sort key `SK`, and on-demand billing.
Different item types use different key values in the same table:

| Item | PK | SK | Status |
| --- | --- | --- | --- |
| Holding | `PORTFOLIO#default` | `HOLDING#<generated-holding-uuid>` | Implemented |
| Holding uniqueness marker | `PORTFOLIO#default` | `HOLDING_IDENTITY#<identity-hash>` | Implemented |
| Latest Twelve Data quote | `QUOTE#TWELVE_DATA#<exchange>#<ticker>` | `LATEST` | Implemented in code; created on a successful refresh |
| Portfolio metadata | `PORTFOLIO#<portfolio-id>` | `METADATA` | Planned; no item created yet |

A holding uses, for example:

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

## Holding creation and uniqueness

`POST /holdings` first checks existing holdings in the configured portfolio.
It then uses Twelve Data's symbol search to validate the exact ticker,
exchange, currency, and supported instrument type (ETF or common stock). This
reference lookup consumes provider allowance but does not fetch a price. A
missing API key or unavailable provider prevents creation. `PUT` repeats the
lookup when the ticker, exchange, or currency changes.

The holding's UUID remains its stable identity. A separate marker item uses a
SHA-256 digest of ticker, canonical exchange, and case-folded account as its
sort key. `NYSE ARCA` is canonicalized to Twelve Data's `NYSE` label; the
holding retains the exchange the user entered. A DynamoDB transaction creates
the holding and marker together only if the marker does not exist. Duplicate
holdings in one account are rejected, while the same instrument in a different
account or portfolio is allowed. Updating an identity moves its marker in a
transaction; deleting a holding deletes its marker. Conditional writes guard
against concurrent changes. The holding list query uses the `HOLDING#` prefix,
so marker items do not appear in API results.

Holding list queries now follow DynamoDB pagination. Ownership and access
checks will be required before multiple users are supported.

## Local backend container

The Stage 4 Docker image installs the FastAPI package on Python 3.12 and runs
Uvicorn as a non-root user. The build context excludes local configuration and
credentials. At runtime, the Twelve Data key is passed from the ignored local
environment file. Local AWS login credentials are mounted from the host;
the login cache needs write access when a token refresh occurs. Neither secret
is baked into the image. The local image was tested with `/health` and a
successful `GET /holdings` request.

For a future `np` deployment, the application will continue reading
`TWELVE_DATA_API_KEY`. Deployment configuration will supply its value from an
`np` Secrets Manager secret at runtime; the secret value will not appear in
Git or the image. DynamoDB access will use the workload's IAM role rather than
a stored AWS access key. Production will use the same application variable
with separate production resources.

## `np` image registry

The private ECR repository `etf-portfolio-dashboard/np/backend` is in
`us-east-2`. It uses immutable tags, AES-256 encryption, and scan-on-push.
Stage 5 builds the backend as `linux/amd64` and tags it with the source Git
commit. The ECR image digest, not a mutable `latest` tag, will identify the
artifact for deployment. The registry stores image layers only; runtime API
keys and AWS credentials remain outside the image.

The published Stage 5 artifact is
`sha-3b5487e701a4` with digest
`sha256:0362a2a69b4c193755f9d5baf717711f74bcecc47aadb349ccf7db8e660515dc`.
It is stored in account `675474619679`. Stage 6 will deploy this digest to
`np`; the image is not yet running in AWS.

## Backend CI and image publishing

GitHub Actions runs backend Python tests for pull requests. PRs and merges do
not build or publish images. Publishing a GitHub Release whose name and tag
both start with `np.v` runs tests, builds and smoke-tests a `linux/amd64` image,
and, if the release commit is on `main`, publishes it tagged with the release
tag. GitHub OIDC will give the publishing job temporary AWS credentials. Its
planned IAM role trusts only this repository's `np.v*` tags and can write only
to the `np` repository. The trust and permission policies are versioned in
`infrastructure/aws/np/ci/`; the AWS provider and role have not been created.
EKS rollout remains a separate Stage 6 operation.

## Market quote cache and request flow

`GET /holdings` first queries the portfolio's holding items. For each distinct
supported USD ticker and exchange, it reads a quote item by exact PK and SK.
The quote item contains `entity_type=market_quote`, symbol, exchange, currency,
price, provider `timestamp`, source, and `fetched_at`. Price and timestamp are
DynamoDB Number attributes; `fetched_at` is an ISO 8601 string. Quotes are
shared by holdings that use the same ticker and exchange. They are not stored
inside holding items.

The backend returns a quote fetched within the past two hours from DynamoDB.
During weekday US market hours (09:30–16:00 America/New_York), an older quote
is refreshed on demand through Twelve Data and the `LATEST` item is replaced.
Outside those hours, an existing old quote is returned as `stale`. A missing
quote may be fetched on demand even outside market hours. Provider errors
return the last cached quote as `stale`, or `unavailable` if none exists.
CAD holdings and holdings outside the supported US exchange list are marked
`unsupported_market` for this first integration.

The list response adds optional `market_quote` and `quote_status` fields to
each holding. The provider timestamp is when the market price was observed;
`fetched_at` is when this backend saved it. Cache items do not have a DynamoDB
TTL and remain available as stale fallbacks. A local `backend/.env.local` file
supplies `TWELVE_DATA_API_KEY` to `backend/run-local.sh`; Git ignores the local
file. The key is never stored in a quote item or returned by the API.

The current process keeps a local guard of at most eight quote calls per minute
and 700 per UTC day. It does not coordinate across multiple processes or
survive restarts. Market-open detection covers weekdays and hours but does not
yet account for US market holidays or early closes. A shared quota mechanism
and exchange calendar are needed before scaling the backend.

## Planned daily price charts

The `LATEST` quote item is overwritten and cannot serve historical charts.
Phase 2 market-data work may fetch daily OHLCV history from Twelve
Data's time-series API and return a daily-close series for one week, one month,
six months, one year, and all time. These ranges are views of the same series,
not separate stored datasets. Historical storage has not been implemented;
if caching is needed, yearly chunks per instrument and interval are a candidate.
Intraday charts and their storage and licensing costs are deferred.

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

## Future transactions and market-data features

Transactions should be separate historical items referencing stable holding
IDs. Their exact keys and access patterns will be decided when transaction
history is implemented. FX conversion is not yet implemented. Portfolio values
should be calculated in the backend from stored
quantities, quotes, and FX rates; missing quantity must not silently count as
zero. User accounts, watchlists, and their storage keys are still to be
designed.
