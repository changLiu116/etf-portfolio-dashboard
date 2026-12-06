# TODO

## Stage 7 frontend

- [x] Build Foliolo home and holdings views from the supplied design references.
- [x] Connect holdings reads, refresh, add, and delete to the existing API.
- [x] Keep quantity optional; show value and allocation only when inputs are complete.
- [ ] Review the frontend with the project owner before merging or deploying.
- [ ] Add portfolio metadata, instrument names, and returns when backend APIs support them.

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

- [ ] Introduce a portfolio metadata item when portfolio creation/settings are
      implemented.
- [ ] Design immutable transaction records before adding transaction history.
- [ ] Replace process-local provider credit limits before multiple workers use
      one Twelve Data key.
- [ ] Add exchange holidays and early closes to quote refresh decisions.
- [ ] Add authentication and portfolio ownership checks before multi-user use.
- [ ] Review market-data display and redistribution rights before serving users.
