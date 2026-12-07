# Development progress

Updated: 2026-12-07 (Asia/Shanghai). This file records the current working
state. Historical stage detail remains in `documents/ROADMAP.md` and
`documents/CHANGELOG.md`.

## Current gate

| Stage | State | Evidence / next decision |
| --- | --- | --- |
| W0 workflow baseline | Accepted by user's instruction to proceed | See `docs/deliveries/W0-workflow-baseline.md` |
| W1 account and portfolio flow | Accepted by user after local review and deletion check | See `docs/deliveries/W1-account-portfolio-flow.md` |
| W2 Lambda-backed np website | Approved direction; implementation in progress | Existing EKS-based deployment review is superseded; no new resources deployed |
| W3 daily history | Proposed | Provider cost and data semantics need review |
| W4 production | Proposed | Architecture and cost need approval |

## Repository audit

- Current branch: `feat/np-lambda-hosting`, fast-forwarded to merged
  `origin/main` commit `dde82df`. W2 files are uncommitted. Superseded local
  EKS/NLB preparation remains in the worktree and must stay out of the W2 PR.
- Backend: FastAPI, DynamoDB holdings/quote repositories, Twelve Data latest
  prices, and local auth/portfolio/visitor additions on the working branch.
- Frontend: React/TypeScript/Vite home and portfolio pages; approved pixel-art
  assets; Cognito client and portfolio dialogs on the working branch.
- AWS: np ECR and EKS backend exist per repository documentation. The
  CloudFront/S3/Cognito website, private API origin, WAF, and visitor cleanup
  are prepared but not confirmed live by this audit.
- CI: `.github/workflows/backend-np-ecr.yml` is release-triggered for `np.v*`;
  current uncommitted edits add frontend verification and publication steps.
- Data limits: Twelve Data quote coverage and CAD/FX support remain limited.
  Historical daily prices are planned, not implemented.

## Baseline verification on this worktree

| Check | Result |
| --- | --- |
| `cd backend && .venv/bin/pytest -q` | 36 passed |
| `python3 -m unittest discover -s infrastructure/aws/np/eks -p 'test_*.py'` | 7 passed |
| `cd frontend && npm run build` | Passed: TypeScript and Vite production build |

These are W0 baseline results. W1 results follow below; neither set proves
browser acceptance, np deployment, or AWS auth in a live user pool.

## W1 implementation and verification

- Reviewed account ownership, Cognito JWT checks, visitor Demo creation,
  transactional portfolio/holding limits, cleanup, and frontend states.
- Fixed owner-created portfolio holding counts so deletion with holdings
  succeeds; preserved legacy default-portfolio metadata during owner linking.
- Changed visitor cleanup to retain a deleted-state marker, blocking account
  recreation by a still-valid token. Added tests for seed data, account
  partition isolation, count tracking, and cleanup retry.
- Local dev API smoke test passed: temporary owner portfolio create (201),
  rename (204), list (200), add holding (201), and delete portfolio with its
  holding (204). Temporary test records were removed; a subsequent portfolio
  list contained only the two pre-existing user portfolios.
- Final automated checks: `cd backend && .venv/bin/pytest -q` — 43 passed;
  deployment-tool tests — 7 passed; `cd frontend && npm run build` — passed;
  `git diff --check` — passed.
- The user requested deletion of every portfolio, including the default and
  last. Home now offers a right-aligned Delete portfolio action beside New
  portfolio; its dialog requires selecting a portfolio. Portfolio pages offer
  direct deletion of the current portfolio.
- After the user deleted the local default portfolio, a read-only DynamoDB
  query in `us-east-2` found zero records in `PORTFOLIO#default`. The
  `ACCOUNT#local-owner` partition contained one portfolio directory entry and
  `STATE.portfolio_count=1`; the stored count matched. No data was changed by
  this verification. Zero-portfolio accounts remain empty until the user
  creates a new one. Browser layout and Cognito account flows remain manual
  checks. No np website resources were deployed.

## W2 Lambda preparation and verification

- The portfolio CRUD/auth PR merged at `dde82df`; this branch was fast-forwarded
  to it. The W2 Lambda changes are prepared for a separate review. No W2
  release, AWS resource creation, or public exposure has occurred.
- Implemented FastAPI/Mangum API and scheduled cleanup handlers, one Lambda
  image, HTTP API/CloudFront/S3/Cognito/SNS template, and release-only Lambda
  and frontend jobs. The old EKS/NLB proposal is superseded. The site, public
  registration, and cleanup schedule default to disabled.
- Local API Gateway v2 event tests cover valid owner/visitor JWT fixtures,
  missing, wrong-client, wrong-issuer, wrong-token-use, expired, invalid-signature,
  and malformed tokens. These are local signed fixtures with a mocked JWKS
  lookup, not a live Cognito sign-in test.
- Final local commands and results: `backend/.venv/bin/pytest -q backend/tests`
  — 48 passed, one Mangum event-loop deprecation warning;
  `backend/.venv/bin/python -m unittest discover -s infrastructure/aws/np/lambda_api -p 'test_*.py'`
  — 4 passed; the analogous EKS regression command — 7 passed;
  `cd frontend && npm run build` — passed. The `linux/amd64` Lambda image built
  locally; its runtime emulator returned `/health` 200 and `/me` 401 without
  or with a malformed token. Read-only CloudFormation `ValidateTemplate`
  accepted `site-lambda.yaml` with nine parameters. Template validation does
  not prove stack creation or routing. A final `--provenance=false` image build
  exported one amd64 image manifest (no OCI index).
- The current cost, security, deployment, and rollback proposal is in
  `docs/W2-lambda-deployment-review.md`. The existing EKS backend remains live.
- Remaining: final selective diff/security review, PR preparation, a check of
  the current AWS bill and resources, explicit authorization for paid resources,
  release and public exposure, real Cognito/browser checks, disposable-account
  cleanup test, cost observation, and W2 delivery report. W2 is pending live
  acceptance.

## Decisions and constraints carried forward

- The user approves each stage after receiving a delivery report; approval
  does not roll forward automatically.
- Backend images and np deployment are triggered by a published `np.v*`
  GitHub Release under the existing workflow. A bare tag or push does not
  trigger publication.
- Owner and visitor data should be isolated by account/portfolio IDs. The
  visitor target is a private Demo portfolio, up to two portfolios, 20 tickers
  per portfolio, and seven-day inactivity expiry.
- The frontend follows the supplied Foliolo pixel-art references. The newest
  home artwork uses a continuous source image on the current branch.
- Paid AWS resources, public exposure, production launch, and provider-plan
  upgrades require explicit decisions after a concrete review.

## Open items and blockers

- W1 was accepted by the owner on 2026-12-07.
- Existing owner-created portfolios with more than 48 holdings cannot be
  deleted in one DynamoDB transaction; the API now tells users to remove some
  holdings first.
- W2 needs authorization for the reviewed paid AWS setup; local tests cannot
  prove Cognito, CloudFront, or visitor cleanup in np.
- GKE comparison remains open in the historical Stage 6 roadmap; W2 will
  evaluate whether it affects the hosting decision.
- Production and historical data have no approved implementation stage yet.
