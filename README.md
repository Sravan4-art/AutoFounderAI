# AutoFounder AI 2.0

An autonomous, tool-using multi-agent business operator built with Python, Groq tool calling,
specialist agents, SQLite memory and Streamlit.

## What changed

- Replaced the fixed supervisor sequence with a bounded autonomous tool-calling loop.
- The CEO orchestrator chooses which registered specialist/tool to call.
- Added web research snippets and source URLs.
- Added tool execution trace with success/error states.
- Added an actual Python financial calculator tool.
- Preserved the existing Streamlit tabs and report downloads.
- Preserved the `run_business(business, budget)` interface and project-history API.
- Added SQLite execution history.
- Added retry handling for Groq rate limits.

## Setup (Windows PowerShell)

Use Python 3.11 in a fresh virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Add a newly generated Groq API key to `.env`:

```env
GROQ_API_KEY=your_new_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

Never upload `.env` or commit it to GitHub.

## Run

```powershell
streamlit run app.py
```

## Architecture

`app.py` -> `agents.supervisor.run_business()` -> Groq tool-calling loop ->
`tools.agent_tools` -> specialist agents / web search / Python calculator ->
SQLite memory and report generation.

The LLM chooses tools dynamically. Python validates tool names, executes only registered
functions, records outputs and feeds results back to the model. The loop is bounded by the
UI's maximum reasoning/tool-round setting.

## Important limitations

- This release is an autonomous business research and planning operator, not an unrestricted
  computer-control agent.
- Browser automation, external account integrations, email sending, payments, company
  registration and other consequential actions are not enabled.
- Search availability and results depend on the search provider and network.
- LLM outputs can be incorrect. Verify market facts, financial assumptions and legal/tax
  requirements independently.
- Tool calling requires a Groq model that supports function/tool calling. If the selected model
  does not support it, choose a compatible model in `GROQ_MODEL`.
- `langgraph` is included in the dependency stack for future graph-based stateful workflows;
  this first implementation uses an explicit bounded tool-calling loop for transparent control.

## Security

A previously uploaded environment file contained API credentials. Revoke any exposed keys and
create a new key. Keep the replacement only in your local `.env`.
