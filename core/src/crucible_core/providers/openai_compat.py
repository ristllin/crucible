"""OpenAI-compatible provider — works with OpenAI, Azure, and custom endpoints.

This single provider handles all OpenAI-compatible APIs including the
Foundry proxy, direct OpenAI, Azure OpenAI, and local servers (Ollama, vLLM).
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncIterator

import httpx

from crucible_core.providers.base import ChatMessage, ChatResponse, ModelProvider, StreamChunk
from crucible_core.schemas.provider import ProviderConfig

logger = logging.getLogger(__name__)


class OpenAICompatProvider(ModelProvider):
    """OpenAI-compatible chat completions provider."""

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._base_url = config.effective_base_url.rstrip("/")
        self._api_key = config.effective_api_key
        self._client = httpx.AsyncClient(
            timeout=300,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        )

    def _build_payload(
        self,
        messages: list[ChatMessage],
        tools: list[dict[str, Any]] | None = None,
        stream: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": [
                {"role": m.role, "content": m.content}
                for m in messages
            ],
            "temperature": self._config.temperature,
            "stream": stream,
        }
        if self._config.max_tokens:
            payload["max_tokens"] = self._config.max_tokens
        if tools:
            payload["tools"] = tools
        payload.update(kwargs)
        return payload

    async def chat(
        self,
        messages: list[ChatMessage],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> ChatResponse:
        payload = self._build_payload(messages, tools, stream=False, **kwargs)

        resp = await self._client.post(
            f"{self._base_url}/chat/completions",
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()

        choice = data["choices"][0]
        message = choice["message"]

        return ChatResponse(
            content=message.get("content", ""),
            model=data.get("model", self._config.model),
            usage=data.get("usage"),
            tool_calls=message.get("tool_calls"),
            finish_reason=choice.get("finish_reason"),
        )

    async def chat_stream(
        self,
        messages: list[ChatMessage],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamChunk]:
        payload = self._build_payload(messages, tools, stream=True, **kwargs)

        async with self._client.stream(
            "POST",
            f"{self._base_url}/chat/completions",
            json=payload,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    choice = data["choices"][0]
                    delta = choice.get("delta", {})
                    yield StreamChunk(
                        content=delta.get("content", ""),
                        finish_reason=choice.get("finish_reason"),
                        tool_calls=delta.get("tool_calls"),
                    )
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue

    async def close(self) -> None:
        await self._client.aclose()
