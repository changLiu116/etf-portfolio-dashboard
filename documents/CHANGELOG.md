# Changelog

This summarizes completed project stages, not every Git commit.

## Stage 2 — DynamoDB holdings

- Added holding validation and CRUD endpoints.
- Added boto3 storage using a generated holding UUID and portfolio key.
- Made account, quantity, and average cost optional.
- Created the on-demand development table in `us-east-2`.
- Verified create, read, list, update, and delete through the local API against
  the real table; removed the temporary verification item afterward.
- Added tests for API behavior and DynamoDB item serialization.

## Stage 1 — Local API

- Set up Python 3.12, FastAPI, Uvicorn, a virtual environment, and pytest.
- Added and verified the `/health` endpoint.
