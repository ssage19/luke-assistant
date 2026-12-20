# Contributing

Thank you for looking. LUKE is a small project with one maintainer, so issues and pull requests may take a few days.

## Before you start

- Read [ARCHITECTURE.md](ARCHITECTURE.md) (one page), [SECURITY.md](SECURITY.md) and [CLAUDE.md](CLAUDE.md) (the
  rules Luke is built on and the repository's conventions).
- For anything bigger than a fix, open an issue first and say what you want to change and why.
- Luke reads Claude Code's screen, which changes between versions. If something broke after a Claude Code update, say
  which version (`claude --version`).

## Setting up

```sh
git clone https://github.com/ssage19/luke-assistant.git luke
cd luke
python3.11 interface/setup.py        # Windows: py -3.11 interface\setup.py
python3 interface/doctor.py          # Windows: python interface\doctor.py
```

`setup.py` makes `interface/server-venv` with the pinned packages and downloads the speech models. You need Claude
Code (or another provider, chosen in the first-run wizard) to talk to Luke, but not to run the offline tests.

## Tests

```sh
python tests/run.py           # the offline suites: no running Luke, no Claude, no browser
python tests/run.py --list    # what each suite covers and needs
python tests/run.py --all     # also the live ones (a running Luke, real Claude, Playwright with Edge)
ruff check interface tests    # settings in ruff.toml
```

- Every pull request needs the offline suites and `ruff` passing, and a behaviour change needs a test that fails
  without it. Add a new suite to `SUITES` in `tests/run.py`.
- **The page** is built from `interface/ui/src`: edit there, then run `python interface/ui/build_page.py`
  (`--check` fails when `index.html` is out of date). Never edit `interface/ui/index.html` by hand; commit the
  rebuilt file with its sources.
- `LUKE_PAGE_FILE=<path to index.html>` makes the browser suites load that page, so a branch's page can be tested
  against a running Luke.
- **Claude Code updates:** `python tests/screens/capture.py` saves a new version's real screens and
  `python tests/screens/t_screens.py --write <version>` records what the reader makes of them; a difference from the
  previous version is the thing to fix in `luke_screen.py`.
- **Decisions:** `eval/brain_build/bench.py` runs Luke's prompt through real Claude on recorded cases. Run it, and add
  a case, for any change to `interface/system_prompt.md` or the actions.

## Pull requests

- One change per pull request, with a description of what changed, why, how you tested it and what you could not test.
- Add a line to `CHANGELOG.md` under the next version for anything a user would notice.
- **Safe by default:** a new behaviour that acts without asking belongs behind Hands-free or another setting that is
  off for new installs, and a setting that loosens safety must be read back when changed by voice
  (`SET_REG[].loosen` in `interface/ui/src/js/33-settings-voice.js`).
- **Design:** follow [docs/design.md](docs/design.md) for anything visual.

## No personal data

Tests, fixtures, screenshots and examples must not contain real names, e-mail addresses, user folders, machine or
tailnet names, phone details or real project names. Use made-up projects (Heron Yard, Kestrel Forge, Wren Mill, The
Anchored, Yarrow Panel), synthesized voices and scratch folders only, never anyone's own voice recordings. Run
`git status` before committing: everything Luke keeps about you is git-ignored, and should stay that way.

## Licence

By contributing you agree that your contribution is licensed under the MIT licence in [LICENSE](LICENSE).
