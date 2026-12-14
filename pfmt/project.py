"""The project of the student: a copy built with make, its Makefile, its header, the libft, the norm.

The project itself is never touched: everything happens in a copy, made
without what make builds (.o, .a), so that make starts from nothing. Each
check gives OK or KO; WARN (to look at) and SKIP (could not be checked) are
not counted. The checks every tester has are in the kit's checks.py.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from pfmt.checks import (BUILTINS, KO, OK, SKIP, WARN, ProjectResult as KitResult, clean, compile_lines,
	has_rule, makefile, nm, norm, readme, relink, symbol, tail)
# What the tests, the engine and the comparator import from here.
from pfmt.checks import Check, Workspace  # noqa: F401
from pfmt.i18n import t

ARCHIVE = "libftprintf.a"
PROTOTYPE = re.compile(r"\bint\s+ft_printf\s*\(\s*const\s+char\s*\*\s*\w*\s*,\s*\.\.\.\s*\)\s*;")
# A compile command with -O, -O1 to -O3, -Os, -Og, -Oz or -Ofast (not -O0), even inside an if or after a mkdir: the
# same as Pushterator's.
OPTIMIZED = re.compile(r"(?:^|[\s@/;&|(])(?:cc|gcc|clang)(?:-\d+(?:\.\d+)*)?[ \t](?:[^\n#;&|]*[ \t])?['\"]?"
	r"-O(?:[1-9sgz]|fast)?(?=['\"\s;)]|$)", re.MULTILINE)

@dataclass
class ProjectResult(KitResult):
	"""The checks, and the libraries built (None when they could not be): by make, and by make bonus."""
	archive: Path = None
	bonus_archive: Path = None
	# make compiles with -O (_optimized): the compiler may then put calloc in the library.
	optimized: bool = False

def check_project(workspace, norminette="norminette", on_check=None):
	"""Build libftprintf.a in the copy and check the Makefile, the header, the libft and the norm."""
	result = ProjectResult(on_check=on_check)
	make = t("Makefile")
	code = makefile(workspace)
	if code is None:
		result.add("make.build", make, t("make builds libftprintf.a"), KO, t("no Makefile at the root"))
		_header(workspace, result)
		_readme(workspace, result)
		norm(workspace, result, norminette)
		return result
	name_ok = re.search(r"^\s*NAME\s*[:?+]?=\s*libftprintf\.a\s*$", code, re.MULTILINE) is not None
	result.add("make.name", make, t("NAME is libftprintf.a"), OK if name_ok else KO,
		"" if name_ok else t("the library must be called libftprintf.a"))
	missing = [rule for rule, pattern in (("$(NAME)", r"(?:\$\(NAME\)|\$\{NAME\}|libftprintf\.a)"), ("all", "all"),
		("clean", "clean"), ("fclean", "fclean"), ("re", "re")) if not has_rule(code, pattern)]
	result.add("make.rules", make, t("Rules $(NAME), all, clean, fclean, re"), KO if missing else OK,
		t("missing: {rules}", rules=", ".join(missing)) if missing else "")
	status, output = workspace.make()
	built = workspace.program(ARCHIVE)
	if status != 0 or built is None:
		detail = tail(output) if status != 0 else t("make ends without libftprintf.a at the root")
		result.add("make.build", make, t("make builds libftprintf.a"), KO, detail)
	else:
		result.add("make.build", make, t("make builds libftprintf.a"), OK)
	compile_lines(workspace, result, make)
	result.optimized = _optimized(workspace)
	_archiver(workspace, result, make)
	_libft(workspace, result, make)
	if built is not None:
		result.archive = workspace.keep(ARCHIVE, "mandatory.a")
		relink(workspace, result, make, ARCHIVE, archive=True)
		clean(workspace, result, make, ARCHIVE)
	# The groups in order: the Makefile above, then the code.
	_header(workspace, result)
	if result.archive is not None:
		_externals(workspace, result, ARCHIVE, "code.externals")
	_bonus(workspace, result, code)
	_readme(workspace, result)
	norm(workspace, result, norminette)
	return result

def _header(workspace, result):
	"""ft_printf.h, at the root or in a folder, with the prototype of ft_printf."""
	group, label = t("Code"), t("ft_printf.h with the prototype of ft_printf")
	headers = sorted(path for path in workspace.path.rglob("ft_printf.h")
		if "libft" not in path.relative_to(workspace.path).parts[:-1])
	if not headers:
		result.add("code.header", group, label, KO, t("no ft_printf.h"))
		return
	text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", headers[0].read_text(encoding="utf-8", errors="replace"), flags=re.DOTALL)
	found = PROTOTYPE.search(text) is not None
	result.add("code.header", group, label, OK if found else KO,
		"" if found else t("expected: {prototype}", prototype="int ft_printf(const char *, ...);"))

def _libft(workspace, result, group):
	"""The libft, when there is one: in a libft folder, with its Makefile, built by it."""
	label = t("The libft in libft/, built with its Makefile")
	folder = workspace.path / "libft"
	if not folder.is_dir():
		elsewhere = [path.relative_to(workspace.path).as_posix() for path in workspace.path.rglob("libft.h")]
		if elsewhere:
			result.add("make.libft", group, label, KO, t("a libft outside libft/: {files}", files=", ".join(elsewhere)))
		else:
			result.add("make.libft", group, label, SKIP, t("no libft"))
		return
	if not any((folder / name).is_file() for name in ("Makefile", "makefile")):
		result.add("make.libft", group, label, KO, t("libft/ has no Makefile"))
		return
	_, output = workspace.dry_run("all")
	uses = re.search(r"make\S*\s+(?:.*\s)?-C\s+\S*libft|cd\s+\S*libft\s*&&\s*\S*make", output) is not None
	result.add("make.libft", group, label, OK if uses else WARN,
		"" if uses else t("the Makefile should build the libft with its own Makefile (make -C libft)"))

def _optimized(workspace):
	"""Whether make compiles with -O: in its commands, or in those of the libft (make -C libft without
	$(MAKE) does not show them with make -n). A libft/ that is a link out of the project is not read."""
	if _compiles_with_o(workspace.dry_run("all")[1]):
		return True
	folder = workspace.path / "libft"
	if not folder.is_dir() or not folder.resolve().is_relative_to(workspace.path.resolve()):
		return False
	return _compiles_with_o(workspace.dry_run("-C", "libft")[1])

def _compiles_with_o(output):
	"""Whether a compile command that make printed has -O; a command may go on after a backslash."""
	return OPTIMIZED.search(output.replace("\\\n", " ")) is not None

def _bonus(workspace, result, code):
	group = t("Bonus")
	label = t("make bonus builds libftprintf.a")
	if not has_rule(code, "bonus"):
		result.add("bonus.build", group, label, SKIP, t("no bonus rule"))
		return
	status, output = workspace.make("bonus")
	built = workspace.program(ARCHIVE)
	if status != 0 or built is None:
		result.add("bonus.build", group, label, KO,
			tail(output) if status != 0 else t("make bonus ends without libftprintf.a at the root"))
		return
	result.add("bonus.build", group, label, OK)
	_externals(workspace, result, ARCHIVE, "bonus.externals", group)
	result.bonus_archive = workspace.keep(ARCHIVE, "bonus.a")

# The functions of the libc the subject allows (va_start and the others are builtins: no symbol), and
# those the compiler adds.
ALLOWED = {"write", "malloc", "free"}
RUNTIME = {"__stack_chk_fail", "__stack_chk_guard", "_GLOBAL_OFFSET_TABLE_", "__gmon_start__", "dyld_stub_binder"}
# gcc -O2 turns a malloc followed by a loop of zeros (an ft_calloc) into calloc: a warning too, but only
# when make compiles with -O; without, the call to calloc is the student's.
OPTIMIZED_BUILTINS = {"calloc"}

def _externals(workspace, result, archive, key, group=None):
	"""Only write, malloc and free from the libc: what the objects of the library use without defining it."""
	group = group or t("Code")
	label = t("Only write, malloc and free from the libc")
	lines = nm(str(workspace.path / archive))
	if lines is None:
		result.add(key, group, label, SKIP, t("nm cannot read {archive}", archive=archive))
		return
	symbols = [(parts[-2], symbol(parts[-1])) for parts in (line.split() for line in lines)
		if len(parts) >= 2 and len(parts[-2]) == 1]
	defined = {name for kind, name in symbols if kind != "U"}
	used = {name for kind, name in symbols if kind == "U"} - defined - RUNTIME - ALLOWED
	by_compiler = BUILTINS | (OPTIMIZED_BUILTINS if result.optimized else set())
	forbidden, builtins = sorted(used - by_compiler), sorted(used & by_compiler)
	if forbidden:
		result.add(key, group, label, KO, t("not allowed: {names}", names=", ".join(forbidden)))
	elif builtins:
		result.add(key, group, label, WARN, t("{names}: maybe put there by the compiler", names=", ".join(builtins)))
	else:
		result.add(key, group, label, OK)

def _archiver(workspace, result, group):
	"""The library made with ar; libtool is forbidden."""
	label = t("The library made with ar, not libtool")
	_, output = workspace.dry_run("all")
	lines = output.splitlines()
	if any(re.search(r"(^|[\s/@])libtool\s", line) for line in lines):
		result.add("make.ar", group, label, KO, t("the subject forbids libtool"))
	elif any(re.match(r"^\s*@?(?:\S*/)?ar\s", line) for line in lines):
		result.add("make.ar", group, label, OK)
	else:
		result.add("make.ar", group, label, SKIP, t("no ar command readable with make -n"))

def _readme(workspace, result):
	"""The README the subject asks for (checks.readme), then the algorithm and the data structure."""
	text = readme(workspace, result)
	if text is None:
		return
	explained = (re.search(r"algorithm|algorithme", text, re.IGNORECASE)
		and re.search(r"data structure|structure de donn", text, re.IGNORECASE))
	result.add("readme.algorithm", "README", t("The algorithm and the data structure explained"),
		OK if explained else WARN,
		"" if explained else t("the subject asks for the algorithm and the data structure chosen, and why"))
