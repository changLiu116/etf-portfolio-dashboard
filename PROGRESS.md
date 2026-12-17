# Development progress

Updated: 2026-12-16 (Asia/Shanghai). This file records the current working
state. Historical stage detail remains in `documents/ROADMAP.md` and
`documents/CHANGELOG.md`.

## Current gate

The owner accepted the 01A.1 editorial UI and revised loader, and merged PR
#12 into `main` on 2026-12-15. The port-8000 API error copy is development-only;
the production bundle omits it. PR #11 merged to `main`. The owner published
`np.v0.0.3` on 2026-12-16: Actions run 49784432989 passed verification and
published the Lambda image to ECR. Lambda and frontend deployment jobs skipped
because their required repository variables are unset. W2 np end-to-end
acceptance remains pending.

| Stage | State | Evidence / next decision |
| --- | --- | --- |
| W0 workflow baseline | Accepted by user's instruction to proceed | See `docs/deliveries/W0-workflow-baseline.md` |
| W1 account and portfolio flow | Accepted by user after local review and deletion check | See `docs/deliveries/W1-account-portfolio-flow.md` |
| W2 Lambda-backed np website | Approved direction; implementation in progress | Existing EKS-based deployment review is superseded; no new resources deployed |
| W3 daily history | Proposed | Provider cost and data semantics need review |
| W4 production | Proposed | Architecture and cost need approval |

## Repository audit (2026-12-15 snapshot)

- Current review branch: `feat/np-lambda-hosting`, merged locally with
  `main` at `afa5423` for PR #11. Superseded EKS/NLB preparation remains
  uncommitted in the original worktree and is excluded from PR #11.
- Backend: FastAPI, DynamoDB holdings/quote repositories, Twelve Data latest
  prices, and local auth/portfolio/visitor additions on the working branch.
- Frontend: React/TypeScript/Vite with the approved 01A.1 editorial UI;
  Cognito client and portfolio dialogs are present.
- AWS: np ECR and EKS backend exist per repository documentation. The
  CloudFront/S3/Cognito website, private API origin, WAF, and visitor cleanup
  are prepared but not confirmed live by this audit.
- CI: At this audit, `.github/workflows/backend-np-ecr.yml` was triggered by
  published `np.v*` releases. PR #11 subsequently merged the Lambda and
  frontend jobs; PR #13 changes the trigger to new tag pushes.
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
- PR #11 review audit: the original CloudFormation resource graph had no
  cycle, but its Cognito invoke permission matched every pool in the account.
  Revised the graph so the pool is created with no signup trigger while
  registration is disabled, the permission references that pool's exact ARN,
  and enabling signup attaches the trigger in a stack update. GitHub's
  immutable OIDC subject format matches the configured numeric IDs and the
  existing successful np ECR publisher role's live trust policy. Added a release
  gate that checks `/api/health` (200) and unauthenticated `/api/me` (401)
  through an enabled CloudFront distribution before frontend asset upload.
  Regression results after that edit: 48 backend tests passed (one Mangum
  deprecation warning), 4 Lambda-tool tests passed, 7 EKS-tool tests passed,
  and `cd frontend && npm run build` passed. Live CloudFront routing, callback,
  and account-isolation checks remain pending stack creation.
- A later PR review again flagged the Cognito permission and OIDC subject.
  The permission scope was tightened as above. The OIDC subject was retained:
  GitHub's 2026 immutable-subject documentation and the live ECR role both
  use `owner@id/repo@id`; replacing it with the legacy name-only subject would
  break this repository's release authentication. The one-time frontend
  bootstrap now refuses to upload if CloudFront is enabled and prints a
  deterministic SHA-256 digest for the built bundle. After this revision,
  `bash scripts/test_coverage.sh` passed (49 backend, 7 EKS, 4 Lambda, 5 web;
  71% combined Python coverage), `cd frontend && npm run build` passed,
  `bash -n infrastructure/aws/np/web/bootstrap_frontend.sh` and
  `git diff --check` passed, and AWS CloudFormation `ValidateTemplate` accepted
  the revised nine-parameter template. Live stack creation remains unverified.
- Remaining: final selective diff/security review, PR preparation, a check of
  the current AWS bill and resources, explicit authorization for paid resources,
  release and public exposure, real Cognito/browser checks, disposable-account
  cleanup test, cost observation, and W2 delivery report. W2 is pending live
  acceptance.

## W2 test reporting and local AWS-boundary verification

- Added a root coverage configuration, a combined Python test runner, ignored
  local HTML/XML/JUnit reports, a workflow-run coverage summary, and a 30-day
  GitHub Actions artifact on the
  existing `np.v*` release workflow. The workflow still does not run on pushes
  or PRs. Frontend coverage remains unavailable because there are no automated
  frontend tests; `npm run build` remains its current check.
- `bash scripts/test_coverage.sh` passed locally: 49 backend tests, 7 EKS-tool
  tests, 4 Lambda-tool tests, and 3 web release-gate tests. The web tests run
  the workflow's actual shell steps with mocked AWS CLI and HTTP responses;
  disabled CloudFront and unexpected `/api/me` access both block S3 upload.
  Combined Python statement/branch coverage was
  71% on this working tree. The tree includes uncommitted EKS preparation, so
  the release-commit report will have a different denominator. The reports are
  in ignored `test-reports/`; see `docs/testing.md`.
- A new local integration test sends API Gateway v2 events through the real
  Mangum/FastAPI Lambda adapter while mocking the Secrets Manager response and
  Cognito JWKS fetch. It verifies stable key injection, owner and visitor roles,
  and unauthenticated rejection. Existing tests cover mocked DynamoDB account
  isolation, cleanup, ECR image resolution, and Lambda rollback.
- A fresh `linux/amd64` Lambda image built locally. Its runtime emulator with
  `APP_ENV=np` returned `/health` 200 and unauthenticated/malformed-token
  `/me` 401; the temporary container was stopped. This does not verify real
  Cognito issuance or CloudFront routing.
- Read-only `aws sts get-caller-identity` reported an expired session. No AWS
  resources were changed. Local `APP_ENV=local` was confirmed afterward;
  `backend/run-local.sh` still exports it and no local configuration file was
  changed. `cd frontend && npm run build`, workflow YAML parsing, report XML
  parsing, `bash -n scripts/test_coverage.sh`, and `git diff --check` passed.
  Live AWS checks remain pending reauthentication and approved setup.

- Later on 2026-12-08, AWS CLI sign-in succeeded and read-only np checks ran.
  The `etf-dashboard-np-web` stack, API and cleanup Lambda functions, and np
  Cognito user pool do not exist. CloudFormation accepted the nine-parameter
  Lambda website template. The np DynamoDB table, secret, ECR repository, and
  EKS cluster exist; the secret has a nonempty `twelve_data_api_key` field,
  with its value kept out of output. ECR contains only earlier backend tags.
  Therefore real Lambda/Cognito/CloudFront end-to-end tests remain pending
  separately approved resource creation. No AWS resources or data were changed.
- Corrected the W2 runbook order: the second frontend release now requires an
  enabled CloudFront distribution because the release gate tests `/api/*`
  through CloudFront before uploading assets. Keep registration disabled until
  a separate approval and browser acceptance check.
- On 2026-12-08, clarified first-release bootstrap: added a one-time private
  S3 upload script so `np.v0.0.3` can supply the Lambda image and initial
  Cognito-configured frontend after the stack exists. The sign-in gate no
  longer advertises signup when self-registration is disabled. The Cognito
  domain explicitly uses hosted UI version 1. `bash scripts/test_coverage.sh`
  passed (49 backend, 7 EKS, 4 Lambda, 3 web; 71% combined Python coverage),
  `cd frontend && npm run build`, bootstrap script syntax, `git diff --check`,
  and AWS CloudFormation `ValidateTemplate` passed. AWS identity was confirmed
  for account `675474619679`; no resources were created in this check.
- The user authorized preparing, pushing, releasing `np.v0.0.3`, and np
  testing. The owner later chose temporary admin-created test users for the
  next np cycle; self-registration remains disabled. The PR must merge to
  `main` before a release can pass its ancestry gate. Live sign-in remains
  unverified.

## 2026-12-15 joint np preparation

- The owner merged UI PR #12 into `main` at `afa5423` and asked to verify the
  editorial frontend, Lambda API, and public website together in the next np
  cycle. PR #11 needed a merge with `main`; its two conflicts were resolved in
  `PROGRESS.md` and the sign-in gate. The gate retains the 01A.1 styles and
  loading animation, and says “Sign in” while public registration is disabled.
- In an isolated checkout of the merged result, `backend/.venv/bin/pytest -q
  backend/tests` passed (50 tests), `bash scripts/test_coverage.sh` passed
  (50 backend, 7 EKS, 4 Lambda, 5 web; 72% combined Python coverage), and
  `cd frontend && npm run build` passed. A fresh `linux/amd64` Lambda image
  built locally; its runtime emulator returned `/health` 200 and `/me` 401
  for missing and malformed tokens. Local FastAPI `/health` and Vite
  `/api/health` both returned 200. A browser rendered the sign-in gate at
  desktop and 500-pixel narrow window sizes without clipping. Real Cognito
  sign-in and CloudFront routing remain cloud acceptance checks.
- AWS CLI sign-in succeeded for account `675474619679`. Read-only checks found
  no `etf-dashboard-np-web` stack, no np API Lambda, and no np Cognito pool.
  CloudFormation accepted the nine-parameter Lambda website template. The
  existing np DynamoDB table is active with on-demand billing, and the np ECR
  repository is immutable. The existing secret was identified by name only;
  its value was not read. No AWS resources or data were changed.
- The owner authorized completing W2 implementation and validation, with
  explicit confirmation required before creating resources that incur new
  charges. The itemized plan is in `docs/W2-np-deployment-approval.md`.
  The optional WAF template also passed CloudFormation `ValidateTemplate`.
  At this review point, PR #11 and the first Lambda image release were pending.
  Both have since completed; the disabled-site stack bootstrap, private
  frontend upload, and controlled public browser acceptance remain.

## 2026-12-16 registration decision

- For the next np deployment, the owner chose `SignupEnabled=false` and no
  WAF. Admin-created accounts can sign in and exercise owner/visitor flows;
  public email self-registration stays unavailable. Cognito verification and
  the pool-scoped signup-alert trigger remain prepared for later activation.
  W2 acceptance now checks that registration is blocked. The later public
  signup decision, abuse controls, and live verification remain separate.
- Updated the W2 plan, deployment runbook, cost request, and a structural
  test that asserts registration defaults off and its trigger is opt-in. The
  signup-alert test checks owner-email suppression and visitor notification.
  `bash scripts/test_coverage.sh` passed (50 backend, 7 EKS, 4 Lambda, 6 web;
  72% combined Python coverage). No cloud resource or release was changed by
  this decision.

## PR #11 review follow-up

- A detailed review reported four findings. The OIDC subject claim is valid
  for this repository's immutable GitHub subject format: its owner and
  repository IDs match GitHub, and the existing ECR publisher role has used
  the same subject successfully on an `np.v*` release. The trust strings were
  retained; the new roles still need live assumption checks after creation.
- Added PyYAML to backend development dependencies so clean release runners
  can import the web template tests. Guarded visitor cleanup against the
  placeholder owner subject in both EventBridge scheduling and manual Lambda
  invocation. Lambda release rollback now attempts every changed function and
  reports all restoration failures while preserving the deployment error.
- `bash scripts/test_coverage.sh` passed: 51 backend, 7 EKS, 5 Lambda, and 7
  web tests; 72% combined Python coverage. CloudFormation `ValidateTemplate`
  accepted the updated website template. A fresh virtual environment installed
  `./backend[dev]` and passed all 7 web tests without an extra PyYAML install.
  Final PR publication is in progress.

## 2026-12-16 release trigger correction

- The owner's published `np.v0.0.3` release triggered Actions run 49784432989
  on commit `16daa998`; `verify` and `publish_np` succeeded. `deploy_lambda_np`
  and `publish_frontend_np` skipped because the np stack output variables were
  not configured. A successful workflow run here proves ECR publication, not
  Lambda or website availability.
- The owner requested a tag-push trigger for future np deployments. The workflow
  now listens for pushes of `np.v*` tags and uses `github.ref_name` for image and
  deployment inputs. The main-ancestry gate and tag-scoped AWS OIDC trust remain.
  Local validation: `backend/.venv/bin/python -m unittest discover -s
  /private/tmp/foliolo-tag-trigger-review/infrastructure/aws/np/web -p
  'test_*.py' -v` passed 11 web tests against the PR workflow and current main
  template, including malformed-tag and actual main-ancestry shell checks plus
  a frontend dependency graph check. Operator
  runbooks now use the new tag-push flow; historical EKS notes are identified.
  Live tag-push verification awaits merge and a fresh tag; the existing tag
  does not replay when the workflow changes.

## 2026-12-17 np website deployment attempt

- The owner authorized completing the np website setup and chose to keep the
  planned CloudFront architecture. AWS login succeeded for account
  `675474619679`. The `np.v0.0.3-lambda` image exists in ECR at digest
  `sha256:bb1ba8ef29e1d20c7cc821bfe0c9516066d7fb5dd9cb6f52883f5055099aaa2b`.
- CloudFormation `ValidateTemplate` accepted the published tag's
  `infrastructure/aws/np/web/site-lambda.yaml`. An attempted
  `aws cloudformation deploy` of `etf-dashboard-np-web` in `us-east-2`
  used `SiteEnabled=false`, `SignupEnabled=false`, and
  `CleanupEnabled=false`. `SiteDistribution` failed with CloudFront 403:
  "Your account must be verified before you can add new CloudFront resources."
  The stack rolled back and its `ROLLBACK_COMPLETE` record was deleted;
  `aws cloudformation wait stack-delete-complete` succeeded.
- Read-only CloudFront inventory returned no existing distribution. No np
  website URL, Cognito pool, or Lambda stack is live from this attempt.
  `npm ci` and `npm run build` passed in an isolated checkout of
  `np.v0.0.3`; no frontend assets were uploaded.
- Next action: the owner opens an AWS Account and billing support case for
  CloudFront account verification. After AWS clears the restriction, rerun
  the disabled-site stack deployment, set `RuntimeClientId`, verify direct
  API health/auth, upload the Cognito-configured frontend privately, set
  GitHub `NP_*` variables, enable CloudFront with signup disabled, and
  verify the public site and API. PR #13's tag-push trigger is still pending
  merge and requires a new tag for automated future deployments.

## Decisions and constraints carried forward

- The user approves each stage after receiving a delivery report; approval
  does not roll forward automatically.
- After this workflow change merges to `main`, pushes of new `np.v*` tags
  trigger np verification and eligible deployment. Creating or editing a
  GitHub Release is optional and does not trigger the workflow.
- Owner and visitor data should be isolated by account/portfolio IDs. The
  visitor target is a private Demo portfolio, up to two portfolios, 20 tickers
  per portfolio, and seven-day inactivity expiry.
- The frontend uses the owner-approved 01A.1 editorial design, with espresso,
  ivory, restrained gold and violet, and no pixel art in the live UI.
- Paid AWS resources, public exposure, production launch, and provider-plan
  upgrades require explicit decisions after a concrete review.

## Open items and blockers

- W1 was accepted by the owner on 2026-12-07.
- Existing owner-created portfolios with more than 48 holdings cannot be
  deleted in one DynamoDB transaction; the API now tells users to remove some
  holdings first.
- W2 website setup is blocked by AWS CloudFront account verification. The
  failed stack rolled back and was removed; Cognito, CloudFront, and visitor
  cleanup still need live np checks.
- GKE comparison remains open in the historical Stage 6 roadmap; W2 will
  evaluate whether it affects the hosting decision.
- Production and historical data have no approved implementation stage yet.
