"""The test program of Printerator: the engine, the cases of a run, and the libftprintf.a of the student.

The engine (engine/*.c) is compiled once, quietly; the cases are written in
C (cases.c_source) and compiled without warnings (some formats are
undefined on purpose); then all of it is linked with the library of the
student. malloc, calloc, free and write go through the engine (ld --wrap).
"""

import shutil
import subprocess
import threading
from pathlib import Path

from pfmt.cases import c_source
from pfmt.i18n import t

ENGINE = Path(__file__).resolve().parent.parent / "engine"
ENGINE_SOURCES = ("harness.c", "alloc.c", "guard.c")
WRAP = "-Wl,--wrap=malloc,--wrap=free,--wrap=calloc,--wrap=write"

def _tail(text, lines=15):
	return "\n".join(text.strip().splitlines()[-lines:])

def timeout_argument(timeout):
	"""The --timeout of the test program: a whole number of seconds, 1 or more (alarm(0) would be none)."""
	if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout < 1:
		raise ValueError(f"the timeout must be a whole number of seconds, 1 or more: {timeout!r}")
	return str(timeout)

def link_hint(output):
	"""Why the link failed, in a few words, when it is a known reason."""
	if "undefined reference to `ft_printf'" in output:
		return t("libftprintf.a has no ft_printf")
	if "undefined reference to `ft_" in output:
		return t("libftprintf.a needs functions it does not hold: the libft must be inside it")
	return ""

class Builder:
	"""Builds test programs in `folder`."""

	def __init__(self, folder, cc="cc"):
		self.folder = Path(folder)
		self.cc = shutil.which(cc) or cc
		self._engine = None
		self._lock = threading.Lock()

	def _run(self, command):
		try:
			done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=300)
		except (OSError, subprocess.TimeoutExpired) as error:
			return False, str(error)
		return done.returncode == 0, done.stdout + done.stderr

	def engine(self):
		"""The objects of the engine, compiled once."""
		with self._lock:
			if self._engine is None:
				out = self.folder / "engine"
				out.mkdir(parents=True, exist_ok=True)
				objects = []
				for source in ENGINE_SOURCES:
					obj = out / (Path(source).stem + ".o")
					ok, output = self._run([self.cc, "-g", "-O0", "-w", "-I", str(ENGINE), "-c", str(ENGINE / source),
						"-o", str(obj)])
					if not ok:
						raise RuntimeError(output)
					objects.append(str(obj))
				self._engine = objects
			return self._engine

	def build(self, name, cases, archive):
		"""The program of `cases` linked with `archive`, or (None, why it could not be built)."""
		out = self.folder / name
		out.mkdir(parents=True, exist_ok=True)
		source = out / "cases.c"
		source.write_text(c_source(cases), encoding="utf-8")
		obj = out / "cases.o"
		ok, output = self._run([self.cc, "-g", "-O0", "-w", "-I", str(ENGINE), "-c", str(source), "-o", str(obj)])
		if not ok:
			return None, _tail(output)
		program = out / "harness"
		ok, output = self._run([self.cc, "-g", str(obj), *self.engine(), str(archive), WRAP, "-o", str(program)])
		if not ok:
			hint = link_hint(output)
			return None, (hint + "\n" if hint else "") + _tail(output)
		return program, None
