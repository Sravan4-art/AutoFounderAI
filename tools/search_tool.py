from duckduckgo_search import DDGS

def search_web(query, max_results=6):
    """Return research snippets and source URLs safely."""
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS

    results = []
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(str(query), max_results=max_results) or []:
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("href", ""),
                    "snippet": item.get("body", ""),
                })
    except Exception as exc:
        return [
            {
                "title": "Search unavailable",
                "url": "",
                "snippet": f"Search error: {exc}",
            }
        ]
    return results
