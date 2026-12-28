# Listener Insights

Listener Insights is a product analytics tool with an AI analyst called Flint. Type a question, or pick a suggested one, and Flint finds what changed and why, then replies in plain English with charts. The first screen also shows the month's biggest change, and the **Dashboard** tab has the figures and charts, each with an **Ask** button.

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
- Why did the cancellation rate rise in October? (choose October 2026 first)
- Where should we focus to get more upgrades?
- Which features do paying listeners use more?
- Create an infographic for Germany

**What can I ask?** at the top lists more questions, every figure and every way to split them.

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

The language model decides which of Flint's 12 analyses to run, reads the results and writes the reply. The analyses are plain Python over the database, and the dashboard uses the same calculations. Answers cover the month and filters on screen, which the code applies rather than the model (`flint/scope.py`), unless the question names something else. Figures in a reply are checked against the results, and Flint has to correct any that don't match. The check can still miss a wrong small whole number, and a model can misread a result, so look at the data table before relying on an answer.

What you type, the conversation and the results are sent to the model provider.

Gemini is the default. If a model is overloaded, Flint tries the next one in `GEMINI_MODELS` (`flint/agent.py`). To use another provider, set `GROQ_API_KEY`, `OPENAI_API_KEY`, or `FLINT_API_KEY` with `FLINT_BASE_URL` and `FLINT_MODEL`. `FLINT_MODEL` also overrides the default model. Environment variables work too.

## Project layout

| Path | Purpose |
| --- | --- |
| `app.py` | Dashboard and chat |
| `flint/agent.py` | Conversation with the language model |
| `flint/tools.py` | The analyses the model can run |
| `flint/metrics.py` | Metric definitions and every calculation |
| `flint/charts.py` | Charts |
| `flint/brief.py` | The month's headline |
| `flint/simulate.py` | Creates the data |
| `flint/scope.py` | Keeps answers on the chosen month and filters |
| `flint/theme.py`, `flint/styles.py` | Colours, font and page styles |
| `scripts/refresh_data.py` | Adds finished months to the database |
| `scripts/check_answers.py` | Asks the real model a set of questions and checks its answers |
| `tests/` | Run with `pip install pytest`, then `pytest`. Uses a stand-in model, so no key is needed |
