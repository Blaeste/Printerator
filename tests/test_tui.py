"""The full screen: the logo and the folder, then the run live, then the report; the visualizer."""

import asyncio
import functools
import tempfile
import threading
import unittest
from pathlib import Path

import pfmt.cli  # noqa: F401  (puts vendor/ in Python's path)
from pfmt.cli.tui import HomeScreen, RunScreen, TesterApp
from pfmt.engine import Report
from pfmt.judge import Result
from pfmt.project import Check
from tests.fakes import make_project
from tests.test_project import GOOD_README

OPTIONS = dict(seed=5, timeout=5, norminette="", steps=("conversions", "write_failures"))

def screen_test(method):
	"""Run an async test with asyncio.run (IsolatedAsyncioTestCase makes textual slow)."""
	@functools.wraps(method)
	def run(self):
		asyncio.run(method(self))
	return run

def log_text(screen):
	return "\n".join(line.text for line in screen.query_one("#log").lines)

def rendered(widget):
	return str(widget.render())

class TuiTestCase(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)
		self.project = make_project(self.folder, "nil_as_0x0")
		(self.project / "README.md").write_text(GOOD_README)
		self.settings = self.folder / "settings.json"

	def app(self, folder=None, run=None, options=OPTIONS):
		app = TesterApp(options, folder=folder, projects_root=self.folder, settings=self.settings, run=run)
		app.animation_level = "none"
		return app

	async def wait(self, pilot, condition, what, tries=400):
		for _ in range(tries):
			await pilot.pause(0.05)
			if condition():
				return
		self.fail(f"never: {what}")

	async def wait_report(self, pilot):
		await self.wait(pilot, lambda: isinstance(pilot.app.screen, RunScreen) and not pilot.app.screen.busy
			and pilot.app.screen.report is not None, "the report")
		return pilot.app.screen

class TestHome(TuiTestCase):

	@screen_test
	async def test_the_logo_and_the_project_found(self):
		app = self.app()
		async with app.run_test(size=(110, 40)) as pilot:
			screen = app.screen
			self.assertIsInstance(screen, HomeScreen)
			self.assertTrue(screen.query(".logo"))
			await self.wait(pilot, lambda: any(path == self.project for _, path in screen.entry_labels()), "found")

	@screen_test
	async def test_the_disclaimer_at_the_bottom(self):
		app = self.app()
		async with app.run_test(size=(110, 40)) as pilot:
			await pilot.pause()
			self.assertIn("not an oracle", rendered(app.screen.query_one(".disclaimer")))

	@screen_test
	async def test_escape_quits(self):
		app = self.app()
		async with app.run_test(size=(110, 40)) as pilot:
			await pilot.press("escape")
			await pilot.pause()
		self.assertFalse(app.is_running)

class TestTheRun(TuiTestCase):

	@screen_test
	async def test_the_project_chosen_runs_then_the_report(self):
		app = self.app()
		async with app.run_test(size=(110, 40)) as pilot:
			screen = app.screen
			await self.wait(pilot, lambda: any(path == self.project for _, path in screen.entry_labels()), "found")
			await pilot.press("down", "enter")
			run = await self.wait_report(pilot)
			text = log_text(run)
			self.assertIn("write() fails", text)
			self.assertIn("ft_printf.h with the prototype of ft_printf", text)
			self.assertIn("✗ KO", rendered(run.query_one("#header")))
			self.assertEqual(run.query_one("#header").border_title, " 42pal · printerator ")
			panel = rendered(run.query_one("#suites"))
			self.assertIn("Conversions", panel)
			self.assertIn("The other tests", panel)

	@screen_test
	async def test_a_folder_given_runs_at_once_and_is_kept(self):
		app = self.app(folder=self.project)
		async with app.run_test(size=(110, 40)) as pilot:
			await self.wait_report(pilot)
		from pfmt.find import last_project
		self.assertEqual(last_project(self.settings), str(self.project))

	@screen_test
	async def test_r_runs_again_and_f_chooses_another_folder(self):
		app = self.app(folder=self.project)
		async with app.run_test(size=(110, 40)) as pilot:
			run = await self.wait_report(pilot)
			first = run.report
			await pilot.press("r")
			await self.wait(pilot, lambda: run.report is not first and not run.busy, "again")
			await pilot.press("f")
			await pilot.pause()
			self.assertIsInstance(app.screen, HomeScreen)

class TestLive(TuiTestCase):

	@screen_test
	async def test_what_comes_shows_at_once(self):
		release = threading.Event()
		self.addCleanup(release.set)

		def run(folder, on_event):
			on_event("start", {"tester": "printerator", "version": "1", "lang": "en"})
			on_event("step", {"step": "subject"})
			on_event("check", {"key": "code.externals", "group": "Code", "label": "Only write, malloc and free",
				"status": "KO", "detail": "not allowed: vsnprintf"})
			on_event("plan", {"tests": 4, "suites": [{"key": "p", "name": "%p", "group": "Conversions",
				"label": "%p", "tests": 4}]})
			on_event("step", {"step": "tests"})
			on_event("phase", {"phase": "conversions"})
			on_event("test", {"name": "p/small", "status": "PASS", "detail": "'0x1'", "ms": 1})
			on_event("test", {"name": "p/null", "status": "FAIL", "detail": "printf: '(nil)'", "ms": 1})
			release.wait(10)
			return Report(checks=[Check("code.externals", "Code", "Only write, malloc and free", "KO")],
				results=[Result("p/null", "FAIL", "printf: '(nil)'")], project=folder)

		app = self.app(folder=self.project, run=run)
		async with app.run_test(size=(110, 40)) as pilot:
			await self.wait(pilot, lambda: isinstance(app.screen, RunScreen)
				and "2/4" in rendered(app.screen.query_one("#activity")), "the counter")
			screen = app.screen
			self.assertIn("1 KO", rendered(screen.query_one("#activity")))
			text = log_text(screen)
			self.assertIn("not allowed: vsnprintf", text)
			self.assertIn("printf: '(nil)'", text)
			# The failure live with the name of its suite, like 42pal shows it.
			self.assertIn("%p · null", text)
			self.assertIn("1/2", rendered(screen.query_one("#suites")))
			self.assertTrue(screen.busy)
			release.set()
			await self.wait_report(pilot)

class TestTheComparator(TuiTestCase):

	@screen_test
	async def test_v_compares_the_cases_that_failed(self):
		from pfmt.cli.comparator import ComparatorScreen
		app = self.app(folder=self.project)
		async with app.run_test(size=(120, 40)) as pilot:
			run = await self.wait_report(pilot)
			await pilot.press("v")
			await self.wait(pilot, lambda: isinstance(app.screen, ComparatorScreen) and app.screen.comparison is not None
				and not app.screen.busy, "the comparison")
			screen = app.screen
			self.assertEqual(screen.cases[0].name, "p/null")
			self.assertIn("(nil)", str(screen.query_one("#cmp-text").render()))
			await pilot.press("escape")
			await pilot.pause()
			self.assertIs(app.screen, run)

class TestThePanel(unittest.TestCase):
	"""The panel of the suites: a row a suite, a cell a test; 42pal draws the same from the JSON."""

	def test_the_groups(self):
		from pfmt.cli.display import suites_panel
		from pfmt.names import suite_rows
		text = suites_panel(suite_rows([("c", 9), ("bonus_d", 1280), ("random", 300), ("info", 4)]), {"c": [(True, None), (False, None)]})
		lines = [line.strip() for line in text.plain.splitlines() if line.strip()]
		self.assertEqual([line[:5] for line in lines], ["Conve", "%c ■■", "Bonus", "%d ■■", "The o", "rando"])
		self.assertIn("1/2", lines[1])

class TestTheReport(unittest.TestCase):

	def test_the_disclaimer_at_the_end(self):
		from pfmt.cli.display import report_lines
		self.assertIn("not an oracle", report_lines(Report())[-1].plain)

if __name__ == "__main__":
	unittest.main()
