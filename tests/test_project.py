"""The project: built on a copy with its Makefile, its library, its header, its libft, the README, the norm."""

import stat
import tempfile
import unittest
from pathlib import Path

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

class TestTheReadmeAndTheNorm(ProjectTestCase):

	def test_no_algorithm_nor_data_structure(self):
		project = self.project()
		(project / "README.md").write_text(GOOD_README.split("## Algorithm")[0])
		self.assertEqual(self.checks(project)["readme.algorithm"].status, "WARN")

	def test_the_norm(self):
		checks = self.checks(self.project(), norminette=str(fake_norminette(self.folder, "Error!", 1)))
		self.assertEqual(checks["norm"].status, "KO")

if __name__ == "__main__":
	unittest.main()
