"""Mistral provider — wraps the Mistral API.

Uses the OpenAI-compatible chat completions endpoint.
"""

from __future__ import annotations

import os

from crucible_core.providers.openai_compat import OpenAICompatProvider
from crucible_core.schemas.provider import ProviderConfig


class MistralProvider(OpenAICompatProvider):
    """Mistral API provider — uses OpenAI-compatible interface."""

    def __init__(self, config: ProviderConfig) -> None:
        # Ensure API key is set from env if not provided
        if not config.api_key:
            config = config.model_copy(
                update={"api_key": os.environ.get("MISTRAL_API_KEY", "")}
            )
        super().__init__(config)
