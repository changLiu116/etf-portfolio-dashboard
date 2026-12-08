# ETF Portfolio Dashboard

An ETF and stock portfolio dashboard with a React/TypeScript frontend and a
Python/FastAPI backend. Stages 1–3 provide a local API, DynamoDB holdings, and
latest US quotes. Daily price history is deferred to Phase 2.

Project plans, requirements, decisions, and progress are in the
[documents folder](documents/README.md).

## Stage 7: local frontend

The prepared Lambda-backed np website, Cognito sign-in, visitor demo, and
release workflow are documented in `infrastructure/aws/np/web/README.md`.
Those AWS resources are not deployed yet; the CloudFront template starts
disabled. The current np backend still runs in EKS.

From the repository root, install the frontend dependencies and start Vite:

```bash
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. Start the FastAPI backend separately on
<http://127.0.0.1:8000>; the Vite development server forwards `/api/*` requests
to the backend's existing routes. To check the production build, run
`npm run build` from `frontend/`.

The current Foliolo UI lists portfolios and their holdings, refreshes latest
quotes, and supports adding or deleting a holding. In np, each verified visitor
gets a private Demo portfolio, can keep up to two portfolios with 20 tickers
each, and can rename or delete any of their portfolios.
Adding a holding requires ticker, exchange, and currency; quantity is optional.
Value and allocation appear only when every holding has a usable quote and
quantity in the same currency. Returns and instrument names are not estimated
by the frontend.

## Stage 1: local Python API

### Prerequisites

- Python 3.12

The repository pins the backend to Python 3.12 in `backend/.python-version`.
Check your installed version with:

```bash
python3.12 --version
```

### Set up the backend

From the repository root:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

The virtual environment is local to `backend/` and is intentionally excluded
from Git. Run `deactivate` when you want to leave it.

Python test and coverage reports can be generated with
`bash scripts/test_coverage.sh` from the repository root. See
[docs/testing.md](docs/testing.md) for the report files and scope.

If `.venv` has already been created in this workspace, activate it directly:

```bash
cd backend
source .venv/bin/activate
```

### Run the API

With the virtual environment active and from the `backend/` directory:

```bash
uvicorn app.main:app --reload
```

The local endpoints are:

- API: <http://127.0.0.1:8000>
- Health check: <http://127.0.0.1:8000/health>
- Interactive API documentation: <http://127.0.0.1:8000/docs>
- OpenAPI document: <http://127.0.0.1:8000/openapi.json>

The health endpoint should return:

```json
{"status": "ok"}
```

### Run the tests

With the virtual environment active and from the `backend/` directory:

```bash
pytest
```

## Stage 2: DynamoDB holdings

The holdings API stores manually maintained ETF information in DynamoDB.
`quantity`, `average_cost`, and `account` are optional. If omitted, those
attributes are not written to DynamoDB and are not returned in API responses.

### AWS configuration

The backend uses boto3's standard AWS credential chain. Configure credentials
outside this repository, for example through the AWS CLI or AWS IAM Identity
Center. Never place access keys in source code or commit them to Git.

This project uses the temporary AWS Console credential flow. Authenticate with:

```bash
~/.local/bin/aws login --region us-east-2
```

The AWS Free Plan project is assigned to `us-east-2`, so the API and DynamoDB
table must use that Region.

The application configuration defaults are:

```text
AWS_REGION=us-east-2
DYNAMODB_TABLE_NAME=etf-portfolio-dashboard-dev
PORTFOLIO_ID=default
```

Each value can be overridden with an environment variable. After AWS
authentication is configured, create the on-demand development table from the
`backend/` directory:

```bash
python scripts/create_dynamodb_table.py
```

The script is safe to run more than once: it leaves an existing table alone.

### Holdings endpoints

With the API running, the following routes are available:

```text
POST   /holdings
GET    /holdings
GET    /holdings/{holding_id}
PUT    /holdings/{holding_id}
DELETE /holdings/{holding_id}
```

Example request body without private position information:

```json
{
  "ticker": "XGRO",
  "exchange": "TSX",
  "currency": "CAD",
  "average_cost": "27.42"
}
```

The latest market quote is stored separately from each holding. `GET /holdings`
returns supported US holdings with a cached or refreshed Twelve Data quote,
its source and timestamp, and a quote status. CAD holdings remain visible with
`unsupported_market` until Canadian pricing is added. `GET /holdings/{id}`
returns the stored holding without a quote.

## Stage 3: local market data

Create a local API-key file from the example, then add your Twelve Data Basic
key. The local file is ignored by Git; never commit the key:

```bash
cp -n backend/.env.example backend/.env.local
```

Set `TWELVE_DATA_API_KEY` inside `backend/.env.local`, then start the backend
from the repository root:

```bash
./backend/run-local.sh
```

The script loads the local file and starts Uvicorn with the existing virtual
environment. To inspect a different development portfolio, set its ID when
starting the script:

```bash
PORTFOLIO_ID=my-test-portfolio ./backend/run-local.sh
```

Creating a holding checks Twelve Data's symbol catalog for the exact ticker,
exchange, and currency, then saves the provider's ETF or common-stock type. Users
do not enter the instrument type. This consumes provider
allowance. A duplicate instrument in the same portfolio and account returns
`409`; the same instrument in a different account is allowed. The first
`GET /holdings` for a supported US symbol fetches its quote, and later requests
reuse the DynamoDB cache until a refresh is due. Quotes are refreshed on demand
after one hour during weekday US market hours. The response includes the
provider timestamp and `quote_status` (`refreshed`, `cached`, `stale`,
`unavailable`, or `unsupported_market`).

Daily historical charts are planned for Phase 2 and are not available yet.

## Stage 4: local backend container

Install Docker Desktop or another Docker-compatible engine, then build the
backend image from the repository root:

```bash
export PATH="$HOME/.docker/bin:$PATH" # if Docker Desktop is not already on PATH
docker build -t etf-portfolio-backend:dev backend
```

For a health check without AWS credentials, run:

```bash
docker run --rm -p 8001:8000 etf-portfolio-backend:dev
curl http://127.0.0.1:8001/health
```

Stop the container with Ctrl+C. To use holdings and quotes, first authenticate
with `aws login --region us-east-2`, then run the container with your local API
key file and AWS configuration:

```bash
docker run --rm -p 8001:8000 \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e APP_ENV=local \
  --env-file backend/.env.local \
  -e AWS_REGION=us-east-2 \
  -v "$HOME/.aws:/tmp/.aws" \
  etf-portfolio-backend:dev
```

If you use a named AWS profile, add `-e AWS_PROFILE=your-profile`. The image
does not include your API key or AWS credentials; the `.dockerignore` excludes
local configuration files from the build context. The API key enters only as a
runtime environment variable. The AWS mount is writable because `aws login`
may refresh its cached token under `~/.aws/login/cache`. It gives this local
container access to your AWS credentials, so stop it after testing. The
`/health` route checks the API process; holdings requests also require valid
AWS credentials. The image uses the official Python image from Amazon ECR
Public, which is also suitable when Docker Hub is unavailable.

## Stage 5: publish the `np` backend image

The private ECR repository is `etf-portfolio-dashboard/np/backend` in
`us-east-2`. First sign in to your AWS account with
`aws login --region us-east-2` (this project's AWS CLI login method). Then use
a clean, committed checkout and run:

```bash
./backend/scripts/push_ecr_np.sh
```

The script builds for `linux/amd64`, signs Docker in to this account's ECR
registry, and pushes an immutable `sha-<commit>` tag. It prints the image URI
and ECR digest for the later `np` deployment. Running it again for the same
commit reports the existing image without replacing it. Neither the Twelve
Data API key nor AWS credentials are included in the image. ECR storage may
incur charges beyond the AWS Free Tier allowance.

The first `np` image was published as `sha-3b5487e701a4` at digest
`sha256:0362a2a69b4c193755f9d5baf717711f74bcecc47aadb349ccf7db8e660515dc`.
This image has been pulled and tested locally. The `np.v0.0.1` release has
also published a verified image to ECR and is running in np EKS.

### Automatic `np` image publishing and deployment

The GitHub Actions workflow in `.github/workflows/backend-np-ecr.yml` runs
only when a GitHub Release is published. For a future release, choose a
commit already on `main`, give both the release name and tag an `np.v` prefix
and use a versioned tag such as `np.v0.0.2`,
then click **Publish release**. On `main` today, the workflow publishes a
tested backend image and updates the EKS Deployment. The W2 branch prepares
a replacement workflow that builds a Lambda image tagged `${release}-lambda`,
checks the API through the local Lambda runtime, and updates the API and
cleanup Lambda functions by immutable digest once the np stack exists. It
restores their prior image URIs if the API check fails. The website upload
then follows the verified API deployment. For releases whose name or tag does
not begin `np.v`, GitHub may show a workflow run with skipped jobs; no tests,
build, ECR publication, or deployment run.

The AWS OIDC trust and ECR permission policies are versioned under
`infrastructure/aws/np/ci/`. The trust policy permits only this repository's
`np.v*` tags. The publishing role can push only to the `np` ECR repository;
the current deployment role can update only the existing backend Deployment in
the np namespace and cannot read its Kubernetes Secret. The W2 stack would
create separate scoped Lambda and frontend publisher roles. The AWS OIDC
provider and existing roles have been created. The `np.v0.0.1` release was
verified in ECR. No long-lived AWS access key is stored in GitHub.

### Stage 6 `np` runtime

The running EKS cluster, scoped workload role, Secrets Manager integration,
and digest-pinned Kubernetes deployment are in
[`infrastructure/aws/np/eks/README.md`](infrastructure/aws/np/eks/README.md).
The backend currently has no public URL; its Service is private to the cluster.
