# Setup and development

[Back to the README](../README.md)

The [quick start](../README.md#quick-start) covers the first run. This page covers the rest.

## Language models

Flint works with any provider that offers an OpenAI-compatible API. It uses the first key it finds, in `.streamlit/secrets.toml` or in environment variables:

| Setting | Provider |
| --- | --- |
| `GEMINI_API_KEY` | Google Gemini, the default |
| `GROQ_API_KEY` | Groq |
| `OPENAI_API_KEY` | OpenAI |
| `FLINT_API_KEY` | Any other. Set `FLINT_BASE_URL` and `FLINT_MODEL` as well |

`FLINT_MODEL` also overrides the default model of the others. The Gemini models are tried in the order of `GEMINI_MODELS` in `flint/agent.py`. Flint is tested with Gemini.

## Tests

```bash
pip install pytest
pytest
```

The tests use a stand-in for the language model, so they need no key and cost nothing.

To see how the real model does, ask it a fixed set of questions and check its answers. This needs a key and uses your allowance:

```bash
python scripts/check_answers.py
```

Add numbers to run only some of them, such as `python scripts/check_answers.py 2 7`, and `-v` to read the replies. Free allowances have a limit per minute, so a full run can fail part of the way.

## Where things are

| Path | Purpose |
| --- | --- |
| `app.py` | The pages: home, chat and dashboard |
| `flint/agent.py` | The conversation with the language model, and the figure check |
| `flint/tools.py` | The analyses the model can run |
| `flint/metrics.py` | Every calculation |
| `flint/scope.py` | Keeps answers on the chosen month and filters |
| `flint/profile.py` | Reads and checks the product profile |
| `flint/stories.py` | What stood out in a month |
| `flint/brief.py` | The month's headline |
| `flint/charts.py`, `flint/visuals.py` | Charts, and drawings such as the infographic |
| `flint/chats.py` | Saved chats, and answers being worked on |
| `flint/suggest.py` | Questions suggested while typing |
| `flint/theme.py`, `flint/styles.py` | Colours, font and page styles |
| `flint/page.js` | What Streamlit has no widget for: smooth page changes, the theme switch, suggestions, the story and saving an infographic |
| `flint/simulate.py` | Creates the data |
| `products/music.toml` | The product profile |
| `scripts/refresh_data.py` | Adds finished months to the database |
| `scripts/check_answers.py` | Checks answers from the real model |
| `tests/` | The tests |

## Good to know

- **Restart after changes.** Streamlit doesn't reload files in `flint/` or `products/`.
- **Upgrading Streamlit.** `flint/page.js` and `flint/styles.py` rely on Streamlit's own buttons and page structure. After an upgrade, check the theme switch, the sidebar and changing pages.
- **Colours.** They are in `flint/styles.py` for the page, `flint/theme.py` for charts and `.streamlit/config.toml` for Streamlit's widgets.
- **Hosting.** Chats are kept in `data/chats.db`, which git ignores. Many free hosts wipe their disk when they restart, so keeping chats there would need a hosted database. There are no accounts, and everyone who can open the app uses your model key.
