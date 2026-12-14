# Development progress

Updated: 2026-12-14 (Asia/Shanghai). This file records the current working
state. Historical stage detail remains in `documents/ROADMAP.md` and
`documents/CHANGELOG.md`.

## Current gate

The owner accepted the local 01A.1 editorial UI and revised loader on
2026-12-10. The UI and quote-freshness changes are isolated on
`codex/editorial-ui-and-quotes` for review before W2 deployment. The local
backend suite passed (44 tests), repository-wide pytest passed (51 tests),
the frontend production build passed, and `git diff --check` passed.
The port-8000 API error copy is development-only; the production bundle omits
it. W2 Lambda and np end-to-end acceptance remain pending.

| Stage | State | Evidence / next decision |
| --- | --- | --- |
| W0 workflow baseline | Accepted by user's instruction to proceed | See `docs/deliveries/W0-workflow-baseline.md` |
| W1 account and portfolio flow | Accepted by user after local review and deletion check | See `docs/deliveries/W1-account-portfolio-flow.md` |
| W2 Lambda-backed np website | Approved direction; Lambda plan and implementation pending | Existing EKS-based deployment review is superseded; no new resources deployed |
| W3 daily history | Proposed | Provider cost and data semantics need review |
| W4 production | Proposed | Architecture and cost need approval |

## Repository audit

- Current review branch: `codex/editorial-ui-and-quotes`, based on
  `origin/main`. The separate `feat/np-lambda-hosting` worktree retains its
  uncommitted infrastructure changes and is excluded from this review.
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

## W2 predeployment review

The user selected Lambda instead of the proposed EKS/NLB website design. The
EKS-based review in `docs/W2-np-deployment-review.md` is retained locally as
historical analysis and is not an authorization to deploy those templates.
Revise W2 for Lambda after the portfolio CRUD changes are pushed.

- Read-only AWS inventory: `etf-dashboard-np` EKS cluster is active; the np
  website stack, Cognito pool, and internal API NLB are absent. Its single
  active worker is `t3.small`; the np table, API-key secret, and GitHub OIDC
  provider exist. Free node capacity has not yet been measured.
- AWS CloudFormation `ValidateTemplate` passed for `site.yaml` and
  `signup-waf.yaml`. The referenced API cache policy disables caching, and
  the origin request policy forwards all viewer headers, cookies, and query
  strings. EKS deployment-tool tests: 7 passed.
- A costed sequence, security checks, stop conditions, and rollback approach
  are in `docs/W2-np-deployment-review.md`. The internal NLB adds roughly
  US$16.43/month before usage; WAF would add roughly US$6/month before
  requests. Current regional/account pricing and billing still require review.
- W2 preparation validation: `cd backend && .venv/bin/pytest -q` — 43 passed;
  `python3 -m unittest discover -s infrastructure/aws/np/eks -p 'test_*.py'`
  — 7 passed; `cd frontend && npm run build` — passed; `git diff --check` —
  passed. A live `kubectl` capacity check could not run because this shell's
  kubeconfig needs the `aws` CLI credential plugin, which is not installed on
  the path. The AWS nodegroup API confirms one active `t3.small` worker but
  does not measure free pod capacity.
- Remaining: obtain explicit authorization for paid resources and public
  exposure, inspect EKS capacity and IAM, narrow the visitor cleanup Cognito
  policy to the actual pool, create resources, run a controlled `np.v*`
  release, and verify browser/owner/visitor/cleanup acceptance.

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
