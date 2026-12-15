# W2 np deployment cost and execution approval

Date: 2026-12-15. Region: `us-east-2`. Account: `675474619679`.
Status: ready for product-owner cost confirmation; no new np website resources
have been created.

## What the first deployment creates

The reviewed `site-lambda.yaml` stack creates a private, versioned S3 bucket;
a disabled CloudFront distribution and two CloudFront Functions; an HTTP API;
API and visitor-cleanup Lambda functions; a Cognito user pool, client, and
managed login domain; an SNS topic and email subscription; a signup-alert
Lambda; IAM roles; and 14-day CloudWatch log groups. It reuses the existing
np DynamoDB table, Twelve Data secret, and ECR repository. The first release
adds one immutable Lambda image to ECR. The EKS cluster remains running until
a separate cutover decision, so its existing charges continue meanwhile.

The optional `signup-waf.yaml` stack adds one regional WAF web ACL with one
per-IP rate rule to the Cognito pool. Apply it before enabling public
self-registration. This is the only proposed new fixed monthly base fee.

## Cost estimate for a small np trial

Example usage: 100 visitors per day, 20 static requests and 10 API requests
per visitor, 0.5 seconds at 512 MB per API invocation, 1 GB of S3 assets,
and one WAF rule. That is roughly 90,000 CloudFront requests, 30,000 API
calls, and 7,500 Lambda GB-seconds per month. This is an illustration, not a
bill cap; account-wide free-tier usage and traffic are unknown.

| Item | Expected incremental charge at example usage | Cost control |
| --- | --- | --- |
| Lambda API, cleanup, signup alert | Typically covered by the account-wide monthly free allowance if unused elsewhere; otherwise usage billed | No provisioned concurrency; API 10 requests/s, burst 20; cleanup schedule initially disabled |
| API Gateway HTTP API | Usage billed; about 30,000 calls in example | API throttle and 401 on private routes |
| CloudFront, S3, CloudFront Functions | Usage/storage billed; example is below published CloudFront monthly free quantities if available in this account | Distribution starts disabled; private bucket; short log retention |
| Cognito and SNS email | Usage billed; direct Cognito sign-in has a published 10,000-MAU monthly free tier, and SNS includes 1,000 email deliveries/month | Signups initially disabled; owner confirms alert subscription |
| ECR image and CloudWatch logs | Storage and ingestion billed; expected to be small at trial traffic | One immutable release image; 14-day log retention |
| Optional WAF for public signup | **About USD 6/month base** through January 2027: USD 5/web ACL + USD 1/rule, plus USD 0.60/million inspected requests | Attach before enabling signup; no premium managed rules |

This estimate excludes the **existing EKS cluster and worker**, existing
DynamoDB and secret charges, Twelve Data plan, taxes, and any unexpected
traffic or account-wide free-tier consumption. AWS Budgets can alert but does
not stop charges. Check the current bill before creation and after the trial.

Current AWS pricing sources: [Lambda](https://aws.amazon.com/lambda/pricing/),
[HTTP API](https://aws.amazon.com/api-gateway/pricing/),
[CloudFront](https://aws.amazon.com/cloudfront/pricing/),
[S3](https://aws.amazon.com/s3/pricing/),
[Cognito](https://aws.amazon.com/cognito/pricing/),
[SNS](https://aws.amazon.com/sns/pricing/), and
[WAF](https://aws.amazon.com/waf/pricing/). AWS lists a WAF pricing change
effective 2027-02-01, so recheck before keeping the trial running past January.

## Execution after cost confirmation and PR merge

1. Confirm the bill and the existing np EKS rollback path. Merge PR #11 to
   `main` after review. Publish `np.v0.0.3` from that merge commit; the first
   release tests and pushes the Lambda image while website jobs skip.
2. Create `etf-dashboard-np-web` with the immutable image digest and the
   existing secret ARN, with site, signup, and cleanup disabled. Set the
   runtime Cognito client ID from the stack output. Verify direct API
   `/health` 200 and unauthenticated `/me` 401.
3. Build and upload the Cognito-configured frontend privately using
   `bootstrap_frontend.sh` while CloudFront is disabled. Configure the
   release variables from stack outputs.
4. Enable CloudFront for the controlled np test. Verify the 01A.1 homepage,
   responsive layout, loading and error states, `/api/health` 200 and
   `/api/me` 401. Create temporary test users, verify sign-in and account
   isolation, then set the verified owner subject.
5. Attach the WAF rate rule, enable public email self-registration, and test
   email verification, signup alerts, visitor quotas, quote access, and
   portfolio CRUD. Test cleanup once with disposable expired accounts before
   enabling its daily schedule. Publish a later `np.v*` release to exercise
   automated Lambda and frontend publication together.
6. Record artifact digest, browser evidence without private holdings, live
   costs, and rollback. Keep EKS until Lambda operation and rollback are
   accepted; its retirement is a separate decision.

Rollback: disable CloudFront, keep signup disabled, and restore the previous
Lambda image digest if the API fails. Do not migrate or delete portfolio data.
