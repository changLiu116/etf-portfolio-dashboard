"""Exercise the release workflow's CloudFront gate without AWS access."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml


WORKFLOW = Path(__file__).resolve().parents[4] / ".github/workflows/backend-np-ecr.yml"
BOOTSTRAP = Path(__file__).resolve().parent / "bootstrap_frontend.sh"
SITE_TEMPLATE = Path(__file__).resolve().parent / "site-lambda.yaml"


def release_steps() -> tuple[str, str]:
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["publish_frontend_np"]["steps"]
    by_name = {step.get("name"): step["run"] for step in steps if "run" in step}
    return by_name["Verify API through CloudFront before publishing"], by_name["Publish assets and entry page"]


class FrontendReleaseGateTests(unittest.TestCase):
    def test_np_tag_push_is_the_only_release_trigger(self):
        text = WORKFLOW.read_text()
        workflow = yaml.load(text, Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"], {"push": {"tags": ["np.v*"]}})
        self.assertNotIn("github.event.release", text)
        for job in ("verify", "publish_np", "deploy_lambda_np"):
            steps = workflow["jobs"][job]["steps"]
            tag_steps = [step for step in steps if step.get("env", {}).get("RELEASE_TAG")]
            self.assertEqual(len(tag_steps), 1, job)
            self.assertEqual(tag_steps[0]["env"]["RELEASE_TAG"], "${{ github.ref_name }}")


    def test_cleanup_schedule_requires_verified_owner(self):
        template = yaml.load(SITE_TEMPLATE.read_text(), Loader=yaml.BaseLoader)
        conditions = template["Conditions"]
        self.assertEqual(conditions["EnableCleanup"], ["CleanupEnabled", "true"])
        self.assertEqual(conditions["CleanupSafe"], [
            "EnableCleanup", [["OwnerSub", "pending-owner"]]
        ])
        self.assertEqual(template["Resources"]["CleanupSchedule"]["Properties"]["State"], [
            "CleanupSafe", "ENABLED", "DISABLED"
        ])

    def test_signup_trigger_is_opt_in_and_permission_is_pool_scoped(self):
        template = yaml.load(SITE_TEMPLATE.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(template["Parameters"]["SignupEnabled"]["Default"], "false")
        resources = template["Resources"]
        pool = resources["UserPool"]
        permission = resources["CognitoInvokeAlertPermission"]
        self.assertNotIn("DependsOn", pool)
        self.assertEqual(pool["Properties"]["AdminCreateUserConfig"]["AllowAdminCreateUserOnly"], [
            "EnableSignups", "false", "true"
        ])
        self.assertEqual(pool["Properties"]["LambdaConfig"], [
            "EnableSignups", {"PostConfirmation": "SignupAlertFunction.Arn"}, "AWS::NoValue"
        ])
        self.assertEqual(permission["Properties"]["SourceArn"], "UserPool.Arn")

    def test_signup_alert_notifies_only_for_another_email(self):
        template = yaml.load(SITE_TEMPLATE.read_text(), Loader=yaml.BaseLoader)
        code = template["Resources"]["SignupAlertFunction"]["Properties"]["Code"]["ZipFile"]
        namespace: dict = {}
        exec(code, namespace)
        sns = Mock()
        with patch("boto3.client", return_value=sns), patch.dict(os.environ, {
            "OWNER_EMAIL": "Owner@Example.com", "TOPIC_ARN": "test-topic"
        }):
            owner = {"request": {"userAttributes": {"email": "owner@example.com"}}}
            visitor = {"request": {"userAttributes": {"email": "visitor@example.com"}}}
            self.assertIs(namespace["handler"](owner, None), owner)
            sns.publish.assert_not_called()
            self.assertIs(namespace["handler"](visitor, None), visitor)
            sns.publish.assert_called_once_with(
                TopicArn="test-topic", Subject="New Foliolo np signup",
                Message="A different email confirmed a Foliolo np account: visitor@example.com",
            )

    def test_bootstrap_refuses_enabled_distribution_before_build_or_upload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            aws = root / "aws"
            aws.write_text("#!/usr/bin/env bash\necho True\n")
            aws.chmod(0o755)
            env = os.environ | {
                "PATH": f"{root}:{os.environ['PATH']}",
                "NP_FRONTEND_BUCKET": "mock-bucket",
                "NP_CLOUDFRONT_DISTRIBUTION_ID": "mock-distribution",
                "NP_COGNITO_USER_POOL_ID": "mock-pool",
                "NP_COGNITO_APP_CLIENT_ID": "mock-client",
                "NP_COGNITO_LOGIN_DOMAIN": "https://mock.example",
            }
            result = subprocess.run(["bash", str(BOOTSTRAP)], env=env,
                                    capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("requires the np CloudFront distribution to be disabled", result.stderr)

    def run_workflow(self, *, enabled: str = "True", me_status: str = "401") -> tuple[subprocess.CompletedProcess[str], str]:
        gate, publish = release_steps()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "frontend/dist/assets").mkdir(parents=True)
            (root / "frontend/dist/index.html").write_text("<html></html>")
            aws = bin_dir / "aws"
            aws.write_text("""#!/usr/bin/env bash
echo "$*" >> "$MOCK_AWS_LOG"
if [[ "$*" == *Distribution.DistributionConfig.Enabled* ]]; then echo "$MOCK_CLOUDFRONT_ENABLED"; fi
if [[ "$*" == *Distribution.DomainName* ]]; then echo example.cloudfront.net; fi
""")
            aws.chmod(0o755)
            curl = bin_dir / "curl"
            curl.write_text("""#!/usr/bin/env bash
if [[ "$*" == *'/api/me'* ]]; then printf '%s' "$MOCK_ME_STATUS"; fi
""")
            curl.chmod(0o755)
            log = root / "aws.log"
            env = os.environ | {
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
                "MOCK_AWS_LOG": str(log),
                "MOCK_CLOUDFRONT_ENABLED": enabled,
                "MOCK_ME_STATUS": me_status,
                "BUCKET": "mock-bucket",
                "DISTRIBUTION_ID": "mock-distribution",
            }
            result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", gate + "\n" + publish],
                                    cwd=root, env=env, capture_output=True, text=True, check=False)
            return result, log.read_text()

    def test_healthy_cloudfront_api_allows_s3_publication(self):
        result, calls = self.run_workflow()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("s3 sync", calls)
        self.assertIn("s3 cp", calls)
        self.assertIn("cloudfront create-invalidation", calls)

    def test_disabled_distribution_blocks_publication(self):
        result, calls = self.run_workflow(enabled="False")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("s3 ", calls)

    def test_unauthenticated_api_access_blocks_publication(self):
        result, calls = self.run_workflow(me_status="200")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("s3 ", calls)


if __name__ == "__main__":
    unittest.main()
