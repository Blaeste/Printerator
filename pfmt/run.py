"""Running the test program: its output as bytes (lines may hold any byte), a crash, a timeout, too much output."""

import array
import fcntl
import os
import selectors
import signal
import subprocess
import termios
import time
from dataclasses import dataclass

from pfmt.i18n import t

# The most a run may print by default, its output and its errors together, in bytes: past it, the program is
# killed. For each case, the test program keeps at most 1 MB of what ft_printf writes on its standard output,
# and 1 MB of what printf prints: a format of the comparator, its whole and each of its pieces, may print a
# few MB. What ft_printf writes on another fd goes through, as it comes: without a limit, a loop on the
# standard error would fill the memory. The suite gives its runs a smaller limit (pfmt.suite.MAX_OUTPUT).
MAX_OUTPUT = 16 << 20
# The most read or written at once.
CHUNK = 32768

@dataclass
class Run:
	"""What a run gave. signal: SIGSEGV... when it was killed; failed: why it could not start; too_long: when it
	printed more than its limit, that limit in bytes (it was killed there), else 0."""
	stdout: bytes = b""
	stderr: bytes = b""
	code: int = None
	signal: str = None
	timed_out: bool = False
	ms: int = 0
	failed: str = None
	too_long: int = 0

def run_program(program, args, stdin=b"", timeout=10, max_output=None, keep_errors=True):
	"""Run `program` with `args`, `stdin` on its standard input.

	What it prints is read as it comes. Past `max_output` bytes (MAX_OUTPUT by default), its output and its
	errors together, or past `timeout` s, it is killed and its pipes are closed at once: a process it started
	that keeps them open cannot hold the tester, and one that keeps writing ends on SIGPIPE. It stays in the
	process group of the tester: what stops the tester (Ctrl-C, 42pal) stops it too. keep_errors=False: its
	errors count toward the limit, but are not kept (stderr stays empty).
	"""
	max_output = MAX_OUTPUT if max_output is None else max_output
	start = time.monotonic()
	deadline = start + timeout
	try:
		process = subprocess.Popen([str(program), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
			stderr=subprocess.PIPE)
	except OSError as error:
		return Run(failed=str(error))
	try:
		stdout, stderr, stop = _exchange(process, stdin, deadline, max_output, keep_errors)
		if stop is None:
			try:
				process.wait(max(0, deadline - time.monotonic()))
			except subprocess.TimeoutExpired:
				stop = "timeout"
	finally:
		if process.poll() is None:
			process.kill()
			process.wait()
		for pipe in (process.stdin, process.stdout, process.stderr):
			pipe.close()
	ms = int((time.monotonic() - start) * 1000)
	if stop == "too_long":
		return Run(bytes(stdout), bytes(stderr), too_long=max_output, ms=ms)
	if stop == "timeout":
		return Run(bytes(stdout), bytes(stderr), timed_out=True, ms=int(timeout * 1000))
	name = None
	if process.returncode < 0:
		try:
			name = signal.Signals(-process.returncode).name
		except ValueError:
			name = f"signal {-process.returncode}"
	return Run(bytes(stdout), bytes(stderr), process.returncode, name, ms=ms)

def _exchange(process, data, deadline, limit, keep_errors=True):
	"""Give `data` to the program, and read what it prints until both its outputs close: (stdout, stderr, stop).

	stop is None, or "timeout" past `deadline`, or "too_long" past `limit` bytes printed: then the program
	still runs. keep_errors=False: what it prints on stderr is counted, then dropped.
	"""
	outputs = {process.stdout.fileno(): bytearray(), process.stderr.fileno(): bytearray()}
	dropped = None if keep_errors else process.stderr.fileno()
	printed, sent, data = 0, 0, memoryview(data)
	writing = process.stdin.fileno()
	with selectors.DefaultSelector() as selector:
		for fd in outputs:
			selector.register(fd, selectors.EVENT_READ)
		if data:
			os.set_blocking(writing, False)
			selector.register(writing, selectors.EVENT_WRITE)
		else:
			process.stdin.close()
		while selector.get_map():
			left = deadline - time.monotonic()
			if left <= 0:
				return (*outputs.values(), "timeout")
			for key, _ in selector.select(left):
				if key.fd == writing:
					try:
						sent += os.write(writing, data[sent:sent + CHUNK])
					except BlockingIOError:
						pass
					except BrokenPipeError:
						# It ended, or closed its input, before reading all of it.
						sent = len(data)
					if sent >= len(data):
						selector.unregister(writing)
						process.stdin.close()
					continue
				chunk = os.read(key.fd, min(CHUNK, limit - printed + 1))
				if not chunk:
					selector.unregister(key.fd)
					continue
				if key.fd != dropped:
					outputs[key.fd] += chunk
				printed += len(chunk)
				if printed > limit:
					_drain({fd: output for fd, output in outputs.items() if fd != dropped})
					return (*outputs.values(), "too_long")
	return (*outputs.values(), None)

def _drain(outputs):
	"""Read what is already in the pipes (a pipe holds 64 KB, 1 MB at most), never what comes after.

	A run holds many cases: the end of the events of the case before the one that printed too much is never
	lost (a leak is said after the counts of its case).
	"""
	for fd, output in outputs.items():
		waiting = array.array("i", [0])
		fcntl.ioctl(fd, termios.FIONREAD, waiting, True)
		os.set_blocking(fd, False)
		left = waiting[0]
		while left > 0:
			try:
				chunk = os.read(fd, min(CHUNK, left))
			except BlockingIOError:
				break
			if not chunk:
				break
			output += chunk
			left -= len(chunk)

def size_text(size):
	"""A size in bytes, to read: 16 MB, 65536 bytes."""
	if size >= 1 << 20:
		return t("{count} MB", count=f"{size / (1 << 20):g}")
	return t("{count} bytes", count=size)

def too_long_text(limit):
	"""Why a run that printed more than `limit` bytes was stopped."""
	return t("output over {size}, stopped", size=size_text(limit))

def timeout_argument(timeout):
	"""The --timeout of the test program: a whole number of seconds, 1 or more (alarm(0) would be none)."""
	if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout < 1:
		raise ValueError(f"the timeout must be a whole number of seconds, 1 or more: {timeout!r}")
	return str(timeout)
