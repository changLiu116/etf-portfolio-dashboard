#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"

repo_root="$(cd "$(dirname "$0")/../.." && pwd)"
if [[ -n "$(git -C "$repo_root" status --porcelain)" ]]; then
  echo "Commit or discard local changes before tagging an ECR image." >&2
  exit 1
fi
region="${AWS_REGION:-us-east-2}"
repository="etf-portfolio-dashboard/np/backend"
revision="$(git -C "$repo_root" rev-parse --short=12 HEAD)"
tag="${ECR_IMAGE_TAG:-sha-$revision}"
if [[ ! "$tag" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]; then
  echo "Invalid ECR image tag: $tag" >&2
  exit 1
fi
account_id="$(aws sts get-caller-identity --query Account --output text --region "$region")"
registry="$account_id.dkr.ecr.$region.amazonaws.com"
image="$registry/$repository:$tag"

aws ecr describe-repositories --repository-names "$repository" --region "$region" >/dev/null
if digest="$(aws ecr describe-images --repository-name "$repository" \
  --image-ids "imageTag=$tag" --query 'imageDetails[0].imageDigest' \
  --output text --region "$region" 2>/dev/null)" \
  && [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  printf 'Already present: %s\nDigest: %s\n' "$image" "$digest"
  exit 0
fi
aws ecr get-login-password --region "$region" | docker login --username AWS --password-stdin "$registry" >/dev/null

if [[ -n "${ECR_SOURCE_IMAGE:-}" ]]; then
  platform="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$ECR_SOURCE_IMAGE")"
  if [[ "$platform" != "linux/amd64" ]]; then
    echo "Expected a linux/amd64 image, got $platform." >&2
    exit 1
  fi
  docker tag "$ECR_SOURCE_IMAGE" "$image"
else
  docker buildx build --platform linux/amd64 --load \
    --label "org.opencontainers.image.revision=$revision" \
    -t "$image" "$repo_root/backend"
fi
docker push "$image"

digest="$(aws ecr describe-images --repository-name "$repository" \
  --image-ids "imageTag=$tag" --query 'imageDetails[0].imageDigest' \
  --output text --region "$region")"
if [[ ! "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "ECR did not return a valid image digest for $image." >&2
  exit 1
fi
printf 'Pushed %s\nDigest: %s\n' "$image" "$digest"
