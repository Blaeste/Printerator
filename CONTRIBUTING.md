# Contributing to Printerator

Printerator is a tester for the ft_printf project of 42. Bug reports, ideas and pull requests are welcome, in
English or in French. By taking part, you agree to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Before you start

- Open an issue first for anything big: a new check, a change in what passes or fails, a new option. A small
  fix can go straight to a pull request.
- A security problem goes through [SECURITY.md](SECURITY.md), never a public issue.
- For a wrong verdict, give the command you ran, what Printerator said and what you expected.

## Set up

```sh
git clone https://github.com/Blaeste/Printerator.git printerator
cd printerator
./printerator --help
```

Nothing to install: Python 3.10 or newer, `make` and `cc`. It runs on Linux and WSL. norminette is optional:
without it, the norm is skipped.

The interface uses textual and rich, copied into `vendor/` (see [vendor/README.md](vendor/README.md)). Don't
update `vendor/` in a pull request: open an issue instead. The core (`pfmt/` outside `cli/`) is standard
library only, and must stay that way.

## Check before a pull request

From the root of the repository:

```sh
python3 -W error::ResourceWarning -m unittest
python3 -W error::ResourceWarning -m unittest tests.test_project    # one module
```

Run them with Python 3.10 (the version of the campus machines) and with a recent 3.x. There is no CI: the
tests are run by hand, so say in the pull request what you ran.

## Rules of the repository

- Never commit a working ft_printf. The tests use a fake ft_printf that formats with `vsnprintf`, which the
  subject forbids (`tests/fakes/ft_printf.c`). A complete reference ft_printf stays on your machine, in
  `selftest/`, which git ignores.
- Never commit the subject PDF.
- `--json` and `--stream` are read by [42pal](https://github.com/Blaeste/42pal) (`"format": 1`, the contract
  of [libfterator](https://github.com/Blaeste/Libfterator)). A change there needs a matching change in 42pal.
- The panel of the suites (`suites_panel` in `pfmt/cli/display.py`) is drawn the same way by 42pal
  (`tester_panel` in `pal42/cli/display.py`), Pushterator and Linerator. Change all of them together.
- Every text the user sees goes through `t()` and has its French in `pfmt/locales/fr.json`;
  `tests/test_locales.py` checks it.
- Small, focused commits in [Conventional Commits](https://www.conventionalcommits.org/), with a full
  sentence that says the behavior, like `fix: a smaller CPU limit of the user is kept, never raised to the
  timeout and 1 s`.
