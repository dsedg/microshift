import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("sync_okd_upstream.sh")


class UpstreamSyncTests(unittest.TestCase):
    def test_creates_branch_and_pr_then_skips_merged_upstream(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, upstream, work, runner = (root / name for name in ("origin.git", "upstream.git", "work", "runner"))

            def run(*args, **kwargs):
                return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, **kwargs).stdout.strip()

            run("git", "init", "--bare", str(origin))
            run("git", "init", "--bare", str(upstream))
            run("git", "init", "-b", "main", str(work))
            run("git", "-C", str(work), "config", "user.email", "test@example.com")
            run("git", "-C", str(work), "config", "user.name", "Test")
            (work / "file").write_text("base\n")
            run("git", "-C", str(work), "add", "file")
            run("git", "-C", str(work), "commit", "-m", "base")
            base = run("git", "-C", str(work), "rev-parse", "HEAD")
            run("git", "-C", str(work), "push", str(origin), "HEAD:refs/heads/main")
            (work / "file").write_text("upstream\n")
            run("git", "-C", str(work), "commit", "-am", "upstream")
            updated = run("git", "-C", str(work), "rev-parse", "HEAD")
            run("git", "-C", str(work), "push", str(upstream), "HEAD:refs/heads/release-5.0")
            run("git", "clone", "--branch", "main", str(origin), str(runner))

            config = root / "gitconfig"
            run("git", "config", "--file", str(config),
                f"url.{upstream}.insteadOf", "https://github.com/openshift/microshift.git")
            bin_dir = root / "bin"
            bin_dir.mkdir()
            gh = bin_dir / "gh"
            gh.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$GH_LOG"\n'
                          'if [ "$2" = list ] && [ -n "${OPEN_PR:-}" ]; then echo "$OPEN_PR"; fi\n')
            gh.chmod(0o755)
            releases = root / "releases.json"
            releases.write_text(json.dumps([{"name": "5.0.0-okd-scos.10"}]))
            log = root / "gh.log"
            env = dict(os.environ, GIT_CONFIG_GLOBAL=str(config), DEFAULT_BRANCH="main",
                       GH_TOKEN="test", GH_LOG=str(log), PATH=f"{bin_dir}:{os.environ['PATH']}")

            run("bash", str(SCRIPT), str(releases), cwd=runner, env=env)
            refs = run("git", "ls-remote", str(origin))
            self.assertIn(f"{base}\trefs/heads/release-5.0", refs)
            self.assertIn(f"{updated}\trefs/heads/automation/sync-release-5.0", refs)
            self.assertIn("pr create", log.read_text())
            self.assertIn("@dsedg", log.read_text())

            (work / "file").write_text("new upstream\n")
            run("git", "-C", str(work), "commit", "-am", "new upstream")
            updated = run("git", "-C", str(work), "rev-parse", "HEAD")
            run("git", "-C", str(work), "push", str(upstream), "HEAD:refs/heads/release-5.0")
            log.unlink()
            run("bash", str(SCRIPT), str(releases), cwd=runner, env=dict(env, OPEN_PR="42"))
            self.assertNotIn("pr create", log.read_text())
            self.assertIn(f"{updated}\trefs/heads/automation/sync-release-5.0",
                          run("git", "ls-remote", str(origin)))

            run("git", "-C", str(work), "push", str(origin), "HEAD:refs/heads/release-5.0")
            log.unlink()
            run("bash", str(SCRIPT), str(releases), cwd=runner, env=env)
            self.assertFalse(log.exists())


if __name__ == "__main__":
    unittest.main()
