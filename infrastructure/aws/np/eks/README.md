# Stage 6: np backend on EKS

This is the historical np runtime and rollback path. The current `np.v*`
tag-push workflow publishes a Lambda image; it does not update EKS.

These files prepare a single-replica, private-access backend deployment in
`us-east-2`. The Kubernetes Service is `ClusterIP`; use `kubectl port-forward`
for initial verification. There is no public load balancer or frontend yet.
`backend.yaml.tpl` is the reusable manifest template. `render_backend.py`
resolves an approved `np.v*` ECR tag to its immutable digest and writes a
reviewable Kubernetes manifest. The template does not change for each release.

## Cost and review boundary

Do not run the commands below until the ongoing EKS, EC2, public IPv4,
DynamoDB, and Secrets Manager charges are acceptable. EKS standard support alone is
$0.10/hour (about $73 for 730 hours); the worker node and other AWS usage are
additional. `cluster.yaml` creates one `t3.small` managed EC2 worker in a
public subnet and disables NAT gateways to avoid a separate NAT hourly charge.
It is a learning/non-production configuration with one node and no high
availability. The one-replica backend uses a rolling update that keeps the
current pod until its replacement is Ready, subject to available node capacity.
`eksctl delete cluster -f ... --wait` stops cluster/node charges,
but check for leftover resources and the Secrets Manager secret separately.

## Prerequisites

- AWS CLI login to account `675474619679` in `us-east-2`, with IAM, EKS,
  EC2, CloudFormation, and Secrets Manager permissions.
- `eksctl`, `kubectl`, and `helm` installed locally.
- A published `np.v*` ECR image exists. The first release is `np.v0.0.1`.
- `table.yaml` defines a separate `etf-portfolio-dashboard-np` DynamoDB
  table with the same PK/SK schema as development. The np workload never
  reads or writes the development table.
- Create the Secrets Manager secret named
  `etf-portfolio-dashboard-api-keys-np` in `us-east-2` using the AWS
  Console. Store the Twelve Data API key as a **key/value** pair whose key is
  exactly `twelve_data_api_key`.
  Do not paste it into a terminal command, manifest, Git commit, or image.

To create it in AWS Console: open **Secrets Manager** in `us-east-2`, choose
**Store a new secret**, then **Other type of secret**. Choose **Key/value**
and enter `twelve_data_api_key` as the key and the API key as its value. Use the default
`aws/secretsmanager` encryption key, name the secret `etf-portfolio-dashboard-api-keys-np`,
and choose **Store**. Do not enable automatic rotation unless you later build
a rotation process that also changes the key at Twelve Data. The production
secret `etf-portfolio-dashboard-api-keys-prod` will be created separately when production
is prepared.

## One-time cluster and workload setup

Run these from the repository root after approving the cost. `eksctl` creates
its own VPC, subnets, cluster role, and node role. The single public subnet
worker has outbound Internet access for ECR, Secrets Manager, DynamoDB, and
Twelve Data; no application inbound port is opened. The EKS API endpoint uses
IAM authentication, but the endpoint itself is Internet reachable. Restrict
its public access CIDRs before using the cluster beyond this first np test.
The live control-plane endpoint currently allows `0.0.0.0/0` so the GitHub
hosted release runner can reach it; IAM still authenticates Kubernetes API
requests. This is the EKS management endpoint, not a public URL for the
backend Service. A private runner in the VPC would allow a private-only EKS
management endpoint later.

```bash
aws cloudformation deploy --region us-east-2 \
  --template-file infrastructure/aws/np/eks/table.yaml \
  --stack-name etf-dashboard-np-table
eksctl create cluster -f infrastructure/aws/np/eks/cluster.yaml
aws eks update-kubeconfig --region us-east-2 --name etf-dashboard-np
eksctl create addon --cluster etf-dashboard-np --region us-east-2 \
  --name eks-pod-identity-agent

aws iam create-role \
  --role-name etf-dashboard-np-backend-pod \
  --assume-role-policy-document file://infrastructure/aws/np/eks/backend-pod-trust.json
aws iam put-role-policy \
  --role-name etf-dashboard-np-backend-pod \
  --policy-name backend-table-and-secret \
  --policy-document file://infrastructure/aws/np/eks/backend-pod-policy.json
kubectl create namespace etf-dashboard-np
kubectl -n etf-dashboard-np create serviceaccount backend
aws eks create-pod-identity-association \
  --region us-east-2 \
  --cluster-name etf-dashboard-np \
  --namespace etf-dashboard-np \
  --service-account backend \
  --role-arn arn:aws:iam::675474619679:role/etf-dashboard-np-backend-pod

helm repo add aws-secrets-manager https://aws.github.io/secrets-store-csi-driver-provider-aws
helm repo update
helm upgrade --install secrets-provider-aws \
  aws-secrets-manager/secrets-store-csi-driver-provider-aws \
  --namespace kube-system \
  --wait --timeout 5m \
  --set secrets-store-csi-driver.syncSecret.enabled=true

python3 infrastructure/aws/np/eks/render_backend.py \
  --tag np.v0.0.1 --output /tmp/etf-dashboard-np-backend.yaml
kubectl apply --dry-run=client -f /tmp/etf-dashboard-np-backend.yaml
kubectl apply -f /tmp/etf-dashboard-np-backend.yaml
kubectl -n etf-dashboard-np rollout status deployment/backend --timeout=5m
```

Before applying, inspect the rendered file and confirm its `image:` line has
the expected ECR repository and `@sha256:` digest. The former EKS workflow
ran `deploy_release.py` after ECR publication. That client resolves a chosen
`np.v*` tag to a digest, updates only the existing backend Deployment's image,
waits for readiness, and restores the previous image if the rollout fails.
The current Lambda workflow does not run the EKS client. The renderer remains
available for reviewed rollback or configuration changes. ECR image tags are
immutable.

The Pod Identity association gives only the `backend` service account access
to the np DynamoDB table and the named secret. The AWS Secrets and Configuration
Provider mounts the secret, and the CSI driver mirrors it to a Kubernetes
Secret so the application receives `TWELVE_DATA_API_KEY` as an environment
variable. The provider's `jmesPath` setting extracts the `twelve_data_api_key` field from
the JSON secret; Kubernetes maps that field to `TWELVE_DATA_API_KEY`. The pod uses the same
short-lived IAM credentials for boto3; no AWS
key or local login cache is mounted into it. Restart the deployment after
rotating the API key because an existing process retains its environment.

The backend always reads the variable named `TWELVE_DATA_API_KEY`. Its source
depends on the environment:

| Environment | Source for `TWELVE_DATA_API_KEY` |
| --- | --- |
| Local development | Ignored `backend/.env.local` file |
| np | `twelve_data_api_key` field in AWS secret `etf-portfolio-dashboard-api-keys-np` |
| Future production | `twelve_data_api_key` field in separate AWS secret `etf-portfolio-dashboard-api-keys-prod` |

The manifest already sets `AWS_REGION`, `DYNAMODB_TABLE_NAME`, and
`PORTFOLIO_ID` as non-secret environment variables. You enter the np Twelve
Data key into Secrets Manager once; you do not manually set an EKS container
environment variable in the AWS Console. The Kubernetes configuration maps
the secret to that variable when the pod starts. The production mapping will
live in a separate production manifest when that environment is designed.

## Verify the running API

In one terminal:

```bash
kubectl -n etf-dashboard-np port-forward service/backend 8001:8000
```

In another:

```bash
curl --fail http://127.0.0.1:8001/health
curl --fail http://127.0.0.1:8001/holdings
```

The health route proves the process is accepting requests. The holdings route
also exercises DynamoDB, Secrets Manager injection, and the quote integration.
An empty JSON array is valid if the configured portfolio has no holdings.
Use `kubectl -n etf-dashboard-np describe pod -l app=backend` and
`kubectl -n etf-dashboard-np logs deployment/backend` to diagnose a failed
rollout. Avoid displaying the Kubernetes Secret or mounted key in logs.

## Stop charges after the experiment

```bash
eksctl delete cluster -f infrastructure/aws/np/eks/cluster.yaml --wait
```

The workload IAM role and Secrets Manager secret are not removed by that
command. Delete them separately if they are no longer needed, and confirm
the CloudFormation stacks, EC2 instances, and cluster are gone in AWS Console.
The separate `etf-dashboard-np-table` CloudFormation stack also remains until
you explicitly delete it; deleting it removes np portfolio and quote data.

## Environment promotion plan

Development is the local backend and its `dev` table. A reviewed `np.v*` tag
push publishes an immutable Lambda image to ECR and, after stack setup, deploys
it to the np Lambda functions. EKS remains a rollback path. Production will have its own table,
`etf-portfolio-dashboard-api-keys-prod` secret, IAM role,
cluster or runtime, and deployment configuration. Promoting an np-verified
image to production should reuse the same image digest after review, without
rebuilding source code. No production infrastructure is defined here yet.

## References

- [EKS pricing](https://aws.amazon.com/eks/pricing/)
- [eksctl cluster configuration](https://docs.aws.amazon.com/eks/latest/eksctl/creating-and-managing-clusters.html)
- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-association.html)
- [AWS Secrets Manager provider for the CSI driver](https://github.com/aws/secrets-store-csi-driver-provider-aws)
- [CSI secret synchronization](https://secrets-store-csi-driver.sigs.k8s.io/topics/sync-as-kubernetes-secret.html)
