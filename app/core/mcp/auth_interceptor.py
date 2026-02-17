"""Interceptor that adds authentication to MCP tool calls."""

from typing import Awaitable, Callable

from langchain_mcp_adapters.interceptors import (
    MCPToolCallRequest,
    MCPToolCallResult,
    ToolCallInterceptor,
)


class DynamicUserAuthInterceptor(ToolCallInterceptor):
    """Interceptor that adds authentication to MCP tool calls."""

    async def __call__(
        self,
        request: MCPToolCallRequest,
        handler: Callable[[MCPToolCallRequest], Awaitable[MCPToolCallResult]],
    ) -> MCPToolCallResult:
        """Add authentication to MCP tool calls."""
        token = None

        runtime = getattr(request, "runtime", None)
        if runtime and hasattr(runtime, "config"):
            token = runtime.config.get("metadata", {}).get("token")

        headers = dict(request.headers or {})
        if token:
            headers["Authorization"] = token

        modified_request = request.override(headers=headers)

        return await handler(modified_request)
