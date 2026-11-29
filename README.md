# Agentic Human-AI Interaction

Exercise 01: First Tool Call (28 October 2026).

This project is a small calendar agent. It sends a
natural-language question to an OpenAI-compatible chat-completions endpoint
and uses tools to retrieve calendar, weather, and train data or create an
appointment.

## Requirements

- Python 3.11 or newer
- An OpenAI-compatible model endpoint that supports tool calls
- Internet access to the model and calendar endpoints

The project has no application dependencies beyond the package listed in
`requirements.txt`.

## Installation

Clone the public repository, create a virtual environment, and activate it:

```bash
git clone https://github.com/SvenFinn/agentic-interaction-ws2627.git
cd agentic-interaction-ws2627
python3 -m venv .venv
source .venv/bin/activate
```

On systems with multiple Python versions, use `python3.11` (or newer) for
both commands. Then install the package:

```bash
python -m pip install -r requirements.txt
```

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

## How to run it

From the repository root, activate the virtual environment and set
`CONDITION` to `preview` or `direct`. In preview mode, the agent displays
irreversible tool actions and asks for approval before each one. In direct
mode, it executes those actions and reports the result without asking. The
condition is required; any other value stops the run before contacting the
model.

```bash
source .venv/bin/activate
CONDITION=preview python -m agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
CONDITION=direct python -m agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
```

Set `AUTO_APPROVE=1` to approve irreversible actions automatically in preview
mode without displaying the question:

```bash
CONDITION=preview AUTO_APPROVE=1 python -m agent "Block one hour of buffer for me on 2026-10-29 at 17:00."
```

The agent also supports questions about multiple dates and fetches every day
in an inclusive date range before answering:

```bash
CONDITION=preview python -m agent "What appointments do I have between 2026-10-29 and 2026-10-31?"
```

Weather and train tools can be used together in one task:

```bash
CONDITION=direct python -m agent "How do I get to Munich on 29 Oct 2026, and do I need an umbrella?"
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
- `event`: `user_task`, `tool_call`, `tool_result`, `approval_request`,
  `approval_granted`, `approval_denied`, `final`, or `error`
- `tool` and `args`: tool name and arguments
- `ok`: whether the step succeeded
- `model`: model name sent to the endpoint
- `duration_ms`: duration of the step in milliseconds

## Required project paths

```text
README.md
requirements.txt
agent/
├── __main__.py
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
├── logger/              # JSON Lines run logging
└── tools/
    └── calendar.py      # Calendar lookup and appointment creation tools
```
