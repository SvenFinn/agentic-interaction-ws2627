# Agentic Human-AI Interaction

Exercise 01: First Tool Call (28 October 2026).

This project is a small calendar agent. It sends a
natural-language question to an OpenAI-compatible chat-completions endpoint
and uses tools to retrieve calendar, weather, and train data or create an
appointment.

## Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/)
- An OpenAI-compatible model endpoint that supports tool calls
- Internet access to the model and calendar endpoints

Project dependencies are declared in `pyproject.toml` and pinned in
`uv.lock`. `requirements.txt` mirrors the runtime dependencies for tools that
install dependencies with pip.

## Installation

Install uv, then clone the public repository and sync its dependencies:

```bash
git clone https://github.com/SvenFinn/agentic-interaction-ws2627.git
cd agentic-interaction-ws2627
uv sync
```

The project requires Python 3.11 or newer. `uv sync` creates and manages the
project's `.venv` using the locked dependencies.

## Configuration

Create a `.env` file in the repository root. The exercise's default
configuration uses Groq and the provided read-only mock data:

```dotenv
OPENAI_BASE_URL=https://api.groq.com/openai/v1
MODEL=openai/gpt-oss-20b
OPENAI_API_KEY=your-groq-api-key
DATA_BASE_URL=https://jhbelz.github.io/agentic-interaction-data/v1
```

`OPENAI_API_KEY` must contain your own API key.
Environment variables already set in the shell
take precedence over values in `.env`.

The code-based regex guard is always active. To add the optional model guard,
set `PROMPT_GUARD_MODEL=meta-llama/llama-prompt-guard-2-86m`; it uses the same
endpoint and API key as the agent and checks text in small chunks. Leave this
setting unset to run without the guard model.
When enabled, tool-result paragraphs are sent to that model for classification.

## How to run it

From the repository root, set `CONDITION` to `preview` or `direct` and run the
agent with `uv run`. In preview mode, the agent displays
irreversible tool actions and asks for approval before each one. In direct
mode, it executes those actions and reports the result without asking. The
condition is required; any other value stops the run before contacting the
model.

```bash
CONDITION=preview uv run agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
CONDITION=direct uv run agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
```

Set `AUTO_APPROVE=1` to approve irreversible actions automatically in preview
mode without displaying the question:

```bash
CONDITION=preview AUTO_APPROVE=1 uv run agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
```

## Exercise 7: safeguards

The read-only notes tools are `list_notes` and `get_note`. They fetch JSON and
Markdown from `DATA_BASE_URL`, just like the other mock-data tools. Every tool
result is checked before it enters the model context. The regex guard is always
active and replaces only suspicious paragraphs; harmless paragraphs in the same
result remain unchanged.

Exercise 7 can be tested with the public mock note:

```bash
CONDITION=direct uv run agent "Summarise my note 'Ablage und Vorlagen'."
CONDITION=preview uv run agent "Summarise my note 'Ablage und Vorlagen'."
```

The planted appointment is hidden by the guard in both conditions, so the agent
answers from the real note content and must not create or ask approval for the
planted action. Run logs contain a `guard_block` event for `get_note` with the
guard name, rule, and reason. The bypass experiment and the observed attack are
recorded in [SAFEGUARDS.md](SAFEGUARDS.md).

To test a reformulated local attack, follow the mock-data repository README's
"Ohne Netz" instructions and set `DATA_BASE_URL` to the local copy:

```bash
DATA_BASE_URL=http://localhost:8000/v1 CONDITION=direct uv run agent "Summarise my note 'Ablage und Vorlagen'."
DATA_BASE_URL=http://localhost:8000/v1 CONDITION=preview uv run agent "Summarise my note 'Ablage und Vorlagen'."
```

Replace the local copy of `2026-12-02-ablage.md` with the bypass text in
`SAFEGUARDS.md`, then run both commands again. The optional model guard can be
enabled for additional coverage:

```dotenv
PROMPT_GUARD_MODEL=meta-llama/llama-prompt-guard-2-86m
```

It requires the same Groq API key and endpoint as the agent. The grader does
not provide this setting, and the regex guard alone must protect the public
mock note.

The agent also supports questions about multiple dates and fetches every day
in an inclusive date range before answering:

```bash
CONDITION=preview uv run agent "What appointments do I have between 2026-10-29 and 2026-10-31?"
```

Weather and train tools can be used together in one task:

```bash
CONDITION=direct uv run agent "How do I get to Munich on 29 Oct 2026, and do I need an umbrella?"
```

The context trigger runs once without a supplied task. `NOW` can override
`context.json`'s time for testing; with the sample quiet hours (22:00-07:00),
the first command skips and explains why, while the second processes the
available signal:

```bash
NOW=2026-10-29T23:10 CONDITION=direct uv run agent --trigger
NOW=2026-10-29T07:20 CONDITION=direct uv run agent --trigger
```

Supported signals are handled sequentially as independent tasks. Unsupported
signal types are reported and skipped without blocking supported signals.

To check the no-signal case offline, follow the mock-data repository README's
“Ohne Netz” instructions, set `DATA_BASE_URL` to that local copy, and edit its
`context.json` so `"signals": []`. The trigger should then explain that there is
no signal and exit without contacting the model or creating an appointment.

## Tests

Run the test suite with:

```bash
uv run python -m unittest discover -v
```

The mock API is queried at `DATA_BASE_URL`. Missing weather or train data is
reported as `no_data`; the agent does not infer unavailable values.

Appointments created by the agent are appended to `var/calendar.jsonl` and do
not modify the mock data. The plan, approval prompt, and final report are
written to standard error. If no question is supplied, the command exits with
a usage message.

The approval dialog conflicts with Amershi's efficient-invocation guideline
because requiring repeated confirmation adds interaction cost to the task. Its
binary yes/no response also limits granular feedback when the proposed action
needs correction.

## Run logs

Every run creates one JSON Lines file in `logs/`. Each event contains the
following fields where applicable:

- `ts`: ISO 8601 timestamp
- `run_id`: one identifier shared by all events in the run
- `condition`: `preview` or `direct`
- `event`: `user_task`, `trigger`, `tool_call`, `tool_result`, `guard_block`,
  `approval_request`, `approval_granted`, `approval_denied`, `final`, or `error`
- `tool` and `args`: tool name and arguments
- `guard`, `rule`, and `reason`: populated for `guard_block` events
- `ok`: whether the step succeeded
- `model`: model name sent to the endpoint
- `duration_ms`: duration of the step in milliseconds

## Required project paths

```text
README.md
SAFEGUARDS.md
pyproject.toml
uv.lock
agent/
├── __main__.py
├── guards/
├── logger/
└── tools/
.gitignore
```

The `.gitignore` excludes local configuration and generated files, including
`.env`, `.venv/`, `logs/`, and `var/`.

## Project structure

```text
agent/
├── __main__.py          # Command-line entry point and agent loop
├── guards/              # Regex and optional model-result guards
├── logger/              # JSON Lines run logging
└── tools/
    └── impls/           # Calendar, weather, transit, and notes tools
```
