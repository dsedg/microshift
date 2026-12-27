import os
import subprocess
import tempfile
import unittest
from pathlib import Path


FUNCTIONS = Path(__file__).with_name("functions.sh")


class ClientSelectionTests(unittest.TestCase):
    def run_with_clients(self, *clients):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "basename").symlink_to("/usr/bin/basename")
            for name in clients:
                client = path / name
                client.write_text("#!/bin/sh\nexit 0\n")
                client.chmod(0o755)
            env = dict(os.environ, PATH=directory)
            return subprocess.run(
                ["/bin/bash", "-c", 'source "$1" >/dev/null || exit; printf "%s\\n" "$OCGET_CMD" "$OCROLLOUT_CMD"',
                 "greenboot-test", str(FUNCTIONS)],
                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )

    def test_prefers_oc_and_falls_back_to_kubectl(self):
        for clients, expected in [(("oc", "kubectl"), "oc"), (("kubectl",), "kubectl")]:
            with self.subTest(clients=clients):
                result = self.run_with_clients(*clients)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([line.split()[0] for line in result.stdout.splitlines()],
                                 [expected, expected])

    def test_missing_client_fails_explicitly(self):
        result = self.run_with_clients()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("neither oc nor kubectl", result.stderr)


if __name__ == "__main__":
    unittest.main()
