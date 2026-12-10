"""The steps of the tests of ft_printf, and their runs.

run_suite gives, in order: ("step", name) when a step starts, then a
Result for each case. The cases of a step run in parallel chunks; their
results come in the order of the cases. plan() says how many results each
suite will give at most: ("fewer", suite, n) says n of them will not come
(malloc is made to fail only as many times as ft_printf calls it).
"""

import os
from concurrent.futures import ThreadPoolExecutor

from pfmt.cases import (bonus_cases, bonus_info_cases, conversion_cases, info_cases, malloc_cases, random_cases,
	write_failure_cases)
from pfmt.i18n import language, t
from pfmt.judge import Outcome, Result, judge, judge_malloc_failure, judge_write_failure, parse
from pfmt.build import timeout_argument
from pfmt.run import run_program

STEPS = ("conversions", "bonus", "random", "write_failures", "malloc_failures", "info")
RANDOM_COUNT = 300
BONUS_RANDOM_COUNT = 200
# The calls to malloc made to fail in each case, at most.
MALLOC_CALLS = 10
# After this many cases in a row that print too much, the others of their chunk are not run (like the
# --max-timeouts of the test program).
MAX_TOO_LONG = 5
# The most a run of the suite may print, its output and its errors together, in bytes: past it, the test
# program is killed (the comparator keeps the 16 MB of pfmt.compare.MAX_OUTPUT). A chunk prints 94 KB at most on
# 8 workers, a whole step 386 KB on one (the bonus), and the test program prints at most 2 MB a case (1 MB of
# what ft_printf writes, 1 MB of printf): a case alone never reaches it on its standard output. Up to 8 runs
# at once each hold what they read: under a flood of the standard error, 16 MB kept gave the tester 480-540 MB;
# 4 MB, the errors counted but not kept, 136 MB, as much as a good ft_printf.
MAX_OUTPUT = 4 << 20

def steps_to_run(steps, bonus):
	return [step for step in STEPS if (steps is None or step in steps) and (step != "bonus" or bonus)]

def main_cases(seed=42):
	"""The cases of the mandatory part, in the order of their steps: {step: [Case]}."""
	return {"conversions": conversion_cases(), "random": random_cases(seed, RANDOM_COUNT),
		"write_failures": write_failure_cases(), "malloc_failures": malloc_cases(), "info": info_cases()}

def extra_cases(seed=42):
	"""The cases built with the library of the bonus: {step: [Case]}."""
	return {"bonus": bonus_cases() + random_cases(seed + 1, BONUS_RANDOM_COUNT, flags=True, suite="bonus_random"),
		"info": bonus_info_cases()}

def _group(cases):
	"""[(suite, count)] of `cases`, in their order."""
	found = []
	for case in cases:
		if found and found[-1][0] == case.suite:
			found[-1] = (case.suite, found[-1][1] + 1)
		else:
			found.append((case.suite, 1))
	return found

def plan(steps, bonus, seed=42):
	"""[(suite, results)] the steps will give, in order (malloc_failures at most)."""
	main, extra = main_cases(seed), extra_cases(seed)
	found = []
	for step in steps_to_run(steps, bonus):
		if step == "malloc_failures":
			found.append(("malloc_failures", len(main[step]) * MALLOC_CALLS))
		elif step == "info":
			found.append(("info", len(main["info"]) + (len(extra["info"]) if bonus else 0)))
		elif step == "bonus":
			found += _group(extra["bonus"])
		else:
			found += _group(main[step])
	return found

def planned(steps, bonus, seed=42):
	return sum(count for _, count in plan(steps, bonus, seed))

class Program:
	"""The test program of a list of cases, built once (or why it cannot be)."""

	def __init__(self, builder, name, steps, archive):
		self.builder, self.name, self.archive = builder, name, archive
		self.cases, self.ranges = [], {}
		for step, cases in steps.items():
			self.ranges[step] = (len(self.cases), len(self.cases) + len(cases))
			self.cases += cases
		self.built = None

	def get(self):
		if self.built is None:
			self.built = self.builder.build(self.name, self.cases, self.archive)
		return self.built

def run_suite(builder, archive, bonus_archive=None, seed=42, timeout=5, steps=None, workers=None):
	"""Run the steps with the library `archive` (and `bonus_archive` for the bonus)."""
	main = Program(builder, "mandatory", main_cases(seed), archive)
	extra = Program(builder, "bonus", extra_cases(seed), bonus_archive) if bonus_archive else None
	lang = ["--lang", "fr"] if language() == "fr" else []
	workers = workers or min(8, os.cpu_count() or 2)
	seconds = timeout_argument(timeout)

	def outcomes(program, start, end, options=()):
		"""{index: Outcome} of the cases start to end - 1, run in chunks in parallel; or (None, why)."""
		built, error = program.get()
		if built is None:
			return None, error
		size = max(1, -(-(end - start) // workers))
		chunks = [(begin, min(end, begin + size)) for begin in range(start, end, size)]

		def run(chunk):
			"""{index: Outcome} of a chunk. A case that prints too much stops the test program: the cases from it
			run again, and when it is the first of its run, it alone printed too much: it gets too_long."""
			found, (begin, end), in_a_row = {}, chunk, 0
			while begin < end:
				done = run_program(built, [*lang, "--timeout", seconds, *options, "run", str(begin), str(end)],
					timeout=timeout * (end - begin) + 60, max_output=MAX_OUTPUT, keep_errors=False)
				found.update(parse(done.stdout))
				stopped = next((index for index in range(begin, end) if index not in found or not found[index].ended),
					None) if done.too_long else None
				if stopped is None:
					break
				if stopped > begin:
					# Cases ended before it: it runs again, first of its run.
					begin, in_a_row = stopped, 0
					continue
				found[stopped] = Outcome(too_long=done.too_long)
				begin, in_a_row = stopped + 1, in_a_row + 1
				if in_a_row >= MAX_TOO_LONG:
					found.update({index: Outcome(too_long=done.too_long, skipped=True) for index in range(begin, end)})
					break
			return found

		found = {}
		with ThreadPoolExecutor(max_workers=workers) as pool:
			for part in pool.map(run, chunks):
				found.update(part)
		return found, None

	def judged(program, step, judge_one=judge, options=()):
		start, end = program.ranges[step]
		found, error = outcomes(program, start, end, options)
		cases = program.cases[start:end]
		if found is None:
			why = t("the test program does not build: {error}", error=error.splitlines()[-1] if error else "")
			return [Result(case.name, "INFO" if case.info else "CRASH", why) for case in cases]
		return [judge_one(case, found.get(start + offset), timeout) for offset, case in enumerate(cases)]

	def malloc_failures():
		start, end = main.ranges["malloc_failures"]
		found, error = outcomes(main, start, end)
		if found is None:
			return [Result("malloc_failures/build", "CRASH", error or "")], 0
		results = []
		for offset, case in enumerate(main.cases[start:end]):
			index = start + offset
			calls = min(MALLOC_CALLS, (found.get(index).stats if found.get(index) else {}).get("mallocs", 0))
			for call in range(1, calls + 1):
				one, _ = outcomes(main, index, index + 1, ("--fail-malloc", str(call), "--max-timeouts", "0"))
				results.append(judge_malloc_failure(case, one.get(index), call, timeout))
				results[-1].name = f"{case.name}_malloc_{call}"
		if not results:
			results.append(Result("malloc_failures/no_malloc", "INFO", t("ft_printf never calls malloc in these cases")))
		return results, len(results)

	for step in steps_to_run(steps, extra is not None):
		yield ("step", step)
		if step == "malloc_failures":
			results, count = malloc_failures()
			planned_count = len(main.cases[main.ranges[step][0]:main.ranges[step][1]]) * MALLOC_CALLS
			if count < planned_count:
				yield ("fewer", "malloc_failures", planned_count - count)
			yield from results
		elif step == "write_failures":
			yield from judged(main, step, judge_write_failure, ("--fail-write", "0"))
		elif step == "bonus":
			yield from judged(extra, step)
		elif step == "info":
			yield from judged(main, step)
			if extra is not None:
				yield from judged(extra, step)
		else:
			yield from judged(main, step)

def judge_all(builder, archive, **options):
	"""The results only, in a list."""
	return [event for event in run_suite(builder, archive, **options) if isinstance(event, Result)]
