#!/usr/bin/env bash
set -euo pipefail

# One-time upload after the first release creates the Lambda image and the
# CloudFormation stack. Keep CloudFront disabled until this upload succeeds.
: "${NP_FRONTEND_BUCKET:?Set NP_FRONTEND_BUCKET from the stack output}"
: "${NP_COGNITO_USER_POOL_ID:?Set NP_COGNITO_USER_POOL_ID from the stack output}"
: "${NP_COGNITO_APP_CLIENT_ID:?Set NP_COGNITO_APP_CLIENT_ID from the stack output}"
: "${NP_COGNITO_LOGIN_DOMAIN:?Set NP_COGNITO_LOGIN_DOMAIN from the stack output}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
(
  cd "$repo_root/frontend"
  npm ci
  VITE_COGNITO_USER_POOL_ID="$NP_COGNITO_USER_POOL_ID" \
  VITE_COGNITO_APP_CLIENT_ID="$NP_COGNITO_APP_CLIENT_ID" \
  VITE_COGNITO_LOGIN_DOMAIN="$NP_COGNITO_LOGIN_DOMAIN" \
    npm run build
)
aws s3 sync "$repo_root/frontend/dist/assets" "s3://$NP_FRONTEND_BUCKET/assets" \
  --cache-control 'public,max-age=31536000,immutable'
aws s3 cp "$repo_root/frontend/dist/index.html" "s3://$NP_FRONTEND_BUCKET/index.html" \
  --cache-control 'no-cache,no-store,must-revalidate' --content-type text/html
