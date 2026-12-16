# np website and Lambda API

This directory prepares a private S3 website, CloudFront, Cognito, an HTTP API,
two Lambda functions, and signup alerts. The CloudFront distribution and
visitor-cleanup schedule start disabled. Creating paid AWS resources and
enabling public access require a separate, reviewed authorization.

`site.yaml` and the EKS/NLB files are superseded historical work. Deploy only
`site-lambda.yaml` after review. For the next np deployment, keep
`SignupEnabled=false` and do not deploy `signup-waf.yaml`. The registration
configuration remains prepared for a later approval.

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

Cognito emails a verification code to new self-registered users when signup is
enabled. The signup alert trigger is attached only when signup is enabled, and
its invoke permission is scoped to this user pool. After confirmation, it sends
an SNS alert when the email differs from the owner email.
The owner must confirm the SNS subscription. Browser sign-in uses authorization
code plus PKCE. The backend checks a signed Cognito **access token** and its
issuer, expiry, client ID, token use, and subject. `APP_ENV=local` bypasses
Cognito only for local development; the np template fixes `APP_ENV=np`.

## Deployment sequence

1. Review the template, current AWS bill and allowances, IAM, and costed W2
   plan. Obtain authorization before creating resources or pushing a deployment tag.
2. Merge the Lambda PR and workflow change into `main`, then push a new `np.v*`
   tag pointing to a commit on `main` (`git fetch origin main`,
   `git tag <next-tag> origin/main`, then
   `git push origin refs/tags/<next-tag>`). The tag push starts the workflow;
   creating a GitHub Release is optional. The first run tests and pushes
   `${tag}-lambda` into the existing np ECR repository; the Lambda and frontend
   jobs skip while their variables are unset.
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
5. Upload the first frontend build while the distribution is disabled. Set
   `NP_FRONTEND_BUCKET`, `NP_CLOUDFRONT_DISTRIBUTION_ID`,
   `NP_COGNITO_USER_POOL_ID`,
   `NP_COGNITO_APP_CLIENT_ID`, and `NP_COGNITO_LOGIN_DOMAIN` from stack outputs,
   then run `bash infrastructure/aws/np/web/bootstrap_frontend.sh`. The script
   refuses to upload if CloudFront is already enabled and prints a SHA-256
   digest of the uploaded frontend bundle. This is a
   one-time static-file bootstrap for the `np.v0.0.3` image; future releases
   publish frontend assets through GitHub Actions.
6. Set GitHub variables from stack outputs: `NP_LAMBDA_API_FUNCTION`,
   `NP_LAMBDA_CLEANUP_FUNCTION`, `NP_HTTP_API_ENDPOINT`, `NP_FRONTEND_BUCKET`,
   `NP_CLOUDFRONT_DISTRIBUTION_ID`, `NP_COGNITO_USER_POOL_ID`,
   `NP_COGNITO_APP_CLIENT_ID`, and `NP_COGNITO_LOGIN_DOMAIN`.
7. After authorization for public exposure, set `SiteEnabled=true`
   while keeping `SignupEnabled=false`. Wait for CloudFront deployment and
   verify `/api/health` and unauthenticated `/api/me` through its domain. The
   static home page and Cognito redirect. The initial release cannot rerun
   frontend publication because its jobs were skipped before the stack existed.
   A subsequent new `np.v*` tag push exercises automated Lambda and frontend
   deployment. Publishing or editing a GitHub Release does not trigger it.
8. To test sign-in while `SignupEnabled=false`, create a temporary user with
   Cognito `AdminCreateUser`, then complete the required password-change flow
   on the hosted sign-in page. Confirm that public signup is unavailable.
   Email self-registration and confirmation are deferred to a later decision.
   Verify browser sign-in, `/api/*`, owner and visitor isolation,
   portfolio CRUD, visitor limits, and missing/invalid token responses. Set
   `OwnerSub` to the confirmed owner's Cognito subject, then confirm their
   legacy portfolio. Until then that account is treated as a visitor.
9. Invoke cleanup once against disposable expired test accounts. Inspect logs
   and tombstones before enabling `CleanupEnabled`. Verify the daily schedule
   and costs. Retire EKS only after the Lambda cutover and rollback are
   accepted separately.

The later public-registration switch changes `SignupEnabled` to `true`, which
allows self-registration and attaches the pool-scoped post-confirmation alert
trigger. Review its abuse controls and incremental charges at that time.

If live checks fail, disable CloudFront and restore the prior Lambda image
digest. Do not delete account data during rollback.

## Local validation

Backend tests sign local JWT fixtures and send API Gateway v2 events through
Mangum for owner, visitor, and rejected-token cases. This tests our adapter
and token checks; it does not prove real Cognito token issuance. The release
workflow also starts the Lambda image's local runtime emulator and checks
`/health` plus unauthenticated `/me`. Once the np distribution is enabled, the
frontend publishing job also requires `/api/health` to return 200 and
unauthenticated `/api/me` to return 401 through CloudFront before uploading
assets. This verifies API routing, but real Cognito login and callbacks still
require a browser check after the reviewed np stack exists. The Twelve Data
secret is cached for each warm Lambda execution environment; after rotating
the secret, recycle the API function's execution environments to apply it
promptly.

## Sources

- [AWS Lambda image support](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html)
- [HTTP API Lambda integration](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-lambda.html)
- [CloudFront origin request policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-origin-request-policies.html)
- [Cognito email verification](https://docs.aws.amazon.com/cognito/latest/developerguide/signing-up-users-in-your-app.html)
