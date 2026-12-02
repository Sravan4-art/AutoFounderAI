import json
from agents.market_agent import market_agent
from agents.competitor_agent import competitor_agent
from agents.swot_agent import swot_agent
from agents.finance_agent import finance_agent
from agents.marketing_agent import marketing_agent
from agents.strategy_agent import strategy_agent
from agents.investor_agent import investor_agent
from agents.comparison_agent import comparison_agent
from agents.collaboration_agent import collaboration_agent
from agents.quality_agent import evaluate_and_retry
from tools.search_tool import search_web
from tools.location_tool import get_current_location


def _text(value):
    return str(value or "")


def _loc(location=None):
    return get_current_location(location or "")


def tool_search_web(query, location=None):
    resolved_loc = _loc(location)
    scoped_query = f"{query} {resolved_loc}".strip() if resolved_loc else query
    return search_web(scoped_query, max_results=6)


def tool_market_research(business, location=None):
    return market_agent(business, location=_loc(location))


def tool_competitor_analysis(business, location=None):
    return competitor_agent(business, location=_loc(location))


def tool_swot_analysis(business, market, competitor):
    return swot_agent(business, market, competitor)


def tool_financial_analysis(business, budget, market="", location=None):
    resolved_loc = _loc(location)
    context = (
        f"{business}\nTarget location: {resolved_loc}\n\nMarket context:\n"
        + _text(market)[:2500]
    )
    return finance_agent(context, float(budget))


def tool_marketing_plan(business, branding="", market="", location=None):
    resolved_loc = _loc(location)
    context = f"{business}\nTarget location: {resolved_loc}"
    if _text(branding).strip():
        context += "\n\nBranding:\n" + _text(branding)[:1800]
    context += "\n\nMarket:\n" + _text(market)[:1800]
    return marketing_agent(context)


def tool_growth_strategy(market, finance, marketing):
    return strategy_agent(market, finance, marketing)


def tool_investor_review(market, finance, strategy):
    return investor_agent(market, finance, strategy)


def tool_compare_startups(startup1, startup2):
    return comparison_agent(startup1, startup2)


def tool_calculate_financials(budget, monthly_revenue, monthly_costs):
    budget = float(budget)
    revenue = float(monthly_revenue)
    costs = float(monthly_costs)
    profit = revenue - costs
    break_even_months = None if profit <= 0 else round(budget / profit, 2)
    return {
        "initial_budget": budget,
        "monthly_revenue_assumption": revenue,
        "monthly_cost_assumption": costs,
        "estimated_monthly_profit": profit,
        "estimated_break_even_months": break_even_months,
        "note": "Illustrative calculation based only on supplied assumptions; not financial advice."
    }


def tool_agent_collaboration(
    business,
    market,
    competitor,
    swot,
    finance,
    investor_review
):
    return collaboration_agent(
        business,
        market,
        competitor,
        swot,
        finance,
        investor_review
    )


def tool_quality_control(agent_name, business, output, max_retries=1):
    return evaluate_and_retry(
        agent_name=agent_name,
        business=business,
        output=output,
        max_retries=max_retries
    )


TOOL_FUNCTIONS = {
    "search_web": tool_search_web,
    "market_research": tool_market_research,
    "competitor_analysis": tool_competitor_analysis,
    "swot_analysis": tool_swot_analysis,
    "financial_analysis": tool_financial_analysis,
    "calculate_financials": tool_calculate_financials,
    "marketing_plan": tool_marketing_plan,
    "growth_strategy": tool_growth_strategy,
    "investor_review": tool_investor_review,
    "compare_startups": tool_compare_startups,
    "quality_control": tool_quality_control,
    "agent_collaboration": tool_agent_collaboration,
}


def stringify_tool_result(result):
    if isinstance(result, (dict, list)):
        return json.dumps(result, ensure_ascii=False, default=str)
    return str(result)