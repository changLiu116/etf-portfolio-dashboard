"""Verify release deployment and failed-rollout recovery without AWS or EKS."""

import subprocess
import sys
import unittest
from unittest.mock import call, patch

import deploy_release


DIGEST = "sha256:" + "a" * 64
NEW_IMAGE = f"{deploy_release.IMAGE_REPOSITORY}@{DIGEST}"
OLD_IMAGE = "example.com/backend@sha256:" + "b" * 64


class DeployReleaseTests(unittest.TestCase):
    def test_deploys_resolved_image_and_checks_rollout(self) -> None:
        with (
            patch.object(sys, "argv", ["deploy_release.py", "--tag", "np.v0.0.2"]),
            patch.object(deploy_release, "resolve_digest", return_value=DIGEST),
            patch.object(deploy_release, "current_image", side_effect=[OLD_IMAGE, NEW_IMAGE]),
            patch.object(deploy_release, "kubectl") as kubectl,
        ):
            deploy_release.main()
        kubectl.assert_has_calls([
            call("set", "image", "deployment/backend", f"backend={NEW_IMAGE}"),
            call("rollout", "status", "deployment/backend", "--timeout=5m"),
        ])

    def test_restores_previous_image_after_failed_rollout(self) -> None:
        failure = subprocess.CalledProcessError(1, ["kubectl", "rollout", "status"])
        with (
            patch.object(sys, "argv", ["deploy_release.py", "--tag", "np.v0.0.2"]),
            patch.object(deploy_release, "resolve_digest", return_value=DIGEST),
            patch.object(deploy_release, "current_image", return_value=OLD_IMAGE),
            patch.object(deploy_release, "kubectl", side_effect=["", failure, "", ""]) as kubectl,
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                deploy_release.main()
        kubectl.assert_has_calls([
            call("set", "image", "deployment/backend", f"backend={NEW_IMAGE}"),
            call("rollout", "status", "deployment/backend", "--timeout=5m"),
            call("set", "image", "deployment/backend", f"backend={OLD_IMAGE}"),
            call("rollout", "status", "deployment/backend", "--timeout=5m"),
        ])


if __name__ == "__main__":
    unittest.main()
