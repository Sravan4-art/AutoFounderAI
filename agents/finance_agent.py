from tools.groq_client import ask_groq

def finance_agent(business, budget):
    return ask_groq(f"""
Prepare an illustrative financial plan for:
Business: {business}
Available budget: {budget}
Include startup cost allocation, monthly operating costs, pricing and revenue assumptions,
gross margin, cash runway, break-even analysis and risks. Show calculations and clearly
label assumptions; do not present projections as guaranteed outcomes.
""", max_tokens=1300)
