"""The names of the suites of tests, in the language chosen, and the rows of the panels that draw them.

The panel of the full screen (and the one of 42pal, from the JSON) draws a
row a suite, a cell a test: the conversions, the bonus, then the others.
"""

from pfmt.i18n import N_, t

CONVERSIONS = ("text", "percent", "c", "s", "p", "d", "i", "u", "x", "X", "mixed")
# The name of each suite of tests (the conversions and the bonus apart).
SUITES = {
	"text": N_("plain text"),
	"percent": "%%",
	"mixed": N_("conversions mixed"),
	"bonus_random": N_("random formats with flags"),
	"random": N_("random formats"),
	"write_failures": N_("write() fails"),
	"malloc_failures": N_("malloc() fails"),
	"info": N_("undefined cases"),
}

def suite_name(suite):
	if suite in CONVERSIONS and suite not in SUITES:
		return f"%{suite}"
	if suite.startswith("bonus_") and suite[len("bonus_"):] in CONVERSIONS:
		return t("%{conversion} with flags", conversion=suite[len("bonus_"):])
	return t(SUITES.get(suite, suite))

def suite_rows(plan):
	"""The rows of the panel from [(suite, tests)]: {key, name, group, label, tests}; the undefined cases apart."""
	rows = []
	for key, count in plan:
		if key == "info":
			continue
		if key in CONVERSIONS:
			group, label = t("Conversions"), suite_name(key)
		elif key.startswith("bonus_"):
			conversion = key[len("bonus_"):]
			group, label = t("Bonus"), f"%{conversion}" if conversion in CONVERSIONS else t("random")
		else:
			group, label = t("The other tests"), suite_name(key)
		rows.append({"key": key, "name": suite_name(key), "group": group, "label": label, "tests": count})
	return rows
