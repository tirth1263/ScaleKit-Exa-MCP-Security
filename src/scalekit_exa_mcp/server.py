"""MCP tool definitions for Exa search."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .exa_client import ExaClient

SEARCH_TYPES = {
    "auto",
    "fast",
    "instant",
    "deep-lite",
    "deep",
    "deep-reasoning",
    "neural",
    "keyword",
}

mcp = FastMCP(
    name="ScaleKit Exa Search",
    instructions=(
        "Securely search the web, retrieve page contents, and discover related "
        "sources through Exa. All tools require an OAuth access token."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
)

_client = ExaClient()


def _validate_result_count(value: int) -> None:
    if not 1 <= value <= 100:
        raise ValueError("num_results must be between 1 and 100")


def _validate_url(value: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("url must be an absolute HTTP or HTTPS URL")


@mcp.tool()
async def exa_search(
    query: Annotated[str, Field(min_length=1, max_length=2000)],
    search_type: str = "auto",
    category: str | None = None,
    num_results: int = 10,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    start_published_date: str | None = None,
    end_published_date: str | None = None,
    include_content: bool = True,
    include_highlights: bool = True,
    include_summary: bool = True,
    user_location: str | None = None,
    moderation: bool = False,
) -> dict:
    """Search the web with Exa using semantic, fast, or deep search modes.

    Use domain and ISO-8601 publication date filters to focus the result set.
    Results can include extracted text, highlights, and generated summaries.
    """
    if search_type not in SEARCH_TYPES:
        raise ValueError(f"search_type must be one of: {', '.join(sorted(SEARCH_TYPES))}")
    _validate_result_count(num_results)
    return await _client.search(
        query=query,
        search_type=search_type,
        category=category,
        num_results=num_results,
        include_domains=include_domains,
        exclude_domains=exclude_domains,
        start_published_date=start_published_date,
        end_published_date=end_published_date,
        include_content=include_content,
        include_highlights=include_highlights,
        include_summary=include_summary,
        user_location=user_location,
        moderation=moderation,
    )


@mcp.tool()
async def exa_get_contents(
    ids: list[str],
    include_text: bool = True,
    include_highlights: bool = True,
    include_summary: bool = True,
    livecrawl: bool = False,
    max_age_hours: int | None = None,
) -> dict:
    """Retrieve full content for one to 100 Exa result IDs or URLs.

    Set livecrawl to true for an always-live crawl, or use max_age_hours for
    explicit freshness control. These two options are mutually exclusive.
    """
    if not 1 <= len(ids) <= 100:
        raise ValueError("ids must contain between 1 and 100 values")
    if any(not value or len(value) > 2048 for value in ids):
        raise ValueError("each ID must contain between 1 and 2048 characters")
    if max_age_hours is not None and not -1 <= max_age_hours <= 720:
        raise ValueError("max_age_hours must be between -1 and 720")
    if livecrawl and max_age_hours is not None:
        raise ValueError("livecrawl and max_age_hours cannot be used together")
    return await _client.get_contents(
        ids=ids,
        include_text=include_text,
        include_highlights=include_highlights,
        include_summary=include_summary,
        livecrawl=livecrawl,
        max_age_hours=max_age_hours,
    )


@mcp.tool()
async def exa_find_similar(
    url: str,
    num_results: int = 10,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    start_published_date: str | None = None,
    end_published_date: str | None = None,
    include_content: bool = True,
    include_highlights: bool = True,
    include_summary: bool = True,
    moderation: bool = False,
) -> dict:
    """Find pages semantically similar to an absolute reference URL."""
    _validate_url(url)
    _validate_result_count(num_results)
    return await _client.find_similar(
        url=url,
        num_results=num_results,
        include_domains=include_domains,
        exclude_domains=exclude_domains,
        start_published_date=start_published_date,
        end_published_date=end_published_date,
        include_content=include_content,
        include_highlights=include_highlights,
        include_summary=include_summary,
        moderation=moderation,
    )
