"""Deploy a published np image to the existing backend Deployment."""

import argparse
import subprocess

from render_backend import IMAGE_REPOSITORY, resolve_digest


NAMESPACE = "etf-dashboard-np"
DEPLOYMENT = "deployment/backend"


def kubectl(*args: str) -> str:
    try:
        result = subprocess.run(
            ["kubectl", "-n", NAMESPACE, *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        if exc.stderr:
            print(exc.stderr.strip(), flush=True)
        raise
    if result.stdout:
        print(result.stdout.strip(), flush=True)
    return result.stdout.strip()


def current_image() -> str:
    return kubectl(
        "get", DEPLOYMENT,
        "-o", "jsonpath={.spec.template.spec.containers[?(@.name==\"backend\")].image}",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="Published np.v* release tag")
    args = parser.parse_args()

    image = f"{IMAGE_REPOSITORY}@{resolve_digest(args.tag)}"
    previous = current_image()
    if not previous:
        parser.exit(1, "The existing backend Deployment has no backend image\n")
    if previous == image:
        print(f"Backend already runs {image}")
        return

    print(f"Deploying {image}", flush=True)
    kubectl("set", "image", DEPLOYMENT, f"backend={image}")
    try:
        kubectl("rollout", "status", DEPLOYMENT, "--timeout=5m")
    except subprocess.CalledProcessError:
        if current_image() != image:
            print("Deployment image changed during rollout; leaving it untouched", flush=True)
            raise
        print(f"Rollout failed; restoring {previous}", flush=True)
        kubectl("set", "image", DEPLOYMENT, f"backend={previous}")
        kubectl("rollout", "status", DEPLOYMENT, "--timeout=5m")
        raise
    if current_image() != image:
        raise RuntimeError("Deployment image changed during rollout; leaving it untouched")
    print(f"Backend is running {image}")


if __name__ == "__main__":
    main()
