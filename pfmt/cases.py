"""The cases of the tests: a format and its arguments, written in C for the test program.

Each Case is run by the test program (engine/harness.c): ft_printf, then
snprintf with the same arguments, which gives what printf prints. Its args
are C expressions ("42", "INT_MIN", "(char *)NULL"). An undefined case
(info) is shown, never counted.
"""

import random
from dataclasses import dataclass

@dataclass(frozen=True)
class Case:
	name: str
	fmt: str
	args: tuple = ()
	info: bool = False

	@property
	def suite(self):
		return self.name.split("/", 1)[0]

def c_string(text):
	"""`text` as a C string literal: printable ASCII as it is, the rest in octal."""
	out = []
	for byte in text.encode("utf-8", "surrogateescape"):
		if byte in (0x22, 0x5C):
			out.append("\\" + chr(byte))
		elif 0x20 <= byte < 0x7F and byte != 0x3F:
			out.append(chr(byte))
		else:
			# Three digits always (no digit after can join it); ? apart (no trigraph).
			out.append(f"\\{byte:03o}")
	return '"' + "".join(out) + '"'

# A long string, in cases.c, for %s.
LONG_STRING = "0123456789abcdefghijklmnopqrstuvwxyz" * 140

def _cases(suite, entries, info=False):
	"""Cases from [(name, fmt, args...)]."""
	return [Case(f"{suite}/{name}", fmt, tuple(args), info) for name, fmt, *args in entries]

# From the testers of francinette (fsoares, MIT): the cases of each conversion, then more.
# Which ones, and the license of francinette: THIRD_PARTY_NOTICES.md.
def conversion_cases():
	"""The mandatory part: each conversion alone, then mixed."""
	cases = _cases("text", [
		("empty", ""),
		("control_characters", "\x01\x02\a\v\b\f\r\n"),
		("plain", "Hello, world!\n"),
		("long", "x" * 3000),
	])
	cases += _cases("percent", [
		("alone", "%%"),
		("after_a_space", " %%"),
		("before_c", "%%c"),
		("three", "%%%%%%"),
		("then_a_char", "%%%c", "'x'"),
	])
	cases += _cases("c", [
		("x", "%c", "'x'"),
		("space_before", " %c", "'x'"),
		("space_after", "%c ", "'x'"),
		("three", "%c%c%c", "'a'", "'\\t'", "'b'"),
		("between", "%cc%cc%c", "'a'", "'\\t'", "'b'"),
		("nul", "%c", "0"),
		("nul_between", "a%cb", "'\\0'"),
		("byte_200", "%c", "200"),
		("int_257", "%c", "257"),
	])
	cases += _cases("s", [
		("empty", "%s", '""'),
		("null", "%s", "(char *)NULL"),
		("with_a_percent", "%s", c_string("some string with %s hehe")),
		("tab_and_newline", " %s", c_string("can it handle \t and \n?")),
		("symbols", "%sx", c_string("{} al$#@@@^&$$^#^@@^$*((&")),
		("three", "%s%s%s", '"And "', '"some"', '"joined"'),
		("between", "%ss%ss%ss", '"And "', '"some other"', '"joined"'),
		("long", "%s", "g_long"),
		("utf8", "%s", c_string("héllo ✓")),
	])
	cases += _cases("p", [
		("empty_string", "%p", '""'),
		("null", "%p", "NULL"),
		("negative", "%p", "(void *)-14523"),
		("ulong_max", "0x%p-", "(void *)ULONG_MAX"),
		("three", "%pp%p%p", "(void *)LONG_MAX + 423856", "(void *)0", "(void *)INT_MAX"),
		("small", "%p", "(void *)1"),
		("a_static", "%p", "(void *)g_long"),
		("long_min", "%p", "(void *)LONG_MIN"),
	])
	values = ("0", "-10", "-200000", "-6000023", "10", "10000", "100023", "INT_MAX", "INT_MIN")
	for conversion in "di":
		cases += _cases(conversion, [(f"v{i}_{value.lower().replace('-', 'minus_')}", f"%{conversion}", value)
			for i, value in enumerate(values)])
		cases += _cases(conversion, [
			("between_text", f"dgs%{conversion}xx", "10"),
			("three", f"%{conversion}%{conversion}{conversion}%{conversion}", "1", "2", "-3"),
		])
	for conversion, more in (("u", ("UINT_MAX",)), ("x", ("0xabcdef", "0x7fedcba1", "UINT_MAX")),
			("X", ("0xabcdef", "0x7fedcba1", "UINT_MAX"))):
		cases += _cases(conversion, [(f"v{i}_{value.lower().replace('-', 'minus_')}", f"%{conversion}", value)
			for i, value in enumerate(values + more)])
		cases += _cases(conversion, [
			("between_text", f"dgs%{conversion}xx", "10"),
			("three", f"%{conversion}%{conversion}{conversion}%{conversion}", "1", "2", "-3"),
		])
	cases += _cases("mixed", [
		("all", "%c|%s|%p|%d|%i|%u|%x|%X|%%", "'A'", '"str"', "(void *)0xdeadbeef", "-42", "42", "4294967295u",
			"255", "255"),
		("text_around", "Name: %s, age %d, %c%c\n", '"Ada"', "36", "'o'", "'k'"),
		("many", "%d " * 30, *[str(n * 7 - 50) for n in range(30)]),
		("nulls", "%s %p %s %p", "(char *)NULL", "NULL", "(char *)NULL", "NULL"),
		("limits", "%d %i %u %x %X", "INT_MIN", "INT_MAX", "UINT_MAX", "INT_MIN", "INT_MAX"),
		("long_with_conversions", "%s|%d|%s", "g_long", "42", "g_long"),
	])
	return cases

def info_cases():
	"""What the subject leaves undefined: shown, never counted."""
	return _cases("info", [
		("percent_at_the_end", "abc%"),
		("unknown_conversion", "%k", "42"),
		("percent_then_space_at_the_end", "abc% "),
		("length_modifier", "%ld", "42L"),
	], info=True)

# The flags each conversion has in C (with a meaning); the others are undefined there.
DEFINED_FLAGS = {"d": "-0+ ", "i": "-0+ ", "u": "-0", "x": "-0#", "X": "-0#", "c": "-", "s": "-", "p": "-"}
# The conversions a precision has a meaning for.
WITH_PRECISION = set("diuxXs")
BONUS_VALUES = {
	"d": ("0", "42", "-42", "INT_MIN"),
	"i": ("0", "7", "-2147483647", "INT_MAX"),
	"u": ("0", "42", "UINT_MAX", "-1"),
	"x": ("0", "42", "0xabcdef", "UINT_MAX"),
	"X": ("0", "42", "0xabcdef", "UINT_MAX"),
	"c": ("'a'", "'~'", "0"),
	"s": ('""', '"hello"', "(char *)NULL", '"a longer string"'),
	"p": ("NULL", "(void *)0x2a", "(void *)ULONG_MAX", "(void *)g_long"),
}
WIDTHS = ("", "1", "6", "15")
PRECISIONS = ("", ".", ".0", ".2", ".8")
NULL_STRING = "(char *)NULL"

def _null_cut_short(conversion, precision, value):
	"""True for NULL given to %s with a precision under 6 (., .0, .2).

	printf prints "(null)" for NULL, but "" when the precision is under 6:
	C leaves it undefined, so it is only an info (null_s_short_precision),
	never counted.
	"""
	return conversion == "s" and value == NULL_STRING and precision.startswith(".") and int(precision[1:] or 0) < 6

def _subsets(flags):
	found = [""]
	for flag in flags:
		found += [subset + flag for subset in found]
	return found

def _value_name(value):
	return {'""': "empty", "(char *)NULL": "null", "NULL": "null", "0": "zero"}.get(value, value.strip("'\"()* ")
		.replace(" ", "_").replace("(void_*)", ""))

def bonus_cases():
	"""Every flag of a conversion with every width and precision it has a meaning with, on a few values."""
	cases = []
	for conversion, flags in DEFINED_FLAGS.items():
		precisions = PRECISIONS if conversion in WITH_PRECISION else ("",)
		for subset in _subsets(flags):
			for width in WIDTHS:
				for precision in precisions:
					spec = f"%{subset}{width}{precision}{conversion}"
					for value in BONUS_VALUES[conversion]:
						if not _null_cut_short(conversion, precision, value):
							cases.append(Case(f"bonus_{conversion}/{spec} {_value_name(value)}", f"[{spec}]", (value,)))
	return cases

def bonus_info_cases():
	"""A few flags C leaves undefined (shown, never counted): like printf, or not."""
	return _cases("info", [
		("zero_with_s", "[%05s]", '"ab"'),
		("hash_with_d", "[%#d]", "42"),
		("plus_with_u", "[%+u]", "42"),
		("space_with_x", "[% x]", "42"),
		("precision_with_c", "[%.3c]", "'a'"),
		("precision_with_p", "[%.3p]", "(void *)0x2a"),
		("zero_with_p", "[%020p]", "(void *)0x2a"),
		("plus_with_p", "[%+p]", "(void *)0x2a"),
		("width_with_percent", "[%5%]"),
		("null_s_short_precision", "[%.3s]", "(char *)NULL"),
	], info=True)

# The conversions of the random formats, and their random values.
def _random_value(rng, conversion):
	if conversion in "di":
		return str(rng.choice((0, 1, -1, 2147483647, -2147483647 - 1, rng.randint(-100000, 100000),
			rng.randint(-2147483647, 2147483647)))).replace("-2147483648", "INT_MIN")
	if conversion in "uxX":
		return str(rng.choice((0, 1, 4294967295, rng.randint(0, 100000), rng.randint(0, 4294967295)))) + "u"
	if conversion == "c":
		return str(rng.choice((ord(" "), ord("a"), ord("Z"), ord("~"), rng.randint(33, 126))))
	if conversion == "s":
		return rng.choice(('""', NULL_STRING, '"x"', '"hello world"', c_string("tab\there"), "g_long"))
	return rng.choice(("NULL", "(void *)1", "(void *)ULONG_MAX", f"(void *){rng.randint(0, 2 ** 48)}ul"))

WORDS = ("", " ", "abc", "|", ": ", "-", "\n", "value ", "%%", "\t")

def random_cases(seed=42, count=300, flags=False, suite="random"):
	"""`count` formats of text and conversions; with flags, the defined ones, with widths and precisions."""
	rng = random.Random(seed)
	cases = []
	for number in range(count):
		parts, args = [], []
		for _ in range(rng.randint(1, 6)):
			parts.append(rng.choice(WORDS))
			conversion = rng.choice("cspdiuxX")
			spec = "%"
			precision = ""
			if flags:
				defined = DEFINED_FLAGS[conversion]
				spec += "".join(flag for flag in defined if rng.random() < 0.3)
				spec += rng.choice(WIDTHS)
				if conversion in WITH_PRECISION:
					precision = rng.choice(PRECISIONS)
			value = _random_value(rng, conversion)
			# NULL cut short is undefined: the same draws, without the precision (the formats after stay the same).
			if _null_cut_short(conversion, precision, value):
				precision = ""
			parts.append(spec + precision + conversion)
			args.append(value)
		parts.append(rng.choice(WORDS))
		cases.append(Case(f"{suite}/format_{number + 1}", "".join(parts), tuple(args)))
	return cases

def write_failure_cases():
	"""The cases run with every write made to fail (or the second one): printf returns -1."""
	return _cases("write_failures", [
		("text", "hello"),
		("conversions", "%d|%s|%c", "42", '"abc"', "'x'"),
		("percent", "%%"),
		("empty", ""),
	])

def malloc_cases():
	"""The cases each malloc of which is made to fail in turn."""
	return _cases("malloc_failures", [
		("text", "hello world"),
		("each_conversion", "%c %s %p %d %i %u %x %X %%", "'a'", '"str"', "(void *)0x2a", "-1", "2", "3u", "255u",
			"255u"),
		("long_string", "%s", "g_long"),
		("nulls", "%s %p", "(char *)NULL", "NULL"),
	])

def c_source(cases):
	"""The C file of `cases`: one function a case, and their table."""
	lines = ["/* Written by Printerator for one run: one function a case. */", "#include <limits.h>",
		"#include <stddef.h>", "#include <stdio.h>", '#include "printerator.h"', "",
		f"static const char\tg_long[] = {c_string(LONG_STRING)};", ""]
	for index, case in enumerate(cases):
		fmt = c_string(case.fmt)
		lines.append(f"static void\tcase_{index}(void) {{ RUN({', '.join((fmt, *case.args))}); }}")
	lines += ["", "const t_case\tg_cases[] = {" + ", ".join(f"case_{index}" for index in range(len(cases))) + "};",
		f"const int\tg_case_count = {len(cases)};", ""]
	return "\n".join(lines)
