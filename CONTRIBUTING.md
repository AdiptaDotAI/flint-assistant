# Contributing

Flint is a personal project, so there is no promise of a quick reply, but bug reports and ideas are welcome in [Issues](../../issues). For anything larger than a small fix, open an issue before you start, so that we agree on it first.

## Branches

`main` always works. Every feature, fix or change gets its own branch from `main` and is merged back when it is done. Merged branches are kept, so each piece of work can still be looked up.

| Prefix | For | Example |
| --- | --- | --- |
| `feat/` | Something new or improved | `feat/analyst-team` |
| `fix/` | Something that was wrong | `fix/chart-labels` |
| `docs/` | Documentation only | `docs/readme-and-guides` |
| `ci/` | Automatic checks | `ci/run-tests` |
| `chore/` | Everything else | `chore/community-files` |

Merge with a merge commit rather than a squash, so that the history shows which branch a change came from:

```bash
git checkout main
git merge --no-ff feat/analyst-team
```

## Commits

Start with what the commit does, as an instruction: "Add a retention analyst". Explain why in the body if it isn't obvious.

## Before you merge

1. Run the tests: `pip install pytest`, then `pytest`. They need no key.
2. If you changed how Flint answers, also run `python scripts/check_answers.py`, which asks the real model.
3. If you changed how something looks, check it on a phone and a wide screen, in light and dark.
4. Update the guides and `CHANGELOG.md` if someone using Flint would notice the change.

## Ground rules

- **Simulated data only.** Never add real customer or company data.
- **Never commit keys.** They belong in `.streamlit/secrets.toml`, which git ignores.
- **Figures come from code.** The language model chooses analyses and writes. It doesn't calculate.
- **Product facts go in the profile.** Labels, definitions and segments belong in `products/`, not in the code.

[Setup and development](docs/development.md) shows where everything is.
