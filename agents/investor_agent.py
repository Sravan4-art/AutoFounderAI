from tools.groq_client import ask_groq

def investor_agent(market, finance, strategy):
    return ask_groq(f"""
Act as an early-stage investor. Review:
Market: {market}
Finance: {finance}
Strategy: {strategy}
Assess market opportunity, business model, unit economics, execution risk and evidence gaps.
Give an invest / do-not-invest / need-more-evidence recommendation. Any investment amount
must be clearly marked as illustrative, not an actual offer.
""", max_tokens=900)
