# How Flint works

[Back to the README](../README.md)

Flint splits the job in two. A language model does what it is good at: understanding the question, choosing the analysis and writing the reply. Plain Python does what has to be exact: every calculation.

## From question to answer

```mermaid
sequenceDiagram
    actor You
    participant App as Flint
    participant Model as Language model
    participant Tools as Analyses
    You->>App: Why did upgrades drop on Android?
    App->>Model: Question, product profile, month and filters
    Model->>Tools: explain_change(metric: upgrades)
    Note over App,Tools: Code applies the month and filters
    Tools-->>Model: Figures
    Tools-->>App: Chart and step
    Model-->>App: Reply, line by line
    App->>App: Check each line's figures
    App-->>You: Reply, charts and next questions
```

1. **Work out what the message needs.** Not every message asks for figures. Someone may want an opinion, an explanation, a draft to send, or to be asked questions first.
2. **Run the analyses.** The model calls one to three of the twelve below.
3. **Keep to what was asked.** A chat started from the dashboard has a month and filters. Code applies them to every analysis, because a model can forget them. Naming something else in the question overrides them (`flint/scope.py`).
4. **Check the figures.** A line is shown only once its figures have been found in the results, or can be worked out simply from them. If they can't, the model is told and has to correct them.
5. **Show the work.** The steps, charts and three likely follow-ups come with the reply.

## The twelve analyses

| Analysis | What it does |
| --- | --- |
| `overview` | All headline figures against the month before |
| `trend` | One metric over time, by month or week |
| `compare` | One metric for each value of a segment |
| `breakdown` | One metric split two ways at once |
| `explain_change` | Finds which segments a change came from, then looks inside the main one |
| `funnel` | From free to paid, step by step |
| `retention` | How many new listeners stay, week by week |
| `features` | How many people use each feature, free and paid |
| `reasons` | Why people cancelled |
| `priorities` | What each lagging segment would add by reaching the overall rate |
| `profile` | Everything about one segment, such as Android, against everyone |
| `infographic` | A month on one page |

The dashboard uses the same calculations, so the two agree.

## Choices worth explaining

**Tools instead of generated SQL.** A model that writes its own queries can be wrong in ways that look right. A fixed set of tested analyses limits what Flint can answer, but each answer comes from code that has been checked.

**Knowing when nothing happened.** Small groups move about by chance. Flint compares a change with the normal movement for a group of that size, and says so when a change isn't clearly bigger.

**Refusing misleading splits.** Some combinations give nonsense. Splitting the upgrade rate by plan is one, because upgrading is what decides the plan. The product profile lists these with the reason, and Flint explains instead of answering.

**"Came from", not "because of".** The data shows where and when something changed, not why.

**Several models in turn.** Free models are often overloaded. If one doesn't respond, Flint tries the next, then the next provider you have a key for. If none can be reached, it still works out the figures for questions it recognises, without an explanation.

## Guardrails

Rules written for a model can be talked around, so the ones that matter most are plain code.

| Guardrail | How |
| --- | --- |
| No invented figures | Every figure in a reply is checked against the results before it is shown |
| No reversed directions | "Rose from 5% to 4%" is sent back to be corrected |
| No access beyond the analyses | The model can only call twelve read-only analyses. It can't run code or queries, open links or change anything |
| Less private data sent | Email addresses, phone, card and ID numbers and keys are taken out before a question is saved or sent |
| No unsafe content on the page | Replies are shown as text, so code, links and images in them do nothing |
| Its instructions stay private | A reply that copies them is replaced |
| Fair use | Limits on questions a day and on their length |
| Stays on its subject | An instruction to the model, so it usually holds but isn't certain. The provider's own safety filters apply as well |

## Known limits

- The figure check can miss a wrong small whole number, up to 10, or a wrong number that happens to match another figure in the results.
- A model can describe a correct figure wrongly, or leave out something that matters.
- Flint can only answer what its twelve analyses cover. It says so when a question goes beyond them.
- Taking out private details relies on patterns. It misses names, addresses and anything written in an unusual way.
- Replies usually take a few seconds, and longer when the model provider is busy.
- One step is still written for the demo product: turning the raw tables into figures per person and month (`_periods` in `flint/metrics.py`).
