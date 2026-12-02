# AutoFounder AI 

An autonomous, tool-using multi-agent business operator built with Python, Groq tool calling,
specialist agents, SQLite memory and Streamlit.

### Key Capabilities

- **Autonomous Planning & Orchestration:** Dynamically selects and orders required tools based on task dependencies, loop limits, and prior agent outputs.
- **Location-Aware Market & Competitor Research:** Resolves target location automatically or via user override and gathers live web search snippets and source URLs.
- **Specialist Agent Suite:** Includes dedicated agents for Market Research, Competitor Analysis, SWOT Analysis, Financial Planning, Marketing Strategy, 12-Month Growth Strategy, Investor Review, Startup Comparison, Cross-Agent Collaboration Audit, and Quality Control (with automated revision retries).
- **Financial Calculator Tool:** Computes monthly profit and break-even timelines from budget, revenue, and cost assumptions.
- **Persistent History & PDF Export:** Saves project reports and execution traces in SQLite (`autofounder.db`) and generates formatted PDF proposals via ReportLab.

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
