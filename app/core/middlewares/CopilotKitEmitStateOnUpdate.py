"""CopilotKitEmitStateOnUpdateMiddleware is a middleware that emits the state of the agent to the LanggraphHttpAgent."""

from typing import Awaitable, Callable

from copilotkit.langgraph import copilotkit_emit_state
from langchain.agents.middleware import AgentMiddleware
from langchain.messages import ToolMessage
from langchain.tools.tool_node import ToolCallRequest
from langgraph.types import Command
from pyasn1.type.univ import Any

from app.core.logging import logger


class CopilotKitEmitStateOnUpdateMiddleware(AgentMiddleware):
    """CopilotKitEmitStateOnUpdateMiddleware is a middleware that emits the state of the agent to the LanggraphHttpAgent."""

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        """Wrap tool call."""
        logger.info("Executing tool: ", tool_name=request.tool_call["name"])
        logger.info("State before tool call: ", state=request.state)
        try:
            result = handler(request)
            logger.info("State after tool call: ", state=result.state)
            return result
        except Exception as e:
            logger.error(f"Tool failed: {e}")
            raise

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        """Wrap tool call."""
        logger.info("Executing tool: ", tool_name=request.tool_call["name"])
        logger.info("State before tool call: ", state=request.state.get("todos", ""))
        try:
            result = await handler(request)
            await copilotkit_emit_state(request.runtime.config, request.state)
            logger.info("State after tool call: ", state=request.state.get("todos", ""))
            return result
        except Exception as e:
            logger.error("Tool failed: ", error=e)
            raise
