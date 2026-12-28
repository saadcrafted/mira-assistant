"""Web search with Tavily. Results come from the internet, so they are untrusted."""

from .. import config
from ..safety import wrap_untrusted
from .base import Tool


def _client():
    from tavily import TavilyClient

    return TavilyClient(config.get_key("TAVILY_API_KEY"))


def format_results(response):
    """Turn Tavily's answer into text, or None if nothing came back."""
    results = response.get("results") or []
    answer = response.get("answer")

    if not results and not answer:
        return None

    lines = []

    if answer:
        lines.append(f"Summary: {answer}")

    for number, result in enumerate(results, start=1):
        lines.append(
            f"{number}. {result.get('title', '')}\n"
            f"   {result.get('url', '')}\n"
            f"   {result.get('content', '')}"
        )

    return "\n".join(lines)


def web_search(query):
    query = (query or "").strip()

    if not query:
        return "Error: no search query was given."

    response = _client().search(
        query=query,
        search_depth="fast",
        include_answer="basic",
        max_results=3,
    )

    text = format_results(response)

    if text is None:
        return "No results found."

    return wrap_untrusted(text, "WEB SEARCH")


TOOLS = [
    Tool(
        name="web_search",
        description="Search the internet when the user asks for current or online information.",
        func=web_search,
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query."}
            },
            "required": ["query"],
        },
    )
]
