# agents/competitor_agent.py
from tools.groq_client import ask_groq
from tools.search_tool import search_web
from tools.location_tool import get_current_location

def competitor_agent(business, location=None):
    resolved_location = get_current_location(location or "")
    results = search_web(
        f"{business} competitors alternatives {resolved_location}",
        max_results=6,
    )
    return ask_groq(f"""
Analyze competitors and alternatives for: {business}
Location: {resolved_location}
Research results: {results}

Focus on competitors relevant to {resolved_location} (local businesses, regional chains, and relevant online alternatives).
Identify likely competitors, their positioning, strengths, weaknesses, market gaps, and differentiation opportunities.
Distinguish verified evidence from inference and include URLs from the research results when relevant.
""", max_tokens=1000)