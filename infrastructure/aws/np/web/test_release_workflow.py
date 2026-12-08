"""Exercise the release workflow's CloudFront gate without AWS access."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


WORKFLOW = Path(__file__).resolve().parents[4] / ".github/workflows/backend-np-ecr.yml"


def release_steps() -> tuple[str, str]:
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["publish_frontend_np"]["steps"]
    by_name = {step.get("name"): step["run"] for step in steps if "run" in step}
    return by_name["Verify API through CloudFront before publishing"], by_name["Publish assets and entry page"]


class FrontendReleaseGateTests(unittest.TestCase):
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
