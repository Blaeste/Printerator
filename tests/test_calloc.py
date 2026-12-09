"""A libft built with gcc -O2: its ft_calloc (malloc, then a loop of zeros) becomes a call to calloc.

The block of calloc must be tracked like those of malloc: freed by ft_printf without a MEMERR, made to fail
in its turn. In libftprintf.a, calloc is a warning only when make compiles with -O; without, it is the
student's call, not allowed.
"""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pfmt.engine import test_project
from pfmt.project import Workspace, check_project
from tests.test_project import GOOD_README

# ft_printf writes its format as it is (no conversion): through a copy from ft_calloc, whose zeros end it.
PRINTF = """#include <stdlib.h>
#include <unistd.h>
#include "ft_printf.h"
#include "libft/libft.h"

int	ft_printf(const char *format, ...)
{
	size_t	n;
	size_t	i;
	char	*copy;
	int		done;

	n = 0;
	while (format[n])
		n++;
	copy = ALLOC(n + 1, 1);
	if (copy == NULL)
		return (-1);
	i = 0;
	while (i < n)
	{
		copy[i] = format[i];
		i++;
	}
	n = 0;
	while (copy[n])
		n++;
	done = write(1, copy, n);
	free(copy);
	if (done < 0)
		return (-1);
	return ((int)n);
}
"""

HEADER = "#ifndef FT_PRINTF_H\n# define FT_PRINTF_H\n\nint\tft_printf(const char *format, ...);\n\n#endif\n"

# The libft is built by its own Makefile, called without $(MAKE): make -n does not show its commands.
MAKEFILE = """NAME = libftprintf.a
CC = cc
CFLAGS = -Wall -Wextra -Werror
SRCS = ft_printf.c
OBJS = $(SRCS:.c=.o)

all: $(NAME)

$(NAME): $(OBJS)
\tmake -C libft
\tcp libft/libft.a $(NAME)
\tar rcs $(NAME) $(OBJS)

%.o: %.c ft_printf.h
\t$(CC) $(CFLAGS) -c $< -o $@

bonus: all

clean:
\tmake -C libft clean
\trm -f $(OBJS)

fclean: clean
\tmake -C libft fclean
\trm -f $(NAME)

re: fclean all

.PHONY: all bonus clean fclean re
"""

LIBFT_H = """#ifndef LIBFT_H
# define LIBFT_H

# include <stddef.h>

void\t*ft_calloc(size_t nmemb, size_t size);

#endif
"""

FT_CALLOC = """#include <stdint.h>
#include <stdlib.h>
#include "libft.h"

void\t*ft_calloc(size_t nmemb, size_t size)
{
\tunsigned char\t*p;
\tsize_t\t\t\ti;

\tif (size && nmemb > SIZE_MAX / size)
\t\treturn (NULL);
\tp = malloc(nmemb * size);
\tif (!p)
\t\treturn (NULL);
\ti = 0;
\twhile (i < nmemb * size)
\t\tp[i++] = 0;
\treturn (p);
}
"""

LIBFT_MAKEFILE = """NAME = libft.a
CC = {cc}
CFLAGS = -Wall -Wextra -Werror{optimize}
SRCS = ft_calloc.c
OBJS = $(SRCS:.c=.o)

all: $(NAME)

$(NAME): $(OBJS)
\tar rcs $(NAME) $(OBJS)

%.o: %.c libft.h
\t$(CC) $(CFLAGS) -c $< -o $@

clean:
\trm -f $(OBJS)

fclean: clean
\trm -f $(NAME)

re: fclean all

.PHONY: all clean fclean re
"""

# ft_printf first checks calloc on an overflow: NULL and errno set to ENOMEM, or it returns -2.
OVERFLOW_PRINTF = """#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>
#include "ft_printf.h"

int	ft_printf(const char *format, ...)
{
	volatile size_t	huge;
	size_t			n;

	huge = SIZE_MAX;
	errno = 0;
	if (calloc(huge, 2) != NULL || errno != ENOMEM)
		return (-2);
	n = 0;
	while (format[n])
		n++;
	return (write(1, format, n));
}
"""

def calloc_project(folder, cc="gcc", optimize=True, direct=False):
	"""The project, its libft built by `cc` (with -O2 if `optimize`). direct: ft_printf calls calloc itself."""
	project = Path(folder)
	(project / "libft").mkdir(parents=True)
	(project / "ft_printf.c").write_text(PRINTF.replace("ALLOC", "calloc" if direct else "ft_calloc"))
	(project / "ft_printf.h").write_text(HEADER)
	(project / "Makefile").write_text(MAKEFILE)
	(project / "README.md").write_text(GOOD_README)
	(project / "libft" / "libft.h").write_text(LIBFT_H)
	(project / "libft" / "ft_calloc.c").write_text(FT_CALLOC)
	(project / "libft" / "Makefile").write_text(LIBFT_MAKEFILE.format(cc=cc, optimize=" -O2" if optimize else ""))
	return project

def gcc_makes_calloc():
	"""Whether a gcc is there and turns the malloc and the loop of zeros of FT_CALLOC into calloc."""
	gcc = shutil.which("gcc")
	if gcc is None:
		return False
	with tempfile.TemporaryDirectory() as folder:
		source, obj = Path(folder) / "ft_calloc.c", Path(folder) / "ft_calloc.o"
		source.write_text(FT_CALLOC)
		(Path(folder) / "libft.h").write_text(LIBFT_H)
		built = subprocess.run([gcc, "-Wall", "-Wextra", "-Werror", "-O2", "-c", str(source), "-o", str(obj)],
			capture_output=True).returncode == 0
		names = subprocess.run(["nm", str(obj)], capture_output=True, text=True).stdout if built else ""
	return re.search(r"\bU calloc$", names, re.MULTILINE) is not None

class CallocTestCase(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)

	def need_gcc_calloc(self):
		if not gcc_makes_calloc():
			self.skipTest("no gcc, or it does not turn malloc and its zeros into calloc")

	def externals(self, project):
		workspace = Workspace(project)
		self.addCleanup(workspace.cleanup)
		return {check.key: check for check in check_project(workspace, norminette="").checks}["code.externals"]

class TestTheBlocksOfCalloc(CallocTestCase):

	def statuses(self, project, steps=("write_failures", "malloc_failures")):
		report = test_project(project, norminette="", steps=steps)
		self.assertIsNone(report.error)
		return [(result.name, result.status, result.detail) for result in report.results]

	def test_a_libft_built_by_gcc_o2_gives_the_verdicts_of_a_plain_build(self):
		self.need_gcc_calloc()
		plain = self.statuses(calloc_project(self.folder / "plain", optimize=False))
		optimized = self.statuses(calloc_project(self.folder / "optimized"))
		self.assertEqual([(name, status) for name, status, _ in optimized],
			[(name, status) for name, status, _ in plain], optimized)
		self.assertEqual({status for _, status, _ in optimized}, {"PASS"})
		# Each calloc made to fail in its turn: the first call of each case.
		failed = [name for name, _, _ in optimized if name.startswith("malloc_failures/")]
		self.assertIn("malloc_failures/text_malloc_1", failed)

	def test_an_overflow_gives_null_and_errno_set_to_enomem(self):
		project = calloc_project(self.folder / "p", cc="cc", optimize=False)
		(project / "ft_printf.c").write_text(OVERFLOW_PRINTF)
		statuses = self.statuses(project, steps=("write_failures",))
		self.assertTrue(statuses)
		self.assertEqual({status for _, status, _ in statuses}, {"PASS"}, statuses)

class TestCallocInTheLibrary(CallocTestCase):

	def test_put_there_by_gcc_o2_is_a_warning(self):
		self.need_gcc_calloc()
		check = self.externals(calloc_project(self.folder / "p"))
		self.assertEqual((check.status, check.detail), ("WARN", "calloc: maybe put there by the compiler"))

	def test_called_by_the_student_without_o_is_not_allowed(self):
		check = self.externals(calloc_project(self.folder / "p", cc="cc", optimize=False, direct=True))
		self.assertEqual((check.status, check.detail), ("KO", "not allowed: calloc"))

	def test_a_plain_build_is_fine(self):
		check = self.externals(calloc_project(self.folder / "p", cc="cc", optimize=False))
		self.assertEqual(check.status, "OK", check.detail)
