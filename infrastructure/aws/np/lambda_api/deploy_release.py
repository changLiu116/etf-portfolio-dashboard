"""Deploy an immutable np Lambda image and restore both functions on failure."""

import argparse
import json
from urllib.error import HTTPError
from urllib.request import urlopen

import boto3


REGION = "us-east-2"
ACCOUNT = "675474619679"
REPOSITORY = "etf-portfolio-dashboard/np/backend"
IMAGE_REPOSITORY = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com/{REPOSITORY}"


def resolve_image(release_tag: str, ecr) -> str:
    from re import fullmatch

    if not fullmatch(r"np\.v[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?", release_tag):
        raise ValueError("Expected a release tag such as np.v0.0.2")
    details = ecr.describe_images(repositoryName=REPOSITORY, imageIds=[{"imageTag": f"{release_tag}-lambda"}])["imageDetails"]
    if len(details) != 1 or not fullmatch(r"sha256:[0-9a-f]{64}", details[0]["imageDigest"]):
        raise ValueError("ECR did not return one valid Lambda image digest")
    return f"{IMAGE_REPOSITORY}@{details[0]['imageDigest']}"


def check_api(endpoint: str) -> None:
    root = endpoint.rstrip("/")
    with urlopen(f"{root}/health", timeout=20) as response:
        if response.status != 200 or json.load(response) != {"status": "ok"}:
            raise RuntimeError("API health check failed")
    try:
        urlopen(f"{root}/me", timeout=20)
    except HTTPError as exc:
        if exc.code == 401:
            return
        raise RuntimeError(f"Unauthenticated /me returned {exc.code}, expected 401") from exc
    raise RuntimeError("Unauthenticated /me was accessible")


def deploy(image: str, api_function: str, cleanup_function: str, endpoint: str, client) -> None:
    functions = (api_function, cleanup_function)
    previous = {}
    for name in functions:
        code = client.get_function(FunctionName=name)["Code"]
        previous[name] = code.get("ResolvedImageUri") or code["ImageUri"]
    changed = []
    try:
        for name in functions:
            if previous[name] == image:
                continue
            client.update_function_code(FunctionName=name, ImageUri=image, Publish=True)
            changed.append(name)
            client.get_waiter("function_updated_v2").wait(FunctionName=name)
        check_api(endpoint)
    except Exception as deployment_error:
        rollback_errors = []
        for name in reversed(changed):
            try:
                client.update_function_code(FunctionName=name, ImageUri=previous[name], Publish=True)
                client.get_waiter("function_updated_v2").wait(FunctionName=name)
            except Exception as rollback_error:
                rollback_errors.append(f"{name}: {rollback_error}")
        if rollback_errors:
            raise RuntimeError("Deployment failed and rollback was incomplete: " + "; ".join(rollback_errors)) from deployment_error
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--api-function", required=True)
    parser.add_argument("--cleanup-function", required=True)
    parser.add_argument("--health-url", required=True)
    args = parser.parse_args()
    ecr = boto3.client("ecr", region_name=REGION)
    image = resolve_image(args.tag, ecr)
    deploy(image, args.api_function, args.cleanup_function, args.health_url, boto3.client("lambda", region_name=REGION))
    print(f"np Lambda functions run {image}")


if __name__ == "__main__":
    main()
