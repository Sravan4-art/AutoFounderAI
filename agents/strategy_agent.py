from tools.groq_client import ask_groq

def strategy_agent(market, finance, marketing):
    return ask_groq(f"""
Create a 12-month growth strategy using the following inputs.
Market: {market}
Finance: {finance}
Marketing: {marketing}
Organize by quarter with milestones, measurable KPIs, dependencies and risks.
""", max_tokens=1100)
