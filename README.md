<div align="center">

<img src="assets/logo.svg" width="84" alt="Flint logo">

# Flint

**Ask your product data a question. Get the answer, the chart and what to check next.**

An AI product analyst for product managers and product owners.

![Python 3.12+](https://img.shields.io/badge/python-3.12+-2463DB)
![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-C2185B)
![Data: simulated](https://img.shields.io/badge/data-100%25%20simulated-0B1B38)
[![License: MIT](https://img.shields.io/badge/license-MIT-2463DB)](LICENSE)

[Features](#features) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Documentation](#documentation) · [Roadmap](docs/roadmap.md)

<img src="docs/images/demo.gif" width="860" alt="Someone asks why upgrades dropped in November. Flint runs an analysis, then writes a reply that points to payments on Android app version 6.2.">

</div>

> [!NOTE]
> The demo product is a made-up music streaming app, and **all of its data is simulated**. It isn't based on any real company, its product or its data.

## Why Flint

A dashboard tells a product manager that a number moved. Finding out where it moved, whether it matters and what to look at next usually means a queue, a query or an afternoon.

Flint is for the question that comes after the dashboard. You ask it in your own words. It chooses the analysis, runs it on the data, shows its steps and replies in plain English.

- **The model doesn't do the maths.** It decides which analysis to run. The figures come from ordinary Python over the database.
- **Figures are checked before you see them.** A line with a number that can't be traced back to the results is held back and corrected.
- **It says where, not why.** The data can show that a drop came from one app version. It can't show the cause, so Flint offers causes only as things to check.

## Features

| | |
| --- | --- |
| **Ask in plain words** | "Why did upgrades drop on Android?" Follow up, dig deeper, or edit a question and ask it again. |
| **See the work** | Each analysis shows as it runs, and every answer keeps its steps. |
| **Answers made for you** | Ask Flint to ask *you* questions. It learns your role and goal, then picks the findings that matter to you. |
| **Charts and infographics** | Flint draws the chart that suits the answer, and one-page summaries you can save as an image. |
| **What stood out** | The home page opens with the month's biggest change, good news and best opportunity, and can play them as a short story. |
| **Dashboard** | The headline figures, the path from free to paid, retention and feature use. Every card has an **Ask** button. |
| **Past chats** | Saved in the sidebar, where you can rename and delete them. |
| **Any screen** | Phone to wide monitor, light and dark. |

<table>
<tr>
<td width="50%"><img src="docs/images/home.webp" alt="Home page with the question box and what stood out in November"><br><sub><b>Home</b>: ask anything, or start from what stood out</sub></td>
<td width="50%"><img src="docs/images/interview.webp" alt="Flint asking the user about their role, with answers to tap"><br><sub><b>Tailored answers</b>: Flint asks about your role first</sub></td>
</tr>
<tr>
<td><img src="docs/images/answer-charts.webp" alt="Charts showing that the drop in upgrades came from Android and app version 6.2"><br><sub><b>Charts</b>: where a change came from, down to the app version</sub></td>
<td><img src="docs/images/infographic.webp" alt="One-page infographic for November 2026"><br><sub><b>Infographic</b>: a month on one page, ready to save</sub></td>
</tr>
<tr>
<td><img src="docs/images/dashboard.webp" alt="Dashboard with five headline figures and charts"><br><sub><b>Dashboard</b>: each figure has an Ask button</sub></td>
<td><img src="docs/images/dashboard-dark.webp" alt="The same dashboard in the dark theme"><br><sub><b>Dark theme</b>: follows your computer, or the switch</sub></td>
</tr>
</table>

## Quick start

You need Python 3.12 or later and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/AdiptaDotAI/flint-assistant.git
cd flint-assistant
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

On Windows, use `.venv\Scripts\activate` to activate and `copy` instead of `cp`.

Put your key in `.streamlit/secrets.toml`, which git ignores. Then start Flint and open http://localhost:8501:

```bash
streamlit run app.py
```

Without a key, the dashboard and the monthly findings still work, but Flint can't answer questions. Groq, OpenAI and other compatible providers work too: see [Setup and development](docs/development.md#language-models).

### Things to ask first

- Why did the free-to-paid rate fall in November?
- Why did the cancellation rate rise in October?
- Where should we focus to get more upgrades?
- Ask me a few questions, then tailor the insights to me
- Create an infographic for Germany

Some months contain a deliberate problem or success, so there is something real to find.

## How it works

```mermaid
flowchart LR
    Q([Your question]) --> M[Language model<br/>chooses the analysis]
    M --> T[12 analyses<br/>plain Python]
    P[(Product profile<br/>what the data means)] -.-> M
    P -.-> T
    D[(SQLite database)] --> T
    T -->|figures| M
    M --> C{Do the figures<br/>match the results?}
    C -->|no| M
    C -->|yes| A([Answer, charts<br/>and next questions])
```

What the data means lives in one file, [`products/music.toml`](products/music.toml): every metric, segment, feature and label. The dashboard, the charts and Flint all read from it, which is the first step to pointing Flint at a different product.

Read more in [How Flint works](docs/how-it-works.md).

## Documentation

| Guide | What it covers |
| --- | --- |
| [Using Flint](docs/using-flint.md) | What to ask, how to read an answer, the dashboard and chats |
| [How Flint works](docs/how-it-works.md) | From question to checked answer, the 12 analyses and the known limits |
| [Data and product profile](docs/data-and-profile.md) | The simulated data, the monthly refresh and how to describe a product |
| [Setup and development](docs/development.md) | Settings, models, tests and where everything is in the code |
| [Roadmap](docs/roadmap.md) | What is built and what comes next |
| [Changelog](CHANGELOG.md) | What changed and when |
| [Contributing](CONTRIBUTING.md) | Branches, commits and checks |

## Privacy

- What you type, the conversation and the results of each analysis are sent to the language model provider you choose. With several keys, that can be any of them.
- Email addresses, phone, card and ID numbers and keys are taken out first. Names and other private details aren't, so leave them out.
- Chats are saved in a file on the computer that runs Flint. There are no accounts and no usage tracking of Flint's own.
- Don't put real customer data into this demo.

## Status

Flint is a personal project and a work in progress. It runs on your own computer, and there is no hosted version yet. Ideas and bug reports are welcome in [Issues](../../issues).

## License

[MIT](LICENSE) © AdiptaDotAI
