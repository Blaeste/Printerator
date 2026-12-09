"""The fake ft_printf of the tests (tests/fakes/ft_printf.c), set in a project folder with its Makefile.

It formats with vsnprintf, which the subject forbids: it can never be
handed in. make_project(folder, mode) writes the project, broken as `mode`
says; bonus=False leaves the bonus rule out of its Makefile.
"""

import shutil
from pathlib import Path

FAKES = Path(__file__).resolve().parent / "fakes"
MODES = {"good": 0, "nil_as_0x0": 1, "one_too_many": 2, "leaks": 3, "crash_on_null": 4, "no_flags": 5,
	"ignores_write_errors": 6, "mallocs": 7, "mallocs_unchecked": 8, "loops_on_c": 9,
	"floods_stderr_on_c": 10, "forks_a_spinner": 11}

def make_project(folder, mode="good", bonus=True, name="ft_printf"):
	project = Path(folder) / name
	project.mkdir(parents=True)
	for file in ("ft_printf.c", "ft_printf.h", "Makefile"):
		shutil.copy(FAKES / file, project / file)
	(project / "fake_mode.h").write_text(f"#define FAKE_MODE {MODES[mode]}\n")
	if not bonus:
		makefile = (project / "Makefile").read_text().replace("bonus: all\n\n", "").replace("all bonus", "all")
		(project / "Makefile").write_text(makefile)
	return project

def build_fake(folder, mode="good", bonus=True):
	"""The project of `mode` built with its Makefile: the path of its libftprintf.a."""
	import subprocess
	project = make_project(folder, mode, bonus=bonus)
	subprocess.run(["make", "-s", "-C", str(project)], check=True, capture_output=True)
	return project / "libftprintf.a"
