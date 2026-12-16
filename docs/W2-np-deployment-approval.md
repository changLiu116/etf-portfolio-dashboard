# W2 np deployment cost and execution approval

Updated: 2026-12-16. Region: `us-east-2`. Account: `675474619679`.
Status: the `np.v0.0.3` image was published to ECR; no np website stack
resources have been created.

## What the first deployment creates

The reviewed `site-lambda.yaml` stack creates a private, versioned S3 bucket;
a disabled CloudFront distribution and two CloudFront Functions; an HTTP API;
API and visitor-cleanup Lambda functions; a Cognito user pool, client, and
managed login domain; an SNS topic and email subscription; a signup-alert
Lambda; IAM roles; and 14-day CloudWatch log groups. It reuses the existing
np DynamoDB table, Twelve Data secret, and ECR repository. The first
`np.v0.0.3` run added one immutable Lambda image to ECR. The EKS cluster remains running until
a separate cutover decision, so its existing charges continue meanwhile.

The next np deployment keeps `SignupEnabled=false`. Cognito sign-in works for
admin-created accounts; public email self-registration is unavailable. The
registration, verification, and alert configuration is prepared but stays
inactive. The optional `signup-waf.yaml` stack is **excluded** from this
deployment. The owner will decide separately whether to activate public
registration and whether to add WAF protection then.

## Cost estimate for a small np trial

Example usage: 100 visitors per day, 20 static requests and 10 API requests
per visitor, 0.5 seconds at 512 MB per API invocation, and 1 GB of S3 assets.
That is roughly 90,000 CloudFront requests, 30,000 API
calls, and 7,500 Lambda GB-seconds per month. This is an illustration, not a
bill cap; account-wide free-tier usage and traffic are unknown.

| Item | Expected incremental charge at example usage | Cost control |
| --- | --- | --- |
| Lambda API, cleanup, signup alert | Typically covered by the account-wide monthly free allowance if unused elsewhere; otherwise usage billed | No provisioned concurrency; API 10 requests/s, burst 20; cleanup schedule initially disabled |
| API Gateway HTTP API | Usage billed; about 30,000 calls in example | API throttle and 401 on private routes |
| CloudFront, S3, CloudFront Functions | Usage/storage billed; example is below published CloudFront monthly free quantities if available in this account | Distribution starts disabled; private bucket; short log retention |
| Cognito and SNS email | Usage billed; direct Cognito sign-in has a published 10,000-MAU monthly free tier, and SNS includes 1,000 email deliveries/month | Signups initially disabled; owner confirms alert subscription |
| ECR image and CloudWatch logs | Storage and ingestion billed; expected to be small at trial traffic | One immutable release image; 14-day log retention |

No WAF base fee is included. WAF, if later selected, has a separate charge;
see its current pricing at the registration decision.

This estimate excludes the **existing EKS cluster and worker**, existing
DynamoDB and secret charges, Twelve Data plan, taxes, and any unexpected
traffic or account-wide free-tier consumption. AWS Budgets can alert but does
not stop charges. Check the current bill before creation and after the trial.

Current AWS pricing sources: [Lambda](https://aws.amazon.com/lambda/pricing/),
[HTTP API](https://aws.amazon.com/api-gateway/pricing/),
[CloudFront](https://aws.amazon.com/cloudfront/pricing/),
[S3](https://aws.amazon.com/s3/pricing/),
[Cognito](https://aws.amazon.com/cognito/pricing/),
[SNS](https://aws.amazon.com/sns/pricing/). The optional
[WAF pricing](https://aws.amazon.com/waf/pricing/) is excluded from this
approval request.

## Execution after the first image publication

1. Confirm the bill and the existing np EKS rollback path. PR #11 is merged;
   the `np.v0.0.3` release already tested and pushed the Lambda image to ECR.
   Its website jobs skipped because the stack variables were not configured.
2. Create `etf-dashboard-np-web` with the immutable image digest and the
   existing secret ARN, with site, signup, and cleanup disabled. Set the
   runtime Cognito client ID from the stack output. Verify direct API
   `/health` 200 and unauthenticated `/me` 401.
3. Build and upload the Cognito-configured frontend privately using
   `bootstrap_frontend.sh` while CloudFront is disabled. Configure the
   deployment variables from stack outputs.
4. Enable CloudFront for the controlled np test with `SignupEnabled=false`.
   Verify the 01A.1 homepage,
   responsive layout, loading and error states, `/api/health` 200 and
   `/api/me` 401. Create temporary test users, verify sign-in and account
   isolation, confirm public signup is unavailable, then set the verified
   owner subject.
5. Test visitor quotas, quote access, and portfolio CRUD. Test cleanup once
   with disposable expired accounts before enabling its daily schedule.
   After the tag-push workflow change is merged, push a **new** `np.v*` tag
   from `main` to exercise automated Lambda and frontend publication together.
   Editing or publishing a GitHub Release does not trigger that workflow.
6. Record artifact digest, browser evidence without private holdings, live
   costs, and rollback. Keep EKS until Lambda operation and rollback are
   accepted; its retirement is a separate decision.

Rollback: disable CloudFront, keep signup disabled, and restore the previous
Lambda image digest if the API fails. Do not migrate or delete portfolio data.

## Later public registration decision

The Cognito switch and alert trigger are prepared. Opening public signup
requires a separate decision on `SignupEnabled=true`, an abuse-control plan,
and live tests of verification email and alert delivery. The optional WAF
stack remains available but is not part of the current np deployment.
