# Data and product profile

[Back to the README](../README.md)

## The simulated product

The demo is a music streaming app that doesn't exist. It has a free plan and a paid plan, listeners in six countries, and apps for Android, iPhone and the web. The numbers come from a script with random choices and fixed rules (`flint/simulate.py`). No real person, company or data set was used.

A few months contain something deliberate, such as an app version that breaks payments, so that a good question has a real answer. The rest is ordinary movement, which Flint should recognise as nothing special.

## The database

`data/flint.db` is a SQLite file that comes with the repository.

| Table | One row for each |
| --- | --- |
| `users` | listener, with sign-up date, country, device, age group and sign-up source |
| `activity` | listener and day, with app version, plays, minutes, features used and upgrade steps |
| `plan_changes` | upgrade or cancellation, with the reason for cancelling |
| `releases` | app version |
| `briefs` | month's headline |
| `simulator_state` | listener the simulator still treats as around. Flint never reads it |

Every field is defined in `products/music.toml`. In the app, open **About this data** in the sidebar.

## The monthly refresh

```mermaid
flowchart LR
    A[1st of the month] --> B[Simulate the month<br/>that just finished]
    B --> C[Check it, and that<br/>earlier months are unchanged]
    C --> D[Write the headline]
    D --> E[Run the tests]
    E --> F[Save to the repository]
```

`.github/workflows/refresh-data.yml` runs `scripts/refresh_data.py` on GitHub. Nothing is saved if a check fails.

A script creates the numbers. The language model only words the headline, from calculated figures. If the model isn't available or gets a figure wrong, a plain version is used. For the worded version, add `GEMINI_API_KEY` under **Settings > Secrets and variables > Actions**.

To run it yourself:

```bash
python scripts/refresh_data.py
```

Add `--rebuild` to start again from the first month.

## The product profile

`products/music.toml` tells Flint what the data means. Change a label or a definition there and the dashboard, the charts and Flint's replies all follow.

| Section | What it holds |
| --- | --- |
| `product`, `plans` | What the product is, what its users are called, and what isn't in the data |
| `metrics` | What each figure means, how it is calculated, whether lower is better, and how big a change counts as news |
| `features` | What people can use |
| `segments` | Ways to split people, with other words users might say for them |
| `not_split` | Combinations that would mislead, and why |
| `funnel` | The steps to paying |
| `dashboard`, `questions` | What the pages show and suggest |
| `data` | Every field in the database, with its definition |

A metric looks like this:

```toml
[metrics.conversion]
label = "free-to-paid rate"
meaning = "share of active free listeners who upgraded to Premium in the period"
top = "upgraded"
bottom = "could_upgrade"
of = "active free listeners"
unit = "percent"
news_at = 0.6
```

A profile that contradicts itself is refused when the app starts, with a message that says what to fix.

### Using another product

This isn't ready yet. The labels, definitions, segments and questions are in the profile, but `_periods` in `flint/metrics.py` still expects the music app's tables. Making that step general is on the [roadmap](roadmap.md).
