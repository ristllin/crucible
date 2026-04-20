"""Anthropic provider — uses the native Anthropic Messages API.

Connects through the Foundry proxy by default, or directly to Anthropic's API.
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncIterator

import httpx

from crucible_core.providers.base import ChatMessage, ChatResponse, ModelProvider, StreamChunk
from crucible_core.schemas.provider import ProviderConfig

logger = logging.getLogger(__name__)


class AnthropicProvider(ModelProvider):
    """Anthropic Messages API provider."""

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._base_url = config.effective_base_url.rstrip("/")
        self._api_key = config.effective_api_key
        self._client = httpx.AsyncClient(
            timeout=300,
            headers={
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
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
        # Separate system message from conversation
        system_msg = ""
        conversation: list[dict[str, str]] = []
        for m in messages:
            if m.role == "system":
                system_msg = m.content
            else:
                conversation.append({"role": m.role, "content": m.content})

        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": conversation,
            "max_tokens": self._config.max_tokens or 4096,
            "temperature": self._config.temperature,
            "stream": stream,
        }
        if system_msg:
            payload["system"] = system_msg
        if tools:
            # Convert OpenAI-style tools to Anthropic format
            anthropic_tools = []
            for tool in tools:
                fn = tool.get("function", tool)
                anthropic_tools.append({
                    "name": fn["name"],
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {}),
                })
            payload["tools"] = anthropic_tools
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
            f"{self._base_url}/v1/messages",
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()

        # Extract text content from content blocks
        content_blocks = data.get("content", [])
        text_parts = [b["text"] for b in content_blocks if b.get("type") == "text"]
        tool_use = [b for b in content_blocks if b.get("type") == "tool_use"]

        return ChatResponse(
            content="\n".join(text_parts),
            model=data.get("model", self._config.model),
            usage={
                "prompt_tokens": data.get("usage", {}).get("input_tokens", 0),
                "completion_tokens": data.get("usage", {}).get("output_tokens", 0),
            },
            tool_calls=tool_use if tool_use else None,
            finish_reason=data.get("stop_reason"),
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
            f"{self._base_url}/v1/messages",
            json=payload,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                try:
                    data = json.loads(line[6:])
                    event_type = data.get("type", "")

                    if event_type == "content_block_delta":
                        delta = data.get("delta", {})
                        if delta.get("type") == "text_delta":
                            yield StreamChunk(content=delta.get("text", ""))

                    elif event_type == "message_stop":
                        yield StreamChunk(finish_reason="end_turn")
                        break

                except (json.JSONDecodeError, KeyError):
                    continue

    async def close(self) -> None:
        await self._client.aclose()
