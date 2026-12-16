# Stage-based development plan

This plan is proposed on 2026-12-07. The user approves one stage at a time.
Approval starts autonomous implementation of that stage only. A stage ends
with a delivery report and a separate manual acceptance decision. The stage
IDs below are new workflow gates; they do not renumber the historical stages
in `documents/ROADMAP.md`.

## Stage W0 — Workflow and repository baseline (current task)

- **Objective:** Establish the autonomous workflow and audit the repository.
- **Scope:** Add the requested guidance, goals, plans, progress, frontend
  design, reference images, and delivery-report structure. Record the working
  branch and baseline checks. **Non-goals:** application functionality,
  infrastructure changes, releases, and deployment.
- **Dependencies:** Existing repository and user-provided approved UI images.
- **Implementation tasks:** Inventory code and documentation; map implemented,
  prepared, and live capabilities; copy approved reference images; write the
  workflow documents; run baseline checks.
- **Acceptance criteria:** Every requested document and folder exists; the
  roadmap names stage gates and verification; existing work is preserved;
  baseline results are recorded accurately.
- **Automated validation:** `cd backend && .venv/bin/pytest -q`;
  `python3 -m unittest discover -s infrastructure/aws/np/eks -p 'test_*.py'`;
  `cd frontend && npm run build`; `git diff --check`.
- **Manual verification:** Review `GOALS.md`, this roadmap, the design spec,
  reference images, and the W0 delivery report for alignment with your intent.
- **Expected deliverables:** New documentation structure and
  `docs/deliveries/W0-workflow-baseline.md`.
- **Approval checkpoint:** Accept W0 and explicitly approve W1 before W1 work
  begins.

## Stage W1 — Account and portfolio flow acceptance

- **Objective:** Make the current auth-flow branch safe and reviewable for a
  private owner and visitor accounts.
- **Scope:** Review and finish Cognito token validation, account isolation,
  portfolio CRUD, visitor Demo seed, 2-portfolio and 20-ticker limits, expiry,
  frontend states, and migration compatibility. **Non-goals:** public website
  launch, broker account linking, production deployment, and historical data.
- **Dependencies:** W0 approval; current `feat/auth-flow` worktree; existing
  DynamoDB schema; Cognito design and np resource plan in `documents/`.
- **Implementation tasks:** Review the uncommitted diff; resolve correctness
  gaps; test owner/visitor boundaries and concurrent limit enforcement; verify
  empty/error/loading states; reconcile old and new API contracts; update docs.
- **Acceptance criteria:** Authenticated users access only their own
  portfolios; owner data remains accessible; each visitor has private Demo
  data and can create at most one additional portfolio; each visitor portfolio
  holds at most 20 tickers; expiration and cleanup are safe to retry; ordinary
  local development still works; no secrets are committed.
- **Automated validation:** Backend pytest suite including auth, portfolio,
  limits, and cleanup; deployment-tool unit tests; `npm run build`;
  `git diff --check`; targeted API integration checks using isolated test data.
- **Manual verification:** In local mode, create, rename, open, and delete a
  non-default portfolio; add and remove holdings; inspect empty and error
  states at desktop and split-window widths. Use two np identities only after
  W2 infrastructure is approved and available.
- **Expected deliverables:** Reviewed code and tests, updated architecture and
  changelog, screenshots of changed UI states, W1 delivery report.
- **Approval checkpoint:** User accepts the W1 report before W2 begins.

## Stage W2 — Lambda-backed np website and end-to-end acceptance

**Approved registration amendment (2026-12-16):** Prepare Cognito email
self-registration, verification, and signup alerts, but keep
`SignupEnabled=false` for the next np deployment. The website may be public
and existing/admin-created accounts may sign in. Do not deploy the optional
WAF stack. Activation and live verification of public self-registration are a
later product decision; W2 acceptance must verify that new users cannot
self-register while the switch is off.

**Approved visual amendment (2026-12-10):** The owner selected 01A.1 for
the existing frontend. Restyle Home, portfolio, holdings, auth, and dialogs
with espresso and ivory, champagne-gold supporting text, and a restrained
violet action color. Remove live pixel art; preserve account, portfolio,
quote, and unavailable-data behavior. Acceptance requires a passing frontend
build, local owner review, and no fabricated financial values. W2 cloud gates
remain separate.

- **Objective:** Make the frontend available in np with a Lambda-hosted API,
  Cognito sign-in, and private account data.
- **Scope:** Adapt the FastAPI API for Lambda, prepare an authenticated HTTP
  API origin, finish S3/CloudFront/Cognito/SNS, move visitor cleanup to a
  scheduled Lambda job, update release publication, and verify access and
  costs. Retire the current EKS deployment only after a verified cutover.
  **Non-goals:** production launch, anonymous API access, and historical data.
- **Dependencies:** W1 accepted; Lambda cost and security design reviewed;
  credentials and permissions; explicit approval for paid resources, external
  side effects, public exposure, and EKS retirement. Existing NLB/VPC-origin
  templates are superseded by the Lambda decision and must not be deployed.
- **Implementation tasks:** Define Lambda packaging and API Gateway contract;
  sync the merged portfolio CRUD work from `main`; verify Cognito access-token
  handling through the local Lambda adapter, including valid and rejected
  tokens; validate IAM and Cognito boundaries; prepare a costed change and
  rollback plan; implement and test the API and cleanup adapters; configure np only
  after approval; publish a controlled `np.v*` release; verify owner/visitor
  isolation, quote calls, limits, cleanup, and billing.
- **Acceptance criteria:** The approved np URL serves the frontend;
  admin-created accounts can sign in, public self-registration stays disabled,
  and the registration/verification/alert configuration is ready for a later
  switch; unauthenticated API requests fail; owner and
  visitor data remain isolated; `/api/*` reaches Lambda; a release deploys
  the verified artifact; cleanup and cost controls are observable; rollback
  is tested or explicitly marked unverified before EKS retirement.
- **Automated validation:** Backend pytest; Lambda/API integration tests;
  local container checks for valid owner/visitor tokens and missing, expired,
  wrong-client, and malformed tokens; portfolio CRUD regression tests;
  frontend build; template validation and least-privilege review; release
  workflow checks; scripted health/auth/API smoke checks against np.
- **Manual verification:** Owner signs in, checks their portfolio, uses an
  admin-created second visitor account, exercises Demo and quotas, confirms
  the sign-in and temporary-password email flows and disabled public signup,
  checks responsive UI and browser console. Inspect AWS billing and live
  resources after the test.
- **Expected deliverables:** np URL, redacted configuration inventory,
  screenshots, actual workflow run and artifact digest, cost notes, rollback
  steps, W2 delivery report with an end-of-cycle verification matrix and
  explicit local-versus-live results.
- **Approval checkpoint:** User accepts the live np experience before W3.

## Stage W3 — Daily historical prices and charts

- **Objective:** Show accurate daily ETF/stock price history over selected
  ranges without exhausting provider allowance.
- **Scope:** Daily candles or adjusted-close policy, one-week/month/six-month/
  year/all-time ranges, cache design, API, chart UI, data provenance, and
  missing-data handling. **Non-goals:** intraday charts, price prediction,
  fabricated portfolio performance, and automatic trading.
- **Dependencies:** W2 accepted; Twelve Data endpoint, credit cost, license,
  exchange coverage, and adjustment semantics reviewed with the user where
  they affect product meaning or budget.
- **Implementation tasks:** Define historical API contract and retention;
  compare storage/cache options against query and cost requirements; implement
  provider adapter and tests; add chart states and range selector; document
  gaps for CAD and unsupported listings.
- **Acceptance criteria:** Each range displays source-backed daily points in
  chronological order with timezone, currency, and update information;
  repeated views respect the cache/budget; missing or unsupported data is
  clear; no decorative banner is mislabeled as a real chart.
- **Automated validation:** Provider-adapter and API tests for pagination,
  range edges, errors, cache, and budget; frontend build and chart-data tests;
  regression suites; `git diff --check`.
- **Manual verification:** Inspect several supported symbols and ranges in np,
  including sparse history and market holidays; compare sample values with
  provider output; review responsive chart screenshots and credit usage.
- **Expected deliverables:** API/schema notes, cost measurements, chart
  screenshots, test results, W3 delivery report.
- **Approval checkpoint:** User accepts the chart behavior before W4.

## Stage W4 — Production readiness and controlled promotion

- **Objective:** Prepare a separate production environment and a repeatable
  promotion of an np-verified image digest.
- **Scope:** Separate production data, secrets, identity, IAM, deployment,
  monitoring, backups, runbooks, cost and security review. **Non-goals:**
  automatic production deployment on np release, brokerage integration, and
  additional paid products without a separate decision.
- **Dependencies:** W2 accepted and relevant W3 features accepted; production
  architecture, monthly cost, data retention, and release policy approved.
- **Implementation tasks:** Design and review prod isolation; provision only
  after authorization; configure promotion by digest, rollback, alerts, and
  recovery; run pre-production security and load checks; reconcile docs.
- **Acceptance criteria:** Prod resources cannot read np data or secrets;
  an approved digest can be promoted and rolled back; auth and data paths pass
  smoke tests; monitoring and cost alerts work; a recovery procedure exists.
- **Automated validation:** Full backend/deployment/frontend suites; template
  and IAM validation; production smoke checks; backup/restore exercise where
  feasible; `git diff --check`.
- **Manual verification:** Review architecture and cost, inspect user sign-in
  and portfolio flows on prod, test rollback drill, approve public launch.
- **Expected deliverables:** Production configuration, runbooks, test and
  security evidence, launch checklist, W4 delivery report.
- **Approval checkpoint:** User explicitly accepts launch; future feature
  stages require their own plan and approval.
