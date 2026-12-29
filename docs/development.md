# Setup and development

[Back to the README](../README.md)

The [quick start](../README.md#quick-start) covers the first run. This page covers the rest.

## Language models

Flint works with any provider that offers an OpenAI-compatible API. Put a key in `.streamlit/secrets.toml` or in an environment variable. With several keys, the providers are tried in this order:

| Setting | Provider |
| --- | --- |
| `GEMINI_API_KEY` | Google Gemini, the default |
| `GROQ_API_KEY` | Groq |
| `OPENAI_API_KEY` | OpenAI |
| `FLINT_API_KEY` | Any other. Set `FLINT_BASE_URL` and `FLINT_MODEL` as well |

Without `FLINT_API_KEY`, `FLINT_BASE_URL` and `FLINT_MODEL` change the first provider you have a key for. The Gemini models are tried in the order of `GEMINI_MODELS` in `flint/agent.py`. Flint is tested with Gemini.

**Add a second provider.** Then Flint keeps working when the first is down, over its limit or has rejected the key. A model that fails goes to the back of the queue for a while. Groq's free plan suits a backup but not much more: at the time of writing it allows [8,000 tokens a minute](https://console.groq.com/docs/rate-limits), and one question needs roughly 10,000 because it takes at least two requests of about 5,000. Questions go to whichever provider answers, so check the data terms of each.

## Limits on use

Everyone who can open the app uses your model key, so Flint limits questions in any 24 hours:

| Setting | Limit | Default |
| --- | --- | --- |
| `FLINT_QUESTIONS_PER_VISITOR` | Questions from one browser | 50 |
| `FLINT_QUESTIONS_PER_DAY` | Questions from everyone together | 500 |

Set them in the same places as the key. `0` means no limit. A question doesn't count if no model could be reached. Otherwise asking again counts too, and deleting a chat gives nothing back. A visitor who clears their cookies starts again, so the limit for everyone is the one that protects your key. One question can need several calls to the model. A question can be up to 4,000 characters (`LONGEST` in `flint/chats.py`).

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
| `flint/guard.py` | Takes out private details, and checks replies for wrong directions and leaked instructions |
| `flint/plain.py` | Answers without a model, when none can be reached |
| `flint/metrics.py` | Every calculation |
| `flint/scope.py` | Keeps answers on the chosen month and filters |
| `flint/profile.py` | Reads and checks the product profile |
| `flint/stories.py` | What stood out in a month |
| `flint/brief.py` | The month's headline |
| `flint/charts.py`, `flint/visuals.py` | Charts, and drawings such as the infographic |
| `flint/chats.py` | Saved chats, limits on use, and answers being worked on |
| `flint/suggest.py` | Questions suggested while typing |
| `flint/theme.py`, `flint/styles.py` | Colours, font and page styles |
| `flint/page.js` | What Streamlit has no widget for: smooth page changes, the theme switch, suggestions, the story and saving an infographic |
| `flint/simulate.py` | Creates the data |
| `products/music.toml` | The product profile |
| `scripts/refresh_data.py` | Adds finished months to the database |
| `scripts/check_answers.py` | Checks answers from the real model |
| `tests/` | The tests |

## When something goes wrong

Visitors see a short message. The reason is in the terminal, or in the logs of your host.

| What fails | What Flint does | What you can do |
| --- | --- | --- |
| A model is busy, slow, over its limit or stops part-way | Tries the next model, then the next provider | Add a [second provider](#language-models) |
| A key is rejected | Uses the other providers for ten minutes, then tries it again | Replace the key |
| No model can be reached | Works out the figures itself for questions it recognises, and says that no AI was used | Wait, or check the provider's status page |
| A provider's safety filter blocks a question | Declines politely. It doesn't try another provider | |
| `data/chats.db` is damaged | Renames it to `chats.db.damaged-…` and starts a new one | Delete the old file once you don't need it |
| The disk is full or read-only | Keeps chats in a temporary file and says they will be lost | Free some space, then restart |
| A saved chat can't be read | Opens the home page and says so | |
| A chart can't be drawn | Shows a message in its place, with the rest of the page | |
| `data/flint.db` or the product profile can't be read | Shows "Flint can't start right now" | Run `git checkout data/flint.db`, or fix the line named in the terminal, then reload |
| The monthly refresh fails | Keeps last month's data. Nothing half-finished is saved | Open the failed run under **Actions** |

## Good to know

- **Restart after changes.** Streamlit doesn't reload files in `flint/` or `products/`.
- **Upgrading Streamlit.** `flint/page.js` and `flint/styles.py` rely on Streamlit's own buttons and page structure. After an upgrade, check the theme switch, the sidebar and changing pages.
- **Colours.** They are in `flint/styles.py` for the page, `flint/theme.py` for charts and `.streamlit/config.toml` for Streamlit's widgets.
- **Hosting.** Chats are kept in `data/chats.db`, which git ignores. Many free hosts wipe their disk when they restart, so keeping chats there would need a hosted database. The count of questions is in the same file, so it starts again too. There are no accounts, and everyone who can open the app uses your model key: check the [limits](#limits-on-use), use a separate key for the hosted app and set a spending limit with your provider if you pay for it.
