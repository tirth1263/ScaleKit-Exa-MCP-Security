from __future__ import annotations

import httpx
import pytest

from scalekit_exa_mcp.main import app


@pytest.mark.asyncio
async def test_homepage_and_security_headers() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "Web intelligence for agents" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.asyncio
async def test_service_and_health_endpoints_are_public() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        service = await client.get("/service")
        health = await client.get("/health")
    assert service.status_code == 200
    assert service.json()["mcp_endpoint"] == "/exa"
    assert service.json()["tools"] == [
        "exa_search",
        "exa_get_contents",
        "exa_find_similar",
    ]
    assert health.status_code == 200
    assert health.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_unconfigured_mcp_transport_is_not_open() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.post("/exa")
    assert response.status_code in {401, 503}


@pytest.mark.asyncio
async def test_metadata_aliases_return_same_status() -> None:
    paths = [
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
        "/.well-known/oauth-protected-resource/exa",
    ]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        responses = [await client.get(path) for path in paths]
    assert len({response.status_code for response in responses}) == 1
