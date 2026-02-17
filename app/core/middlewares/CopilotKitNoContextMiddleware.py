"""CopilotKitMiddleware without system message context injection.

Inherits all CopilotKit functionality (frontend tool injection, interception,
restoration) but skips the before_agent hook that injects App Context as a
SystemMessage into the graph state. This prevents checkpoint message count
inflation that causes "Message ID not found in history" errors.

Context is handled separately by CopilotKitReadableMiddleware which injects
it into the model's system prompt instead.
"""

from typing import Any

from copilotkit import CopilotKitMiddleware
from langgraph.runtime import Runtime


class CopilotKitNoContextMiddleware(CopilotKitMiddleware):
    """CopilotKit middleware that skips App Context system message injection."""

    @property
    def name(self) -> str:
        return "CopilotKitNoContextMiddleware"

    def before_agent(self, state, runtime: Runtime[Any]):
        """No-op: skip context injection to avoid checkpoint desync."""
        return None

    async def abefore_agent(self, state, runtime: Runtime[Any]):
        """No-op: skip context injection to avoid checkpoint desync."""
        return None
