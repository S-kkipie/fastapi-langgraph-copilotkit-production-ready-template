"""MCP Client configuration for connecting to external MCP servers.

Provides a production-ready MultiServerMCPClient setup for inventory
MCP servers (category, product, warehouse, stock, productVariant)
using streamable HTTP transport.

Usage:
    from app.core.mcp.client import InventoryMCPClient

    # Get the singleton client
    mcp_client = InventoryMCPClient().get_client()
    tools = await mcp_client.get_tools()
"""

from typing import Dict, Optional

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.core.mcp.base import BaseMCPClient


class InventoryMCPClient(BaseMCPClient):
    """MCP Client for Inventory Management."""

    @property
    def endpoints(self) -> Dict[str, str]:
        """Return a dictionary of MCP server endpoints."""
        return {
            "category": "/api/mcp/category/mcp",
            "product": "/api/mcp/product/mcp",
            "warehouse": "/api/mcp/warehouse/mcp",
            "stock": "/api/mcp/stock/mcp",
            "productVariant": "/api/mcp/productVariant/mcp",
        }


def get_mcp_client(
    headers: Optional[Dict[str, str]] = None,
) -> MultiServerMCPClient:
    """Get the InventoryMCPClient instance.

    Args:
        headers: Optional headers (deprecated, handled by auth interceptor).

    Returns:
        MultiServerMCPClient ready to call .get_tools().
    """
    return InventoryMCPClient().get_client()
