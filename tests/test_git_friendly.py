import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import time
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "bin/git-friendly"


class FriendlyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="git-friendly-test-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.bin = root / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null",
                        GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.env["PATH"] = str(self.bin) + ":" + self.env["PATH"]
        self.env["MOCK_REPO"] = str(self.repo)
        self.env["MOCK_MARKER"] = str(root / "called")
        self.env["MOCK_INPUT"] = str(root / "input")
        for name in ("copilot", "claude"):
            mock = self.bin / name
            mock.write_text(
                "#!/bin/bash\n"
                'cat > "$MOCK_INPUT"\n'
                'if [ "$(basename "$0")" = copilot ]; then\n'
                '  while [ "$#" -gt 0 ]; do\n'
                '    if [ "$1" = -p ]; then printf "%s" "$2" > "$MOCK_INPUT"; break; fi\n'
                '    shift\n'
                '  done\n'
                'fi\n'
                'printf "%s" "$(basename "$0")" > "$MOCK_MARKER"\n'
                'if [ "${MOCK_FAIL:-}" = 1 ]; then echo "Authentication failed" >&2; exit 2; fi\n'
                'if [ "${MOCK_CHANGE:-}" = 1 ]; then\n'
                '  echo changed >> "$MOCK_REPO/file.txt"\n'
                '  git -C "$MOCK_REPO" add file.txt\n'
                'fi\n'
                'printf "%s\\n" "${MOCK_MESSAGE:-feat: add greeting}"\n'
            )
            mock.chmod(0o700)
        self.git("init", "-q")
        self.git("config", "user.name", "Friendly test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")
        (self.repo / "file.txt").write_text("hello\n")
        self.git("add", "file.txt")

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.repo, env=self.env, stderr=subprocess.STDOUT,
            text=True,
        ).strip()

    def run_tool(self, answers, *args, timeout=10):
        master, slave = pty.openpty()
        proc = subprocess.Popen(
            ["git", "-c", f"alias.friendly=!'{SCRIPT}'", "friendly", *args],
            cwd=self.repo, env=self.env, stdin=slave, stdout=slave, stderr=slave,
        )
        os.close(slave)
        os.write(master, answers.encode())
        output = bytearray()
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if select.select([master], [], [], 0.1)[0]:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    output.extend(chunk)
            if proc.poll() is None:
                proc.kill()
                self.fail("Command did not finish")
            return proc.wait(), output.decode()
        finally:
            os.close(master)
            if proc.poll() is None:
                proc.kill()
            proc.wait()

    def assert_no_commit(self):
        result = subprocess.run(["git", "rev-parse", "--verify", "HEAD"],
                                cwd=self.repo, env=self.env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_commit_only_staged_content(self):
        (self.repo / "file.txt").write_text("hello\nunstaged\n")
        code, output = self.run_tool("y\nc\n")
        self.assertEqual(code, 0, output)
        self.assertEqual(self.git("log", "-1", "--format=%B"), "feat: add greeting")
        self.assertEqual(self.git("show", "HEAD:file.txt"), "hello")
        self.assertIn("unstaged", self.git("diff"))
        self.assertNotIn("unstaged", Path(self.env["MOCK_INPUT"]).read_text())
        self.assertEqual(Path(self.env["MOCK_MARKER"]).read_text(), "copilot")

    def test_cancel_before_transmission(self):
        code, output = self.run_tool("\n")
        self.assertEqual(code, 0, output)
        self.assertFalse(Path(self.env["MOCK_MARKER"]).exists())
        self.assert_no_commit()

    def test_cancel_after_generation(self):
        code, output = self.run_tool("y\n\n")
        self.assertEqual(code, 0, output)
        self.assert_no_commit()

    def test_claude_preview(self):
        code, output = self.run_tool("y\n", "--provider", "claude", "--preview")
        self.assertEqual(code, 0, output)
        self.assertEqual(Path(self.env["MOCK_MARKER"]).read_text(), "claude")
        self.assert_no_commit()

    def test_empty_staging(self):
        self.git("rm", "--cached", "file.txt")
        code, output = self.run_tool("")
        self.assertNotEqual(code, 0)
        self.assertIn("No staged changes", output)
        self.assertFalse(Path(self.env["MOCK_MARKER"]).exists())

    def test_provider_failure(self):
        self.env["MOCK_FAIL"] = "1"
        code, output = self.run_tool("y\nc\n")
        self.assertNotEqual(code, 0)
        self.assertIn("Authentication failed", output)
        self.assert_no_commit()

    def test_reject_changed_index(self):
        self.env["MOCK_CHANGE"] = "1"
        code, output = self.run_tool("y\nc\n")
        self.assertNotEqual(code, 0)
        self.assertIn("Staged changes changed", output)
        self.assert_no_commit()

    def test_reject_attribution_and_empty_output(self):
        for message in ("", "No stdin content was provided.",
                        "feat: add greeting\n\nCo-authored-by: Copilot <x@y>"):
            with self.subTest(message=message):
                self.env["MOCK_MESSAGE"] = message
                # The mock uses a default for empty values; whitespace tests stripspace.
                if not message:
                    self.env["MOCK_MESSAGE"] = " \n "
                code, output = self.run_tool("y\nc\n")
                self.assertNotEqual(code, 0, output)
                self.assert_no_commit()

    def test_reject_oversized_diff(self):
        (self.repo / "file.txt").write_text("x" * 61000 + "\n")
        self.git("add", "file.txt")
        code, output = self.run_tool("y\nc\n")
        self.assertNotEqual(code, 0)
        self.assertIn("limit: 60000", output)
        self.assertFalse(Path(self.env["MOCK_MARKER"]).exists())

    def test_edit_and_commit(self):
        self.env["GIT_EDITOR"] = "true"
        code, output = self.run_tool("y\ne\n")
        self.assertEqual(code, 0, output)
        self.assertEqual(self.git("log", "-1", "--format=%B"), "feat: add greeting")


if __name__ == "__main__":
    unittest.main()
