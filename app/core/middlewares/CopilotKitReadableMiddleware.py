"""This file contains the CopilotKitReadableMiddleware class."""

from typing import Any, Callable, List

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import SystemMessage


class CopilotKitReadableMiddleware(AgentMiddleware):
    """This class handles the CopilotKitReadableMiddleware."""

    @property
    def name(self) -> str:
        """Get the name of the middleware."""
        return "CopilotKitReadableMiddleware"

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        """Wrap the model call to add context to the system prompt."""
        readables: List[Any] = request.state.get("copilotkit", {}).get("context", [])

        formatted_readables = []
        for r in readables:
            formatted_readables.append(f"## {r.get('description', '')}\n{r.get('value', '')}")

        system_prompt = request.system_prompt + "\n\n" + "# Context\n\n" + "\n\n".join(formatted_readables)
        request = request.override(system_message=SystemMessage(content=system_prompt))

        return handler(request)

    def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        """Wrap the model call to add context to the system prompt."""
        readables = request.state.get("copilotkit", {}).get("context", [])

        formatted_readables = []
        for r in readables:
            formatted_readables.append(f"## {r.get('description', '')}\n{r.get('value', '')}")

        system_prompt = request.system_prompt + "\n\n" + "# Context\n\n" + "\n\n".join(formatted_readables)

        request = request.override(system_message=SystemMessage(content=system_prompt))

        return handler(request)
