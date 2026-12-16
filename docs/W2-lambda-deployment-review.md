# W2 Lambda deployment review

Date: 2026-12-08. Status: local implementation under review. No Lambda API,
HTTP API, Cognito pool, S3 site, or CloudFront distribution has been created.
The existing np EKS backend remains running. This report is preparation, not
authorization to create resources, push a deployment tag, or expose the site.

## Proposed change

Use one `linux/amd64` Lambda image for the FastAPI API and the scheduled
visitor cleanup function. API Gateway HTTP API invokes FastAPI through
Mangum. CloudFront serves React files from a private S3 bucket and sends
`/api/*` to API Gateway, forwarding Cognito access tokens. Cognito handles
email sign-up and verification; a post-confirmation trigger notifies the owner
through SNS when another email confirms an account. The frontend and backend
remain on the same CloudFront origin from the browser's perspective.

The API endpoint is publicly addressable, including directly through API
Gateway. Private routes require a valid Cognito token. The public `/health`
route is used for readiness. The CloudFront distribution and cleanup schedule
start disabled, as does public self-registration. The earlier local
NLB/VPC-origin proposal is superseded and must not be deployed.

## Existing resources and incremental cost

The previous read-only inventory found the np EKS cluster, DynamoDB table,
Secrets Manager API-key secret, ECR repository, and GitHub OIDC provider in
`us-east-2`. It found no np website stack, user pool, or internal API NLB.
The ECR repository has no Lambda repository policy; the prepared execution
and deploy roles grant image-read actions on that repository. The stack
creator must also have image-read permission when creating the functions.
Recheck this inventory and the current bill immediately before applying the
stack. The existing EKS cluster and worker continue to incur cost until a
separately approved retirement.

| New service | Cost driver | Control |
| --- | --- | --- |
| Lambda API, cleanup, signup alert | Requests and GB-seconds; no provisioned concurrency planned | HTTP API throttling; 14-day log retention; cleanup initially disabled |
| API Gateway HTTP API | Calls and data transfer | 10 requests/s steady, 20 burst initially |
| CloudFront and S3 | Requests, transfer, storage and object versions | Distribution disabled until acceptance; private bucket |
| Cognito and SNS | Active users and signup alert messages | Email verification; owner subscription confirmation; review WAF before open registration |
| Existing Secrets Manager secret | Existing per-secret and retrieval charges | Reuse the np secret; cache key per warm Lambda process |

AWS currently documents a Lambda free allowance of 1 million requests and
400,000 GB-seconds/month, and an HTTP API free allowance of 1 million calls
per month for eligible new accounts. Eligibility and actual pricing depend on
the account and region. These allowances must not be treated as a bill cap.
Sources: [Lambda pricing](https://aws.amazon.com/lambda/pricing/),
[API Gateway pricing](https://aws.amazon.com/api-gateway/pricing/),
[CloudFront pricing](https://aws.amazon.com/cloudfront/pricing/),
[Cognito pricing](https://aws.amazon.com/cognito/pricing/), and
[SNS pricing](https://aws.amazon.com/sns/pricing/).

## Validation completed locally

- The Lambda image built for `linux/amd64` and its runtime emulator returned
  `/health` 200 and unauthenticated `/me` 401 under np-like settings.
- The release build disables BuildKit provenance so the pushed Lambda image is
  a single-architecture manifest rather than an OCI index with an attestation.
- API Gateway v2 events passed through Mangum in tests. Locally signed JWT
  fixtures covered owner, visitor, missing, expired, wrong-client, wrong-issuer,
  wrong-token-use, invalid-signature, and malformed-token cases. These do not
  validate real Cognito issuance or the browser callback.
- `site-lambda.yaml` passed read-only CloudFormation `ValidateTemplate` with
  nine parameters. This does not prove the stack can be created, its IAM
  policies work, or CloudFront routes are correct.
- Backend tests: 49 passed; Lambda deployment-tool tests: 4 passed; EKS tool
  regressions: 7 passed; web release-gate tests: 3 passed; frontend production
  build passed. Combined Python statement/branch coverage on this worktree is
  71%; see `docs/testing.md`. Refresh all results
  at the end of the cycle after any further changes.

## Live read-only verification on 2026-12-08

AWS CLI sign-in succeeded for account `675474619679` in `us-east-2`. The
`etf-dashboard-np-web` CloudFormation stack, API Lambda, cleanup Lambda, and
`etf-portfolio-dashboard-np` Cognito pool do not exist. `ValidateTemplate`
accepted the prepared template. The existing np DynamoDB table is active with
on-demand billing; the API-key secret exists and contains a nonempty
`twelve_data_api_key` field (the value was not printed); the ECR repository is
immutable and has only earlier backend image tags; and the EKS cluster is
active. No resources or data were changed. Live Lambda, Cognito, HTTP API,
CloudFront, email, and cleanup tests remain impossible until their reviewed
resources are created.

## PR review follow-up

The Cognito signup-alert permission now uses the exact `UserPool.Arn`. Initial
stack creation leaves the post-confirmation trigger unattached while public
registration is disabled; enabling `SignupEnabled` later attaches it after the
pool-scoped invoke permission exists. This removes the wildcard pool scope
without introducing a CloudFormation dependency cycle. A local structural
regression test and AWS `ValidateTemplate` passed, but stack creation remains
unverified.

The release-role OIDC subject remains `repo:changLiu116@52021120/etf-portfolio-dashboard@1392093145:ref:refs/tags/np.v*`.
GitHub's immutable-subject format for new repositories includes these numeric
IDs. The existing np ECR publishing role uses this exact condition and has
already authenticated release publishing; changing to the older name-only
format would reject this repository's tokens. The new Lambda and frontend
roles still require a live release assumption check after stack creation.

The one-time frontend bootstrap verifies that CloudFront is disabled before
upload and prints a SHA-256 digest over the built files and paths.

## Deployment and rollback gates

1. Finish local review and tests; prepare the PR. Confirm IAM resource scope,
   no secret values in Git or image, and tag-push-only workflow behavior.
2. Obtain the product owner's approval for paid resources, tag publication,
   and eventual public exposure. Check billing and cost alerts.
3. Push a new `np.v*` tag from `main` to create the immutable Lambda image in
   existing ECR. Deploy `site-lambda.yaml` with the image digest, existing
   secret ARN, and disabled site/signups/cleanup. Wire stack outputs to GitHub vars.
4. Upload the first Cognito-configured React build to the private S3 bucket
   using `bootstrap_frontend.sh` while CloudFront is disabled. This one-time
   bootstrap lets the first `np.v0.0.3` tag supply the Lambda image and
   the initial site without requiring a second tag.
5. Enable CloudFront and verify the site, `/api/health` 200, and unauthenticated
   `/api/me` 401. With sign-up disabled, an admin-created temporary Cognito
   user can test hosted sign-in and the required password change. A later
   new `np.v*` tag push exercises automated Lambda and frontend deployment.
6. With separate registration approval, enable sign-up; verify real email
   confirmation, Cognito login, owner/visitor isolation, portfolio CRUD,
   provider access, quotas, responsive UI, and alert delivery. Configure the
   confirmed owner subject. Test cleanup with disposable accounts before
   enabling its schedule. Record screenshots without tokens or holdings.
7. Retire EKS only after Lambda operation and rollback have passed acceptance.

If the live API fails after exposure, disable CloudFront and restore the
previous Lambda image digest. Do not migrate or delete portfolio data during
rollback. The complete live gate and actual costs belong in the W2 delivery
report; until then W2 remains pending acceptance.

## 2026-12-15 readiness addendum

UI PR #12 is merged into `main`. The Lambda PR #11 is being updated with that
commit so the next np release contains both changes. The merged checkout
passed 50 backend tests, 7 EKS-tool tests, 4 Lambda-tool tests, 5 web-tool
tests, the frontend production build, and the local Lambda container smoke
test. Python statement/branch coverage was 72%. The Vite `/api/health` proxy
returned 200 against local FastAPI; desktop and narrow sign-in-gate renders
were inspected. These local checks do not establish Cognito or CloudFront
behavior.

The owner signed into AWS for a read-only inventory. The np website stack,
API Lambda, and Cognito pool are absent. The existing np DynamoDB table and
immutable ECR repository are present, and CloudFormation accepted the
template. No new AWS resources or data were changed. The owner asked to
complete W2 but requires a concrete charge review and confirmation before
creating paid resources. Stack creation, release publication, public access,
real email sign-up, browser login, and EKS retirement therefore remain
unverified or pending their respective gates.

## 2026-12-16 registration decision

The owner chose to deploy the next np website with public self-registration
disabled and without the optional WAF stack. Admin-created users can sign in.
The `SignupEnabled` parameter defaults to `false`, and the Cognito user pool
permits only admin-created users while it remains false. The email
verification and post-confirmation alert configuration stays prepared for a
later registration decision. The next live acceptance will confirm that the
public registration path is closed; email self-registration and alert delivery
are deferred. The separate WAF charge is excluded from this deployment.
The local registration-default and signup-alert tests passed in the updated
coverage run (50 backend, 7 EKS, 4 Lambda, 6 web; 72% Python coverage).

## PR #11 detailed review follow-up

The reported OIDC subject mismatch is not present: this repository was created
after GitHub's immutable-subject rollout, its numeric owner/repository IDs
match the trust policy, and an earlier `np.v*` run assumed the existing ECR
publisher role with the same condition. The two new release roles still need
live assumption checks when created.

Three other findings were fixed. PyYAML is now a declared development
dependency for clean CI runners. The cleanup schedule requires both its
explicit enable switch and a configured owner subject, while the handler
rejects the placeholder before AWS access. Failed Lambda deployments attempt
rollback for every changed function and report incomplete restoration with
the original error retained as the cause. Local validation passed 51 backend,
7 EKS-tool, 5 Lambda-tool, and 7 web-tool tests (72% Python coverage), and
CloudFormation accepted the revised website template. Live role assumption,
cleanup, and rollback remain np acceptance checks. A clean virtual environment
installed `./backend[dev]` and passed the web-tool tests, confirming PyYAML
is declared for the release runner.
