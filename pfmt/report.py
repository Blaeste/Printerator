"""The results for other tools (42pal): the JSON of --json (format 1, like libfterator) and --stream.

The JSON is written even when nothing could run. Its fields are those of
libfterator; the notes say which conversions fail, and "suites" gives the
name of each suite and the rows of the panel (names.suite_rows), so that
42pal shows them like Printerator does.
"""

import json
from pathlib import Path

from pfmt import __version__
from pfmt.engine import check_dict, test_dict
from pfmt.i18n import t
from pfmt.names import CONVERSIONS, suite_name

JSON_FORMAT = 1

def notes(report):
	"""What the report says besides the tests: no bonus rule, the conversions that fail."""
	failing = []
	for result in report.results:
		if result.bad and result.suite in CONVERSIONS and result.suite not in failing:
			failing.append(result.suite)
	found = list(report.notes)
	if failing:
		found.append(t("These conversions fail: {suites}", suites=", ".join(suite_name(suite) for suite in failing)))
	return found

def to_dict(report, lang="en"):
	error = {"title": report.error[0], "detail": report.error[1]} if report.error else None
	return {
		"format": JSON_FORMAT,
		"tester": "printerator",
		"version": __version__,
		"lang": lang,
		"seed": report.seed,
		"log": None,
		"error": error,
		"notes": notes(report),
		"conformity": [check_dict(check) for check in report.checks],
		"tests": [test_dict(result) for result in report.results],
		"suites": report.suites,
	}

def to_json(report, path, lang="en"):
	Path(path).write_text(json.dumps(to_dict(report, lang), ensure_ascii=False, indent=1), encoding="utf-8")

class Stream:
	"""--stream: each event on a line of JSON, as it comes."""

	def __init__(self, out):
		self.out = out

	def __call__(self, kind, data):
		self.out.write(json.dumps({"event": kind, **data}, ensure_ascii=False) + "\n")
		self.out.flush()
