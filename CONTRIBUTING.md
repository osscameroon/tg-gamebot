# Contributing to Telegram Quiz Bot

Fork this repository, clone your fork, and create a branch from `master`. Use Python 3.8 to match the project's CI configuration. From the repository root, run:

```sh
make install-deps
```

## Check your changes

Run both checks before opening a pull request:

```sh
make lint
venv/bin/python -m pytest src/tests
```

The lint target runs flake8 with the same checks as CI. Read its output and fix findings before submitting. Confirm pytest collects the tests and that all of them pass. Add tests under `src/tests` for behavior you change. Run the checks again after addressing review feedback.

## Open a pull request

Push your branch to your fork and open a pull request against `osscameroon/tg-gamebot:master`. Link the issue, summarize what changed, and include the lint and test results. If you tested a bot interaction manually, describe what you tried and what happened. Keep bot tokens and local `.env` files out of commits and pull requests.
