# W2 Lambda deployment review

Date: 2026-12-07. Status: local implementation under review. No Lambda API,
HTTP API, Cognito pool, S3 site, or CloudFront distribution has been created.
The existing np EKS backend remains running. This report is preparation, not
authorization to create resources, publish a release, or expose the site.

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
  eight parameters. This does not prove the stack can be created, its IAM
  policies work, or CloudFront routes are correct.
- Backend tests: 48 passed; Lambda deployment-tool tests: 4 passed; EKS tool
  regressions: 7 passed; frontend production build passed. Refresh all results
  at the end of the cycle after any further changes.

## Deployment and rollback gates

1. Finish local review and tests; prepare the PR. Confirm IAM resource scope,
   no secret values in Git or image, and release-only workflow behavior.
2. Obtain the product owner's approval for paid resources, release publication,
   and eventual public exposure. Check billing and cost alerts.
3. Publish a first `np.v*` release to create the immutable Lambda image in
   existing ECR. Deploy `site-lambda.yaml` with the image digest, existing
   secret ARN, and disabled site/signups/cleanup. Wire stack outputs to GitHub vars.
4. Publish a second `np.v*` release to exercise automated Lambda and frontend
   deployment. Confirm direct `/health` 200 and unauthenticated `/me` 401;
   inspect Lambda logs and ECR digest. The workflow restores prior image URIs
   if the API smoke check fails. A failed CloudFormation creation must be
   diagnosed before any site exposure.
5. With separate public-exposure approval, enable CloudFront, verify real
   email sign-up, Cognito login, owner/visitor isolation, portfolio CRUD,
   provider access, quotas, responsive UI, and alert delivery. Configure the
   confirmed owner subject. Test cleanup with disposable accounts before
   enabling its schedule. Record screenshots without tokens or holdings.
6. Retire EKS only after Lambda operation and rollback have passed acceptance.

If the live API fails after exposure, disable CloudFront and restore the
previous Lambda image digest. Do not migrate or delete portfolio data during
rollback. The complete live gate and actual costs belong in the W2 delivery
report; until then W2 remains pending acceptance.
