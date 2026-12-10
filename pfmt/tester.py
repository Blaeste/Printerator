"""What the kit needs to know about Printerator: the project it tests, its texts, its steps, its options, its tool.

The kit is the set of files that are the same in Pushterator, Linerator and
Printerator: each one says so on its first line. Whatever differs between
the testers, they read here, in the tester's own tester.py. The contract,
so that nothing imports in a circle:
- like the rest of the core, the standard library only;
- at its top, this module imports only i18n, and modules of the tester that
  import no kit module other than i18n (here: cases, names); anything else
  is imported inside the function that needs it;
- a kit module imports it at its top (`from . import tester`, or
  `from .. import tester` in cli/) and reads `tester.X` when it runs;
- the kit may also import the tester's names (suite_name, suite_rows) and
  engine (test_project): every tester has them, with that API.
"""

from .i18n import t
from .names import CONVERSIONS, suite_name

# The project of the subject, as the student names it.
PROJECT = "ft_printf"
# The line under the usage of --help.
DESCRIPTION = "A tester of ft_printf."

# What make builds at the root of the project, never copied besides what the kit skips (checks.Workspace):
# libftprintf.a is a .a, already skipped.
BUILT = ()
# The file names that make a folder worth asking looks_like_project (find.iter_projects).
MARKERS = ("Makefile", "makefile")

def looks_like_project(folder):
	"""True when `folder` has a Makefile that speaks of libftprintf."""
	from .find import makefile_mentions
	return makefile_mentions(folder, "libftprintf")

def notes(report):
	"""What the report says besides the tests, in the JSON and at the end of the report: no bonus rule, the conversions that fail."""
	failing = []
	for result in report.results:
		if result.bad and result.suite in CONVERSIONS and result.suite not in failing:
			failing.append(result.suite)
	found = list(report.notes)
	if failing:
		found.append(t("These conversions fail: {suites}", suites=", ".join(suite_name(suite) for suite in failing)))
	return found

def json_extra(report):
	"""What the JSON adds after "tests": nothing here (report is None when the folder is not found)."""
	return {}
