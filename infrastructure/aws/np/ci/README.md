# `np` ECR publishing role

The GitHub Actions workflow uses OIDC to assume
`arn:aws:iam::675474619679:role/etf-portfolio-dashboard-np-ecr-publisher`.
This role is for image publication only; it cannot deploy to EKS or read
Secrets Manager. The trust policy permits release tags beginning `np.v` from
this repository. It uses GitHub's immutable owner and repository IDs because
the repository was created after July 15, 2026.

The AWS identity provider and role have not yet been created. After reviewing
the JSON policies, create them once from the repository root with an AWS
identity that can administer IAM:

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com

aws iam create-role \
  --role-name etf-portfolio-dashboard-np-ecr-publisher \
  --assume-role-policy-document file://infrastructure/aws/np/ci/ecr-publisher-trust.json

aws iam put-role-policy \
  --role-name etf-portfolio-dashboard-np-ecr-publisher \
  --policy-name np-ecr-publish \
  --policy-document file://infrastructure/aws/np/ci/ecr-publisher-policy.json
```

The OIDC provider is account-wide; if one already exists, skip its creation
and check that it includes `sts.amazonaws.com` as an audience. The role policy
permits authentication to ECR and image writes only in the `np` repository.
No long-lived AWS access key is required in GitHub.
