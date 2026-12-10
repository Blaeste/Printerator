"""The steps of Printerator, with the fake ft_printf of tests/fakes (vsnprintf: it can never be handed in)."""

import collections
import os
import re
import resource
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pfmt.compare
import pfmt.run
import pfmt.suite
from pfmt.build import Builder
from pfmt.cases import Case, bonus_cases, bonus_info_cases, c_string, conversion_cases, random_cases
from pfmt.judge import Outcome, judge, parse
from pfmt.run import too_long_text
from pfmt.suite import MALLOC_CALLS, judge_all, plan, planned, run_suite
from tests.fakes import build_fake

# A conversion of a format: its flags, width, precision (None without one) and letter.
SPEC = re.compile(r"%([-0# +]*)(\d*)(\.\d*)?([cspdiuxX%])")

def conversions(case):
	"""(letter, precision or None, argument) for each conversion of `case`; %% takes no argument."""
	args = iter(case.args)
	found = []
	for match in SPEC.finditer(case.fmt):
		if match.group(4) == "%":
			continue
		precision = match.group(3)
		found.append((match.group(4), None if precision is None else int(precision[1:] or 0), next(args)))
	return found

def null_with_a_short_precision(case):
	"""True when `case` gives NULL to a %s with a precision under 6: printf prints "", C leaves it undefined."""
	return any(letter == "s" and arg == "(char *)NULL" and precision is not None and precision < 6
		for letter, precision, arg in conversions(case))

def running(folder):
	"""The processes that still run a program of `folder` (a zombie has ended)."""
	found, folder = [], Path(folder).resolve()
	for entry in Path("/proc").iterdir():
		try:
			if entry.name.isdigit() and Path(os.readlink(entry / "exe")).is_relative_to(folder):
				found.append(int(entry.name))
		except OSError:
			pass
	return found

class SuiteTestCase(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	def results(self, mode="good", steps=None, bonus=False, timeout=5):
		archive = build_fake(self.folder / mode, mode)
		builder = Builder(self.folder / mode / "build")
		return {r.name: r for r in judge_all(builder, archive, bonus_archive=archive if bonus else None, steps=steps,
			timeout=timeout)}

	def statuses(self, results, suite):
		return collections.Counter(r.status for name, r in results.items() if name.split("/")[0] == suite)

class TestTheParts(unittest.TestCase):

	def test_c_strings(self):
		self.assertEqual(c_string('a"b\\c\n'), '"a\\"b\\\\c\\012"')
		self.assertEqual(c_string("?1"), '"\\0771"')

	def test_the_events_of_the_program(self):
		out = parse(b"G 0 3 3\nabc\nE 0 2 2\nab\nS 0 mallocs=1 writes=2\nK 1 SIGSEGV\nT 2\nM 3 L 1 block(s) not freed\n")
		self.assertEqual(out[0].got, (3, b"abc"))
		self.assertEqual(out[0].expected, (2, b"ab"))
		self.assertEqual(out[0].stats, {"mallocs": 1, "writes": 2})
		self.assertEqual(out[1].signal, "SIGSEGV")
		self.assertTrue(out[2].timed_out)
		self.assertEqual(out[3].memory, ("L", "1 block(s) not freed"))

	def test_a_wrong_output_and_a_wrong_return(self):
		case = Case("d/x", "%d", ("42",))
		self.assertEqual(judge(case, Outcome(got=(2, b"42"), expected=(2, b"42"))).status, "PASS")
		wrong = judge(case, Outcome(got=(3, b"42"), expected=(2, b"42")))
		self.assertEqual(wrong.status, "FAIL")
		self.assertIn("returns 3: 2 expected", wrong.detail)
		self.assertIn("printf: '42'", judge(case, Outcome(got=(2, b"4"), expected=(2, b"42"))).detail)

	def test_the_plan(self):
		self.assertEqual(sum(count for suite, count in plan(["conversions"], False)), len(conversion_cases()))
		self.assertEqual(planned(["bonus"], True), len(bonus_cases()) + 200)
		self.assertEqual(planned(["bonus"], False), 0)
		self.assertEqual(dict(plan(["malloc_failures"], False))["malloc_failures"], 4 * MALLOC_CALLS)

	def test_the_bonus_cases_use_only_defined_flags(self):
		for case in bonus_cases():
			conversion = case.fmt[-2]
			self.assertFalse("#" in case.fmt and conversion not in "xX", case.name)
			self.assertFalse("." in case.fmt and conversion in "cp", case.name)
			self.assertFalse(("+" in case.fmt or " " in case.fmt) and conversion not in "di", case.name)

	def test_random_formats_from_a_seed(self):
		self.assertEqual(random_cases(5, 10), random_cases(5, 10))
		self.assertNotEqual(random_cases(5, 10), random_cases(6, 10))

	def test_no_counted_case_gives_null_to_a_short_precision(self):
		"""%.2s of NULL: printf prints "", which C leaves undefined; never counted, in the grid or the random formats."""
		randoms = [case for seed in range(30) for case in random_cases(seed, 200, flags=True, suite="bonus_random")]
		for case in bonus_cases() + randoms + conversion_cases() + random_cases(42, 300):
			self.assertFalse(null_with_a_short_precision(case), case)

	def test_null_keeps_no_precision_and_a_long_one(self):
		formats = {case.fmt for case in bonus_cases() if case.args == ("(char *)NULL",)}
		self.assertTrue({"[%s]", "[%-15s]", "[%.8s]", "[%-6.8s]"} <= formats, formats)
		self.assertFalse({"[%.s]", "[%.0s]", "[%.2s]", "[%-15.2s]"} & formats, formats)
		randoms = [case for seed in range(30) for case in random_cases(seed, 200, flags=True, suite="bonus_random")]
		nulls = [(letter, precision) for case in randoms for letter, precision, arg in conversions(case)
			if letter == "s" and arg == "(char *)NULL"]
		self.assertIn(("s", None), nulls)
		self.assertIn(("s", 8), nulls)

	def test_null_with_a_short_precision_stays_an_info(self):
		shown = [case for case in bonus_info_cases() if null_with_a_short_precision(case)]
		self.assertTrue(shown)
		self.assertTrue(all(case.info for case in shown))

class TestAGoodFake(SuiteTestCase):

	def test_everything_passes(self):
		results = self.results(bonus=True)
		bad = {name: r.detail for name, r in results.items() if r.bad}
		self.assertEqual(bad, {})
		self.assertEqual(self.statuses(results, "write_failures"), {"PASS": 4})
		self.assertEqual(results["malloc_failures/no_malloc"].status, "INFO")
		self.assertTrue(all(r.status == "INFO" for name, r in results.items() if name.startswith("info/")))
		self.assertIn("bonus_x/%-#6.2x 0xabcdef", results)

class TestBrokenFakes(SuiteTestCase):

	def test_null_p_as_0x0(self):
		results = self.results("nil_as_0x0", steps=("conversions",))
		self.assertEqual(results["p/null"].status, "FAIL")
		self.assertIn("printf: '(nil)'", results["p/null"].detail)
		self.assertEqual(results["d/v1_minus_10"].status, "PASS")

	def test_a_return_one_too_many(self):
		results = self.results("one_too_many", steps=("conversions",))
		self.assertEqual(results["c/x"].status, "FAIL")
		self.assertIn("returns 2: 1 expected", results["c/x"].detail)

	def test_leaks(self):
		results = self.results("leaks", steps=("conversions",))
		self.assertEqual(results["c/x"].status, "LEAK")
		self.assertIn("1 block(s) not freed, 16 byte(s)", results["c/x"].detail)

	def test_a_crash_on_null_ends_only_its_case(self):
		results = self.results("crash_on_null", steps=("conversions",))
		self.assertEqual(results["s/null"].status, "CRASH")
		self.assertIn("SIGSEGV", results["s/null"].detail)
		self.assertEqual(results["s/empty"].status, "PASS")

	def test_no_flags_fails_the_bonus_only(self):
		results = self.results("no_flags", steps=("conversions", "bonus"), bonus=True)
		self.assertEqual(self.statuses(results, "d"), {"PASS": 11})
		self.assertEqual(results["bonus_d/%6d 42"].status, "FAIL")
		self.assertIn("printf: '[    42]'", results["bonus_d/%6d 42"].detail)

	def test_a_loop_times_out_then_the_rest_is_not_run(self):
		results = self.results("loops_on_c", steps=("conversions",), timeout=1)
		self.assertEqual(results["c/x"].status, "TIMEOUT")
		self.assertEqual(results["d/v0_0"].status, "PASS")

	def test_a_run_of_the_suite_has_a_smaller_limit_than_the_comparator(self):
		"""8 runs at once: 16 MB each gave the tester 480 MB under a flood."""
		self.assertEqual(pfmt.suite.MAX_OUTPUT, 4 << 20)
		self.assertEqual(pfmt.compare.MAX_OUTPUT, 16 << 20)

	@mock.patch("pfmt.suite.MAX_OUTPUT", 1 << 16)
	def test_a_flood_on_the_standard_error_stops_its_case_only(self):
		archive = build_fake(self.folder / "f", "floods_stderr_on_c")
		builder = Builder(self.folder / "f" / "build")
		runs = []

		def run_program(*args, **options):
			runs.append((options, pfmt.run.run_program(*args, **options)))
			return runs[-1][1]

		with mock.patch("pfmt.suite.run_program", run_program):
			results = {r.name: r for r in judge_all(builder, archive, steps=("conversions",), workers=1)}
		# The limit of the suite, not the 16 MB of the comparator; what flooded the errors is not kept.
		self.assertTrue(all(options["max_output"] == 1 << 16 for options, _ in runs))
		self.assertTrue(any(run.too_long for _, run in runs))
		self.assertTrue(all(run.stderr == b"" for _, run in runs))
		self.assertEqual(results["percent/after_a_space"].status, "PASS")
		self.assertEqual(results["percent/before_c"].status, "FAIL")
		self.assertTrue(results["percent/before_c"].detail.endswith(too_long_text(1 << 16)))
		self.assertEqual(results["percent/three"].status, "PASS")
		self.assertEqual(results["c/x"].status, "FAIL")
		self.assertEqual(results["c/x"].detail, 'ft_printf("%c", \'x\'): ' + too_long_text(1 << 16))
		# 5 cases in a row (percent/then_a_char to c/three) printed too much: the rest of the chunk is not run.
		self.assertEqual(results["c/three"].status, "FAIL")
		self.assertEqual(results["c/between"].status, "FAIL")
		self.assertEqual(results["c/between"].detail, "not run: the cases before it printed more than 65536 bytes each")

	def test_write_errors_ignored(self):
		results = self.results("ignores_write_errors", steps=("write_failures",))
		# The empty format writes nothing: nothing fails, 0 is right.
		self.assertEqual(self.statuses(results, "write_failures"), {"WARN": 3, "PASS": 1})
		self.assertEqual(results["write_failures/empty"].status, "PASS")
		self.assertIn("printf returns -1", results["write_failures/text"].detail)

	def test_a_child_that_spins_on_failed_writes_is_stopped(self):
		"""A process ft_printf forks gets no alarm, and its writes made to fail never reach a pipe (no SIGPIPE):
		a limit of CPU time ends it, it holds neither the run nor the machine."""
		start = time.monotonic()
		results = self.results("forks_a_spinner", steps=("write_failures",), timeout=1)
		self.assertLess(time.monotonic() - start, 30)
		self.assertEqual(self.statuses(results, "write_failures"), {"PASS": 4})
		self.assertEqual(running(self.folder), [])

	def test_a_smaller_cpu_limit_of_the_user_is_kept(self):
		"""zsh's `ulimit -t 1` sets the soft limit only, bash's sets both: the case that loops is killed at 1 s of
		CPU time either way, never let run to its timeout and 1 s (the timeout here: 10 s)."""
		archive = build_fake(self.folder / "loops", "loops_on_c")
		case = next(case for case in conversion_cases() if case.name == "c/x")
		program, error = Builder(self.folder / "build").build("cpu", [case], archive)
		self.assertIsNone(error)
		for hard in (resource.getrlimit(resource.RLIMIT_CPU)[1], 1):
			done = subprocess.run([str(program), "--timeout", "10", "run", "0", "1"], capture_output=True, text=True,
				preexec_fn=lambda hard=hard: resource.setrlimit(resource.RLIMIT_CPU, (1, hard)))
			self.assertEqual((done.returncode, done.stdout), (0, "K 0 signal 9\n"), hard)

	def test_each_malloc_made_to_fail(self):
		results = self.results("mallocs", steps=("malloc_failures",))
		self.assertEqual(results["malloc_failures/text_malloc_1"].status, "PASS")
		self.assertEqual(len(results), 4)
		results = self.results("mallocs_unchecked", steps=("malloc_failures",))
		self.assertEqual(results["malloc_failures/text_malloc_1"].status, "CRASH")
		self.assertIn("malloc #1", results["malloc_failures/text_malloc_1"].detail)

	def test_a_timeout_under_one_second_is_refused(self):
		for wrong in (0, -1, 0.5):
			with self.assertRaises(ValueError):
				list(run_suite(Builder(self.folder / "build"), self.folder / "nothing.a", timeout=wrong))

	def test_the_test_program_refuses_a_timeout_under_one_second(self):
		"""alarm(0) would be no timeout at all."""
		archive = build_fake(self.folder / "good", "good")
		program, error = Builder(self.folder / "build").build("timeout", conversion_cases()[:1], archive)
		self.assertIsNone(error)
		for wrong in ("0", "-1", "0.5", "abc", ""):
			done = subprocess.run([str(program), "--timeout", wrong, "run", "0", "1"], capture_output=True, text=True)
			self.assertEqual(done.returncode, 2, wrong)
			self.assertIn("whole seconds, 1 or more", done.stderr)
		done = subprocess.run([str(program), "--timeout", "1", "run", "0", "1"], capture_output=True, text=True)
		self.assertEqual(done.returncode, 0, done.stderr)
		self.assertIn("S 0 ", done.stdout)

	def test_the_fewer_mallocs_said(self):
		archive = build_fake(self.folder / "f", "mallocs")
		events = list(run_suite(Builder(self.folder / "f" / "build"), archive, steps=("malloc_failures",)))
		self.assertIn(("fewer", "malloc_failures", 4 * MALLOC_CALLS - 4), events)

if __name__ == "__main__":
	unittest.main()
