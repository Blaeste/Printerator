# Security Policy

## Supported versions

Only the latest tag of Printerator is supported. That is the version the Testers menu of
[42pal](https://github.com/Blaeste/42pal) installs: it pins a tag and a commit of each tester. If you run an
older version, update first and check that the problem is still there.

## Report a vulnerability

Report it privately, with GitHub's private vulnerability reporting:
<https://github.com/Blaeste/Printerator/security/advisories/new> (the **Security** tab, then **Report a
vulnerability**), never in a public issue or a pull request. It may be written in English or French.

In scope:

- anything Printerator itself writes, deletes or runs outside the files it uses: its temporary folder
  (`printerator-…` in the system's temporary folder, with the copy of the project, removed at the end),
  `~/.42pal/settings.json` (the last project tested) and the file given to `--json`;
- any change to the project you test: Printerator works on a copy and only reads the project.

Out of scope: your own programs. Printerator builds and runs the project you give it, on your machine and with
your rights: that is what it is for.

In your report, give:

- what `./printerator --version` prints, your system and your Python version;
- the steps to reproduce the problem;
- what someone could do with it;
- a fix, if you have one.

## Response

Printerator is a personal project, maintained in spare time: reports are handled on a best-effort basis, with
no fixed delay. A fix comes in a new tag, and reaches the Testers menu of 42pal once 42pal pins that tag.
