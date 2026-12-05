# ETF Portfolio Dashboard

An ETF and stock portfolio dashboard with a planned React frontend and a
Python/FastAPI backend. Stages 1 and 2 are complete; Stage 3 has live US quotes
and will add daily price history next.

Project plans, requirements, decisions, and progress are in the
[documents folder](documents/README.md).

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
exchange, currency, and ETF or common-stock type. This consumes provider
allowance. A duplicate instrument in the same portfolio and account returns
`409`; the same instrument in a different account is allowed. The first
`GET /holdings` for a supported US symbol fetches its quote, and later requests
reuse the DynamoDB cache until a refresh is due. Quotes are refreshed on demand
after two hours during weekday US market hours. The response includes the
provider timestamp and `quote_status` (`refreshed`, `cached`, `stale`,
`unavailable`, or `unsupported_market`).

Daily historical charts are planned next and are not available yet.
