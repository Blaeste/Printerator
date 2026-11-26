"""./printerator [folder] [options]: the command line."""

import argparse

from pfmt import __version__

def parse_args(argv):
	parser = argparse.ArgumentParser(prog="printerator", description="A tester of ft_printf.")
	parser.add_argument("--version", action="version", version=f"printerator {__version__}")
	return parser.parse_args(argv)

def main(argv=None):
	parse_args(argv)
	return 0
