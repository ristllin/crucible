"""Provider registry — creates the right provider from a ProviderConfig."""

from __future__ import annotations

from crucible_core.providers.anthropic import AnthropicProvider
from crucible_core.providers.base import ModelProvider
from crucible_core.providers.mistral import MistralProvider
from crucible_core.providers.openai_compat import OpenAICompatProvider
from crucible_core.schemas.provider import ProviderConfig, ProviderType


def create_provider(config: ProviderConfig) -> ModelProvider:
    """Create the appropriate provider instance from config."""
    match config.provider:
        case ProviderType.MISTRAL:
            return MistralProvider(config)
        case ProviderType.ANTHROPIC:
            return AnthropicProvider(config)
        case ProviderType.OPENAI | ProviderType.AZURE | ProviderType.CUSTOM:
            return OpenAICompatProvider(config)
