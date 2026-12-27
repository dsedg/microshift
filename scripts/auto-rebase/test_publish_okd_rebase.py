import os
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("publish_okd_rebase.sh")


class PublishTests(unittest.TestCase):
    def test_publishes_only_after_success_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, upstream, work = (root / name for name in ("origin.git", "upstream.git", "work"))

            def run(*args, **kwargs):
                return subprocess.run(args, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, **kwargs)

            def checked(*args, **kwargs):
                return run(*args, check=True, **kwargs).stdout.strip()

            checked("git", "init", "--bare", str(origin))
            checked("git", "init", "--bare", str(upstream))
            checked("git", "init", "-b", "release-5.0", str(work))
            checked("git", "-C", str(work), "config", "user.name", "Test")
            checked("git", "-C", str(work), "config", "user.email", "test@example.com")
            script = work / "scripts/auto-rebase/rebase.sh"
            script.parent.mkdir(parents=True)
            spec = work / "packaging/rpm/microshift.spec"
            spec.parent.mkdir(parents=True)
            spec.write_text("%global fedora_kubernetes_minor 34\n")
            (work / "Makefile.kube_git.var").write_text("KUBE_GIT_MINOR=36\n")
            script.write_text(
                '#!/bin/bash\nset -e\n'
                'if [[ "${FAIL_REBASE:-}" == 1 ]]; then exit 1; fi\n'
                'git switch -c generated-rebase\n'
                'printf "rebased\\n" > result\n'
                'git add result\n'
                'git commit -m rebase\n'
            )
            checked("git", "-C", str(work), "add", ".")
            checked("git", "-C", str(work), "commit", "-m", "base")
            checked("git", "-C", str(work), "remote", "add", "origin", str(origin))
            checked("git", "-C", str(work), "push", "origin", "HEAD:refs/heads/release-5.0")
            checked("git", "-C", str(work), "push", str(upstream), "HEAD:refs/heads/release-5.0")
            config = root / "gitconfig"
            checked("git", "config", "--file", str(config),
                    f"url.{upstream}.insteadOf", "https://github.com/openshift/microshift.git")
            env = dict(os.environ, GIT_CONFIG_GLOBAL=str(config))
            args = ("bash", str(SCRIPT), "5.0.0-okd-scos.10", "example/amd64", "example/arm64")

            failed = run(*args, cwd=work, env=dict(env, FAIL_REBASE="1"))
            self.assertNotEqual(failed.returncode, 0)
            self.assertNotIn("okd-", checked("git", "ls-remote", str(origin)))

            result = run(*args, cwd=work, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            refs = checked("git", "ls-remote", str(origin)).splitlines()
            branch = next(line.split()[0] for line in refs if line.endswith("refs/heads/okd-5.0.0-okd-scos.10"))
            tag = next(line.split()[0] for line in refs if line.endswith("refs/tags/okd-5.0.0-okd-scos.10"))
            self.assertEqual(branch, tag)
            self.assertEqual(checked("git", "-C", str(work), "show",
                                     f"{branch}:packaging/rpm/microshift.spec"),
                             "%global fedora_kubernetes_minor 36")
            result = run(*args, cwd=work, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("already exists", result.stdout)

            checked("git", "-C", str(work), "push", "origin",
                    "HEAD:refs/heads/okd-5.0.0-okd-scos.11")
            partial_args = ("bash", str(SCRIPT), "5.0.0-okd-scos.11", "example/amd64", "example/arm64")
            result = run(*partial_args, cwd=work, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to overwrite", result.stderr)
            self.assertNotIn("refs/tags/okd-5.0.0-okd-scos.11",
                             checked("git", "ls-remote", str(origin)))

            (work / "result").write_text("new upstream\n")
            checked("git", "-C", str(work), "commit", "-am", "advance upstream")
            checked("git", "-C", str(work), "push", str(upstream), "HEAD:refs/heads/release-5.0")
            stale_args = ("bash", str(SCRIPT), "5.0.0-okd-scos.12", "example/amd64", "example/arm64")
            result = run(*stale_args, cwd=work, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must contain the current upstream branch", result.stderr)
            self.assertNotIn("okd-5.0.0-okd-scos.12", checked("git", "ls-remote", str(origin)))


if __name__ == "__main__":
    unittest.main()
