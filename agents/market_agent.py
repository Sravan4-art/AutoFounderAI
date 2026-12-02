# agents/market_agent.py
from tools.groq_client import ask_groq
from tools.search_tool import search_web
from tools.location_tool import get_current_location

def market_agent(business, location=None):
    resolved_location = get_current_location(location or "")
    research = search_web(
        f"{business} market demand customers trends {resolved_location}",
        max_results=6,
    )
    prompt = f"""
You are a market research analyst.
Analyze this business for: {resolved_location}
Business: {business}
Search evidence:
{research}

Rules:
- Prioritize findings relevant to {resolved_location} (locality, city/state, and country context).
- Separate sourced facts from assumptions.
- Cover target customers, demand, trends, opportunities, risks, and missing local information.
- Cite source URLs when available; do not invent statistics or present assumptions as verified facts.
"""
    return ask_groq(prompt, max_tokens=1100)