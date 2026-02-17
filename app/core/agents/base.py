"""Base class for LangGraph agents."""

import asyncio
from typing import (
    AsyncGenerator,
    Optional,
)

from langchain_core.messages import (
    BaseMessage,
    convert_to_openai_messages,
)
from langchain_mcp_adapters.client import MultiServerMCPClient
from langfuse.langchain import CallbackHandler
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import StateSnapshot
from mem0 import AsyncMemory

from app.core.config import settings
from app.core.database import db
from app.core.logging import logger
from app.core.memory import memory
from app.schemas import (
    Message,
)
from app.schemas.chat import RunAgentInputCustom
from app.services.llm import llm_service
from app.utils import dump_messages


class BaseAgent:
    """Base class for LangGraph agents handling common functionality."""

    def __init__(self):
        """Initialize the Base Agent."""
        self.memory: Optional[AsyncMemory] = None
        self._agui_agent: Optional[CompiledStateGraph] = None  # The compiled graph
        self.llm_service = llm_service

        # Initialize MCP Client
        self.mcp_client: Optional[MultiServerMCPClient] = None

    async def _get_mcp_client(self) -> MultiServerMCPClient:
        """Get the MCP client instance."""
        raise NotImplementedError("Subclasses must implement _get_mcp_client")

    async def _long_term_memory(self) -> AsyncMemory:
        """Get the long term memory instance."""
        if self.memory is None:
            self.memory = memory.get_memory()
            if self.memory is None:
                raise ValueError("Memory not initialized")
        return self.memory

    async def _get_relevant_memory(self, user_id: str, query: str) -> str:
        """Get the relevant memory for the user and query."""
        try:
            memory = await self._long_term_memory()
            search_result = await memory.search(user_id=str(user_id), query=query)

            if isinstance(search_result, dict):
                results = search_result.get("results", [])
            elif isinstance(search_result, list):
                results = search_result
            else:
                results = []

            return "\n".join([f"* {r['memory']}" for r in results])
        except Exception as e:
            logger.error("failed_to_get_relevant_memory", error=str(e), user_id=user_id, query=query)
            return ""

    async def _update_long_term_memory(self, user_id: str, messages: list[dict], metadata: dict = None) -> None:
        """Update the long term memory."""
        try:
            memory = await self._long_term_memory()
            await memory.add(messages, user_id=str(user_id), metadata=metadata)
            logger.info("long_term_memory_updated_successfully", user_id=user_id)
        except Exception as e:
            logger.exception(
                "failed_to_update_long_term_memory",
                user_id=user_id,
                error=str(e),
            )

    async def create_graph(self) -> CompiledStateGraph:
        """Create and return the compiled graph. Must be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement create_graph")

    async def get_stream_response(
        self,
        input: RunAgentInputCustom,
        session_id: str,
        user_id: Optional[str] = None,
        agent_name: str = "Agent",
        agent_description: str = "A LangGraph Agent",
    ) -> AsyncGenerator[str, None]:
        """Get a stream response from the LLM."""
        config = {
            "configurable": {"token": input.forwarded_props.get("token", "")},
            "recursion_limit": 100,
            "callbacks": [CallbackHandler()],
            "metadata": {
                "user_id": user_id,
                "session_id": session_id,
                "environment": settings.ENVIRONMENT.value,
                "debug": settings.DEBUG,
            },
        }

        # Initialize graph if needed (this caches the compiled graph)
        if self._agui_agent is None:
            self._agui_agent = await self.create_graph()

        # Instantiate CopilotKit agent wrapper (per request)
        from app.core.agents.custom_agui_agent import CustomLangGraphAGUIAgent

        agent = CustomLangGraphAGUIAgent(
            name=agent_name,
            description=agent_description,
            graph=self._agui_agent,
            config=config,
        )

        # Extract context and memory logic
        last_message = input.messages[-1]
        query_text = None
        if last_message.role == "user":
            last_content = last_message.content
            if isinstance(last_content, list):
                query_text = " ".join(block.text for block in last_content if hasattr(block, "text"))
            else:
                query_text = str(last_content)

        relevant_memory = "No relevant memory found."
        if query_text:
            try:
                relevant_memory = await self._get_relevant_memory(user_id, query_text) or relevant_memory
            except Exception as e:
                logger.error("memory_retrieval_failed", error=str(e))

        serialized_context = [c.model_dump() if hasattr(c, "model_dump") else c for c in (input.context or [])]

        updated_input = input.model_copy(
            update={
                "state": {
                    **(input.state if isinstance(input.state, dict) else {}),
                    "long_term_memory": relevant_memory,
                },
                "context": serialized_context,
            }
        )

        if query_text:
            asyncio.create_task(
                self._update_long_term_memory(
                    user_id,
                    query_text,
                    config["metadata"],
                )
            )

        async for chunk in agent.run(updated_input):
            yield chunk

    async def get_chat_history(self, session_id: str) -> list[Message]:
        """Get the chat history for a given thread ID."""
        if self._agui_agent is None:
            self._agui_agent = await self.create_graph()

        # The checkpointer is bound to the graph, so we can access usage through get_state if underlying storage is shared
        # However, checking langgraph docs, get_state works on the compiled graph
        state: StateSnapshot = await self._agui_agent.get_state(config={"configurable": {"thread_id": session_id}})
        return self.__process_messages(state.values["messages"]) if state.values else []

    def __process_messages(self, messages: list[BaseMessage]) -> list[Message]:
        openai_style_messages = convert_to_openai_messages(messages)
        return [
            Message(role=message["role"], content=str(message["content"]))
            for message in openai_style_messages
            if message["role"] in ["assistant", "user"] and message["content"]
        ]

    async def clear_chat_history(self, session_id: str) -> None:
        """Clear all chat history for a given thread ID."""
        try:
            conn_pool = db.get_pool()
            if not conn_pool:
                logger.warning("no_connection_pool_available_for_clear_history")
                return

            async with conn_pool.connection() as conn:
                for table in settings.CHECKPOINT_TABLES:
                    try:
                        await conn.execute(f"DELETE FROM {table} WHERE thread_id = %s", (session_id,))
                        logger.info(f"Cleared {table} for session {session_id}")
                    except Exception as e:
                        logger.error(f"Error clearing {table}", error=str(e))
                        raise

        except Exception as e:
            logger.error("Failed to clear chat history", error=str(e))
            raise
