"""The ft_printf projects of the student, found in the home folder: a Makefile that builds libftprintf.a."""

import json
import tempfile
import unittest
from pathlib import Path

from pfmt.find import iter_projects, last_project, looks_like_project, remember_project

class TestFind(unittest.TestCase):

	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.home = Path(folder.name)

	def project(self, relative, makefile="NAME = libftprintf.a\n"):
		path = self.home / relative
		path.mkdir(parents=True)
		(path / "Makefile").write_text(makefile)
		return path

	def test_a_makefile_that_builds_libftprintf(self):
		self.assertTrue(looks_like_project(self.project("a")))
		self.assertFalse(looks_like_project(self.project("b", "NAME = libft.a\n")))

	def test_the_nearest_first_and_not_in_hidden_folders(self):
		deep = self.project("42/common/ft_printf")
		near = self.project("printf")
		self.project(".trash/ft_printf")
		self.assertEqual(list(iter_projects(self.home)), [near, deep])

	def test_the_last_project_is_kept_with_the_other_settings(self):
		settings = self.home / "settings.json"
		settings.write_text(json.dumps({"language": "fr"}))
		remember_project("/home/me/ft_printf", settings)
		self.assertEqual(last_project(settings), "/home/me/ft_printf")
		self.assertEqual(json.loads(settings.read_text())["language"], "fr")

if __name__ == "__main__":
	unittest.main()
