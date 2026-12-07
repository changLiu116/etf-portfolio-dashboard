# np website and Lambda API

This directory prepares a private S3 website, CloudFront, Cognito, an HTTP API,
two Lambda functions, and signup alerts. The CloudFront distribution and
visitor-cleanup schedule start disabled. Creating paid AWS resources and
enabling public access require a separate, reviewed authorization.

`site.yaml` and the EKS/NLB files are superseded historical work. Deploy only
`site-lambda.yaml` after review. `signup-waf.yaml` is optional and separately
billed.

## Request path

```text
Browser -> CloudFront -> private S3 (React files)
                    -> /api/* -> HTTP API -> Lambda (FastAPI + Mangum)
                                                 -> DynamoDB / Twelve Data
```

CloudFront strips `/api`, forwards the viewer's bearer token, replaces the
viewer `Host` header with the API Gateway origin host, and does not cache API
responses. The HTTP API endpoint is directly reachable too; FastAPI checks
Cognito access tokens for private routes in both paths. `/health` is public.
No VPC origin, NLB, or Lambda function URL is needed.

The API Lambda reads `twelve_data_api_key` from the existing np Secrets
Manager secret and supplies it as `TWELVE_DATA_API_KEY`. A warm Lambda process
reuses that value; secret rotation takes effect when execution environments
are recycled. Its role reads the np table, secret, and image layers in the np
ECR repository. The cleanup Lambda has a separate role for np table, Cognito
user cleanup, and the same image repository. The stack creator also needs
`ecr:BatchGetImage` and `ecr:GetDownloadUrlForLayer` on that existing
repository. The read-only inventory found no ECR repository policy; same-account
image access is therefore granted through these scoped identity policies.

Cognito emails a verification code to new users. After confirmation, a Lambda
trigger sends an SNS signup alert when the email differs from the owner email.
The owner must confirm the SNS subscription. Browser sign-in uses authorization
code plus PKCE. The backend checks a signed Cognito **access token** and its
issuer, expiry, client ID, token use, and subject. `APP_ENV=local` bypasses
Cognito only for local development; the np template fixes `APP_ENV=np`.

## Deployment sequence

1. Review the template, current AWS bill and allowances, IAM, and costed W2
   plan. Obtain authorization before creating resources or publishing a release.
2. Merge the Lambda PR and publish a new `np.v*` GitHub Release from `main`.
   The first release tests and pushes `${tag}-lambda` into the existing np ECR
   repository; the Lambda and frontend jobs skip while their variables are
   unset.
3. Resolve the ECR tag to its immutable digest. Create the
   `etf-dashboard-np-web` stack from `site-lambda.yaml` in `us-east-2` with
   that digest URI, the existing np secret ARN, a unique Cognito domain prefix,
and the approved notification email. Use `CAPABILITY_NAMED_IAM`,
   `SiteEnabled=false`, `SignupEnabled=false`, and `CleanupEnabled=false`.
   Never pass the API key value.
4. Confirm the SNS subscription. Update the stack with
   `RuntimeClientId=<CognitoAppClientId output>`; leave
   `OwnerSub=pending-owner` until the confirmed owner subject is known. Check
   direct HTTP API `/health` (200) and `/me` without a token (401).
5. Set GitHub variables from stack outputs: `NP_LAMBDA_API_FUNCTION`,
   `NP_LAMBDA_CLEANUP_FUNCTION`, `NP_HTTP_API_ENDPOINT`, `NP_FRONTEND_BUCKET`,
   `NP_CLOUDFRONT_DISTRIBUTION_ID`, `NP_COGNITO_USER_POOL_ID`,
   `NP_COGNITO_APP_CLIENT_ID`, and `NP_COGNITO_LOGIN_DOMAIN`.
6. Publish a second reviewed `np.v*` release. Inspect the tests, digest,
   Lambda rollout, and frontend upload. A push or bare tag does not trigger
   this workflow; the release name and tag must both start with `np.v`.
7. After authorization for public exposure and registration, set
   `SiteEnabled=true` and `SignupEnabled=true`. Verify
   email confirmation, browser sign-in, `/api/*`, owner and visitor isolation,
   portfolio CRUD, visitor limits, and missing/invalid token responses. Set
   `OwnerSub` to the confirmed owner's Cognito subject, then confirm their
   legacy portfolio. Until then that account is treated as a visitor.
8. Invoke cleanup once against disposable expired test accounts. Inspect logs
   and tombstones before enabling `CleanupEnabled`. Verify the daily schedule
   and costs. Retire EKS only after the Lambda cutover and rollback are
   accepted separately.

If live checks fail, disable CloudFront and restore the prior Lambda image
digest. Do not delete account data during rollback.

## Local validation

Backend tests sign local JWT fixtures and send API Gateway v2 events through
Mangum for owner, visitor, and rejected-token cases. This tests our adapter
and token checks; it does not prove real Cognito token issuance. The release
workflow also starts the Lambda image's local runtime emulator and checks
`/health` plus unauthenticated `/me`. Live Cognito and CloudFront checks wait
until the reviewed np stack exists.

## Sources

- [AWS Lambda image support](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html)
- [HTTP API Lambda integration](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-lambda.html)
- [CloudFront origin request policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-origin-request-policies.html)
- [Cognito email verification](https://docs.aws.amazon.com/cognito/latest/developerguide/signing-up-users-in-your-app.html)
