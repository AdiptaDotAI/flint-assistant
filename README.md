<img src="assets/logo.svg" width="56" alt="">

# Flint

Flint is an AI product analyst. Type a question, or pick a suggested one, and Flint finds what changed and where, then replies in plain English with charts. You can watch each analysis run and see what it found. The home page also shows what stood out this month and can play it as a short story. The **Dashboard** has the figures and charts, each with an **Ask** button.

Past chats are in the sidebar, where they can be renamed and deleted, and Flint's name leads back home. A question can be edited and asked again, which replaces what came after it. Flint can also interview you first: ask it to ask you questions. An answer carries on if you leave while it is being worked out.

The demo product is a made-up music streaming app with a free plan and a paid one. **All of its data is simulated.** It isn't based on any real company or its data.

## Run it

Needs Python 3.11 or later.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Flint needs a language model key to answer questions. Create `.streamlit/secrets.toml`, which git ignores, with a [Gemini API key](https://aistudio.google.com/apikey):

```toml
GEMINI_API_KEY = "your-key"
```

Then start it and open http://localhost:8501:

```bash
streamlit run app.py
```

## Try asking

- Why did the free-to-paid rate fall in November?
- Where do free listeners stop before upgrading?
- Why did the cancellation rate rise in October?
- Where should we focus to get more upgrades?
- Which features do paying listeners use more?
- Create an infographic for Germany

Questions Flint can answer are suggested as you type. **What can I ask?** in the sidebar lists more questions, every figure and every way to split them.

## The product profile

`products/music.toml` describes the product being analysed: every metric, segment, feature and data field with its label and definition, which splits would mislead, the suggested questions and what the dashboard shows first. The dashboard, charts and Flint all read from it, so a change there shows up everywhere. A profile that contradicts itself is refused when the app starts.

To read it in the app, open **About this data** in the sidebar.

The step that turns the database tables into figures per person and month is still written for this product, in `_periods` in `flint/metrics.py`.

## Light and dark

The first visit follows the computer's setting, and the switch at the top right changes it. It uses Streamlit's own theme choice, so menus and tables change too. The colours are in `flint/styles.py` for the page, `flint/theme.py` for charts and `.streamlit/config.toml` for Streamlit's widgets. `flint/page.js` relies on Streamlit's own menu and sidebar buttons, so check the switch, the sidebar and page changes after upgrading Streamlit.

If the computer is set to reduce motion, things fade instead of moving.

## Chats

Chats are saved in `data/chats.db`, which git ignores, under a random id kept in a cookie. There are no accounts: each browser sees only its own chats, and clearing its cookies loses them. Many free hosts wipe their disk when they restart, so keeping chats there would need a hosted database.

## Data

`data/flint.db` is a SQLite database with these tables:

| Table | One row for each |
| --- | --- |
| `users` | listener, with sign-up date, country, device, age group and sign-up source |
| `activity` | listener and day, with app version, plays, minutes, features used and upgrade steps |
| `plan_changes` | upgrade or cancellation, with the reason for cancelling |
| `releases` | app version |
| `briefs` | month's headline |
| `simulator_state` | listener the simulator still treats as around. Flint never reads it |

`flint/simulate.py` creates the data. Some months contain a deliberate problem or success, so that there is something real to find.

### Monthly refresh

On the 1st of each month, `.github/workflows/refresh-data.yml` runs `scripts/refresh_data.py` on GitHub. It adds the month that just finished, checks it, runs the tests and saves the database to the repository. Earlier months never change, and nothing is saved if a check fails.

A script creates the numbers. The language model only words the headline, from calculated figures, and a plain version is used if the model isn't available or gets a figure wrong. For the worded version, add `GEMINI_API_KEY` under Settings > Secrets and variables > Actions.

To refresh by hand, run `python scripts/refresh_data.py`. Add `--rebuild` to start again from the first month.

## How answers are produced

The language model decides which of Flint's 12 analyses to run, reads the results and writes the reply. The analyses are plain Python over the database, and the dashboard uses the same calculations. A question says what it covers, such as "on Android in October", and covers everyone in the latest month if it doesn't. One asked from the dashboard keeps the dashboard's month and filters, which the code applies rather than the model (`flint/scope.py`), unless it names something else. Each line of a reply is shown only once its figures have been checked against the results, and Flint has to correct any that don't match. The check can still miss a wrong small whole number, and a model can misread a result, so open the steps above an answer, or ask for a table, before relying on it.

What you type, the conversation and the results are sent to the model provider.

Gemini is the default. If a model is overloaded, Flint tries the next one in `GEMINI_MODELS` (`flint/agent.py`). To use another provider, set `GROQ_API_KEY`, `OPENAI_API_KEY`, or `FLINT_API_KEY` with `FLINT_BASE_URL` and `FLINT_MODEL`. `FLINT_MODEL` also overrides the default model. Environment variables work too.

## Project layout

| Path | Purpose |
| --- | --- |
| `app.py` | The pages: home, chat and dashboard |
| `flint/chats.py` | Saved chats, and answers being worked on |
| `flint/stories.py` | What stood out in a month |
| `flint/visuals.py` | Drawings, including the infographic |
| `flint/agent.py` | Conversation with the language model |
| `flint/tools.py` | The analyses the model can run |
| `products/music.toml` | What the data means, what to measure and how to talk about it |
| `flint/profile.py` | Reads and checks the product profile |
| `flint/metrics.py` | Every calculation |
| `flint/charts.py` | Charts |
| `flint/brief.py` | The month's headline |
| `flint/simulate.py` | Creates the data |
| `flint/scope.py` | Keeps answers on the chosen month and filters |
| `flint/suggest.py` | Questions suggested while typing |
| `flint/theme.py`, `flint/styles.py` | Colours, font and page styles |
| `flint/page.js` | What Streamlit has no widget for: smooth page changes, the theme switch, suggestions, the story and saving an infographic |
| `assets/logo.svg` | The logo |
| `scripts/refresh_data.py` | Adds finished months to the database |
| `scripts/check_answers.py` | Asks the real model a set of questions and checks its answers |
| `tests/` | Run with `pip install pytest`, then `pytest`. Uses a stand-in model, so no key is needed |
