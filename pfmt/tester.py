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

from .i18n import N_, t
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

# What the tests are doing, in the counter (the phase events of engine.test_project).
PHASES = {
	"conversions": N_("conversions"),
	"bonus": N_("bonus"),
	"random": N_("random formats"),
	"write_failures": N_("write() fails"),
	"malloc_failures": N_("malloc() fails"),
	"info": N_("undefined cases"),
}
# The suites of benchmarks, drawn as bars: none here.
BENCHMARKS = ()

# The home screen of the full screen: under the logo, above the folder, and what the list of folders says.
TAGLINE = N_("ft_printf tester")
FOLDER_LABEL = N_("Folder of your ft_printf")
LOOKING = N_("Looking for your ft_printf… {count} found")
NOT_FOUND = N_("No ft_printf found: type its path, or browse from ~/.")
IS_PROJECT = N_("✓ an ft_printf project: Enter tests it")

# The tool the v key opens on a report: its hint at the bottom of the run screen, its binding, its look (in cli/).
TOOL_HINT = N_("compare")
TOOL_BINDING = "Comparator"
TOOL_CSS = "comparator.tcss"

def tool_options(args):
	"""What the tool needs from the command line, given to the full screen (TesterApp(**options)): nothing here."""
	return {}

def open_tool(app, report):
	"""v on a report: the comparator, with the library tested and the cases that failed."""
	from .cli.comparator import ComparatorScreen, failed_cases
	workspace = getattr(report, "workspace", None)
	archive = workspace.root / "mandatory.a" if workspace is not None else None
	if archive is None or not archive.is_file():
		app.notify(t("The comparator needs libftprintf.a built: run the tests first."), severity="warning")
		return
	bonus = workspace.root / "bonus.a"
	app.push_screen(ComparatorScreen(workspace.root / "comparator", archive, bonus if bonus.is_file() else None,
		failed_cases(report)))
