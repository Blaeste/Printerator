# Printerator

<p align="center">
  <img src="docs/images/home.png" alt="The first screen: the ft_printf projects found on the computer" width="760">
</p>

A tester for **ft_printf** (subject version 12.1). It builds your `libftprintf.a` on a copy and checks the
Makefile, `ar`, the header, the libft, the functions you use, the README and the norm. Then it compares
ft_printf with the real printf on thousands of formats: every conversion with its limits, every flag of the
bonus with every width and precision, and random formats. It makes `write` and each `malloc` fail, and checks
every case for leaks and memory errors. Everything shows live. A comparator puts ft_printf and printf side by
side, piece by piece, to see where they differ.

> A helper tool, not an oracle: it does not cover every test of the evaluation. Test your project yourself
> too.

## Install

Nothing to install: Python 3.10 or newer (the system one on the campus machines), `make` and `cc`.

```sh
git clone https://github.com/Blaeste/Printerator.git printerator
cd printerator
./printerator
```

It runs on Linux and WSL. norminette is optional: without it, the norm is skipped.

## Use it

```sh
./printerator                       # full screen: it finds your ft_printf, or you type its folder
./printerator ../ft_printf          # full screen, this project at once
./printerator ../ft_printf --plain  # the report line by line (also when the output is a pipe)
```

In full screen, the first screen lists the ft_printf projects found in your home folder (any folder whose
Makefile builds `libftprintf.a`). The one tested last comes first. Type a path and the list follows it, with
the folders inside (★ for a project, `..` to go up). ↑↓ move, Enter opens a folder or tests a project, Tab
completes.

<p align="center">
  <img src="docs/images/run.png" alt="A run: the tests by conversion, and a cell a test for each suite" width="760">
</p>

During the run, the checks and the failures show as they come. On the side, each suite fills up with a cell a
test, green or red. Then the whole report. `r` runs again, `v` opens the comparator, Esc chooses another
folder.

Your project is never touched: Printerator copies it (without the `.o` and `.a` files), builds the copy with
your Makefile and tests the library it gives.

## What it checks

| Step | Checks |
|---|---|
| Makefile | `NAME = libftprintf.a`, the rules `$(NAME) all clean fclean re`, `cc` with `-Wall -Wextra -Werror`, the library made with `ar` (`libtool` is forbidden), no relink, what `clean`, `fclean` and `re` do, the libft in a `libft/` folder built with its own Makefile |
| Code | `ft_printf.h` with the prototype, no function of the libc but `write`, `malloc` and `free` (read in the library with `nm`) |
| README | its first line in italics with your login, the sections Description, Instructions and Resources (with the use of AI), the algorithm and the data structure explained |
| Norm | norminette on the `.c` and `.h` files |
| Conversions | `%c %s %p %d %i %u %x %X %%` alone and mixed: the limits (`INT_MIN`, `UINT_MAX`, `ULONG_MAX` for `%p`), `NULL` for `%s` and `%p`, the nul character, plain text, long strings, 30 conversions in a row. The output and the return value, against printf |
| Bonus | with `make bonus`: every combination of the flags `-0# +` that C defines for each conversion, with widths and precisions, on a few values each (about 4,400 cases), and random formats with flags |
| Random formats | 300 formats of text and conversions, from a seed |
| `write` fails | every `write` returns -1: printf returns -1 (0 when it has nothing to write); another return is a warning |
| `malloc` fails | each `malloc` of a case in turn returns `NULL`: no crash, no leak |
| Undefined cases | a `%` at the end, an unknown conversion, a length modifier, flags C leaves undefined (`%05s`, `%#d`, `%+u`…), `NULL` for `%s` with a precision under 6 (`%.3s`: printf prints nothing): what your ft_printf does, never counted |

The reference is the real printf of the machine: each case calls ft_printf, then `snprintf` with the same
arguments. So `%p` of `NULL` is `(nil)`, like on the campus machines. Each case runs in its own process: a
crash, a loop or a leak ends only its case. A case can end in `LEAK` (blocks still allocated when ft_printf
returns), `MEMERR` (a double free), `OOB` (a read or a write outside a block), `CRASH` or `TIMEOUT`. After 5
timeouts in a row, the next cases are not run. `malloc`, `free` and `write` go through Printerator: each
block sits next to a protected page, so an access outside it stops at once. The random formats come from a
seed (`--seed`): the same seed gives the same formats.

## The comparator

`v` after a run opens it on the cases that failed; `./printerator ../ft_printf --visualize` opens it at once
(42pal opens it this way): it looks for the cases that fail first. Type a format and its arguments, as in a
call (`42, "hi", NULL, 'x'`), and press Enter. You get the whole output of each one, with its return value.
Then each piece of the format in its own column: the text between the conversions, and each conversion with
what it gave. The pieces that differ are in red. A space shows as `·`, a newline as `⏎`, the nul byte as `␀`.

<p align="center">
  <img src="docs/images/comparator.png" alt="The comparator: ft_printf and printf side by side, piece by piece" width="760">
</p>

| Key | Effect |
|---|---|
| Enter | compare |
| Tab | from the format to the arguments |
| ↑ ↓ | the previous or the next case that failed |
| Esc | back to the report |

## Options

| Option | Effect |
|---|---|
| `--plain` | the report line by line, instead of the full screen |
| `--no-color` | no colors |
| `--seed N` | the seed of the random formats (42 by default) |
| `--timeout S` | seconds a case may take (5 by default) |
| `--only STEPS` | only these steps, comma separated: `conversions,bonus,random,write_failures,malloc_failures,info` |
| `--no-norm` | skip the norm |
| `--lang en\|fr` | the language; by default the one of 42pal (`~/.42pal/settings.json`), else English |
| `--visualize` | build ft_printf and open the comparator at once |
| `--json FILE` | the results in JSON |
| `--stream` | each event on a line of JSON, as it comes |
| `--version` | the version |

The exit code is `0` when everything passes, `1` when something fails, `2` for a wrong use.

## For other tools

`--json` and `--stream` follow the contract of [libfterator](https://github.com/Blaeste/Libfterator), so
that 42pal can run Printerator from its Testers menu. The JSON has `"format": 1`, the checks of the project in
`conformity`, each case in `tests`, notes (no bonus rule, the conversions that fail) in `notes`, and `error`
when the tests could not run. `suites` gives each suite its name in the language chosen and its row in the
panel (`{"key": "bonus_d", "name": "%d with flags", "group": "Bonus", "label": "%d", "tests": 1280}`), so that
42pal shows the same names and the same panel. `--stream` gives `start`, `step` (`subject`, then `tests`),
`check`, `plan` (the number of tests and the suites; it may come again, smaller), `phase`, `test` and
`error`.

## Credits

Many cases of the conversions come from the testers of [francinette](https://github.com/xicodomingues/francinette)
(MIT, © 2021 Francisco), by fsoares: which ones, and the license of francinette, are in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The memory engine (`engine/alloc.c`, `engine/guard.c`, `engine/lft_internal.h`): from the engine of libfterator
(github.com/Blaeste/Libfterator), by the same author. Those files are copied as they are: the last section of
`KIT.sha256` says from which commit.

## For contributors

```sh
python3 -m unittest
```

The tests use a fake ft_printf that formats with `vsnprintf`, which the subject forbids, so it can never be
handed in. No working ft_printf is in this repository. The interface uses textual and rich, copied into
`vendor/` (see [vendor/README.md](vendor/README.md)); the core (`pfmt/` outside `cli/`) is standard library
only. Many files are shared with Pushterator and Linerator, the testers of push_swap and get_next_line: that
kit is listed in `KIT.sha256`, and is changed in Pushterator (CONTRIBUTING.md says how). The plan, in French,
is in [docs/plans/printerator.md](docs/plans/printerator.md).

Before a pull request, read [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Printerator is under the MIT license: see [LICENSE](LICENSE). What keeps its own license is listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): the parts from francinette (MIT) and the libraries
in `vendor/`.
