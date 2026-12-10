"""The comparator: the format cut into pieces, the arguments, each piece run; and its screen."""

import asyncio
import functools
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pfmt.cli  # noqa: F401  (puts vendor/ in Python's path)
from pfmt.build import Builder
from pfmt.compare import compare, split_args, split_format
from pfmt.run import run_program, too_long_text
from tests.fakes import build_fake

def screen_test(method):
	@functools.wraps(method)
	def run(self):
		asyncio.run(method(self))
	return run

class TestThePieces(unittest.TestCase):

	def test_the_format_cut_at_the_conversions(self):
		self.assertEqual(split_format("a%-5.2db%%c%s"), [("a", False), ("%-5.2d", True), ("b", False), ("%%", False),
			("c", False), ("%s", True)])
		self.assertEqual(split_format("abc%"), [("abc", False), ("%", False)])

	def test_the_arguments_cut_at_the_commas(self):
		self.assertEqual(split_args('42, "a, b", \',\', (void *)0x2a, f(1, 2)'),
			["42", '"a, b"', "','", "(void *)0x2a", "f(1, 2)"])
		self.assertEqual(split_args(""), [])
		self.assertEqual(split_args('"say \\"hi\\", now"'), ['"say \\"hi\\", now"'])

class TestAComparison(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	def test_the_piece_that_differs(self):
		archive = build_fake(self.folder / "nil", "nil_as_0x0")
		found = compare(Builder(self.folder / "build"), archive, "%d|%p", ["42", "NULL"])
		self.assertIsNone(found.error)
		self.assertFalse(found.same)
		self.assertEqual(found.whole[1], (6, b"42|0x0"))
		self.assertEqual(found.whole[2], (8, b"42|(nil)"))
		self.assertEqual([(text, got[1] == want[1]) for text, got, want in found.pieces],
			[("%d", True), ("|", True), ("%p", False)])

	def test_arguments_that_do_not_compile_or_are_missing(self):
		archive = build_fake(self.folder / "good", "good")
		builder = Builder(self.folder / "build")
		self.assertIn("1 conversion(s) for 0 argument(s)", compare(builder, archive, "%d", []).error)
		self.assertIn("does not compile", compare(builder, archive, "%d", ["nope("]).error)
		self.assertTrue(compare(builder, archive, "%s!", ['"ok"']).same)

	@mock.patch("pfmt.compare.MAX_OUTPUT", 1 << 16)
	def test_too_much_output(self):
		archive = build_fake(self.folder / "flood", "floods_stderr_on_c")
		with mock.patch("pfmt.compare.run_program", wraps=run_program) as runs:
			found = compare(Builder(self.folder / "build"), archive, "%c", ["'x'"])
		self.assertEqual(found.error, too_long_text(1 << 16))
		# Its errors are never read: not kept.
		self.assertEqual(runs.call_args.kwargs["keep_errors"], False)
		self.assertFalse(found.same)

	def test_a_timeout_under_one_second_is_refused(self):
		archive = build_fake(self.folder / "good", "good")
		with self.assertRaises(ValueError):
			compare(Builder(self.folder / "build"), archive, "%d", ["42"], timeout=0)

class TestTheScreen(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	@screen_test
	async def test_a_format_typed_then_the_cases_that_failed(self):
		from pfmt.cases import Case
		from pfmt.cli.comparator import ComparatorApp, ComparatorScreen
		archive = build_fake(self.folder / "nil", "nil_as_0x0")
		failed = [Case("p/null", "%p", ("NULL",)), Case("c/x", "%c", ("'x'",))]
		app = ComparatorApp(self.folder / "cmp", archive, find=lambda: failed)
		async with app.run_test(size=(120, 40)) as pilot:
			screen = None
			for _ in range(200):
				await pilot.pause(0.05)
				screen = app.screen
				if isinstance(screen, ComparatorScreen) and screen.comparison is not None and screen.cases:
					break
			self.assertIn("printf", str(screen.query_one("#cmp-text").render()))
			await pilot.press("down")
			for _ in range(200):
				await pilot.pause(0.05)
				if screen.comparison.fmt == "%c" and not screen.busy:
					break
			await pilot.press("up")
			for _ in range(200):
				await pilot.pause(0.05)
				if screen.comparison.fmt == "%p" and not screen.busy:
					break
			text = str(screen.query_one("#cmp-text").render())
			self.assertIn("(nil)", text)
			self.assertIn("0x0", text)
			self.assertIn("different", text)
			header = str(screen.query_one("#cmp-header").render())
			self.assertIn("case 1/2 that failed", header)
			self.assertNotIn("looking for", header)
			await pilot.press("escape")
			await pilot.pause()
		self.assertFalse(app.is_running)

	@screen_test
	async def test_no_case_failed_and_the_header_says_so(self):
		from pfmt.cli.comparator import ComparatorApp, ComparatorScreen
		archive = build_fake(self.folder / "good")
		app = ComparatorApp(self.folder / "cmp", archive, find=lambda: [])
		async with app.run_test(size=(120, 40)) as pilot:
			screen = None
			for _ in range(200):
				await pilot.pause(0.05)
				screen = app.screen
				if (isinstance(screen, ComparatorScreen) and screen.comparison is not None and not screen.busy
						and not any(worker.group == "find" and not worker.is_finished for worker in app.workers)):
					break
			header = str(screen.query_one("#cmp-header").render())
			self.assertNotIn("looking for", header)
			self.assertIn("no case failed: type your own", header)
			self.assertEqual(screen.cases, [])
			await pilot.press("escape")
			await pilot.pause()
		self.assertFalse(app.is_running)

if __name__ == "__main__":
	unittest.main()
