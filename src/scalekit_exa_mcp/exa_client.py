"""Small asynchronous client for the Exa REST API."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from .config import Settings, settings


class ExaAPIError(RuntimeError):
    """A sanitized error returned by or encountered while calling Exa."""


class ExaClient:
    base_url = "https://api.exa.ai"

    def __init__(
        self,
        app_settings: Settings = settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = app_settings
        self._http_client = http_client

    async def _post(self, endpoint: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        if not self.settings.exa_api_key:
            raise ExaAPIError("EXA_API_KEY is not configured on the server")

        headers = {
            "x-api-key": self.settings.exa_api_key,
            "content-type": "application/json",
            "user-agent": "scalekit-exa-mcp/1.0",
        }
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(self.settings.exa_timeout_seconds)
        )
        try:
            response = await client.post(
                f"{self.base_url}/{endpoint}", json=dict(payload), headers=headers
            )
            if response.is_error:
                message = "request failed"
                try:
                    data = response.json()
                    message = str(data.get("error") or data.get("message") or message)
                except (ValueError, AttributeError):
                    pass
                raise ExaAPIError(f"Exa API returned {response.status_code}: {message[:300]}")
            data = response.json()
            if not isinstance(data, dict):
                raise ExaAPIError("Exa API returned an unexpected response")
            return data
        except httpx.TimeoutException as exc:
            raise ExaAPIError("Exa API request timed out") from exc
        except httpx.RequestError as exc:
            raise ExaAPIError("Unable to connect to the Exa API") from exc
        finally:
            if owns_client:
                await client.aclose()

    @staticmethod
    def _contents(
        include_text: bool,
        include_highlights: bool,
        include_summary: bool,
    ) -> dict[str, Any]:
        contents: dict[str, Any] = {}
        if include_text:
            contents["text"] = True
        if include_highlights:
            contents["highlights"] = True
        if include_summary:
            contents["summary"] = True
        return contents

    async def search(
        self,
        *,
        query: str,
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
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "query": query,
            "type": search_type,
            "numResults": num_results,
        }
        optional = {
            "category": category,
            "includeDomains": include_domains,
            "excludeDomains": exclude_domains,
            "startPublishedDate": start_published_date,
            "endPublishedDate": end_published_date,
            "userLocation": user_location,
        }
        payload.update({key: value for key, value in optional.items() if value is not None})
        if moderation:
            payload["moderation"] = True
        contents = self._contents(include_content, include_highlights, include_summary)
        if contents:
            payload["contents"] = contents

        response = await self._post("search", payload)
        return {
            "success": True,
            "query": query,
            "search_type": search_type,
            "resolved_search_type": response.get("resolvedSearchType"),
            "request_id": response.get("requestId"),
            "num_results": len(response.get("results", [])),
            "results": response.get("results", []),
            "cost_dollars": response.get("costDollars"),
        }

    async def get_contents(
        self,
        *,
        ids: list[str],
        include_text: bool = True,
        include_highlights: bool = True,
        include_summary: bool = True,
        livecrawl: bool = False,
        max_age_hours: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"ids": ids}
        payload.update(self._contents(include_text, include_highlights, include_summary))
        if livecrawl:
            payload["livecrawl"] = "always"
        if max_age_hours is not None:
            payload["maxAgeHours"] = max_age_hours

        response = await self._post("contents", payload)
        return {
            "success": True,
            "request_id": response.get("requestId"),
            "num_results": len(response.get("results", [])),
            "results": response.get("results", []),
            "statuses": response.get("statuses", []),
            "cost_dollars": response.get("costDollars"),
        }

    async def find_similar(
        self,
        *,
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
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"url": url, "numResults": num_results}
        optional = {
            "includeDomains": include_domains,
            "excludeDomains": exclude_domains,
            "startPublishedDate": start_published_date,
            "endPublishedDate": end_published_date,
        }
        payload.update({key: value for key, value in optional.items() if value is not None})
        if moderation:
            payload["moderation"] = True
        contents = self._contents(include_content, include_highlights, include_summary)
        if contents:
            payload["contents"] = contents

        response = await self._post("findSimilar", payload)
        return {
            "success": True,
            "reference_url": url,
            "request_id": response.get("requestId"),
            "num_results": len(response.get("results", [])),
            "results": response.get("results", []),
            "cost_dollars": response.get("costDollars"),
        }
