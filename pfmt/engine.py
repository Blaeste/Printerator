"""The whole run of Printerator: the project, then the tests.

test_project gives a Report. on_event(kind, data), when given, is called
as things happen, with the events of --stream: start, step (subject: the
project; tests), check, plan (the number of runs to come and the rows of
the panel; it may come again, smaller), phase (lines, limits... : what the
tests are doing), test, error.
"""

from pathlib import Path

from pfmt import NAME, __version__
from pfmt.build import Builder
from pfmt.i18n import language, t
from pfmt.judge import Result
from pfmt.names import suite_rows
from pfmt.project import Workspace, check_project
from pfmt.report import Report, check_dict, fail, plan_dict, test_dict
from pfmt.suite import plan, run_suite

def test_project(source, seed=42, timeout=5, norminette="norminette", steps=None, on_event=None, keep=False,
		workers=None):
	"""Test the ft_printf of the folder `source`."""
	emit = on_event or (lambda kind, data: None)
	source = Path(source).expanduser()
	report = Report(project=source, seed=seed)
	emit("start", {"tester": NAME, "version": __version__, "lang": language()})
	if not source.is_dir():
		return fail(report, emit, t("Folder not found: {path}", path=source), "")
	workspace = Workspace(source)
	try:
		emit("step", {"step": "subject"})
		project = check_project(workspace, norminette, on_check=lambda check: emit("check", check_dict(check)))
		report.checks = project.checks
		if project.archive is None:
			build = next((check for check in project.checks if check.key == "make.build"), None)
			return fail(report, emit, t("make does not build libftprintf.a: the tests cannot run."),
				build.detail if build else "")
		builder = Builder(workspace.root / "build")
		bonus = project.bonus_archive
		if bonus is None:
			report.notes.append(t("No bonus rule (or make bonus fails): the bonus is not tested."))
		suites = plan(steps, bonus is not None, seed)
		report.suites = suite_rows(suites)
		emit("plan", plan_dict(suites, report.suites))
		emit("step", {"step": "tests"})
		for event in run_suite(builder, project.archive, bonus, seed=seed, timeout=timeout, steps=steps,
				workers=workers):
			if isinstance(event, Result):
				report.results.append(event)
				emit("test", test_dict(event))
			elif event[0] == "fewer":
				suites = [(key, count - event[2] if key == event[1] else count) for key, count in suites]
				report.suites = suite_rows(suites)
				emit("plan", plan_dict(suites, report.suites))
			else:
				emit("phase", {"phase": event[1]})
		return report
	finally:
		if keep:
			report.workspace = workspace
		else:
			workspace.cleanup()
