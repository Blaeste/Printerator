"""The test program of Printerator: the arguments it is given."""

import unittest

from pfmt.build import timeout_argument

class TestTheTimeoutOfTheTestProgram(unittest.TestCase):

	def test_whole_seconds_1_or_more(self):
		self.assertEqual(timeout_argument(1), "1")
		self.assertEqual(timeout_argument(30), "30")
		for wrong in (0, -1, 0.5, 2.0, True, "5", None):
			with self.assertRaises(ValueError, msg=repr(wrong)):
				timeout_argument(wrong)

if __name__ == "__main__":
	unittest.main()
