
import json
import re

from tools.groq_client import ask_groq


def quality_agent(agent_name, business, output):

    prompt = f"""
You are an AI output quality evaluator.

Evaluate the work produced by this specialist agent.

AGENT:
{agent_name}

BUSINESS:
{business}

AGENT OUTPUT:
{output}

Evaluate these criteria:

1. Relevance to the business
2. Completeness
3. Logical consistency
4. Evidence and assumption handling
5. Practical usefulness

Return valid JSON only:

{{
    "score": 85,
    "status": "PASS",
    "issues": [],
    "feedback": "Specific feedback for improvement."
}}

Rules:
- Score must be an integer from 0 to 100.
- PASS means score is at least 70 and there are no critical issues.
- RETRY means the output needs meaningful improvement.
- Do not reward invented facts or unsupported statistics.
- Do not treat missing external evidence as proof that a claim is false.
"""

    raw = ask_groq(
        prompt,
        max_tokens=700
    )

    try:

        match = re.search(
            r"\{.*\}",
            raw,
            re.DOTALL
        )

        if not match:
            raise ValueError("JSON response not found.")

        result = json.loads(match.group(0))

        score = result.get("score")

        if isinstance(score, bool):
            raise ValueError("Invalid score.")

        score = int(score)

        if not 0 <= score <= 100:
            raise ValueError("Score must be between 0 and 100.")

        issues = result.get("issues", [])

        if not isinstance(issues, list):
            issues = [str(issues)]

        status = (
            "PASS"
            if score >= 70 and not issues
            else "RETRY"
        )

        return {
            "score": score,
            "status": status,
            "issues": issues,
            "feedback": str(result.get("feedback", ""))
        }

    except Exception as exc:

        return {
            "score": 0,
            "status": "RETRY",
            "issues": ["Quality evaluation could not be validated."],
            "feedback": str(exc),
            "raw_response": raw
        }

def revise_agent_output(
    agent_name,
    business,
    original_output,
    feedback
):

    prompt = f"""
You are revising the output of a specialist AI agent.

AGENT:
{agent_name}

BUSINESS:
{business}

ORIGINAL OUTPUT:
{original_output}

QUALITY FEEDBACK:
{feedback}

Produce an improved version.

Requirements:
- Address the identified weaknesses.
- Preserve useful information.
- Do not invent facts or evidence.
- Clearly label assumptions.
- Return the complete revised output.
"""

    return ask_groq(
        prompt,
        max_tokens=1400
    )


def evaluate_and_retry(
    agent_name,
    business,
    output,
    max_retries=1
):

    current_output = output
    evaluations = []

    for attempt in range(max_retries + 1):

        evaluation = quality_agent(
            agent_name,
            business,
            current_output
        )

        evaluations.append({
            "attempt": attempt + 1,
            "score": evaluation["score"],
            "status": evaluation["status"],
            "issues": evaluation["issues"]
        })

        if evaluation["status"] == "PASS":
            break

        if attempt == max_retries:
            break

        current_output = revise_agent_output(
            agent_name,
            business,
            current_output,
            evaluation["feedback"]
        )

    return {
        "final_output": current_output,
        "evaluations": evaluations,
        "retry_count": len(evaluations) - 1
    }
