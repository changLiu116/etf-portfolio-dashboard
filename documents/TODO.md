# TODO

## Stage 7 frontend

- [x] Build Foliolo home and holdings views from the supplied design references.
- [x] Connect holdings reads, refresh, add, and delete to the existing API.
- [x] Keep quantity optional; show value and allocation only when inputs are complete.
- [ ] Review the frontend with the project owner before merging or deploying.
- [x] Prepare per-account portfolio metadata and visitor-owned portfolio controls.
- [ ] Add instrument names and returns when backend APIs support them.

## np website setup (Lambda direction selected; implementation in progress)

- [x] After the portfolio CRUD PR merges, sync `main` into the Lambda branch
      and isolate the intended Lambda/Cognito changes for the next PR.
- [x] Verify Cognito with the Lambda adapter locally: a valid signed access
      token reaches `/me` as the correct owner or visitor, while missing,
      expired, wrong-client, and malformed tokens are rejected. Confirm local
      `APP_ENV=local` remains an explicit development-only bypass.
- [ ] Design and test the Lambda API adapter, HTTP API route, and scoped IAM.
- [ ] Replace the prepared EKS/NLB website templates and release deployment
      steps with Lambda equivalents; do not deploy the old templates.
- [ ] Design scheduled Lambda visitor cleanup and failure handling.
- [ ] Create a disabled CloudFront/S3/Cognito/SNS stack after cost and security
      review; confirm the owner's SNS email subscription.
- [ ] Configure Cognito and deployment variables, push a new `np.v*` tag
      from `main`, and verify auth and website artifacts before enabling the site.
- [ ] Retire the existing EKS resources only after Lambda cutover is verified.
- [ ] Verify owner and visitor isolation, private Demo creation, 2-portfolio and
      20-ticker caps, seven-day expiry, and cleanup end to end.
- [ ] Before closing the next development cycle, rerun the backend and frontend
      suites, Lambda container smoke checks, portfolio CRUD regressions, and
      deployment-tool checks; review the complete diff and record exact results
      and any unverified live Cognito/AWS behavior in the W2 delivery report.

## Next: Stage 6 `np` deployment

- [x] Design `np` EKS infrastructure, networking, workload IAM, and deployment manifests.
- [x] Define a separate np DynamoDB table with the existing PK/SK schema.
- [x] Prepare `np` deployment configuration that injects `TWELVE_DATA_API_KEY`
      from Secrets Manager without storing its value in Git or the image.
- [x] Render a release-specific, digest-pinned manifest from an immutable
      `np.v*` ECR tag without editing the base template.
- [x] Review ongoing EKS/EC2 costs and approve creation of paid `np` resources.
- [x] Deploy the published image by digest and verify `/health` and holdings.
- [ ] Compare the verified np EKS deployment with GKE before choosing a longer-term platform.

## Backend CI follow-up

- [x] Create the AWS GitHub OIDC provider and the `np.v*` ECR publishing role.
- [x] Merge the release workflow to `main`.
- [x] Publish `np.v0.0.1` from `main` and verify its first OIDC-backed ECR push.
- [x] Add EKS rollout automation after the `np` deployment is configured.
- [x] Verify the automated rollout with the next published `np.v*` release.

## Completed: Stage 5 ECR

- [x] Create the `np` ECR repository with immutable commit tags.
- [x] Push the verified amd64 image and record its digest.

## Completed: Stage 4 backend container

- [x] Add a Python 3.12 backend image and exclude secrets from its build context.
- [x] Build and run the image locally; verify `/health` and a holdings request.
- [x] Document the writable AWS login cache mount needed for token refresh.

## Phase 2: historical market data

- [ ] Define the daily history API response and date-range behavior.
- [ ] Add Twelve Data daily time-series retrieval and failure handling.
- [ ] Build one-week, one-month, six-month, one-year, and all-time views from
      the same daily series.
- [ ] Measure credit use before choosing a historical cache format.

## Later portfolio work

- [ ] Calculate values only where quantity and usable quotes exist.
- [ ] Add CAD/USD conversion only after selecting a reliable FX source.
- [ ] Decide how to handle Canadian market prices and chart coverage.

## Known follow-ups

- [x] Prepare portfolio metadata and account directory items for portfolio CRUD.
- [ ] Design immutable transaction records before adding transaction history.
- [ ] Replace process-local provider credit limits before multiple workers use
      one Twelve Data key.
- [ ] Add exchange holidays and early closes to quote refresh decisions.
- [x] Prepare Cognito authentication and portfolio ownership checks.
- [x] Prepare distributed market-data credit limits for np.
- [ ] Review cost and deploy the prepared Cognito WAF rate rule before opening
      public registration; tune it with observed np traffic.
- [ ] Review market-data display and redistribution rights before serving users.
