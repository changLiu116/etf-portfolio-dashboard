#!/usr/bin/env bash
set -euo pipefail

# One-time upload after the first release creates the Lambda image and the
# CloudFormation stack. Keep CloudFront disabled until this upload succeeds.
: "${NP_FRONTEND_BUCKET:?Set NP_FRONTEND_BUCKET from the stack output}"
: "${NP_CLOUDFRONT_DISTRIBUTION_ID:?Set NP_CLOUDFRONT_DISTRIBUTION_ID from the stack output}"
: "${NP_COGNITO_USER_POOL_ID:?Set NP_COGNITO_USER_POOL_ID from the stack output}"
: "${NP_COGNITO_APP_CLIENT_ID:?Set NP_COGNITO_APP_CLIENT_ID from the stack output}"
: "${NP_COGNITO_LOGIN_DOMAIN:?Set NP_COGNITO_LOGIN_DOMAIN from the stack output}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
site_enabled="$(aws cloudfront get-distribution --id "$NP_CLOUDFRONT_DISTRIBUTION_ID" \
  --query 'Distribution.DistributionConfig.Enabled' --output text)"
if [[ "$site_enabled" != False ]]; then
  echo "Bootstrap requires the np CloudFront distribution to be disabled" >&2
  exit 1
fi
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
python3 - "$repo_root/frontend/dist" <<'PY'
import hashlib
import pathlib
import sys

dist = pathlib.Path(sys.argv[1])
digest = hashlib.sha256()
for path in sorted(p for p in dist.rglob('*') if p.is_file()):
    digest.update(path.relative_to(dist).as_posix().encode())
    digest.update(b'\0')
    digest.update(path.read_bytes())
print(f"Uploaded frontend bundle SHA-256: {digest.hexdigest()}")
PY
