# Changelog

This summarizes completed project stages, not every Git commit.

## Backend CI and `np` image automation (in progress)

- Added GitHub Actions Python tests for backend pull requests.
- Prepared a release-triggered workflow that publishes immutable `np.v*`
  images to `np` ECR after tests, a release-only build, and a container health
  check pass. AWS OIDC setup remains pending.

## Stage 5 — `np` image registry (complete)

- Created the private `np` ECR repository in `us-east-2` with immutable tags,
  AES-256 encryption, and scan-on-push.
- Built and smoke-tested a `linux/amd64` backend image before publishing.
- Pushed an immutable commit-tagged image to ECR and verified its recorded
  digest. Pulled a temporary ECR image and verified `/health` and
  `GET /holdings` locally; removed the temporary tag afterward.

## Stage 4 — Local backend container (complete)

- Added a Python 3.12 Docker image for the FastAPI backend and a build-context
  exclusion file for local secrets and development artifacts.
- Built the image locally and verified `/health` and `GET /holdings` from the
  container. Documented runtime API-key injection and AWS login cache access.
- Moved daily historical prices to Phase 2 in the project plan.

## Stage 3 — Latest market quotes (complete)

- Added Twelve Data Basic integration for supported US stocks and ETFs.
- Added local ignored API-key configuration and a backend startup script.
- Added on-demand latest-quote caching in the existing DynamoDB table, with
  source timestamps, stale fallback, and a process-local credit guard.
- Added exact instrument validation on creation and identity-changing updates.
- Added atomic holding uniqueness markers, conflict handling, and paginated
  holding queries.
- Hardened transaction cancellation mapping and quote-cache validation; invalid
  cached items now trigger a refresh instead of breaking portfolio reads.
- Verified provider quote exchange matches the requested listing and improved
  provider error messages.
- Verified the live POST and GET flow with an isolated test portfolio and
  verified duplicate rejection and marker cleanup in a separate temporary one.
- Deferred daily historical charts to Phase 2; history is not implemented yet.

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
