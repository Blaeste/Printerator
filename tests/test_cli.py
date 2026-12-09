"""The launcher: ./printerator from any folder, with the system python3."""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "printerator"

class TestLauncher(unittest.TestCase):

	def test_the_version(self):
		from pfmt import __version__
		done = subprocess.run([str(LAUNCHER), "--version"], capture_output=True, text=True, cwd="/")
		self.assertEqual(done.returncode, 0, done.stderr)
		self.assertEqual(done.stdout.strip(), f"printerator {__version__}")

	def test_a_timeout_of_0_is_refused(self):
		"""alarm(0) would be no timeout at all: like Pushterator and Linerator, a usage error."""
		for wrong in ("0", "-3"):
			done = subprocess.run([str(LAUNCHER), "--timeout", wrong, "/nowhere"], capture_output=True, text=True, cwd="/")
			self.assertEqual(done.returncode, 2, done.stderr)
			self.assertIn("--timeout must be positive", done.stderr)
		done = subprocess.run([str(LAUNCHER), "--timeout", "0.5", "/nowhere"], capture_output=True, text=True, cwd="/")
		self.assertEqual(done.returncode, 2, done.stderr)
		self.assertIn("invalid int value", done.stderr)

if __name__ == "__main__":
	unittest.main()
