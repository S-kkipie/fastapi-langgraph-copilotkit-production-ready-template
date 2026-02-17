"""Base MCP Client configuration."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type, TypeVar
from urllib.parse import urljoin

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.core.config import settings
from app.core.logging import logger
from app.core.mcp.auth_interceptor import DynamicUserAuthInterceptor

T = TypeVar("T", bound="BaseMCPClient")


class BaseMCPClient(ABC):
    """Base class for MCP Clients implementing Singleton pattern."""

    _instance: Optional["BaseMCPClient"] = None
    _client: Optional[MultiServerMCPClient] = None

    def __new__(cls: Type[T]) -> T:
        """Create or return the singleton instance."""
        if cls._instance is None:
            cls._instance = super(BaseMCPClient, cls).__new__(cls)
        return cls._instance

    @property
    @abstractmethod
    def endpoints(self) -> Dict[str, str]:
        """Return a dictionary of MCP server endpoints."""
        pass

    def _build_server_config(self) -> Dict[str, Dict[str, Any]]:
        """Build MCP server connection config from settings."""
        mcp_url = settings.MCP_URL.rstrip("/")
        config: Dict[str, Dict[str, Any]] = {}

        for name, path in self.endpoints.items():
            server_entry: Dict[str, Any] = {
                "transport": "streamable_http",
                "url": urljoin(mcp_url + "/", path.lstrip("/")),
            }
            config[name] = server_entry

        return config

    def get_client(self) -> MultiServerMCPClient:
        """Get or create the MultiServerMCPClient instance."""
        if self._client is None:
            server_config = self._build_server_config()

            logger.info(
                "mcp_client_creating",
                client_class=self.__class__.__name__,
                servers=list(server_config.keys()),
                mcp_url=settings.MCP_URL,
            )

            self._client = MultiServerMCPClient(server_config, tool_interceptors=[DynamicUserAuthInterceptor()])

        return self._client
