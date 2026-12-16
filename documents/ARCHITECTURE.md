# Architecture

The current np backend runs on EKS. On 2026-12-07 the product owner selected
Lambda for the next np website stage. W2 prepares a Lambda/API Gateway API and
CloudFront/S3 website in `infrastructure/aws/np/web/site-lambda.yaml`. No W2
cloud resources are live. The EKS/NLB website templates and references below
are historical design and must not be deployed.

## W2 target path (prepared, not deployed)

The browser downloads React assets from private S3 through CloudFront. Its
same-origin `/api/*` requests reach API Gateway HTTP API and a Lambda image
running FastAPI through Mangum. CloudFront removes `/api` and forwards the
Cognito access token without caching API responses. Private FastAPI routes
verify the token; API Gateway's direct endpoint uses the same checks. The API
Lambda reads the np Twelve Data secret's `twelve_data_api_key` field and sets
`TWELVE_DATA_API_KEY` inside the process. A separate scheduled Lambda handles
visitor cleanup with table and Cognito permissions; its schedule starts off.
`np.v*` published releases build and test a Lambda image, push it to ECR,
then update the API and cleanup functions by digest after the stack exists.
The first release bootstraps ECR; a second release exercises the full rollout.
The website stays disabled until authorization and live acceptance checks.

## Current system

The FastAPI backend exposes `/health`, `/me`, and holdings CRUD. Routes validate
requests with Pydantic and use boto3 repositories to access the development
DynamoDB table in `us-east-2`. `GET /holdings` also combines stored holdings
with cached or newly fetched Twelve Data quotes. Other holding endpoints return
stored holding data only. The React/TypeScript frontend is implemented locally;
np hosting is prepared in `infrastructure/aws/np/web/`.

## DynamoDB table

Development and np have separate DynamoDB tables with the same schema.
It has a string partition key `PK`, string sort key `SK`, and on-demand billing.
Different item types use different key values in the same table:

| Item | PK | SK | Status |
| --- | --- | --- | --- |
| Account state | `ACCOUNT#<Cognito-sub>` | `STATE` | Prepared; portfolio count and visitor expiry |
| Account portfolio directory | `ACCOUNT#<Cognito-sub>` | `PORTFOLIO#<portfolio-id>` | Prepared; name and creation time |
| Portfolio metadata | `PORTFOLIO#<portfolio-id>` | `METADATA` | Prepared; owner and holding count |
| Holding | `PORTFOLIO#<portfolio-id>` | `HOLDING#<generated-holding-uuid>` | Implemented |
| Holding uniqueness marker | `PORTFOLIO#<portfolio-id>` | `HOLDING_IDENTITY#<identity-hash>` | Implemented |
| Latest Twelve Data quote | `QUOTE#TWELVE_DATA#<exchange>#<ticker>` | `LATEST` | Implemented in code; created on a successful refresh |
| Market-data budget | `MARKET_BUDGET#GLOBAL` or `MARKET_BUDGET#VISITOR#<sub>` | `MINUTE#<UTC-minute>` or `DAY#<UTC-day>` | Prepared; transactional provider-call limits |

A holding uses, for example:

```text
PK = PORTFOLIO#default
SK = HOLDING#<generated-holding-uuid>
```

The holding item contains `entity_type`, `holding_id`, ticker, exchange,
currency, creation/update timestamps, and optional instrument type (ETF or
common stock, populated from Twelve Data for new holdings), account, quantity, and
average cost. Numeric position values use Python `Decimal` and DynamoDB
Number attributes. Omitted optional attributes are not persisted.

Listing uses a query for the portfolio PK and `HOLDING#` SK prefix. Individual
reads use the exact PK and SK. Local development uses the configured portfolio
ID. The prepared np authentication verifies Cognito access tokens. The owner's
existing holdings remain under `PORTFOLIO#default`. Each confirmed visitor
has a separate account partition keyed by their Cognito `sub`, a private Demo
portfolio with sample tickers, and can create one more portfolio. Names are
attributes and can be changed without changing keys. Before every holdings
request, the backend confirms that the selected portfolio appears in that
user's account directory. A visitor can store at most 20 holdings in each
portfolio; transactionally updated counters prevent concurrent requests from
bypassing the two limits. New owner-created portfolios also track holding
counts so a portfolio containing holdings can be deleted consistently. The
legacy owner default portfolio keeps its existing records until explicitly
deleted. Its stored count is reconciled with actual holdings during deletion.
An account may have zero portfolios after deleting its last one; account
state remains so the default or Demo is not silently recreated.

## Holding creation and uniqueness

`POST /holdings` first checks existing holdings in the configured portfolio.
It then uses Twelve Data's symbol search to validate the exact ticker,
exchange, currency, and supported instrument type (ETF or common stock). This
reference lookup consumes provider allowance but does not fetch a price. A
missing API key or unavailable provider prevents creation. `PUT` repeats the
lookup when the ticker, exchange, or currency changes.

The holding's UUID remains its stable identity. A separate marker item uses a
SHA-256 digest of ticker, canonical exchange, and case-folded account as its
sort key. The existing `NYSE ARCA`/`NYSE` identity equivalence is retained for
backward compatibility with previously written uniqueness markers. Provider
lookups and quote requests use the exact normalized exchange entered by the
user, without that alias. A DynamoDB transaction creates
the holding and marker together only if the marker does not exist. Duplicate
holdings in one account are rejected, while the same instrument in a different
account or portfolio is allowed. Updating an identity moves its marker in a
transaction; deleting a holding deletes its marker. Conditional writes guard
against concurrent changes. The holding list query uses the `HOLDING#` prefix,
so marker items do not appear in API results.

Holding list queries follow DynamoDB pagination. The account directory is
queried when listing portfolios and checked with a consistent read before
accessing holdings. Visitor account state stores `last_seen_at` and
`expires_at`. Each API visit extends expiry seven days from that visit. A
daily, separately permissioned EKS CronJob marks expired visitors as deleting,
removes their portfolio records and Cognito user, and removes unconfirmed
sign-ups older than seven days. A deleting account cannot make new holding
writes; incomplete cleanup is retried on the next run. After successful
cleanup, a small `STATE` item remains with `status=deleted`; this prevents a
still-valid access token from recreating the same visitor account. The
expired visitor's portfolio records are removed.

In np, a DynamoDB transaction reserves a global minute credit, global daily
credit, and visitor daily credit before a Twelve Data request. This is shared
across API workers. Current limits are 8 provider requests per minute,
700 per UTC day globally, and 40 per UTC day per visitor. Quote requests use
cached data or show unavailable when the budget is exhausted. Budget records
use DynamoDB TTL after two days; the np table template enables TTL on `ttl`.
These are application safety limits, not a guarantee of provider billing or
coverage. Public sign-up still needs a separately reviewed abuse control.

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
It is stored in account `675474619679`. The first release artifact,
`np.v0.0.1`, has digest
`sha256:7223d8bba988a94dc9360591b36769497f571319fcce32ca970154d160dedc3a`.
The Stage 6 manifest template resolves a chosen immutable release tag to its
digest before deployment. The `np.v0.0.1` image is running in np EKS.

## Backend CI and image publishing

GitHub Actions runs backend Python tests only for published GitHub Releases
whose name and tag both start with `np.v`. Publishing such a release runs
tests, builds and smoke-tests a `linux/amd64` image,
and, if the release commit is on `main`, publishes it tagged with the release
tag. GitHub OIDC gives the publishing job temporary AWS credentials. Its IAM
role trusts only this repository's `np.v*` tags and can write only to the
`np` repository. The trust and permission policies are versioned in
`infrastructure/aws/np/ci/`; the `np.v0.0.1` release completed successfully.
After publishing, a separate GitHub OIDC deployment role resolves the release
tag to its ECR digest and patches the existing np backend Deployment. The
Kubernetes group bound to that role can get, patch, and watch only that
Deployment. The workflow waits for readiness and restores the previous image
if rollout fails. Its first end-to-end release run remains to be verified.

## Stage 6 `np` runtime design

`infrastructure/aws/np/eks/` defines a single managed EKS worker, a
digest-rendered backend Deployment, a ClusterIP Service, and a Pod Identity
role scoped to a separate np DynamoDB table and the named Secrets Manager
secret. The Secrets Store CSI driver supplies `TWELVE_DATA_API_KEY` to the
process through a synced Kubernetes Secret. The service has no public load
balancer; the first verification used `kubectl port-forward`. The EKS
cluster and one `t3.small` worker are running in `us-east-2`. The backend has
no public URL today. The prepared website route uses a private S3 bucket
behind CloudFront. Its `/api/*` behavior forwards to an internal NLB via a
CloudFront VPC origin; the backend validates Cognito JWTs. The distribution
starts disabled until an authenticated release has been verified.
The release tag is an input to `render_backend.py`; it queries ECR and writes
a manifest with the exact image digest, leaving the base template unchanged.
The np secret is named `etf-portfolio-dashboard-api-keys-np` and stores a JSON key/value
pair with key `twelve_data_api_key`. The CSI provider extracts that field, and Kubernetes
maps it to the application variable `TWELVE_DATA_API_KEY`. A future production
manifest will read `twelve_data_api_key` from `etf-portfolio-dashboard-api-keys-prod` and supply the
same application variable.
`table.yaml` defines `etf-portfolio-dashboard-np` with the same PK/SK schema
as development. The np workload cannot access the development table through
its IAM role. A future production environment will use separate data, secrets,
IAM, and deployment configuration. A verified image should be promoted by
digest from np to production rather than rebuilt.

## Market quote cache and request flow

`GET /holdings` first queries the portfolio's holding items. For each distinct
supported USD ticker and exchange, it reads a quote item by exact PK and SK.
The quote item contains `entity_type=market_quote`, symbol, exchange, currency,
price, provider `timestamp`, source, and `fetched_at`. Price and timestamp are
DynamoDB Number attributes; `fetched_at` is an ISO 8601 string. Quotes are
shared by holdings that use the same ticker and exchange. They are not stored
inside holding items.

The backend returns a quote fetched within the past one hour from DynamoDB.
During weekday US market hours (09:30–16:00 America/New_York), an older quote
is refreshed on demand through Twelve Data and the `LATEST` item is replaced.
Outside those hours, a cached quote fetched within the past day is returned as
`stale`; older cache entries are refreshed on demand. A missing quote may be
fetched on demand even outside market hours. Provider errors
return the last cached quote as `stale`, or `unavailable` if none exists.
Twelve Data returned a 404 for `exchange=NYSE ARCA` on VOO while accepting
`exchange=NYSE` and `mic_code=ARCX`; the Phase 1 adapter does not translate
between these identifiers. Existing `NYSE ARCA` holdings may therefore have
unavailable quotes until listing selection and provider identifiers are added.
CAD holdings and holdings outside the supported US exchange list are marked
`unsupported_market` for this first integration.

The list response adds optional `market_quote` and `quote_status` fields to
each holding. The provider timestamp is when the market price was observed;
`fetched_at` is when this backend saved it. Cache items do not have a DynamoDB
TTL and remain available as stale fallbacks. A local `backend/.env.local` file
supplies `TWELVE_DATA_API_KEY` to `backend/run-local.sh`; Git ignores the local
file. The key is never stored in a quote item or returned by the API.

The current process retains a local guard of at most eight provider calls per
minute and 700 per UTC day. In np, DynamoDB transactions add shared counters
across processes, including a daily visitor budget. Market-open detection
covers weekdays and hours but does not yet account for US market holidays or
early closes. The configured budget must be checked against the provider plan
before public release.

## Planned daily price charts

The `LATEST` quote item is overwritten and cannot serve historical charts.
Phase 2 market-data work may fetch daily OHLCV history from Twelve
Data's time-series API and return a daily-close series for one week, one month,
six months, one year, and all time. These ranges are views of the same series,
not separate stored datasets. Historical storage has not been implemented;
if caching is needed, yearly chunks per instrument and interval are a candidate.
Intraday charts and their storage and licensing costs are deferred.

## Portfolio metadata

Each account-owned portfolio has a separate metadata item:

```text
PK = PORTFOLIO#<portfolio-uuid>
SK = METADATA
```

It currently holds owner `sub` and holding count. The portfolio name and
creation time live in the account directory item, which supports listing by
account. Holdings share the portfolio PK and use `HOLDING#<uuid>` sort keys.
The owner keeps the legacy `default` portfolio ID so existing holdings are
preserved.

## Future transactions and market-data features

Transactions should be separate historical items referencing stable holding
IDs. Their exact keys and access patterns will be decided when transaction
history is implemented. FX conversion is not yet implemented. Portfolio values
should be calculated in the backend from stored
quantities, quotes, and FX rates; missing quantity must not silently count as
zero. User accounts, watchlists, and their storage keys are still to be
designed.
