import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="git-friendly-install-test-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        mock_bin = self.home / "mock-bin"
        mock_bin.mkdir()
        mock = mock_bin / "curl"
        mock.write_text(
            "#!/bin/sh\n"
            'while [ "$#" -gt 0 ]; do\n'
            '  if [ "$1" = -o ]; then cp "$MOCK_SOURCE" "$2"; exit; fi\n'
            '  shift\n'
            'done\n'
            "exit 1\n"
        )
        mock.chmod(0o700)
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(mock_bin) + ":" + os.environ["PATH"],
                        MOCK_SOURCE=str(ROOT / "bin/git-friendly"),
                        GIT_CONFIG_NOSYSTEM="1")
        self.env.pop("GIT_CONFIG_GLOBAL", None)

    def git(self, *args):
        return subprocess.check_output(["git", *args], env=self.env, text=True).strip()

    def install(self):
        return subprocess.run(["sh", str(ROOT / "install.sh")], env=self.env,
                              capture_output=True, text=True)

    def test_install_and_update(self):
        for _ in range(2):
            result = self.install()
            self.assertEqual(result.returncode, 0, result.stderr)
        target = self.home / ".local/bin/git-friendly"
        self.assertEqual(target.read_bytes(), (ROOT / "bin/git-friendly").read_bytes())
        self.assertTrue(os.access(target, os.X_OK))
        self.assertEqual(self.git("config", "--global", "--get", "alias.friendly"),
                         f'!"{target}"')
        result = subprocess.run(["git", "friendly", "-h"], env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage: git friendly", result.stdout)

    def test_preserve_existing_alias(self):
        self.git("config", "--global", "alias.friendly", "status --short")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refusing to overwrite", result.stderr)
        self.assertEqual(self.git("config", "--global", "--get", "alias.friendly"),
                         "status --short")
        self.assertFalse((self.home / ".local/bin/git-friendly").exists())

    def test_invalid_download_preserves_installation(self):
        self.assertEqual(self.install().returncode, 0)
        invalid = self.home / "invalid"
        invalid.write_text("#!/bin/bash\nif\n")
        self.env["MOCK_SOURCE"] = str(invalid)
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.home / ".local/bin/git-friendly").read_bytes(),
                         (ROOT / "bin/git-friendly").read_bytes())
        self.assertFalse(list((self.home / ".local/bin").glob(".git-friendly.*")))


if __name__ == "__main__":
    unittest.main()
