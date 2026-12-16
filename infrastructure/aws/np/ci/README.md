# `np` release roles

The GitHub Actions workflow uses OIDC to assume
`arn:aws:iam::675474619679:role/etf-portfolio-dashboard-np-ecr-publisher`.
This role is for image publication only; it cannot deploy to EKS or read
Secrets Manager. The trust policy permits pushes of tags beginning `np.v` from
this repository. It uses GitHub's immutable owner and repository IDs because
the repository was created after July 15, 2026.

The AWS identity provider and publishing role already exist in the np account.
Their creation commands are retained here for a new account:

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

## Legacy EKS deployment role

The earlier EKS release workflow assumed
`etf-portfolio-dashboard-np-eks-deployer`. The current tag-push workflow deploys
Lambda and does not assume this role. The role remains for the EKS rollback
path. It can describe
only the np EKS cluster and the np backend ECR image. Its EKS access entry
places it in the `np-release-deployers` Kubernetes group. The RoleBinding in
`../eks/release-deployer-rbac.yaml` permits that group to get, patch, and
watch only `deployment/backend` in `etf-dashboard-np`. It cannot read the
Kubernetes Secret or change other workloads.

These resources have been created in the np account. To reproduce them in a
new account after the cluster and namespace exist:

```bash
aws iam create-role \
  --role-name etf-portfolio-dashboard-np-eks-deployer \
  --assume-role-policy-document file://infrastructure/aws/np/ci/eks-deployer-trust.json
aws iam put-role-policy \
  --role-name etf-portfolio-dashboard-np-eks-deployer \
  --policy-name np-release-deploy \
  --policy-document file://infrastructure/aws/np/ci/eks-deployer-policy.json
aws eks create-access-entry --region us-east-2 \
  --cluster-name etf-dashboard-np \
  --principal-arn arn:aws:iam::675474619679:role/etf-portfolio-dashboard-np-eks-deployer \
  --type STANDARD --kubernetes-groups np-release-deployers
kubectl apply -f infrastructure/aws/np/eks/release-deployer-rbac.yaml
```

The historical EKS deployment client accepts a versioned tag such as
`np.v0.0.2`, updates the existing backend Deployment by digest, waits up to
five minutes for the rollout, and restores the previous image on failure.
The current Lambda tag-push workflow does not run this client. Infrastructure
and Kubernetes configuration changes still require a reviewed, separate apply
step. No AWS access key is stored in GitHub.
