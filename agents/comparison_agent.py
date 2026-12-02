from tools.groq_client import ask_groq

def comparison_agent(startup1, startup2):
    return ask_groq(f"""
Compare these startup concepts:
Startup 1: {startup1}
Startup 2: {startup2}
Compare customer need, market potential, revenue potential, competition, cost and execution risk.
Recommend one or explain what evidence is needed before choosing.
""", max_tokens=900)
