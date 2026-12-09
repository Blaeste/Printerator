"""The project of the student: a copy built with make, its Makefile, its header, the libft, the norm.

The project itself is never touched: everything happens in a copy, made
without what make builds (.o, .a), so that make starts from nothing. Each
check gives OK or KO; WARN (to look at) and SKIP (could not be checked) are
not counted.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pfmt.i18n import t

OK, KO, WARN, SKIP = "OK", "KO", "WARN", "SKIP"
ARCHIVE = "libftprintf.a"
PROTOTYPE = re.compile(r"\bint\s+ft_printf\s*\(\s*const\s+char\s*\*\s*\w*\s*,\s*\.\.\.\s*\)\s*;")
FLAGS = ("-Wall", "-Wextra", "-Werror")
# A compiler at the start of a command (make -n), maybe with its path or version: cc, gcc-12, /usr/bin/clang.
COMPILER = re.compile(r"^\s*(?:@)?((?:\S*/)?(?:cc|gcc|clang|g\+\+|c\+\+)(?:-\d+(?:\.\d+)*)?)\s")
# An optimization in a compile command: -O, -O1 to -O3, -Os, -Og, -Oz, -Ofast (not -O0).
OPTIMIZE = re.compile(r"(?:^|\s)-O(?:[1-9sgz]|fast)?(?=\s|$)")

@dataclass
class Check:
	key: str
	group: str
	label: str
	status: str
	detail: str = ""

@dataclass
class ProjectResult:
	"""The checks, and the libraries built (None when they could not be): by make, and by make bonus."""
	checks: list = field(default_factory=list)
	archive: Path = None
	bonus_archive: Path = None
	on_check: object = None
	# make compiles with -O (_compile_lines): the compiler may then put calloc in the library.
	optimized: bool = False

	def add(self, key, group, label, status, detail=""):
		check = Check(key, group, label, status, detail)
		self.checks.append(check)
		if self.on_check is not None:
			self.on_check(check)
		return check

def _tail(text, lines=12):
	return "\n".join(text.strip().splitlines()[-lines:])

class Workspace:
	"""A copy of the project in a temporary folder."""

	def __init__(self, source):
		self.source = Path(source).resolve()
		self.root = Path(tempfile.mkdtemp(prefix="printerator-"))
		self.path = self.root / (self.source.name or "project")

		def ignore(folder, names):
			return {name for name in names if name == ".git" or name.endswith((".o", ".a"))
				or name.startswith("printerator")}

		shutil.copytree(self.source, self.path, symlinks=True, ignore=ignore)

	def make(self, *args, timeout=300):
		"""Run make in the copy; return (exit code, what it printed). Its messages in English."""
		env = dict(os.environ, LC_ALL="C", LANG="C", MAKEFLAGS="")
		try:
			done = subprocess.run(["make", "-C", str(self.path), *args], capture_output=True, text=True,
				errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
		except subprocess.TimeoutExpired:
			return 124, t("make took more than {seconds} s", seconds=timeout)
		except OSError as error:
			return 127, t("make cannot run: {error}", error=error)
		return done.returncode, done.stdout + done.stderr

	def program(self, name):
		"""The file `name` at the root of the copy, or None."""
		path = self.path / name
		return path if path.is_file() else None

	def keep(self, name, as_name):
		"""A copy of the file `name` of the copy, kept apart (make fclean will not touch it), or None."""
		path = self.program(name)
		if path is None:
			return None
		kept = self.root / as_name
		shutil.copy(path, kept)
		return kept

	def objects(self):
		return sorted(path.relative_to(self.path).as_posix() for path in self.path.rglob("*.o"))

	def stamp(self, name):
		try:
			return (self.path / name).stat().st_mtime_ns
		except OSError:
			return None

	def cleanup(self):
		shutil.rmtree(self.root, ignore_errors=True)

def _makefile(workspace):
	"""The Makefile without its comments, or None."""
	for name in ("Makefile", "makefile", "GNUmakefile"):
		path = workspace.path / name
		if path.is_file():
			lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
			return "\n".join(line.split("#", 1)[0] for line in lines)
	return None

def _has_rule(code, rule):
	return re.search(rf"^(?:[^:=\n]*\s)?{rule}(?:\s[^:=\n]*)?\s*::?(?!=)", code, re.MULTILINE) is not None

def check_project(workspace, norminette="norminette", on_check=None):
	"""Build libftprintf.a in the copy and check the Makefile, the header, the libft and the norm."""
	result = ProjectResult(on_check=on_check)
	make = t("Makefile")
	code = _makefile(workspace)
	if code is None:
		result.add("make.build", make, t("make builds libftprintf.a"), KO, t("no Makefile at the root"))
		_header(workspace, result)
		_readme(workspace, result)
		_norm(workspace, result, norminette)
		return result
	name_ok = re.search(r"^\s*NAME\s*[:?+]?=\s*libftprintf\.a\s*$", code, re.MULTILINE) is not None
	result.add("make.name", make, t("NAME is libftprintf.a"), OK if name_ok else KO,
		"" if name_ok else t("the library must be called libftprintf.a"))
	missing = [rule for rule, pattern in (("$(NAME)", r"(?:\$\(NAME\)|\$\{NAME\}|libftprintf\.a)"), ("all", "all"),
		("clean", "clean"), ("fclean", "fclean"), ("re", "re")) if not _has_rule(code, pattern)]
	result.add("make.rules", make, t("Rules $(NAME), all, clean, fclean, re"), KO if missing else OK,
		t("missing: {rules}", rules=", ".join(missing)) if missing else "")
	status, output = workspace.make()
	built = workspace.program(ARCHIVE)
	if status != 0 or built is None:
		detail = _tail(output) if status != 0 else t("make ends without libftprintf.a at the root")
		result.add("make.build", make, t("make builds libftprintf.a"), KO, detail)
	else:
		result.add("make.build", make, t("make builds libftprintf.a"), OK)
	_compile_lines(workspace, result, make)
	_archiver(workspace, result, make)
	_libft(workspace, result, make)
	if built is not None:
		result.archive = workspace.keep(ARCHIVE, "mandatory.a")
		_relink(workspace, result, make)
		_clean(workspace, result, make)
	# The groups in order: the Makefile above, then the code.
	_header(workspace, result)
	if result.archive is not None:
		_externals(workspace, result, ARCHIVE, "code.externals")
	_bonus(workspace, result, code)
	_readme(workspace, result)
	_norm(workspace, result, norminette)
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
	_, output = workspace.make("-n", "-B", "all")
	uses = re.search(r"make\S*\s+(?:.*\s)?-C\s+\S*libft|cd\s+\S*libft\s*&&\s*\S*make", output) is not None
	result.add("make.libft", group, label, OK if uses else WARN,
		"" if uses else t("the Makefile should build the libft with its own Makefile (make -C libft)"))

def _compile_lines(workspace, result, group):
	"""The compiler and its flags, read from the commands make would run."""
	_, output = workspace.make("-n", "-B", "all")
	lines = [line for line in output.splitlines() if COMPILER.match(line)]
	result.optimized = _optimized(workspace, lines)
	if not lines:
		reason = t("no compile command readable with make -n")
		result.add("make.cc", group, t("Compiled with cc"), SKIP, reason)
		result.add("make.flags", group, t("Flags -Wall -Wextra -Werror"), SKIP, reason)
		return
	compilers = sorted({os.path.basename(COMPILER.match(line).group(1)) for line in lines} - {"cc"})
	result.add("make.cc", group, t("Compiled with cc"), KO if compilers else OK,
		t("the subject asks for cc, the Makefile uses {compilers}", compilers=", ".join(compilers)) if compilers else "")
	compiles = [line for line in lines if " -c " in f" {line} "] or lines
	missing = sorted({flag for line in compiles for flag in FLAGS if flag not in line.split()}, key=FLAGS.index)
	result.add("make.flags", group, t("Flags -Wall -Wextra -Werror"), KO if missing else OK,
		t("missing: {flags}", flags=" ".join(missing)) if missing else "")

def _optimized(workspace, lines):
	"""Whether make compiles with -O: in its commands (lines), or in those of the libft (make -C libft
	without $(MAKE) does not show them with make -n)."""
	if any(OPTIMIZE.search(line) for line in lines):
		return True
	if not (workspace.path / "libft").is_dir():
		return False
	_, output = workspace.make("-n", "-B", "-C", "libft")
	return any(OPTIMIZE.search(line) for line in output.splitlines() if COMPILER.match(line))

def _relink(workspace, result, group):
	before = workspace.stamp(ARCHIVE)
	_, output = workspace.make()
	relinked = workspace.stamp(ARCHIVE) != before or any(COMPILER.match(line) or re.match(r"^\s*@?ar\s", line)
		for line in output.splitlines())
	result.add("make.relink", group, t("No relink"), KO if relinked else OK,
		t("a second make builds again although nothing changed") if relinked else "")

def _clean(workspace, result, group):
	problems = []
	if workspace.make("clean")[0] != 0:
		problems.append(t("make clean fails"))
	left = workspace.objects()
	if left:
		problems.append(t("{count} .o file(s) left, like {file}", count=len(left), file=left[0]))
	if workspace.program(ARCHIVE) is None:
		problems.append(t("clean must keep libftprintf.a"))
	result.add("make.clean", group, t("clean removes the .o files and keeps libftprintf.a"), KO if problems else OK,
		"\n".join(problems))
	problems = []
	if workspace.make("fclean")[0] != 0:
		problems.append(t("make fclean fails"))
	if workspace.stamp(ARCHIVE) is not None:
		problems.append(t("libftprintf.a still there"))
	if workspace.objects():
		problems.append(t(".o files still there"))
	result.add("make.fclean", group, t("fclean removes libftprintf.a and the .o files"), KO if problems else OK,
		"\n".join(problems))
	status, output = workspace.make("re")
	rebuilt = status == 0 and workspace.program(ARCHIVE) is not None
	result.add("make.re", group, t("re builds libftprintf.a again"), OK if rebuilt else KO,
		"" if rebuilt else _tail(output))
	if not rebuilt:
		workspace.make()

def _bonus(workspace, result, code):
	group = t("Bonus")
	label = t("make bonus builds libftprintf.a")
	if not _has_rule(code, "bonus"):
		result.add("bonus.build", group, label, SKIP, t("no bonus rule"))
		return
	status, output = workspace.make("bonus")
	built = workspace.program(ARCHIVE)
	if status != 0 or built is None:
		result.add("bonus.build", group, label, KO,
			_tail(output) if status != 0 else t("make bonus ends without libftprintf.a at the root"))
		return
	result.add("bonus.build", group, label, OK)
	_externals(workspace, result, ARCHIVE, "bonus.externals", group)
	result.bonus_archive = workspace.keep(ARCHIVE, "bonus.a")

# The functions of the libc the subject allows (va_start and the others are builtins: no symbol), and
# those the compiler adds.
ALLOWED = {"write", "malloc", "free"}
RUNTIME = {"__stack_chk_fail", "__stack_chk_guard", "_GLOBAL_OFFSET_TABLE_", "__gmon_start__", "dyld_stub_binder"}
# A compiler may turn a loop into one of these: a warning, not an error.
BUILTINS = {"memset", "memcpy", "memmove", "memcmp", "strlen", "bzero"}
# gcc -O2 turns a malloc followed by a loop of zeros (an ft_calloc) into calloc: a warning too, but only
# when make compiles with -O; without, the call to calloc is the student's.
OPTIMIZED_BUILTINS = {"calloc"}

def _nm(*args, cwd=None):
	"""The lines of nm, or None when it cannot run."""
	try:
		done = subprocess.run(["nm", *args], capture_output=True, text=True, errors="replace", timeout=60, cwd=cwd)
	except (OSError, subprocess.TimeoutExpired):
		return None
	return done.stdout.splitlines() if done.returncode == 0 else None

def _symbol(name):
	"""A name of nm without its version (write@GLIBC_2.2.5) nor the _ macOS puts before it."""
	name = name.split("@")[0]
	return name[1:] if sys.platform == "darwin" and name.startswith("_") else name

def _externals(workspace, result, archive, key, group=None):
	"""Only write, malloc and free from the libc: what the objects of the library use without defining it."""
	group = group or t("Code")
	label = t("Only write, malloc and free from the libc")
	lines = _nm(str(workspace.path / archive))
	if lines is None:
		result.add(key, group, label, SKIP, t("nm cannot read {archive}", archive=archive))
		return
	symbols = [(parts[-2], _symbol(parts[-1])) for parts in (line.split() for line in lines)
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
	_, output = workspace.make("-n", "-B", "all")
	lines = output.splitlines()
	if any(re.search(r"(^|[\s/@])libtool\s", line) for line in lines):
		result.add("make.ar", group, label, KO, t("the subject forbids libtool"))
	elif any(re.match(r"^\s*@?(?:\S*/)?ar\s", line) for line in lines):
		result.add("make.ar", group, label, OK)
	else:
		result.add("make.ar", group, label, SKIP, t("no ar command readable with make -n"))

# The first line the README must have, with the logins.
FIRST_LINE = re.compile(r"^(\*|_)This project has been created as part of the 42 curriculum by (?P<logins>[^*_]+?)\.?\1\.?\s*$")
AI_WORDS = re.compile(r"\b(AI|IA|LLM|ChatGPT|GPT|Claude|Copilot|Gemini)\b|artificial intelligence|intelligence artificielle",
	re.IGNORECASE)

def _readme_sections(text):
	"""[(title, content)] for the titles with # and the underlined ones."""
	sections, title, body = [], None, []
	lines = text.splitlines()
	for number, line in enumerate(lines):
		underlined = number + 1 < len(lines) and re.match(r"^\s*(=+|-+)\s*$", lines[number + 1]) and line.strip()
		heading = re.match(r"^\s*#{1,6}\s+(.*)$", line)
		if heading or underlined:
			if title is not None:
				sections.append((title, "\n".join(body)))
			title, body = (heading.group(1) if heading else line).strip(), []
		elif not re.match(r"^\s*(=+|-+)\s*$", line):
			body.append(line)
	if title is not None:
		sections.append((title, "\n".join(body)))
	return sections

def _readme(workspace, result):
	"""The README the subject asks for: its first line, its sections, AI, the algorithm and the data structure."""
	group = "README"
	path = next((workspace.path / name for name in ("README.md", "readme.md", "Readme.md")
		if (workspace.path / name).is_file()), None)
	if path is None:
		result.add("readme.exists", group, t("README.md at the root"), KO, t("no README.md"))
		return
	result.add("readme.exists", group, t("README.md at the root"), OK)
	text = path.read_text(encoding="utf-8", errors="replace")
	first = FIRST_LINE.match(text.splitlines()[0] if text.strip() else "")
	result.add("readme.first_line", group, t("First line in italics with the login"), OK if first else KO,
		"" if first else t("expected: {line}", line="*This project has been created as part of the 42 curriculum by <login>.*"))
	sections = _readme_sections(text)
	titles = [title for title, _ in sections]
	absent = [name for name, pattern in (("Description", r"description"), ("Instructions", r"instructions?"),
		("Resources", r"res+ources?")) if not any(re.search(pattern, title, re.IGNORECASE) for title in titles)]
	result.add("readme.sections", group, t("Sections Description, Instructions, Resources"), KO if absent else OK,
		t("missing: {sections}", sections=", ".join(absent)) if absent else "")
	resources = "\n".join(body for title, body in sections if re.search(r"res+ources?", title, re.IGNORECASE))
	result.add("readme.ai", group, t("Use of AI said in Resources"), OK if AI_WORDS.search(resources) else WARN,
		"" if AI_WORDS.search(resources) else t("the subject asks for which tasks and which parts AI was used"))
	explained = (re.search(r"algorithm|algorithme", text, re.IGNORECASE)
		and re.search(r"data structure|structure de donn", text, re.IGNORECASE))
	result.add("readme.algorithm", group, t("The algorithm and the data structure explained"), OK if explained else WARN,
		"" if explained else t("the subject asks for the algorithm and the data structure chosen, and why"))

# What would make git read another repository than the one of the folder (set in a git hook, say).
GIT_REDIRECTS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")

def _pushed(folder, depth=0):
	"""The files git would push from `folder`, relative to it: tracked, or untracked and not ignored, with those
	of its submodules; None when git cannot tell (no git, not in a repository, unsafe, nothing listed)."""
	env = {key: value for key, value in os.environ.items() if key not in GIT_REDIRECTS}
	env.update(LC_ALL="C", LANG="C", GIT_OPTIONAL_LOCKS="0")
	try:
		done = subprocess.run(["git", "-C", str(folder), "ls-files", "-co", "--exclude-standard", "-z", "--", "."],
			capture_output=True, timeout=60, env=env, stdin=subprocess.DEVNULL)
	except (OSError, subprocess.TimeoutExpired):
		return None
	names = [os.fsdecode(name) for name in done.stdout.split(b"\0") if name]
	if done.returncode != 0 or not names:
		return None
	files = []
	for name in names:
		path = folder / name
		if name.endswith("/"):
			# A repository inside, never added (a tester cloned there): git would not push its files.
			continue
		if path.is_dir() and not path.is_symlink():
			# A submodule: its own files.
			inner = _pushed(path, depth + 1) if depth < 8 else None
			files += [f"{name}/{inner_name}" for inner_name in inner or ()]
		else:
			files.append(name)
	return files

def _norm(workspace, result, norminette):
	group = t("Norm")
	command = shutil.which(norminette) or (norminette if os.access(norminette, os.X_OK) else None)
	if command is None:
		result.add("norm", group, t("Norminette on the .c and .h files"), SKIP, t("norminette not found"))
		return
	# At 42 the norm is checked on the repository pushed: in a git repository, only what git would push.
	pushed = _pushed(workspace.source)
	if pushed is None:
		label = t("Norminette on all the .c and .h files")
		paths = (path.relative_to(workspace.path) for path in workspace.path.rglob("*"))
	else:
		label = t("Norminette on the .c and .h files git would push")
		paths = (Path(name) for name in pushed)
	# Only what was copied: never a file deleted since, nor a dot folder.
	files = sorted({str(workspace.path / path) for path in paths if path.suffix in (".c", ".h")
		and not any(part.startswith(".") for part in path.parts) and (workspace.path / path).is_file()})
	if not files:
		result.add("norm", group, label, SKIP, t("no file to check"))
		return
	try:
		done = subprocess.run([command, *files], capture_output=True, text=True, errors="replace", timeout=120,
			cwd=workspace.path)
	except (OSError, subprocess.TimeoutExpired) as error:
		result.add("norm", group, label, SKIP, t("cannot run it: {error}", error=error))
		return
	output = done.stdout.replace(str(workspace.path) + "/", "")
	errors = [line for line in output.splitlines() if "Error" in line]
	if done.returncode == 0 and not errors:
		result.add("norm", group, label, OK)
	else:
		result.add("norm", group, label, KO, _tail("\n".join(errors) or output, 15))
