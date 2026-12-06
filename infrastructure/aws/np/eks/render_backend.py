"""Render the np Kubernetes manifest from an immutable ECR release tag."""

import argparse
from pathlib import Path
import re
import subprocess


REGION = "us-east-2"
ACCOUNT_ID = "675474619679"
REPOSITORY = "etf-portfolio-dashboard/np/backend"
IMAGE_REPOSITORY = f"{ACCOUNT_ID}.dkr.ecr.{REGION}.amazonaws.com/{REPOSITORY}"
TEMPLATE = Path(__file__).with_name("backend.yaml.tpl")
PLACEHOLDER = "__BACKEND_IMAGE__"
TAG_PATTERN = re.compile(r"np\.v[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?\Z")
DIGEST_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")


def resolve_digest(tag: str) -> str:
    if not TAG_PATTERN.fullmatch(tag):
        raise ValueError("Expected a release tag such as np.v0.0.1")
    result = subprocess.run(
        [
            "aws", "--region", REGION, "ecr", "describe-images",
            "--registry-id", ACCOUNT_ID,
            "--repository-name", REPOSITORY,
            "--image-ids", f"imageTag={tag}",
            "--query", "imageDetails[0].imageDigest",
            "--output", "text",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    digest = result.stdout.strip()
    if not DIGEST_PATTERN.fullmatch(digest):
        raise ValueError("ECR did not return a valid SHA-256 image digest")
    return digest


def render(digest: str) -> str:
    if not DIGEST_PATTERN.fullmatch(digest):
        raise ValueError("Invalid image digest")
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise ValueError("The backend template must contain one image placeholder")
    return template.replace(PLACEHOLDER, f"{IMAGE_REPOSITORY}@{digest}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="Immutable np release tag, e.g. np.v0.0.1")
    parser.add_argument("--output", required=True, type=Path, help="Path for the rendered YAML")
    args = parser.parse_args()
    if args.output.resolve() == TEMPLATE.resolve():
        parser.error("The output must not overwrite the template")
    try:
        digest = resolve_digest(args.tag)
        manifest = render(digest)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"ECR lookup failed: {exc.stderr.strip()}\n")
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(1, f"Could not render deployment: {exc}\n")
    args.output.write_text(manifest, encoding="utf-8")
    print(f"Rendered {args.tag} as {IMAGE_REPOSITORY}@{digest} to {args.output}")


if __name__ == "__main__":
    main()
