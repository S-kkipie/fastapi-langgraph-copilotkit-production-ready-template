"""Middleware for agent tool call processing."""

import json
from collections.abc import Awaitable, Callable

from langchain.agents.middleware.types import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command


async def stringify_tool_content(
    request: ToolCallRequest,
    handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
) -> ToolMessage | Command:
    """Wrap tool calls to ensure content is always a string.

    Args:
        request: Tool call request with tool call info, tool, state, and runtime.
        handler: Async callable to execute the tool and return ToolMessage or Command.

    Returns:
        ToolMessage or Command with string content if it was a list.
    """
    result = await handler(request)

    if isinstance(result, ToolMessage):
        if isinstance(result.content, list):
            text_parts = []
            for item in result.content:
                if isinstance(item, dict):
                    if item.get("type") == "text" and "text" in item:
                        text_parts.append(str(item["text"]))
                    else:
                        text_parts.append(json.dumps(item, ensure_ascii=False))
                else:
                    text_parts.append(str(item))

            if text_parts:
                result.content = "\n".join(text_parts)
            else:
                result.content = json.dumps(result.content, ensure_ascii=False)
        elif not isinstance(result.content, str):
            result.content = json.dumps(result.content, ensure_ascii=False)
    return result


"""Middleware for agent tool call processing."""


class StringifyToolContentMiddleware(AgentMiddleware):
    """Middleware to convert ToolMessage content from lists to strings for AG-UI compatibility.

    This middleware ensures that ToolMessage content is always a string, as required by the
    AG-UI protocol. When MCP tools return structured content (lists of content blocks), this
    middleware extracts text content and converts it to a string format.

    The middleware preserves the artifact field which contains structuredContent from MCP tools,
    while ensuring the content field is a string for AG-UI compatibility.
    """

    name = "stringify_tool_content"

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        """Wrap tool calls to ensure content is always a string.

        Args:
            request: Tool call request with tool call info, tool, state, and runtime.
            handler: Async callable to execute the tool and return ToolMessage or Command.

        Returns:
            ToolMessage or Command with string content if it was a list.
        """
        result = await handler(request)

        if isinstance(result, ToolMessage):
            result.toolCallName = ""
            if isinstance(result.content, list):
                text_parts = []
                for item in result.content:
                    if isinstance(item, dict):
                        if item.get("type") == "text" and "text" in item:
                            text_parts.append(str(item["text"]))
                        else:
                            text_parts.append(json.dumps(item, ensure_ascii=False))
                    else:
                        text_parts.append(str(item))

                if text_parts:
                    result.content = "\n".join(text_parts)
                else:
                    result.content = json.dumps(result.content, ensure_ascii=False)
            elif not isinstance(result.content, str):
                result.content = json.dumps(result.content, ensure_ascii=False)

        return result
