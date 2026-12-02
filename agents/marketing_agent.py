from tools.groq_client import ask_groq

def marketing_agent(business):
    return ask_groq(f"""
Create a practical marketing plan for: {business}
Include positioning, channels, launch campaign, content pillars, sample social posts,
customer acquisition experiments, KPIs and a low-budget 30-day action plan.
""", max_tokens=1100)
