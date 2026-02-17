"""Memory abstraction for the application."""

from typing import Optional

from mem0 import AsyncMemory

from app.core.config import settings
from app.core.logging import logger
from app.services.llm import llm_service


class Memory:
    """Singleton class for managing AsyncMemory."""

    _instance = None
    _memory: Optional[AsyncMemory] = None

    def __new__(cls):
        """Create or return the singleton instance."""
        if cls._instance is None:
            cls._instance = super(Memory, cls).__new__(cls)
        return cls._instance

    async def initialize(self):
        """Initialize the AsyncMemory instance."""
        if self._memory is None:
            try:
                self._memory = await AsyncMemory.from_config(
                    config_dict={
                        "vector_store": {
                            "provider": "pgvector",
                            "config": {
                                "collection_name": settings.LONG_TERM_MEMORY_COLLECTION_NAME,
                                "dbname": settings.POSTGRES_DB,
                                "user": settings.POSTGRES_USER,
                                "password": settings.POSTGRES_PASSWORD,
                                "host": settings.POSTGRES_HOST,
                                "port": settings.POSTGRES_PORT,
                            },
                        },
                        "llm": {
                            "provider": "langchain",
                            "config": {
                                "model": llm_service.get_model_by_name("x-ai/grok-4.1-fast"),
                            },
                        },
                        "embedder": {
                            "provider": "langchain",
                            "config": {
                                "model": llm_service.get_model_by_name("openai/text-embedding-3-small"),
                            },
                        },
                    }
                )
                logger.info("memory_initialized", environment=settings.ENVIRONMENT.value)
            except Exception as e:
                logger.error("memory_initialization_failed", error=str(e), environment=settings.ENVIRONMENT.value)
                raise e

    def get_memory(self) -> Optional[AsyncMemory]:
        """Get the AsyncMemory instance."""
        return self._memory


memory = Memory()
