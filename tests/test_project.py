"""The project: built on a copy with its Makefile, its library, its header, its libft, the README, the norm."""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pfmt.project import Workspace, check_project
from tests.fakes import make_project

GOOD_README = """*This project has been created as part of the 42 curriculum by alice.*

## Description
A printf of my own.

## Instructions
make, then link with libftprintf.a

## Resources
man 3 printf. AI was used to review the README.

## Algorithm and data structure
The format is read once, left to right; each conversion is written as it comes, no buffer: the
data structure is a small struct of the flags of the conversion.
"""

def fake_norminette(folder, output, code):
	path = Path(folder) / "norminette"
	path.write_text(f"#!/bin/sh\necho '{output}'\nexit {code}\n")
	path.chmod(path.stat().st_mode | stat.S_IXUSR)
	return path

class ProjectTestCase(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	def project(self, bonus=True):
		project = make_project(self.folder / "p", bonus=bonus)
		(project / "README.md").write_text(GOOD_README)
		return project

	def checks(self, project, norminette=None):
		workspace = Workspace(project)
		self.addCleanup(workspace.cleanup)
		self.result = check_project(workspace, norminette=norminette or str(self.folder / "none"))
		return {check.key: check for check in self.result.checks}

	def edit(self, project, name, old, new):
		path = project / name
		path.write_text(path.read_text().replace(old, new))

class TestAGoodProject(ProjectTestCase):

	def test_the_makefile_the_library_the_header(self):
		checks = self.checks(self.project())
		for key in ("make.name", "make.rules", "make.build", "make.cc", "make.flags", "make.ar", "make.relink",
				"make.clean", "make.fclean", "make.re", "code.header", "bonus.build", "readme.exists",
				"readme.first_line", "readme.sections", "readme.ai", "readme.algorithm"):
			self.assertEqual(checks[key].status, "OK", (key, checks[key].detail))
		self.assertEqual(checks["make.libft"].status, "SKIP")
		self.assertTrue(self.result.archive.is_file())
		self.assertTrue(self.result.bonus_archive.is_file())

	def test_the_fake_uses_a_forbidden_function(self):
		checks = self.checks(self.project())
		self.assertEqual(checks["code.externals"].status, "KO")
		self.assertIn("vsnprintf", checks["code.externals"].detail)

class TestTheMakefile(ProjectTestCase):

	def test_another_name(self):
		project = self.project()
		self.edit(project, "Makefile", "NAME = libftprintf.a", "NAME = printf.a")
		checks = self.checks(project)
		self.assertEqual(checks["make.name"].status, "KO")
		self.assertEqual(checks["make.build"].status, "KO")
		self.assertIsNone(self.result.archive)

	def test_libtool_is_forbidden(self):
		project = self.project()
		self.edit(project, "Makefile", "\tar rcs $(NAME) $(OBJS)", "\tlibtool -static -o $(NAME) $(OBJS) || ar rcs $(NAME) $(OBJS)")
		self.assertEqual(self.checks(project)["make.ar"].status, "KO")

	def test_a_relink(self):
		project = self.project()
		self.edit(project, "Makefile", "$(NAME): $(OBJS)\n", ".PHONY: $(NAME)\n$(NAME): $(OBJS)\n")
		self.assertEqual(self.checks(project)["make.relink"].status, "KO")

	def test_clean_that_removes_the_library(self):
		project = self.project()
		self.edit(project, "Makefile", "clean:\n\trm -f $(OBJS)", "clean:\n\trm -f $(OBJS) $(NAME)")
		self.assertEqual(self.checks(project)["make.clean"].status, "KO")

	def test_no_bonus_rule(self):
		checks = self.checks(self.project(bonus=False))
		self.assertEqual(checks["bonus.build"].status, "SKIP")
		self.assertIsNone(self.result.bonus_archive)

# The .d files a Makefile includes, made by a rule of their own.
DEPENDENCIES = "\n%.d: %.c\n\t$(CC) -MM $< -o $@\n\n-include $(OBJS:.o=.d)\n"
LIBFT = """OBJS = ft_strlen.o

libft.a: $(OBJS)
\tar rcs $@ $(OBJS)

%.o: %.c %.d
\tcc -Wall -Wextra -Werror -c $< -o $@
""" + DEPENDENCIES.replace("$(CC)", "cc")

class TestTheDependencyFiles(ProjectTestCase):
	"""Reading what make would do writes the .d files again: never in the copy where the second make runs."""

	def with_rule(self):
		"""The project, whose .o depends on a .d that a rule makes."""
		project = self.project()
		self.edit(project, "Makefile", "%.o: %.c ", "%.o: %.c %.d ")
		with (project / "Makefile").open("a") as makefile:
			makefile.write(DEPENDENCIES)
		return project

	def with_libft(self, make):
		"""The project, without any .d, and its libft, built by `make`, whose .o depends on a .d."""
		project = self.project()
		(project / "libft").mkdir()
		(project / "libft" / "Makefile").write_text(LIBFT)
		(project / "libft" / "ft_strlen.c").write_text("int\tft_strlen(const char *s)\n{\n\treturn (s[0] != 0);\n}\n")
		self.edit(project, "Makefile", "all: $(NAME)\n", f"all: library $(NAME)\n\nlibrary:\n\t{make} -C libft\n")
		self.edit(project, "Makefile", ".PHONY: all", ".PHONY: library all")
		return project

	def test_the_o_files_depend_on_the_d_files(self):
		checks = self.checks(self.with_rule())
		for key in ("make.build", "make.cc", "make.flags", "make.ar", "make.relink", "make.clean", "make.fclean", "make.re"):
			self.assertEqual(checks[key].status, "OK", (key, checks[key].detail))

	def test_the_d_files_of_the_libft(self):
		for number, make in enumerate(("make", "$(MAKE)")):
			with self.subTest(make):
				self.folder = self.folder / str(number)
				checks = self.checks(self.with_libft(make))
				for key in ("make.build", "make.libft", "make.relink"):
					self.assertEqual(checks[key].status, "OK", (key, checks[key].detail))

	def test_a_relink_is_still_found(self):
		project = self.with_rule()
		self.edit(project, "Makefile", ".PHONY: all", ".PHONY: ft_printf.d all")
		self.assertEqual(self.checks(project)["make.relink"].status, "KO")

	def test_nothing_changes_in_the_copy_before_the_second_make(self):
		project = self.with_libft("make")
		self.edit(project, "Makefile", "%.o: %.c ", "%.o: %.c %.d ")
		with (project / "Makefile").open("a") as makefile:
			makefile.write(DEPENDENCIES)
		copies, dry_runs = [], []
		real_make = Workspace.make

		def files(workspace):
			return {path.relative_to(workspace.path).as_posix():
				(path.lstat().st_mtime_ns, path.is_file() and path.read_bytes()) for path in workspace.path.rglob("*")}

		def make(workspace, *args, **options):
			if "-n" in args:
				dry_runs.append(workspace.path)
			elif not args:
				# The first make, then the one of the relink check: what is there before it.
				copies.append(files(workspace))
			answer = real_make(workspace, *args, **options)
			if not args:
				copies.append(files(workspace))
			return answer

		with mock.patch.object(Workspace, "make", make):
			workspace = Workspace(project)
			self.addCleanup(workspace.cleanup)
			check_project(workspace, norminette=str(self.folder / "none"))
		before, built, again, after = copies[:4]
		self.assertNotIn("libft/ft_strlen.d", before)
		self.assertIn("libft/ft_strlen.d", built)
		self.assertEqual(again, built)
		self.assertEqual(after, built)
		self.assertTrue(dry_runs)
		self.assertNotIn(workspace.path, dry_runs)

class TestTheHeaderAndTheLibft(ProjectTestCase):

	def test_no_prototype(self):
		project = self.project()
		(project / "ft_printf.h").write_text("#ifndef FT_PRINTF_H\n# define FT_PRINTF_H\n#endif\n")
		project.joinpath("ft_printf.c").write_text(project.joinpath("ft_printf.c").read_text().replace(
			'#include "ft_printf.h"', "int\tft_printf(const char *format, ...);"))
		self.assertEqual(self.checks(project)["code.header"].status, "KO")

	def test_a_header_in_a_folder(self):
		project = self.project()
		(project / "include").mkdir()
		(project / "ft_printf.h").rename(project / "include" / "ft_printf.h")
		self.edit(project, "Makefile", "CFLAGS = -Wall -Wextra -Werror", "CFLAGS = -Wall -Wextra -Werror -I include")
		self.edit(project, "Makefile", "%.o: %.c ft_printf.h fake_mode.h", "%.o: %.c include/ft_printf.h fake_mode.h")
		self.assertEqual(self.checks(project)["code.header"].status, "OK")

	def test_a_libft_without_its_makefile(self):
		project = self.project()
		(project / "libft").mkdir()
		(project / "libft" / "libft.h").write_text("")
		self.assertEqual(self.checks(project)["make.libft"].status, "KO")

	def test_a_libft_built_with_its_makefile(self):
		project = self.project()
		(project / "libft").mkdir()
		(project / "libft" / "Makefile").write_text("all:\n\t@true\nclean:\n\t@true\nfclean:\n\t@true\nre:\n\t@true\n")
		self.edit(project, "Makefile", "$(NAME): $(OBJS)\n", "$(NAME): $(OBJS)\n\t$(MAKE) -C libft\n")
		self.assertEqual(self.checks(project)["make.libft"].status, "OK")

	def test_no_make_runs_in_a_libft_out_of_the_project(self):
		"""A libft/ that is a link, and that the Makefile does not build: make -n alone would run its $(shell)."""
		project = self.project()
		elsewhere = self.folder / "elsewhere"
		elsewhere.mkdir()
		(elsewhere / "Makefile").write_text("X := $(shell touch ran.txt)\nall:\n\t@true\n")
		(project / "libft").symlink_to(elsewhere)
		self.assertEqual(self.checks(project)["make.libft"].status, "WARN")
		self.assertEqual([path.name for path in elsewhere.iterdir()], ["Makefile"])

COMPILE = "cc -Wall -Wextra -Werror -c $< -o $@"
# How a recipe may hold a compile command with -O.
WITH_O = {"plain": COMPILE.replace("-Werror", "-Werror -O2"),
	"cut by a backslash": COMPILE.replace("-Werror", "-Werror \\\n\t\t-O2"),
	"after a mkdir": "@mkdir -p obj && " + COMPILE.replace("-Werror", "-Werror -O2"),
	"in an if": "@if " + COMPILE.replace("-Werror", "-Werror -O2") + "; then echo built; else exit 1; fi"}
WITHOUT_O = {"plain": COMPILE, "-O0": COMPILE.replace("-Werror", "-Werror -O0"), "in a comment": COMPILE + " # -O2",
	"in an echo": 'echo "with -O2"\n\t' + COMPILE, "in the name of a file": COMPILE + "\n\ttouch my-O2.c -- -O2.c"}

class TestCallocInAnObject(ProjectTestCase):
	"""A direct call to calloc, that every compiler keeps: a warning when make compiles with -O, else a KO."""

	def externals(self, recipe, libft=False):
		"""The check on what the library uses, its ft_calloc.o built by `recipe`, in the project or in its libft."""
		project = make_project(self.folder / f"{len(list(self.folder.iterdir()))}")
		folder = project / "libft" if libft else project
		folder.mkdir(exist_ok=True)
		(folder / "ft_calloc.c").write_text("#include <stdlib.h>\n\nvoid\t*ft_calloc(size_t count, size_t size)\n"
			"{\n\treturn (calloc(count, size));\n}\n")
		# No vsnprintf here: calloc is the only function that is not allowed.
		(project / "ft_printf.c").write_text('#include "ft_printf.h"\n\nint\tft_printf(const char *format, ...)\n'
			"{\n\treturn (format[0]);\n}\n")
		path = "libft/ft_calloc.o" if libft else "ft_calloc.o"
		self.edit(project, "Makefile", "ar rcs $(NAME) $(OBJS)", f"ar rcs $(NAME) $(OBJS) {path}")
		if libft:
			(folder / "Makefile").write_text(f"ft_calloc.o: ft_calloc.c\n\t{recipe}\n")
			self.edit(project, "Makefile", "\tar rcs", "\tmake -C libft\n\tar rcs")
		else:
			self.edit(project, "Makefile", "$(NAME): $(OBJS)\n", "$(NAME): $(OBJS) ft_calloc.o\n")
			with (project / "Makefile").open("a") as makefile:
				makefile.write(f"\nft_calloc.o: ft_calloc.c\n\t{recipe}\n")
		checks = self.checks(project)
		self.assertEqual(checks["make.build"].status, "OK", checks["make.build"].detail)
		return checks["code.externals"].status, checks["code.externals"].detail

	def test_with_o_however_the_recipe_is_written(self):
		for libft in (False, True):
			for name, recipe in WITH_O.items():
				with self.subTest(name, libft=libft):
					self.assertEqual(self.externals(recipe, libft), ("WARN", "calloc: maybe put there by the compiler"))

	def test_without_o(self):
		for libft in (False, True):
			for name, recipe in WITHOUT_O.items():
				with self.subTest(name, libft=libft):
					self.assertEqual(self.externals(recipe, libft), ("KO", "not allowed: calloc"))

class TestTheReadmeAndTheNorm(ProjectTestCase):

	def test_no_algorithm_nor_data_structure(self):
		project = self.project()
		(project / "README.md").write_text(GOOD_README.split("## Algorithm")[0])
		self.assertEqual(self.checks(project)["readme.algorithm"].status, "WARN")

	def test_the_norm(self):
		checks = self.checks(self.project(), norminette=str(fake_norminette(self.folder, "Error!", 1)))
		self.assertEqual(checks["norm"].status, "KO")

GOOD = "int\tmain(void)\n{\n\treturn (0);\n}\n"
BAD = "/* BAD_NORM */\n" + GOOD
# A fake norminette: Error! for each file that holds BAD_NORM, OK! for the others; the files given, in a log.
JUDGE = """#!/bin/sh
code=0
for file in "$@"; do
	echo "$file" >> "LOG"
	if grep -q BAD_NORM "$file"; then echo "$file: Error!"; code=1; else echo "$file: OK!"; fi
done
exit $code
"""
GIT_LABEL = "Norminette on the .c and .h files git would push"
ALL_LABEL = "Norminette on all the .c and .h files"

@unittest.skipUnless(shutil.which("git"), "git is not installed")
class TestTheNormOfWhatGitWouldPush(ProjectTestCase):
	"""In a git repository, the norm of the files git would push only; without git, of every .c and .h."""
	name = "ft_printf"

	def setUp(self):
		super().setUp()
		self.folder = self.folder.resolve()
		# git reads neither the config of the user nor a repository above the folder of the test.
		patcher = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
			"XDG_CONFIG_HOME": str(self.folder), "GIT_CEILING_DIRECTORIES": str(self.folder)})
		patcher.start()
		self.addCleanup(patcher.stop)
		for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
			os.environ.pop(name, None)

	def tree(self, files, inside=""):
		"""A project with `files` ({path: text}), in self.folder/<inside>/<name>."""
		project = self.folder / inside / self.name
		for name, text in files.items():
			(project / name).parent.mkdir(parents=True, exist_ok=True)
			(project / name).write_text(text)
		return project

	def git(self, folder, *args):
		subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.com",
			"-c", "protocol.file.allow=always", *args], check=True, capture_output=True)

	def norm(self, project):
		"""The norm check, and the files the norminette was given, relative to the copy."""
		log = self.folder / "checked"
		norminette = self.folder / "norminette"
		norminette.write_text(JUDGE.replace("LOG", str(log)))
		norminette.chmod(norminette.stat().st_mode | stat.S_IXUSR)
		workspace = Workspace(project)
		self.addCleanup(workspace.cleanup)
		check = {item.key: item for item in check_project(workspace, norminette=str(norminette)).checks}["norm"]
		lines = log.read_text().splitlines() if log.exists() else []
		return check, sorted(Path(line).relative_to(workspace.path).as_posix() for line in lines)

	def test_an_ignored_file_is_not_checked(self):
		project = self.tree({"main.c": GOOD, "header.h": GOOD, ".gitignore": "test_main.c\nscratch/\n",
			"test_main.c": BAD, "scratch/try.c": BAD, "scratch/try.h": BAD})
		self.git(project, "init")
		self.git(project, "add", "main.c", ".gitignore")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("OK", GIT_LABEL), check.detail)
		self.assertEqual(checked, ["header.h", "main.c"])

	def test_an_untracked_file_not_ignored_is_checked(self):
		project = self.tree({"main.c": GOOD, "test_main.c": BAD})
		self.git(project, "init")
		self.git(project, "add", "main.c")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", GIT_LABEL))
		self.assertIn("test_main.c: Error!", check.detail)
		self.assertEqual(checked, ["main.c", "test_main.c"])

	def test_a_tracked_file_is_checked_even_if_ignored(self):
		project = self.tree({"main.c": GOOD, ".gitignore": "*_test.c\ngone.c\n", "main_test.c": BAD, "gone.c": GOOD})
		self.git(project, "init")
		self.git(project, "add", "-f", "main.c", "main_test.c", "gone.c")
		# Tracked, but no longer there: never given to the norminette.
		(project / "gone.c").unlink()
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", GIT_LABEL))
		self.assertIn("main_test.c: Error!", check.detail)
		self.assertEqual(checked, ["main.c", "main_test.c"])

	def test_a_project_in_a_folder_of_a_repository(self):
		project = self.tree({"main.c": GOOD, "tests/test.c": BAD}, inside="cursus")
		(self.folder / "cursus" / ".gitignore").write_text(f"{self.name}/tests/\n")
		(self.folder / "cursus" / "other").mkdir()
		(self.folder / "cursus" / "other" / "other.c").write_text(BAD)
		self.git(self.folder / "cursus", "init")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("OK", GIT_LABEL), check.detail)
		self.assertEqual(checked, ["main.c"])

	def test_a_repository_cloned_inside_is_not_checked(self):
		project = self.tree({"main.c": GOOD, "some_tester/tester.c": BAD})
		self.git(project / "some_tester", "init")
		self.git(project / "some_tester", "add", "tester.c")
		self.git(project, "init")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("OK", GIT_LABEL), check.detail)
		self.assertEqual(checked, ["main.c"])

	def test_the_files_of_a_submodule_are_checked(self):
		library = self.folder / "library"
		library.mkdir()
		(library / "ft_lib.c").write_text(BAD)
		self.git(library, "init")
		self.git(library, "add", "ft_lib.c")
		self.git(library, "commit", "-m", "library")
		project = self.tree({"main.c": GOOD})
		self.git(project, "init")
		self.git(project, "submodule", "add", str(library), "lib")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", GIT_LABEL))
		self.assertIn("lib/ft_lib.c: Error!", check.detail)
		self.assertEqual(checked, ["lib/ft_lib.c", "main.c"])

	def test_without_git_every_file_is_checked(self):
		project = self.tree({"main.c": GOOD, ".gitignore": "test_main.c\n", "test_main.c": BAD,
			"scratch/try.c": BAD, ".hidden/hidden.c": BAD})
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", ALL_LABEL))
		self.assertIn("test_main.c: Error!", check.detail)
		self.assertEqual(checked, ["main.c", "scratch/try.c", "test_main.c"])

	def test_when_git_fails_every_file_is_checked(self):
		project = self.tree({"main.c": GOOD, ".gitignore": "test_main.c\n", "test_main.c": BAD})
		self.git(project, "init")
		bin_folder = self.folder / "bin"
		bin_folder.mkdir()
		(bin_folder / "git").write_text("#!/bin/sh\necho 'fatal: detected dubious ownership' >&2\nexit 128\n")
		(bin_folder / "git").chmod(0o755)
		os.environ["PATH"] = f"{bin_folder}{os.pathsep}{os.environ['PATH']}"
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", ALL_LABEL))
		self.assertEqual(checked, ["main.c", "test_main.c"])

	def test_a_project_the_repository_ignores_whole_is_checked_whole(self):
		project = self.tree({"main.c": GOOD, "test_main.c": BAD}, inside="home")
		(self.folder / "home" / ".gitignore").write_text(f"{self.name}/\n")
		self.git(self.folder / "home", "init")
		check, checked = self.norm(project)
		self.assertEqual((check.status, check.label), ("KO", ALL_LABEL))
		self.assertEqual(checked, ["main.c", "test_main.c"])

if __name__ == "__main__":
	unittest.main()
