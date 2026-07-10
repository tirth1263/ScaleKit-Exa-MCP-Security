from __future__ import annotations

import httpx
import pytest

from scalekit_exa_mcp.config import Settings
from scalekit_exa_mcp.exa_client import ExaAPIError, ExaClient


@pytest.mark.asyncio
async def test_search_builds_exa_payload_and_normalizes_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.exa.ai/search"
        assert request.headers["x-api-key"] == "exa-test"
        payload = __import__("json").loads(request.content)
        assert payload["query"] == "secure MCP"
        assert payload["numResults"] == 5
        assert payload["contents"] == {
            "text": True,
            "highlights": True,
            "summary": True,
        }
        return httpx.Response(
            200,
            json={
                "requestId": "req_123",
                "resolvedSearchType": "neural",
                "results": [{"id": "result_1", "url": "https://example.com"}],
                "costDollars": {"total": 0.007},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = ExaClient(Settings(exa_api_key="exa-test"), http)
        result = await client.search(query="secure MCP", num_results=5)

    assert result["success"] is True
    assert result["request_id"] == "req_123"
    assert result["num_results"] == 1
    assert result["results"][0]["id"] == "result_1"


@pytest.mark.asyncio
async def test_get_contents_translates_livecrawl_for_current_exa_api() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        payload = __import__("json").loads(request.content)
        assert payload["ids"] == ["exa-id"]
        assert payload["livecrawl"] == "always"
        assert "contents" not in payload
        return httpx.Response(200, json={"requestId": "req", "results": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = ExaClient(Settings(exa_api_key="exa-test"), http)
        result = await client.get_contents(ids=["exa-id"], livecrawl=True)

    assert result["num_results"] == 0


@pytest.mark.asyncio
async def test_upstream_errors_are_sanitized() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"message": "rate limit exceeded"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = ExaClient(Settings(exa_api_key="exa-test"), http)
        with pytest.raises(ExaAPIError, match="429: rate limit exceeded"):
            await client.search(query="test")


@pytest.mark.asyncio
async def test_missing_exa_key_fails_before_network_call() -> None:
    client = ExaClient(Settings(exa_api_key=""))
    with pytest.raises(ExaAPIError, match="EXA_API_KEY"):
        await client.search(query="test")
