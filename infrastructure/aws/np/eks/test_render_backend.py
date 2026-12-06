"""Check release tag resolution and manifest rendering without AWS access."""

import subprocess
import unittest
from unittest.mock import patch

import render_backend


DIGEST = "sha256:" + "a" * 64


class RenderBackendTests(unittest.TestCase):
    def test_release_tag_resolves_to_exact_image(self) -> None:
        with patch.object(render_backend.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, DIGEST + "\n", "")
            self.assertEqual(render_backend.resolve_digest("np.v0.0.1"), DIGEST)
            self.assertIn("imageTag=np.v0.0.1", run.call_args.args[0])
            self.assertIn(render_backend.ACCOUNT_ID, run.call_args.args[0])
        manifest = render_backend.render(DIGEST)
        self.assertIn(f"image: {render_backend.IMAGE_REPOSITORY}@{DIGEST}", manifest)
        self.assertNotIn(render_backend.PLACEHOLDER, manifest)

    def test_rejects_unapproved_tag_before_ecr_call(self) -> None:
        with patch.object(render_backend.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                render_backend.resolve_digest("prod.v0.0.1")
            with self.assertRaises(ValueError):
                render_backend.resolve_digest("np.vnot-a-version")
            run.assert_not_called()

    def test_rejects_invalid_ecr_digest(self) -> None:
        with patch.object(render_backend.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "None\n", "")
            with self.assertRaises(ValueError):
                render_backend.resolve_digest("np.v0.0.1")


if __name__ == "__main__":
    unittest.main()
