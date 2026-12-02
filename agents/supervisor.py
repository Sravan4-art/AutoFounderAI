import json
import re
import time
from datetime import datetime
from pathlib import Path

from tools.groq_client import chat_with_tools, MODEL, get_client
from tools.agent_tools import TOOL_FUNCTIONS, stringify_tool_result
from tools.location_tool import get_current_location
from memory.sqlite_memory import save_project, save_execution
from tools.pdf_generator import generate_pdf


def emit_progress(callback, event_type, **details):
    if callback is None:
        return
    try:
        callback({"type": event_type, **details})
    except Exception:
        pass


def _tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


S = {"type": "string"}
N = {"type": "number"}

TOOL_SCHEMAS = [
    _tool("search_web", "Search the web for current information scoped to the target location.", {"query": S, "location": S}, ["query"]),
    _tool("market_research", "Run market research using web search for the target location.", {"business": S, "location": S}, ["business"]),
    _tool("competitor_analysis", "Analyze competitors and differentiation for the target location.", {"business": S, "location": S}, ["business"]),
    _tool("swot_analysis", "Create SWOT from market and competitor findings.", {"business": S, "market": S, "competitor": S}, ["business", "market", "competitor"]),
    _tool("financial_analysis", "Create an illustrative budget-based financial plan.", {"business": S, "budget": N, "market": S, "location": S}, ["business", "budget", "market"]),
    _tool("calculate_financials", "Calculate monthly profit and break-even from numeric inputs.", {"budget": N, "monthly_revenue": N, "monthly_costs": N}, ["budget", "monthly_revenue", "monthly_costs"]),
    _tool("marketing_plan", "Create a practical launch and marketing plan.", {"business": S, "branding": S, "market": S, "location": S}, ["business", "market"]),
    _tool("growth_strategy", "Create a 12-month quarterly growth strategy.", {"market": S, "finance": S, "marketing": S}, ["market", "finance", "marketing"]),
    _tool("investor_review", "Assess investment readiness, unit economics, and evidence gaps.", {"market": S, "finance": S, "strategy": S}, ["market", "finance", "strategy"]),
    _tool("agent_collaboration", "Identify cross-agent disagreements, missing evidence, and top actions.", {"business": S, "market": S, "competitor": S, "swot": S, "finance": S, "investor_review": S}, ["business", "market", "competitor", "swot", "finance", "investor_review"]),
    _tool("quality_control", "Evaluate and optionally revise a completed specialist output.", {"agent_name": S, "business": S, "output": S, "max_retries": {"type": "integer"}}, ["agent_name", "business", "output"]),
    _tool("compare_startups", "Compare two startup concepts side by side.", {"startup1": S, "startup2": S}, ["startup1", "startup2"]),
]


SYSTEM_PROMPT = """You are AutoFounder AI's Autonomous Agent.
You decide on your own which tools are needed for the task, how many steps to take, when to gather web evidence, and when you have enough information to finish.
Rules:
- Choose only the tools genuinely needed to answer the task well—do not force unnecessary tools just to fill steps.
- Never call a tool before its prerequisites have completed outputs.
- Never repeat an identical tool call after it succeeds or fails twice.
- Use search_web when local market or competitor facts need verification.
- Use calculate_financials when concrete revenue and cost numbers are evaluated.
- Do not invent statistics, URLs, or financial guarantees; clearly mark assumptions.
- As soon as the task is thoroughly addressed (or remaining tools are not needed), stop calling tools and give a clear final response.
"""

PLAN_SYSTEM_PROMPT = """Act as an autonomous planning agent. Decide on your own which tools—and how many—are actually necessary for this task and location.
Return ONLY valid JSON:
{
  "goal": "one concise sentence tailored to the task and location",
  "planning_rationale": "why this specific set and count of tools is needed for the task",
  "tasks": [
    {
      "tool": "exact tool name",
      "objective": "concise objective",
      "priority": "high|medium|low",
      "dependencies": ["prerequisite tool names"]
    }
  ]
}
Available tools: search_web, market_research, competitor_analysis, swot_analysis, financial_analysis, calculate_financials, marketing_plan, growth_strategy, investor_review, agent_collaboration, quality_control, compare_startups.
Prerequisites:
- swot_analysis -> market_research, competitor_analysis
- financial_analysis -> market_research
- marketing_plan -> market_research
- growth_strategy -> market_research, financial_analysis, marketing_plan
- investor_review -> market_research, financial_analysis, growth_strategy
- agent_collaboration -> market_research, competitor_analysis, swot_analysis, financial_analysis, investor_review
Guidelines:
- Let the nature of the task determine which agents are needed and how many tasks to include.
- Do not include compare_startups unless two startup concepts are provided.
- Avoid duplicate tools.
"""


def _extract_json_object(text):
    raw = str(text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(raw):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(raw[idx:])
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
    return None


def _tool_schema_name(schema):
    return schema.get("function", {}).get("name", "")


def _call_groq_with_retry(messages, tools, max_tokens=900):
    for attempt in range(3):
        try:
            return chat_with_tools(messages, tools, max_tokens=max_tokens)
        except Exception as exc:
            err = str(exc).lower()
            status = getattr(exc, "status_code", None)
            retryable = status in (429, 500, 502, 503, 504) or any(
                k in err for k in ("rate_limit", "rate limit", "429", "500", "502", "503", "504", "tool_use_failed")
            )
            if not retryable or attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def _safe_filename(name):
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_")
    return (cleaned or "startup")[:70]


def _tool_call_key(name, arguments):
    return (name, json.dumps(arguments, sort_keys=True, ensure_ascii=False))


class DependencyNotReadyError(ValueError):
    pass


TOOL_DEPENDENCIES = {
    "swot_analysis": {"market": "market", "competitor": "competitor"},
    "financial_analysis": {"market": "market"},
    "marketing_plan": {"market": "market"},
    "growth_strategy": {"market": "market", "finance": "finance", "marketing": "marketing"},
    "investor_review": {"market": "market", "finance": "finance", "strategy": "strategy"},
    "agent_collaboration": {"market": "market", "competitor": "competitor", "swot": "swot", "finance": "finance", "investor_review": "investor"},
}

QUALITY_AGENT_STATE = {
    "market_research": "market",
    "competitor_analysis": "competitor",
    "swot_analysis": "swot",
    "financial_analysis": "finance",
    "marketing_plan": "marketing",
    "growth_strategy": "strategy",
    "investor_review": "investor",
    "agent_collaboration": "collaboration",
}


LOCATION_AWARE_TOOLS = {
    "search_web",
    "market_research",
    "competitor_analysis",
    "financial_analysis",
    "marketing_plan",
}


def _resolve_tool_arguments(tool_name, arguments, business, budget, state, location):
    resolved = dict(arguments)
    if "business" in resolved:
        resolved["business"] = business
    if "budget" in resolved:
        resolved["budget"] = float(budget)
    if tool_name in LOCATION_AWARE_TOOLS:
        resolved["location"] = str(resolved.get("location") or location).strip() or location

    for arg_name, state_key in TOOL_DEPENDENCIES.get(tool_name, {}).items():
        val = state.get(state_key)
        if not val or not str(val).strip():
            raise DependencyNotReadyError(f"{tool_name} requires '{state_key}' first.")
        resolved[arg_name] = val

    if tool_name == "quality_control":
        target = str(resolved.get("agent_name", "")).strip()
        state_key = QUALITY_AGENT_STATE.get(target)
        if not state_key or not state.get(state_key):
            raise DependencyNotReadyError(f"quality_control requires completed '{target}'.")
        resolved["output"] = state[state_key]
        resolved["business"] = business

    return resolved


def _default_args_for_tool(tool_name, business, budget, state, location):
    if tool_name in {"market_research", "competitor_analysis"}:
        return {"business": business, "location": location}
    if tool_name == "swot_analysis":
        return {
            "business": business,
            "market": state.get("market", ""),
            "competitor": state.get("competitor", ""),
        }
    if tool_name == "financial_analysis":
        return {
            "business": business,
            "budget": float(budget),
            "market": state.get("market", ""),
            "location": location,
        }
    if tool_name == "marketing_plan":
        return {
            "business": business,
            "branding": state.get("branding", ""),
            "market": state.get("market", ""),
            "location": location,
        }
    if tool_name == "growth_strategy":
        return {
            "market": state.get("market", ""),
            "finance": state.get("finance", ""),
            "marketing": state.get("marketing", ""),
        }
    if tool_name == "investor_review":
        return {
            "market": state.get("market", ""),
            "finance": state.get("finance", ""),
            "strategy": state.get("strategy", ""),
        }
    if tool_name == "agent_collaboration":
        return {
            "business": business,
            "market": state.get("market", ""),
            "competitor": state.get("competitor", ""),
            "swot": state.get("swot", ""),
            "finance": state.get("finance", ""),
            "investor_review": state.get("investor", ""),
        }
    if tool_name == "search_web":
        return {"query": f"{business} {location}", "location": location}
    return {}


def _next_ready_pending_tool(plan, state, failed_tools):
    done_state_keys = {k for k, v in state.items() if v and str(v).strip()}
    completed_tools = {
        t["tool"] for t in plan.get("tasks", []) if t.get("status") == "completed"
    }
    for task in plan.get("tasks", []):
        tool = task.get("tool")
        if not tool or tool in completed_tools or tool not in TOOL_FUNCTIONS:
            continue
        if failed_tools.get(tool, 0) >= 2:
            continue
        deps = task.get("dependencies", [])
        if all(d in completed_tools for d in deps):
            req_states = TOOL_DEPENDENCIES.get(tool, {}).values()
            if all(s in done_state_keys for s in req_states):
                return tool
    return None


def _fallback_execution_plan(business, location, max_tasks):
    order = [
        ("market_research", f"Research market demand and customers in {location}."),
        ("competitor_analysis", f"Identify competitors and differentiation gaps in {location}."),
        ("swot_analysis", f"Assess strengths, weaknesses, opportunities, and threats in {location}."),
        ("financial_analysis", f"Evaluate financial feasibility for '{business}' in {location}."),
        ("marketing_plan", f"Identify practical local acquisition channels in {location}."),
        ("growth_strategy", "Outline a phased growth approach."),
        ("investor_review", "Assess viability, risks, and evidence gaps."),
        ("agent_collaboration", "Synthesize findings, disagreements, and next steps."),
    ]
    tasks = [
        {"tool": t, "objective": obj, "priority": "medium", "dependencies": [], "status": "pending"}
        for i, (t, obj) in enumerate(order[: max(1, max_tasks)])
    ]
    return {
        "goal": f"Evaluate '{business}' in {location}",
        "planning_rationale": f"Task-focused workflow for {location}.",
        "tasks": tasks,
        "planner_mode": "fallback",
    }


def _create_execution_plan(business, budget, currency, location, max_steps):
    allowed = {_tool_schema_name(s) for s in TOOL_SCHEMAS}
    planner_error = ""
    raw_plan = None
    try:
        resp = get_client().chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": PLAN_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Task / Business Idea: {business}\n"
                        f"Reference Budget: {currency}{budget:,.0f}\n"
                        f"Target Location: {location}\n"
                        f"Upper Step Cap: {max_steps}"
                    ),
                },
            ],
            max_tokens=1100,
            temperature=0.2,
        )
        raw_plan = _extract_json_object(resp.choices[0].message.content or "")
        if not raw_plan or not isinstance(raw_plan.get("tasks"), list):
            planner_error = "Planner returned invalid JSON."
    except Exception as exc:
        planner_error = str(exc)

    if planner_error:
        plan = _fallback_execution_plan(business, location, max_steps)
        plan["planner_error"] = planner_error
    else:
        plan = {
            "goal": str(raw_plan.get("goal") or f"Evaluate {business} in {location}")[:300],
            "planning_rationale": str(raw_plan.get("planning_rationale") or "Selected tools needed for the task.")[:800],
            "tasks": raw_plan["tasks"][:max_steps],
            "planner_mode": "llm",
        }

    state_to_tool = {
        "market": "market_research",
        "competitor": "competitor_analysis",
        "swot": "swot_analysis",
        "finance": "financial_analysis",
        "marketing": "marketing_plan",
        "strategy": "growth_strategy",
        "investor": "investor_review",
    }

    task_by_tool = {}
    for item in plan.get("tasks", []):
        if not isinstance(item, dict):
            continue
        t = str(item.get("tool", "")).strip()
        if t in allowed and t not in task_by_tool:
            prio = str(item.get("priority", "medium")).lower()
            task_by_tool[t] = {
                "tool": t,
                "objective": str(item.get("objective") or f"Run {t}")[:300],
                "priority": prio if prio in {"high", "medium", "low"} else "medium",
                "dependencies": [],
                "status": "pending",
            }

    changed = True
    while changed and len(task_by_tool) < max_steps:
        changed = False
        for t in list(task_by_tool):
            for s_key in TOOL_DEPENDENCIES.get(t, {}).values():
                prereq = state_to_tool.get(s_key)
                if prereq and prereq not in task_by_tool and len(task_by_tool) < max_steps:
                    task_by_tool[prereq] = {
                        "tool": prereq,
                        "objective": f"Prerequisite for {t}",
                        "priority": "medium",
                        "dependencies": [],
                        "status": "pending",
                    }
                    changed = True

    for t, task in task_by_tool.items():
        deps = [
            state_to_tool[s_key]
            for s_key in TOOL_DEPENDENCIES.get(t, {}).values()
            if state_to_tool.get(s_key) in task_by_tool and state_to_tool.get(s_key) != t
        ]
        task["dependencies"] = list(dict.fromkeys(deps))

    if not task_by_tool:
        plan = _fallback_execution_plan(business, location, max_steps)
        task_by_tool = {t["tool"]: t for t in plan["tasks"]}

    ordered = []
    rem = list(task_by_tool.keys())
    while rem:
        ready = [n for n in rem if all(d in ordered for d in task_by_tool[n]["dependencies"])]
        if not ready:
            ordered.extend(rem)
            break
        for n in ready:
            ordered.append(n)
            rem.remove(n)

    plan["tasks"] = [task_by_tool[n] for n in ordered]
    plan["task_count"] = len(plan["tasks"])
    plan["planned_tools"] = ordered
    return plan


def _set_status(plan, tool_name, status, msg=""):
    for task in plan.get("tasks", []):
        if task.get("tool") == tool_name:
            task["status"] = status
            if msg:
                task["last_message"] = str(msg)[:300]
            return


def _plan_text(plan):
    lines = [
        f"GOAL: {plan.get('goal', '')}",
        f"RATIONALE: {plan.get('planning_rationale', '')}",
        "SELECTED TASKS:",
    ]
    for i, t in enumerate(plan.get("tasks", []), 1):
        lines.append(f"{i}. {t['tool']} (deps={t['dependencies']}): {t['objective']}")
    return "\n".join(lines)


def _update_state(state, tool_name, result_text):
    mapping = {
        "market_research": "market",
        "competitor_analysis": "competitor",
        "swot_analysis": "swot",
        "financial_analysis": "finance",
        "marketing_plan": "marketing",
        "growth_strategy": "strategy",
        "investor_review": "investor",
        "agent_collaboration": "collaboration",
        "quality_control": "quality",
    }
    if tool_name in mapping:
        state[mapping[tool_name]] = result_text


def _compact_messages(system_msg, user_msg, plan, state, trace, step, step_limit):
    parts = [f"AUTONOMOUS LOOP STATUS (Round {step}/{step_limit}):"]
    for k, v in state.items():
        if v and str(v).strip():
            parts.append(f"[{k.upper()}] {str(v).strip()[:450]}")

    done_states = {k for k, v in state.items() if v and str(v).strip()}
    pending_ready = []
    pending_waiting = []
    for t in plan.get("tasks", []):
        tool = t["tool"]
        if t.get("status") == "completed":
            continue
        req = TOOL_DEPENDENCIES.get(tool, {}).values()
        if all(s in done_states for s in req):
            pending_ready.append(tool)
        else:
            pending_waiting.append(tool)

    if pending_ready:
        parts.append("Ready if needed for the task: " + ", ".join(dict.fromkeys(pending_ready)))
    if pending_waiting:
        parts.append("Waiting on prerequisites: " + ", ".join(dict.fromkeys(pending_waiting)))
    errs = [x["tool"] for x in trace if x.get("status") == "error"]
    if errs:
        parts.append("Previous errors (adapt/retry if useful): " + ", ".join(dict.fromkeys(errs)))
    return [system_msg, user_msg, {"role": "user", "content": "\n".join(parts)}]


def _final_synthesis(messages, state, limit_reached):
    blocks = [
        f"=== {k.upper()} ===\n{str(v).strip()[:1200]}"
        for k, v in state.items()
        if v and str(v).strip()
    ]
    note = " Note: step limit was reached; note any uncompleted items." if limit_reached else ""
    resp = get_client().chat.completions.create(
        model=MODEL,
        messages=[
            messages[0],
            {
                "role": "user",
                "content": (
                    f"Synthesize completed findings accurately without inventing facts.{note}\n\n"
                    + ("\n\n".join(blocks) if blocks else "No specialist results completed.")
                ),
            },
        ],
        max_tokens=850,
        temperature=0.2,
    )
    return resp.choices[0].message.content or ""


def _execute_tool_step(
    step,
    tool_name,
    raw_args,
    business,
    budget,
    state,
    resolved_location,
    plan,
    trace,
    executed_calls,
    failed_attempts,
    failed_tools,
    action_count,
    step_limit,
    progress_callback,
):
    resolved_args = None
    tool_content = ""
    limit_reached = False
    try:
        if not isinstance(raw_args, dict):
            raise ValueError("Arguments must be a JSON object.")
        resolved_args = _resolve_tool_arguments(
            tool_name, raw_args, business, float(budget), state, resolved_location
        )
        call_key = _tool_call_key(tool_name, resolved_args)

        if call_key in executed_calls:
            tool_content = json.dumps({"status": "duplicate_blocked", "tool": tool_name})
            trace.append({"step": step, "tool": tool_name, "summary": "Duplicate call blocked.", "status": "duplicate_blocked"})
        elif failed_attempts.get(call_key, 0) >= 2:
            tool_content = json.dumps({"status": "retry_exhausted", "tool": tool_name})
            trace.append({"step": step, "tool": tool_name, "summary": "Retry limit reached.", "status": "retry_exhausted"})
        elif action_count >= step_limit:
            limit_reached = True
            _set_status(plan, tool_name, "not_executed", "Step limit reached.")
            tool_content = json.dumps({"error": "Step limit reached.", "tool": tool_name})
            trace.append({"step": step, "tool": tool_name, "summary": "Not executed: limit reached.", "status": "limit_reached"})
        else:
            action_count += 1
            _set_status(plan, tool_name, "running")
            emit_progress(progress_callback, "tool_started", step=step, action=action_count, tool=tool_name)
            if tool_name not in TOOL_FUNCTIONS:
                raise ValueError(f"Unregistered tool: {tool_name}")
            result = TOOL_FUNCTIONS[tool_name](**resolved_args)
            result_text = stringify_tool_result(result)
            _update_state(state, tool_name, result_text)
            executed_calls.add(call_key)
            _set_status(plan, tool_name, "completed")
            trace.append({"step": step, "tool": tool_name, "summary": result_text[:800], "status": "success"})
            tool_content = result_text[:2500]
            emit_progress(progress_callback, "tool_completed", step=step, action=action_count, tool=tool_name)

    except DependencyNotReadyError as exc:
        _set_status(plan, tool_name, "blocked", str(exc))
        trace.append({"step": step, "tool": tool_name, "summary": str(exc), "status": "blocked_dependency"})
        tool_content = json.dumps({"status": "blocked_dependency", "tool": tool_name, "message": str(exc)})
        emit_progress(progress_callback, "tool_blocked", step=step, tool=tool_name, message=str(exc))

    except Exception as exc:
        err_msg = str(exc)
        _set_status(plan, tool_name, "failed", err_msg)
        if resolved_args is not None:
            k = _tool_call_key(tool_name, resolved_args)
            failed_attempts[k] = failed_attempts.get(k, 0) + 1
        failed_tools[tool_name] = failed_tools.get(tool_name, 0) + 1
        trace.append({"step": step, "tool": tool_name, "summary": err_msg, "status": "error"})
        tool_content = json.dumps({"error": err_msg, "tool": tool_name})
        emit_progress(progress_callback, "tool_failed", step=step, action=action_count, tool=tool_name, message=err_msg)

    return action_count, tool_content, limit_reached


def run_business(business, budget, max_steps=10, progress_callback=None, currency="₹", location=None):
    start_ts = time.perf_counter()
    started = datetime.now().isoformat(timespec="seconds")
    step_limit = max(1, min(30, int(max_steps)))
    budget_label = f"{currency}{float(budget):,.0f}"
    resolved_location = get_current_location(location or "")

    state = {
        k: ""
        for k in [
            "market", "competitor", "swot", "finance", "marketing",
            "strategy", "investor", "collaboration", "quality",
        ]
    }
    trace = []

    emit_progress(progress_callback, "planning_started", message="Planning autonomous tasks...")
    plan = _create_execution_plan(business, float(budget), currency, resolved_location, step_limit)
    planned_set = set(plan.get("planned_tools", []))
    active_tools = [
        s for s in TOOL_SCHEMAS
        if _tool_schema_name(s) in planned_set or _tool_schema_name(s) in {"search_web", "calculate_financials"}
    ]
    emit_progress(progress_callback, "plan_created", task_count=plan.get("task_count", 0), plan=plan)

    executed_calls = set()
    failed_attempts = {}
    failed_tools = {}
    action_count = 0
    final_answer = ""
    limit_reached = False
    orchestration_error = ""
    nudge_count = 0

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Task / Business idea: {business}\n"
                f"Budget context: {budget_label}\n"
                f"Target location: {resolved_location}\n\n"
                + _plan_text(plan)
            ),
        },
    ]

    for step in range(1, step_limit + 1):
        emit_progress(progress_callback, "round_started", step=step, max_steps=step_limit)
        try:
            response = _call_groq_with_retry(messages, active_tools, max_tokens=850)
        except Exception as exc:
            orchestration_error = str(exc)
            trace.append({"step": step, "tool": "groq_orchestrator", "summary": orchestration_error, "status": "error"})
            emit_progress(progress_callback, "orchestration_failed", step=step, message=orchestration_error)
            break

        msg = response.choices[0].message
        tool_calls = getattr(msg, "tool_calls", None)
        if not tool_calls:
            pending_tools = [
                t["tool"]
                for t in plan.get("tasks", [])
                if t.get("status") in {"pending", "blocked"}
            ]
            if not any(state.values()) and pending_tools and step < step_limit and nudge_count < 2:
                nudge_count += 1
                messages.append({
                    "role": "user",
                    "content": (
                        f"No tools have run yet. Planned tasks: {', '.join(pending_tools)}. "
                        "Call the first ready tool needed for the task."
                    ),
                })
                continue
            final_answer = msg.content or ""
            break

        messages.append(msg.model_dump(exclude_none=True))

        for call in tool_calls:
            tool_name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except Exception as exc:
                args = {}
                err_msg = f"Invalid JSON arguments: {exc}"
                _set_status(plan, tool_name, "failed", err_msg)
                failed_tools[tool_name] = failed_tools.get(tool_name, 0) + 1
                trace.append({"step": step, "tool": tool_name, "summary": err_msg, "status": "error"})
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps({"error": err_msg, "tool": tool_name})})
                continue

            action_count, tool_content, step_limit_hit = _execute_tool_step(
                step=step,
                tool_name=tool_name,
                raw_args=args,
                business=business,
                budget=float(budget),
                state=state,
                resolved_location=resolved_location,
                plan=plan,
                trace=trace,
                executed_calls=executed_calls,
                failed_attempts=failed_attempts,
                failed_tools=failed_tools,
                action_count=action_count,
                step_limit=step_limit,
                progress_callback=progress_callback,
            )
            if step_limit_hit:
                limit_reached = True
            messages.append({"role": "tool", "tool_call_id": call.id, "content": tool_content})

        if action_count >= step_limit:
            limit_reached = True
        messages = _compact_messages(messages[0], messages[1], plan, state, trace, step, step_limit)
        if limit_reached:
            break

    if (orchestration_error or action_count == 0) and action_count < step_limit:
        while action_count < step_limit:
            next_tool = _next_ready_pending_tool(plan, state, failed_tools)
            if not next_tool:
                break
            fallback_step = len(trace) + 1
            default_args = _default_args_for_tool(next_tool, business, float(budget), state, resolved_location)
            action_count, _, step_limit_hit = _execute_tool_step(
                step=fallback_step,
                tool_name=next_tool,
                raw_args=default_args,
                business=business,
                budget=float(budget),
                state=state,
                resolved_location=resolved_location,
                plan=plan,
                trace=trace,
                executed_calls=executed_calls,
                failed_attempts=failed_attempts,
                failed_tools=failed_tools,
                action_count=action_count,
                step_limit=step_limit,
                progress_callback=progress_callback,
            )
            if step_limit_hit:
                limit_reached = True
                break

    if not final_answer:
        emit_progress(progress_callback, "finalizing", message="Preparing executive summary...")
        try:
            final_answer = _final_synthesis(messages, state, limit_reached)
        except Exception as exc:
            completed = [k for k, v in state.items() if v]
            final_answer = f"Summary synthesis note: {exc}\nCompleted sections: {', '.join(completed) or 'None'}"

    plan_report = _plan_text(plan) + "\n\nSTATUS:\n" + "\n".join(
        f"- {t['tool']}: {t.get('status', 'pending')}" for t in plan.get("tasks", [])
    )
    sections = [
        ("AUTONOMOUS EXECUTION PLAN", plan_report),
        ("AUTONOMOUS SUMMARY", final_answer),
        ("MARKET RESEARCH", state["market"]),
        ("COMPETITOR ANALYSIS", state["competitor"]),
        ("SWOT ANALYSIS", state["swot"]),
        ("FINANCE", state["finance"]),
        ("MARKETING", state["marketing"]),
        ("STRATEGY", state["strategy"]),
        ("INVESTOR REVIEW", state["investor"]),
        ("AGENT COLLABORATION REVIEW", state["collaboration"]),
        ("QUALITY CONTROL RESULTS", state["quality"]),
    ]
    report_text = "\n\n" + ("\n\n" + "=" * 70 + "\n\n").join(
        f"{title}\n{val or 'Not generated in this run.'}" for title, val in sections
    )

    out_dir = Path("generated/reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    base = _safe_filename(business)
    pdf_path = out_dir / f"{base}.pdf"

    pdf_value = None
    try:
        generate_pdf(str(pdf_path), business, report_text)
        pdf_value = str(pdf_path)
    except Exception as exc:
        trace.append({"step": len(trace) + 1, "tool": "pdf_generation", "summary": str(exc), "status": "error"})

    persistence_errors = []
    try:
        save_project(business, report_text)
    except Exception as exc:
        persistence_errors.append(f"save_project: {exc}")
    try:
        save_execution(business, started, trace, final_answer)
    except Exception as exc:
        persistence_errors.append(f"save_execution: {exc}")

    elapsed = round(time.perf_counter() - start_ts, 2)
    emit_progress(progress_callback, "completed", elapsed_seconds=elapsed)

    return {
        **state,
        "location": resolved_location,
        "final_answer": final_answer,
        "execution_trace": trace,
        "report_text": report_text,
        "pdf_file": pdf_value,
        "started_at": started,
        "model": MODEL,
        "execution_seconds": elapsed,
        "tool_actions": action_count,
        "max_tool_actions": step_limit,
        "limit_reached": limit_reached,
        "execution_plan": plan,
        "plan_error": plan.get("planner_error", ""),
        "failed_tools": failed_tools,
        "orchestration_error": orchestration_error,
        "persistence_errors": persistence_errors,
    }