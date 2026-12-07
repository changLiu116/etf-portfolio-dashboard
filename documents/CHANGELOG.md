# Changelog

This summarizes completed project stages, not every Git commit.

## W1 account and portfolio review (local; pending owner acceptance)

- Track holding counts for owner-created portfolios so deletion works while
  they contain holdings; keep the legacy default portfolio behavior intact.
- Reuse existing default-portfolio metadata when linking the owner account.
- Retain a deleted-state visitor marker after cleanup to block account
  recreation by an unexpired access token.
- Add regression coverage for private Demo creation, account partition
  ownership, owner metadata migration, count tracking, and deleted visitors.
- Verify temporary owner portfolio CRUD and holding creation/deletion against
  the local dev API; remove the test records afterward.
- Allow deletion of the default or last portfolio with confirmation; show a
  selection-based delete action on Home and a direct delete action on every
  portfolio page.

## np website and account access (prepared; not deployed)

- Prepared private S3/CloudFront frontend hosting and a CloudFront VPC origin
  for the internal EKS API. The distribution starts disabled.
- Added Cognito email sign-up/sign-in, backend JWT verification, portfolio
  ownership checks, and private, editable Demo portfolios for verified visitors.
- Prepared a daily cleanup job that removes visitor accounts inactive for seven
  days and unconfirmed sign-ups older than seven days.
- Prepared an SNS notification for confirmed sign-ups from addresses other
  than the owner's, and a release-only frontend publishing job.

## Stage 7 — Foliolo frontend (complete locally)

- Added a React/TypeScript/Vite frontend with the supplied pixel-art visual
  direction, a default-portfolio home view, holdings table, quote refresh,
  optional value and allocation display, and responsive layouts.
- Added holding creation and deletion dialogs. Creation requires ticker,
  exchange, and currency, while quantity remains optional.
- The frontend uses the existing holdings API and does not invent portfolio
  returns, instrument names, or historical prices.
- Added visible per-holding quote timestamps, newest-first holding order, and
  viewport-aware portfolio spacing. The add flow now records instrument type
  from Twelve Data while keeping exchange required.
- Shortened quote cache reuse to one hour and removed the provider's
  `NYSE ARCA` to `NYSE` alias. Existing DynamoDB uniqueness markers retain
  their historical identity rule for compatibility.

## Backend CI and `np` image automation (complete)

- Prepared a release-only workflow that publishes immutable `np.v*`
  images to `np` ECR after Python tests, an image build, and a container health
  check pass. Created the AWS OIDC provider and ECR publishing role, then
  verified the `np.v0.0.1` release image in ECR.

## Stage 6 — `np` EKS deployment (in progress)

- Prepared a one-node EKS cluster definition, scoped Pod Identity role,
  an isolated np DynamoDB table, Secrets Manager injection, and a release-tag
  renderer that pins the image digest in the generated manifest.
- Created the np EKS cluster, separate DynamoDB table, scoped Pod Identity
  role, and Secrets Manager integration. The first `t3.medium` worker could not
  launch under the account's Free Tier restrictions; changed the worker to
  `t3.small`, which became Ready.
- Deployed `np.v0.0.1` by ECR digest. Verified the backend rollout,
  `/health` returned HTTP 200, and `/holdings` returned HTTP 200 with an empty
  result from the new np table. Verified secret presence without exposing its
  value and saved the np EKS context in the local kubeconfig.
- Added release-triggered np rollout after ECR publication, with a dedicated
  OIDC role, access entry, namespace Role, five-minute readiness check, and
  restoration of the prior image on failure. The automated path awaits its
  first new `np.v*` release for end-to-end verification.
- Changed the backend from `Recreate` to a rolling update with zero planned
  unavailable replicas, and prevented rollback from overwriting an image that
  changed independently during rollout. Applied the strategy to the live np
  Deployment and verified it stayed Ready.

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
