
from tools.groq_client import ask_groq


def collaboration_agent(
    business,
    market,
    competitor,
    swot,
    finance,
    investor_review
):
    prompt = f"""
You are an AI Agent Collaboration Coordinator.

Your task is to review the work produced by multiple specialist agents.

BUSINESS:
{business}

MARKET RESEARCH AGENT:
{market}

COMPETITOR AGENT:
{competitor}

SWOT AGENT:
{swot}

FINANCE AGENT:
{finance}

INVESTOR AGENT:
{investor_review}

Perform the following:

1. Identify disagreements between agents.
2. Identify unsupported assumptions.
3. Find missing research or financial evidence.
4. Identify weaknesses in the business strategy.
5. Recommend which agent's output needs further work.
6. Give specific feedback to the CEO supervisor.
7. Rank the five most important actions.

Do not invent evidence.

Return your response with these headings:

AGENT AGREEMENTS
AGENT DISAGREEMENTS
MISSING EVIDENCE
REQUIRED REVISIONS
CEO RECOMMENDATIONS
"""
    return ask_groq(
        prompt,
        max_tokens=1300
    )
