"""Release deployment restores both Lambda functions after a failed API check."""

import unittest
from unittest.mock import Mock, patch

from deploy_release import deploy, resolve_image


class LambdaDeployTests(unittest.TestCase):
    def test_resolves_immutable_lambda_tag(self):
        ecr = Mock()
        ecr.describe_images.return_value = {"imageDetails": [{"imageDigest": "sha256:" + "a" * 64}]}
        image = resolve_image("np.v0.0.2", ecr)
        self.assertTrue(image.endswith("@sha256:" + "a" * 64))
        self.assertEqual(ecr.describe_images.call_args.kwargs["imageIds"], [{"imageTag": "np.v0.0.2-lambda"}])

    def test_rejects_non_np_release_tag_before_ecr_call(self):
        ecr = Mock()
        with self.assertRaises(ValueError):
            resolve_image("prod.v0.0.2", ecr)
        ecr.describe_images.assert_not_called()

    def test_restores_both_functions_when_api_check_fails(self):
        client = Mock()
        client.get_function.side_effect = [
            {"Code": {"ResolvedImageUri": "example.com/api@sha256:" + "b" * 64}},
            {"Code": {"ResolvedImageUri": "example.com/cleanup@sha256:" + "c" * 64}},
        ]
        with patch("deploy_release.check_api", side_effect=RuntimeError("bad health")):
            with self.assertRaisesRegex(RuntimeError, "bad health"):
                deploy("example.com/new@sha256:" + "a" * 64, "api", "cleanup", "https://example.test", client)
        self.assertEqual(client.update_function_code.call_count, 4)
        self.assertEqual(client.update_function_code.call_args.kwargs["ImageUri"], "example.com/api@sha256:" + "b" * 64)

    def test_restores_api_when_cleanup_update_fails(self):
        client = Mock()
        client.get_function.side_effect = [
            {"Code": {"ResolvedImageUri": "example.com/api@sha256:" + "b" * 64}},
            {"Code": {"ResolvedImageUri": "example.com/cleanup@sha256:" + "c" * 64}},
        ]
        client.update_function_code.side_effect = [None, RuntimeError("cleanup failed"), None]
        with self.assertRaisesRegex(RuntimeError, "cleanup failed"):
            deploy("example.com/new@sha256:" + "a" * 64, "api", "cleanup", "https://example.test", client)
        self.assertEqual(client.update_function_code.call_count, 3)
        self.assertEqual(client.update_function_code.call_args.kwargs["FunctionName"], "api")
        self.assertEqual(client.update_function_code.call_args.kwargs["ImageUri"], "example.com/api@sha256:" + "b" * 64)

    def test_rollback_attempts_every_function_and_reports_failures(self):
        client = Mock()
        client.get_function.side_effect = [
            {"Code": {"ResolvedImageUri": "example.com/api@sha256:" + "b" * 64}},
            {"Code": {"ResolvedImageUri": "example.com/cleanup@sha256:" + "c" * 64}},
        ]
        client.update_function_code.side_effect = [
            None, None, RuntimeError("cleanup rollback failed"), RuntimeError("api rollback failed")
        ]
        with patch("deploy_release.check_api", side_effect=RuntimeError("bad health")):
            with self.assertRaisesRegex(RuntimeError, "rollback was incomplete") as caught:
                deploy("example.com/new@sha256:" + "a" * 64, "api", "cleanup", "https://example.test", client)
        self.assertEqual(client.update_function_code.call_count, 4)
        self.assertIn("cleanup: cleanup rollback failed", str(caught.exception))
        self.assertIn("api: api rollback failed", str(caught.exception))
        self.assertEqual(str(caught.exception.__cause__), "bad health")


if __name__ == "__main__":
    unittest.main()
