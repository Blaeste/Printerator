"""What the test program printed for each case, and what Printerator says of it.

parse() reads the events of a run of the test program (see
engine/harness.c) into an Outcome a case. judge() gives the Result of a
case: PASS, FAIL, CRASH, TIMEOUT, LEAK, MEMERR, OOB; WARN (to look at) and
INFO (an undefined case) are not counted.
"""

from dataclasses import dataclass, field

from pfmt.i18n import t
from pfmt.run import size_text, too_long_text

@dataclass
class Result:
	name: str
	status: str
	detail: str = ""
	ms: int = 0

	@property
	def suite(self):
		return self.name.split("/", 1)[0]

	@property
	def bad(self):
		return self.status not in ("PASS", "INFO", "WARN")

@dataclass
class Outcome:
	"""A case as it ran: what ft_printf and printf gave (return, bytes), its counts, and how it ended."""
	got: tuple = None
	expected: tuple = None
	stats: dict = field(default_factory=dict)
	# (kind, message) from the memory engine: L a leak, O out of bounds, M a memory error, C a crash, X internal.
	memory: tuple = None
	signal: str = None
	timed_out: bool = False
	# Not run: too many cases in a row took more than the timeout (or printed too much, with too_long).
	skipped: bool = False
	# The case printed more than this many bytes: the test program was stopped there. Else 0.
	too_long: int = 0

	@property
	def ended(self):
		"""Whether its events go up to its end: its counts, a memory error, a crash, a timeout, not run."""
		return bool(self.stats or self.memory or self.signal or self.timed_out or self.skipped or self.too_long)

def parse(data):
	"""{case index: Outcome} from the bytes the test program printed."""
	outcomes, at, size = {}, 0, len(data)

	def line():
		nonlocal at
		end = data.find(b"\n", at)
		if end < 0:
			end = size
		text = data[at:end].decode("utf-8", "replace")
		at = end + 1
		return text

	while at < size:
		head = line()
		parts = head.split(" ", 3)
		if len(parts) < 2 or not parts[1].lstrip("-").isdigit():
			continue
		kind, index = parts[0], int(parts[1])
		outcome = outcomes.setdefault(index, Outcome())
		if kind in ("G", "E") and len(parts) == 4:
			ret, length = int(parts[2]), int(parts[3])
			value = (ret, data[at:at + length])
			at += length + 1
			if kind == "G":
				outcome.got = value
			else:
				outcome.expected = value
		elif kind == "S":
			outcome.stats = {key: int(value) for key, value in (word.split("=") for word in " ".join(parts[2:]).split()
				if "=" in word)}
		elif kind == "M" and len(parts) >= 3:
			outcome.memory = (parts[2], parts[3] if len(parts) == 4 else "")
		elif kind == "K":
			outcome.signal = " ".join(parts[2:]) or "signal"
		elif kind == "T":
			outcome.timed_out = True
		elif kind == "A":
			outcome.skipped = True
	return outcomes

def shown(data, length=48):
	"""Bytes for a message: quoted, the newline as ⏎, the other control characters escaped, cut when long."""
	text = data.decode("utf-8", "replace")
	text = "".join("⏎" if char == "\n" else f"\\x{ord(char):02x}" if ord(char) < 32 or ord(char) == 127 else char
		for char in text)
	if len(text) > length:
		text = text[:length] + "… " + t("({count} bytes)", count=len(data))
	return f"'{text}'"

def call_text(case):
	"""ft_printf("%5d|", 42), cut when long."""
	text = "ft_printf(" + ", ".join((repr(case.fmt).replace("'", '"') if len(case.fmt) <= 40 else
		repr(case.fmt[:40]).replace("'", '"')[:-1] + '…"', *case.args)) + ")"
	return text if len(text) <= 90 else text[:89] + "…"

MEMORY = {"L": "LEAK", "O": "OOB", "M": "MEMERR", "C": "CRASH", "X": "CRASH"}

def problem(case, outcome, timeout=5):
	"""The status and the detail when the case went wrong as a process, else None."""
	if outcome is None:
		return "CRASH", t("the test program gave nothing for this case")
	if outcome.too_long and outcome.skipped:
		return "FAIL", t("not run: the cases before it printed more than {size} each", size=size_text(outcome.too_long))
	if outcome.too_long:
		return "FAIL", f"{call_text(case)}: {too_long_text(outcome.too_long)}"
	if outcome.skipped:
		return "TIMEOUT", t("not run: the cases before it took more than {seconds} s each", seconds=timeout)
	if outcome.timed_out:
		return "TIMEOUT", t("{call}: more than {seconds} s", call=call_text(case), seconds=timeout)
	if outcome.signal and outcome.got is not None and outcome.expected is None:
		return "INFO", t("{call}: printf itself crashes ({signal}); ft_printf gave {output} (returns {ret})",
			call=call_text(case), signal=outcome.signal, output=shown(outcome.got[1]), ret=outcome.got[0])
	if outcome.signal:
		return "CRASH", t("{call}: {signal}", call=call_text(case), signal=outcome.signal)
	if outcome.memory:
		kind, message = outcome.memory
		return MEMORY.get(kind, "CRASH"), f"{call_text(case)}: {message}"
	if outcome.got is None or outcome.expected is None:
		return "CRASH", t("{call}: the case ended before its end", call=call_text(case))
	return None

def judge(case, outcome, timeout=5):
	"""The Result of a case: what ft_printf wrote and returned, against printf."""
	found = problem(case, outcome, timeout)
	if found:
		status, detail = found
		return Result(case.name, "INFO" if case.info else status, detail)
	(ret, got), (want_ret, want) = outcome.got, outcome.expected
	if case.info:
		same = (ret, got) == (want_ret, want)
		return Result(case.name, "INFO", (t("like printf: {output}", output=shown(got)) if same else
			t("{output} (returns {ret}); printf: {expected} (returns {want})", output=shown(got), ret=ret,
			expected=shown(want), want=want_ret)))
	if got == want and ret == want_ret:
		return Result(case.name, "PASS", shown(got))
	if got == want:
		detail = t("{call}: the output is right, but it returns {ret}: {want} expected", call=call_text(case), ret=ret,
			want=want_ret)
	else:
		detail = t("{call}\n{output} (returns {ret})\nprintf: {expected} (returns {want})", call=call_text(case),
			output=shown(got), ret=ret, expected=shown(want), want=want_ret)
	return Result(case.name, "FAIL", detail)

def judge_write_failure(case, outcome, timeout=5):
	"""write() made to fail: printf returns -1 (0 when it has nothing to write); another return is to look at."""
	found = problem(case, outcome, timeout)
	if found:
		return Result(case.name, *found)
	ret = outcome.got[0]
	# Nothing to write (an empty format): printf writes nothing, so nothing fails.
	want = -1 if outcome.expected[1] else outcome.expected[0]
	if ret == want:
		return Result(case.name, "PASS", t("{ret} when write fails", ret=want))
	return Result(case.name, "WARN", t("{call}: returns {ret} when write fails; printf returns {want}",
		call=call_text(case), ret=ret, want=want))

def judge_malloc_failure(case, outcome, call, timeout=5):
	"""The malloc number `call` made to fail: no crash, no leak (what it prints then is not checked)."""
	found = problem(case, outcome, timeout)
	if found:
		status, detail = found
		return Result(case.name, status, t("malloc #{call} fails: {detail}", call=call, detail=detail))
	return Result(case.name, "PASS", t("malloc #{call} fails: no crash, no leak", call=call))
