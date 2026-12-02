from tools.groq_client import ask_groq

def swot_agent(business, market, competitor):
    return ask_groq(f"""
Business: {business}
Market research: {market}
Competitor analysis: {competitor}
Create a concise SWOT analysis with Strengths, Weaknesses, Opportunities and Threats.
Base it on the supplied context and label assumptions.
""", max_tokens=900)
