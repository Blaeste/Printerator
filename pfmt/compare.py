"""The comparator: a format and its arguments, ft_printf and printf side by side, piece by piece.

The format is cut into pieces (the text between the conversions, and each
conversion with its argument); the whole call and each piece run in the
test program, so that the piece that differs shows. The arguments are C
expressions, as in a call: 42, "hi", 'c', NULL, (void *)0x2a.
"""

import re
from dataclasses import dataclass, field

from pfmt.cases import Case
from pfmt.i18n import t
from pfmt.judge import parse, problem
from pfmt.build import timeout_argument
from pfmt.run import run_program, too_long_text

# The most a run of the comparator may print, its output and its errors together, in bytes: past it, the
# program is killed. For each case, the test program keeps at most 1 MB of what ft_printf writes on its
# standard output, and 1 MB of what printf prints: a format of the comparator, its whole and each of its
# pieces, may print a few MB. What ft_printf writes on another fd goes through, as it comes: without a limit,
# a loop on the standard error would fill the memory. The suite gives its runs a smaller limit
# (pfmt.suite.MAX_OUTPUT).
MAX_OUTPUT = 16 << 20

# A conversion: % then the flags, the width, the precision, then a letter (or a lone % at the end).
CONVERSION = re.compile(r"%[-0#+ ]*\d*(?:\.\d*)?(.)?", re.DOTALL)

def split_format(fmt):
	"""[(text, takes an argument)]: the text between the conversions, and each conversion."""
	pieces, at = [], 0
	for match in CONVERSION.finditer(fmt):
		if match.start() > at:
			pieces.append((fmt[at:match.start()], False))
		letter = match.group(1)
		pieces.append((match.group(0), letter is not None and letter != "%"))
		at = match.end()
	if at < len(fmt):
		pieces.append((fmt[at:], False))
	return pieces

def split_args(text):
	"""The C expressions of `text`, cut at the commas outside quotes and brackets."""
	args, current, depth, quote, escaped = [], [], 0, None, False
	for char in text:
		if quote:
			current.append(char)
			if escaped:
				escaped = False
			elif char == "\\":
				escaped = True
			elif char == quote:
				quote = None
		elif char in "\"'":
			quote = char
			current.append(char)
		elif char in "([{":
			depth += 1
			current.append(char)
		elif char in ")]}":
			depth -= 1
			current.append(char)
		elif char == "," and depth == 0:
			args.append("".join(current).strip())
			current = []
		else:
			current.append(char)
	if "".join(current).strip():
		args.append("".join(current).strip())
	return args

@dataclass
class Comparison:
	"""What a format gave: the whole call and each piece, (text, ft_printf (ret, bytes), printf (ret, bytes))."""
	fmt: str
	args: list
	whole: tuple = None
	pieces: list = field(default_factory=list)
	# Why it could not run (the arguments do not compile, a crash...), else None.
	error: str = None

	@property
	def same(self):
		return self.error is None and self.whole is not None and self.whole[1] == self.whole[2]

def compare(builder, archive, fmt, args, name="comparator", timeout=5):
	"""The Comparison of ft_printf(fmt, *args) with printf, built by `builder` with `archive`."""
	found = Comparison(fmt, list(args))
	pieces = split_format(fmt)
	wanted = sum(takes for _, takes in pieces)
	if wanted != len(args):
		found.error = t("{conversions} conversion(s) for {args} argument(s)", conversions=wanted, args=len(args))
		return found
	seconds = timeout_argument(timeout)
	cases, queue = [Case("compare/whole", fmt, tuple(args))], list(args)
	for number, (text, takes) in enumerate(pieces):
		cases.append(Case(f"compare/{number}", text, (queue.pop(0),) if takes else ()))
	program, error = builder.build(name, cases, archive)
	if program is None:
		found.error = t("does not compile: {error}", error=error)
		return found
	# Its errors are never read: counted toward the limit, not kept.
	run = run_program(program, ["--timeout", seconds, "run", "0", str(len(cases))], timeout=timeout * len(cases) + 30,
		max_output=MAX_OUTPUT, keep_errors=False)
	outcomes = parse(run.stdout)
	whole = outcomes.get(0)
	trouble = problem(cases[0], whole, timeout)
	if run.too_long:
		found.error = too_long_text(run.too_long)
	elif trouble:
		found.error = f"{trouble[0]}: {trouble[1]}"
	if whole is not None and whole.got is not None and whole.expected is not None:
		found.whole = (fmt, whole.got, whole.expected)
	for number, (text, _) in enumerate(pieces, start=1):
		outcome = outcomes.get(number)
		got = outcome.got if outcome and outcome.got is not None else None
		expected = outcome.expected if outcome and outcome.expected is not None else None
		found.pieces.append((text, got, expected))
	return found
