"""The comparator: ft_printf and printf side by side, piece by piece (compare.py).

Type a format and its arguments (C expressions, like in a call), Enter
runs them: the whole output of each, then each piece of the format in its
column, the conversions in color, what differs in red. ↑ and ↓ go through
the cases that failed in the tests. Esc goes back.
"""

from pathlib import Path

from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Input, Static

from pfmt.build import Builder
from pfmt.cases import Case
from pfmt.compare import compare, split_args, split_format
from pfmt.i18n import N_, t
from pfmt.judge import call_text

EXAMPLE = ("%d|%s|%p|%c%%", '42, "hi", NULL, \'x\'')
PIECE_COLORS = ("#a5b4fc", "#67e8f9")
GOOD, BAD = "#4ade80", "bold #fecaca on #7f1d1d"

def glyphs(data):
	"""Bytes as cells: a space as ·, a newline as ⏎, a tab as ⇥, the nul byte as ␀, another control character as ¤."""
	text = data.decode("utf-8", "replace")
	special = {" ": "·", "\n": "⏎", "\t": "⇥", "\0": "␀"}
	return "".join(special.get(char, "¤" if ord(char) < 32 or ord(char) == 127 else char) for char in text)

def _flags_in(fmt):
	"""True when a conversion of `fmt` has flags, a width or a precision (the bonus)."""
	return any(len(text) > 2 and text.startswith("%") for text, _ in split_format(fmt))

def render(comparison, width=100):
	"""The comparison as a Text: the call, the whole outputs, then the pieces in columns."""
	text = Text()
	text.append(call_text_of(comparison) + "\n\n", style="bold #e0e7ff")
	if comparison.whole is not None:
		_, (ret, got), (want_ret, want) = comparison.whole
		same = (ret, got) == (want_ret, want)
		text.append(f"{'printf':10}", style="#9ca3af")
		text.append(f"'{glyphs(want)}'", style="#e0e7ff")
		text.append(f"  {t('returns {ret}', ret=want_ret)}\n", style="#9ca3af")
		text.append(f"{'ft_printf':10}", style="#9ca3af")
		text.append(f"'{glyphs(got)}'", style=GOOD if got == want else BAD)
		text.append(f"  {t('returns {ret}', ret=ret)}", style="#9ca3af" if ret == want_ret else BAD)
		text.append("   " + ("✓ " + t("the same") if same else "✗ " + t("different")) + "\n\n",
			style=f"bold {GOOD}" if same else "bold #f87171")
	if comparison.error:
		text.append(comparison.error + "\n\n", style="bold #f87171")
	if comparison.pieces:
		text.append(t("Piece by piece") + "\n", style="bold")
		text.append_text(_columns(comparison.pieces, width))
	return text

def call_text_of(comparison):
	return call_text(Case("compare/x", comparison.fmt, tuple(comparison.args)))

def _columns(pieces, width):
	"""The pieces in columns (format, printf, ft_printf), as many blocks as the width needs."""
	cells = []
	for number, (piece, got, expected) in enumerate(pieces):
		shown_got = glyphs(got[1]) if got else "?"
		shown_want = glyphs(expected[1]) if expected else "?"
		size = max(len(piece), len(shown_got), len(shown_want), 1)
		conversion = piece.startswith("%")
		color = PIECE_COLORS[number % 2] if conversion else "#6b7280"
		same = got is not None and expected is not None and got[1] == expected[1]
		cells.append((piece, shown_want, shown_got, size, color, same))
	text, block = Text(), []
	room = max(20, width - 12)

	def flush(block):
		for row, label in ((0, "format"), (1, "printf"), (2, "ft_printf")):
			text.append(f"\n{label:10}", style="#9ca3af")
			for cell in block:
				piece, want, got, size, color, same = cell
				value = (piece, want, got)[row].ljust(size)
				style = color if row < 2 else (GOOD if same else BAD)
				text.append(value, style=style)
				text.append(" ")
		text.append("\n")

	used = 0
	for cell in cells:
		if block and used + cell[3] + 1 > room:
			flush(block)
			block, used = [], 0
		block.append(cell)
		used += cell[3] + 1
	if block:
		flush(block)
	return text

def failed_cases(report):
	"""The cases of the report that failed, in order (the conversions, the bonus, the random formats)."""
	from pfmt.suite import extra_cases, main_cases
	cases = {case.name: case for step in (main_cases(report.seed), extra_cases(report.seed))
		for cases_ in step.values() for case in cases_}
	return [cases[result.name] for result in report.results if (result.bad or result.status == "WARN")
		and result.name in cases and not result.suite.endswith("failures")]

class ComparatorScreen(Screen):
	"""ft_printf and printf side by side, built in `folder` with `archive` (and `bonus_archive` for the flags)."""

	BINDINGS = [
		("escape", "back", "Back"),
		("up", "case(-1)", "Previous case"),
		("down", "case(1)", "Next case"),
	]

	def __init__(self, folder, archive, bonus_archive=None, cases=(), leave=False, find=None):
		super().__init__()
		self.builder = Builder(Path(folder))
		self.archive, self.bonus_archive = archive, bonus_archive
		self.cases = list(cases)
		self.index = 0
		self.leave = leave
		# find(): the cases that fail, looked for in a thread (when they are not given).
		self.find = find
		self.comparison = None
		self.runs = 0
		self.busy = False

	def compose(self) -> ComposeResult:
		yield Static(id="cmp-header")
		with Horizontal(id="cmp-inputs"):
			yield Input(id="fmt", placeholder=t("format, like %5d|%s"))
			yield Input(id="args", placeholder=t("arguments, like 42, \"hi\""))
		with VerticalScroll(id="cmp-view"):
			yield Static(id="cmp-text")
		yield Static(id="cmp-hints")

	def on_mount(self):
		self.query_one("#cmp-header").border_title = " printerator · comparator "
		self.query_one("#cmp-view").border_title = f" {t('ft_printf and printf')} "
		from pfmt.cli.tui import hints
		self.query_one("#cmp-hints", Static).update(hints([("⏎", N_("compare")), ("tab", N_("format / arguments")),
			("↑↓", N_("the cases that failed")), ("esc", N_("back"))]))
		self.query_one("#fmt", Input).focus()
		if self.cases:
			self.show_case()
		else:
			self.set_inputs(*EXAMPLE)
			self.run_comparison()
			if self.find is not None:
				self.look_for_failures()

	def set_inputs(self, fmt, args):
		self.query_one("#fmt", Input).value = fmt
		self.query_one("#args", Input).value = args

	def show_case(self):
		case = self.cases[self.index]
		self.set_inputs(case.fmt, ", ".join(case.args))
		self.run_comparison()

	@work(thread=True, group="find")
	def look_for_failures(self):
		found = self.find()
		self.app.call_from_thread(self.failures_found, found)

	def failures_found(self, found):
		self.cases = list(found)
		# The search is over: with no case found, the header says so instead of still looking.
		self.find = None
		self.refresh_header()

	def refresh_header(self):
		text = Text("ft_printf", style="bold #e0e7ff")
		if self.cases:
			case = self.cases[self.index]
			text.append("   " + t("case {index}/{count} that failed", index=self.index + 1, count=len(self.cases)),
				style="#9ca3af")
			text.append(f"   {case.name}", style="#a5b4fc")
		elif self.find is not None:
			text.append("   " + t("looking for the cases that fail…"), style="#fbbf24")
		else:
			text.append("   " + t("no case failed: type your own"), style="#9ca3af")
		if self.busy:
			text.append("   ⠿", style="#fbbf24")
		self.query_one("#cmp-header", Static).update(text)

	def run_comparison(self):
		fmt = self.query_one("#fmt", Input).value
		args = split_args(self.query_one("#args", Input).value)
		archive = self.bonus_archive if self.bonus_archive and _flags_in(fmt) else self.archive
		self.busy = True
		self.refresh_header()
		self.runs += 1
		self.compare_in_background(fmt, args, archive, self.runs)

	@work(thread=True, exclusive=True, group="compare")
	def compare_in_background(self, fmt, args, archive, number):
		found = compare(self.builder, archive, fmt, args, name=f"run_{number}")
		self.app.call_from_thread(self.show, found)

	def show(self, comparison):
		self.comparison = comparison
		self.busy = False
		self.refresh_header()
		width = self.query_one("#cmp-view").size.width or 100
		self.query_one("#cmp-text", Static).update(render(comparison, width - 4))

	def on_input_submitted(self, event):
		self.run_comparison()

	def action_case(self, step):
		if self.cases:
			self.index = (self.index + step) % len(self.cases)
			self.show_case()

	def action_back(self):
		if self.leave:
			self.app.exit()
		else:
			self.app.pop_screen()

class ComparatorApp(App):
	"""The comparator alone, full screen: ./printerator <folder> --visualize. Esc leaves."""

	CSS_PATH = ["tui.tcss", "comparator.tcss"]
	ENABLE_COMMAND_PALETTE = False
	TITLE = "printerator"
	BINDINGS = [("ctrl+c", "quit", "Quit"), ("ctrl+q", "quit", "Quit")]

	def __init__(self, folder, archive, bonus_archive=None, find=None):
		super().__init__()
		self.folder, self.archive, self.bonus_archive, self.find = folder, archive, bonus_archive, find

	def on_mount(self):
		self.push_screen(ComparatorScreen(self.folder, self.archive, self.bonus_archive, leave=True, find=self.find))

def run_comparator(args):
	"""Build libftprintf.a on a copy of the folder, then the comparator; return the exit code."""
	from rich.console import Console

	from pfmt.project import ARCHIVE, Workspace
	from pfmt.suite import extra_cases, judge_all, main_cases
	console = Console(highlight=False)
	folder = Path(args.folder).expanduser() if args.folder else Path.cwd()
	if not folder.is_dir():
		Console(stderr=True).print(t("Folder not found: {path}", path=folder), markup=False)
		return 2
	console.print(t("Building libftprintf.a…"), style="#fbbf24")
	workspace = Workspace(folder.resolve())
	try:
		status, output = workspace.make()
		archive = workspace.keep(ARCHIVE, "mandatory.a")
		if archive is None:
			console.print(t("make does not build libftprintf.a: the tests cannot run."), style="bold red")
			console.print("\n".join(output.strip().splitlines()[-12:]), markup=False)
			return 1
		bonus = workspace.keep(ARCHIVE, "bonus.a") if workspace.make("bonus")[0] == 0 else None

		def find():
			builder = Builder(workspace.root / "find")
			results = judge_all(builder, archive, bonus_archive=bonus, steps=("conversions", "bonus", "random"))
			cases = {case.name: case for step in (main_cases(), extra_cases()) for cases_ in step.values()
				for case in cases_}
			return [cases[result.name] for result in results if result.bad and result.name in cases]

		ComparatorApp(workspace.root / "comparator", archive, bonus, find=find).run()
		return 0
	finally:
		workspace.cleanup()
