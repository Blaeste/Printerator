"""The whole run, its JSON for 42pal, its report and the command line, with the fake ft_printf."""

import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from pfmt.engine import test_project
from pfmt.report import Stream, to_dict
from tests.fakes import make_project
from tests.test_project import GOOD_README

ROOT = Path(__file__).resolve().parent.parent

class EngineTestCase(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	def project(self, mode="good", bonus=True):
		project = make_project(self.folder / mode, mode, bonus=bonus)
		(project / "README.md").write_text(GOOD_README)
		return project

class TestTheRun(EngineTestCase):

	def test_the_events_in_order(self):
		events = []
		report = test_project(self.project(), norminette="", steps=("write_failures",),
			on_event=lambda kind, data: events.append((kind, data)))
		kinds = [kind for kind, _ in events]
		self.assertEqual(kinds[0], "start")
		self.assertEqual(events[1], ("step", {"step": "subject"}))
		self.assertLess(kinds.index("plan"), kinds.index("test"))
		plans = [data for kind, data in events if kind == "plan"]
		self.assertEqual(plans[0]["tests"], 4)
		self.assertEqual(plans[0]["suites"], [{"key": "write_failures", "name": "write() fails",
			"group": "The other tests", "label": "write() fails", "tests": 4}])
		self.assertEqual(kinds.count("test"), 4)
		self.assertIsNone(report.error)

	def test_a_folder_that_does_not_exist(self):
		report = test_project(self.folder / "nowhere")
		self.assertIn("Folder not found", report.error[0])

	def test_make_that_fails(self):
		project = self.project()
		(project / "ft_printf.c").write_text("int\tbroken(void)\n{\n\treturn (x);\n}\n")
		report = test_project(project, norminette="")
		self.assertIn("make does not build libftprintf.a", report.error[0])
		self.assertEqual(report.results, [])

	def test_no_bonus_rule_said(self):
		report = test_project(self.project(bonus=False), norminette="", steps=("bonus", "write_failures"))
		self.assertEqual({result.suite for result in report.results}, {"write_failures"})
		self.assertIn("the bonus is not tested", " ".join(to_dict(report)["notes"]))

	def test_the_workspace_kept(self):
		report = test_project(self.project(), norminette="", steps=("write_failures",), keep=True)
		self.addCleanup(report.workspace.cleanup)
		self.assertTrue((report.workspace.root / "mandatory.a").is_file())

class TestTheJson(EngineTestCase):

	def test_format_1_with_the_suites(self):
		report = test_project(self.project("nil_as_0x0"), norminette="", steps=("conversions",))
		data = to_dict(report)
		self.assertEqual((data["format"], data["tester"]), (1, "printerator"))
		self.assertEqual(set(data), {"format", "tester", "version", "lang", "seed", "log", "error", "notes",
			"conformity", "tests", "suites"})
		self.assertTrue(any(test["name"] == "p/null" and test["status"] == "FAIL" for test in data["tests"]))
		self.assertIn("%p", " ".join(data["notes"]))
		self.assertEqual(data["suites"][2], {"key": "c", "name": "%c", "group": "Conversions", "label": "%c",
			"tests": 9})

	def test_the_stream(self):
		out = io.StringIO()
		Stream(out)("plan", {"tests": 3})
		self.assertEqual(json.loads(out.getvalue()), {"event": "plan", "tests": 3})

class TestTheCommandLine(EngineTestCase):

	def run_printerator(self, *args):
		return subprocess.run([str(ROOT / "printerator"), *args], capture_output=True, text=True, cwd="/",
			env={"PATH": "/usr/bin:/bin", "PAL42_LANG": "en", "HOME": str(self.folder)})

	def test_the_plain_report(self):
		done = self.run_printerator(str(self.project()), "--plain", "--no-color", "--no-norm", "--only",
			"conversions,write_failures", "--json", str(self.folder / "out.json"))
		# The fake formats with vsnprintf: the functions it uses fail the project, never the tests.
		self.assertEqual(done.returncode, 1, done.stderr)
		self.assertIn("%c", done.stdout)
		self.assertIn("not an oracle", done.stdout)
		data = json.loads((self.folder / "out.json").read_text())
		self.assertTrue(all(test["status"] in ("PASS", "INFO") for test in data["tests"]), data["tests"][:3])

	def test_the_stream_option(self):
		done = self.run_printerator(str(self.project()), "--stream", "--no-norm", "--only", "write_failures")
		events = [json.loads(line)["event"] for line in done.stdout.splitlines()]
		self.assertEqual(events[0], "start")
		self.assertEqual(events.count("test"), 4)

	def test_a_wrong_folder(self):
		done = self.run_printerator(str(self.folder / "nowhere"), "--plain", "--json", str(self.folder / "out.json"))
		self.assertEqual(done.returncode, 2)

	def test_a_wrong_step(self):
		done = self.run_printerator("--only", "nothing")
		self.assertEqual(done.returncode, 2)
		self.assertIn("unknown step", done.stderr)

if __name__ == "__main__":
	unittest.main()
