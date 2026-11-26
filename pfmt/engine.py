"""The whole run of Printerator: the project, then the tests.

test_project gives a Report. on_event(kind, data), when given, is called
as things happen, with the events of --stream: start, step (subject: the
project; tests), check, plan (the number of runs to come and the rows of
the panel; it may come again, smaller), phase (lines, limits... : what the
tests are doing), test, error.
"""

from dataclasses import dataclass, field
from pathlib import Path

from pfmt import __version__
from pfmt.build import Builder
from pfmt.i18n import language, t
from pfmt.judge import Result
from pfmt.names import suite_rows
from pfmt.project import Workspace, check_project
from pfmt.suite import plan, run_suite

@dataclass
class Report:
	checks: list = field(default_factory=list)
	results: list = field(default_factory=list)
	# (title, detail) when the tests could not run.
	error: tuple = None
	project: Path = None
	seed: int = 42
	# The copy where the tests were built, kept for the visualizer (keep=True).
	workspace: object = None
	# The rows of the panel: a row a suite (names.suite_rows).
	suites: list = field(default_factory=list)
	# What the report says besides the tests (no bonus rule...).
	notes: list = field(default_factory=list)

	@property
	def conformity_score(self):
		counted = [check for check in self.checks if check.status in ("OK", "KO")]
		return sum(check.status == "OK" for check in counted), len(counted)

	@property
	def test_score(self):
		"""The tests passed out of those counted: an undefined case (INFO) is not; a warning passes."""
		counted = [result for result in self.results if result.status != "INFO"]
		return sum(not result.bad for result in counted), len(counted)

	@property
	def passed(self):
		return (self.error is None and all(check.status != "KO" for check in self.checks)
			and not any(result.bad for result in self.results))

def test_project(source, seed=42, timeout=5, norminette="norminette", steps=None, on_event=None, keep=False,
		workers=None):
	"""Test the ft_printf of the folder `source`."""
	emit = on_event or (lambda kind, data: None)
	source = Path(source).expanduser()
	report = Report(project=source, seed=seed)
	emit("start", {"tester": "printerator", "version": __version__, "lang": language()})
	if not source.is_dir():
		return _fail(report, emit, t("Folder not found: {path}", path=source), "")
	workspace = Workspace(source)
	try:
		emit("step", {"step": "subject"})
		project = check_project(workspace, norminette, on_check=lambda check: emit("check", check_dict(check)))
		report.checks = project.checks
		if project.archive is None:
			build = next((check for check in project.checks if check.key == "make.build"), None)
			return _fail(report, emit, t("make does not build libftprintf.a: the tests cannot run."),
				build.detail if build else "")
		builder = Builder(workspace.root / "build")
		bonus = project.bonus_archive
		if bonus is None:
			report.notes.append(t("No bonus rule (or make bonus fails): the bonus is not tested."))
		suites = plan(steps, bonus is not None, seed)
		report.suites = suite_rows(suites)
		emit("plan", plan_dict(suites))
		emit("step", {"step": "tests"})
		for event in run_suite(builder, project.archive, bonus, seed=seed, timeout=timeout, steps=steps,
				workers=workers):
			if isinstance(event, Result):
				report.results.append(event)
				emit("test", test_dict(event))
			elif event[0] == "fewer":
				suites = [(key, count - event[2] if key == event[1] else count) for key, count in suites]
				report.suites = suite_rows(suites)
				emit("plan", plan_dict(suites))
			else:
				emit("phase", {"phase": event[1]})
		return report
	finally:
		if keep:
			report.workspace = workspace
		else:
			workspace.cleanup()

def _fail(report, emit, title, detail):
	report.error = (title, detail)
	emit("error", {"title": title, "detail": detail})
	return report

def check_dict(check):
	return {"key": check.key, "group": check.group, "label": check.label, "status": check.status,
		"detail": check.detail}

def plan_dict(suites):
	"""The plan event: the number of tests to come, and the rows of the panel."""
	return {"tests": sum(count for _, count in suites), "suites": suite_rows(suites)}

def test_dict(result):
	return {"name": result.name, "status": result.status, "detail": result.detail, "ms": result.ms}
