"""Model provider configuration schemas.

Crucible is model-agnostic — any LLM provider can power the agents.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class ProviderType(StrEnum):
    MISTRAL = "mistral"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    AZURE = "azure"
    CUSTOM = "custom"


class ProviderConfig(BaseModel):
    """Configuration for an LLM provider."""

    provider: ProviderType = Field(default=ProviderType.MISTRAL)
    model: str = Field(default="devstral-2", description="Model identifier")
    api_key: str | None = Field(default=None, description="API key (None = use env var or Foundry proxy)")
    base_url: str | None = Field(default=None, description="Custom endpoint URL for custom providers")
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, description="Max output tokens")

    @property
    def effective_base_url(self) -> str:
        """Resolve the base URL based on provider type."""
        if self.base_url:
            return self.base_url
        match self.provider:
            case ProviderType.MISTRAL:
                return "https://api.mistral.ai/v1"
            case ProviderType.ANTHROPIC:
                return "https://foundry-proxy.cheetah-koi.ts.net/anthropic"
            case ProviderType.OPENAI:
                return "https://foundry-proxy.cheetah-koi.ts.net/openai/v1"
            case ProviderType.AZURE:
                return "https://foundry-proxy.cheetah-koi.ts.net/openai/v1"
            case ProviderType.CUSTOM:
                return self.base_url or "http://localhost:11434/v1"

    @property
    def effective_api_key(self) -> str:
        """Resolve the API key — Foundry proxy doesn't need real keys."""
        if self.api_key:
            return self.api_key
        match self.provider:
            case ProviderType.MISTRAL:
                return ""  # Resolved from MISTRAL_API_KEY env var at runtime
            case ProviderType.ANTHROPIC:
                return "dont-worry-this-key-will-be-auto-injected"
            case ProviderType.OPENAI | ProviderType.AZURE:
                return "dont-worry-this-key-will-be-auto-injected"
            case ProviderType.CUSTOM:
                return self.api_key or "no-key"
