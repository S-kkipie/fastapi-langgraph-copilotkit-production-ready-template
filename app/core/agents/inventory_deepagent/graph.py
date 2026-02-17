"""This file contains the LangGraph Agent/workflow and interactions with the LLM."""

import asyncio

# --- MONKEY PATCH START ---
# ag_ui_langgraph uses dataclasses.asdict which deepcopies everything.
# MCP tools contain asyncio.Task which cannot be deepcopied.
# We patch asdict to be shallow-copy safe for these objects.
import dataclasses
from typing import (
    Optional,
)
from urllib.parse import quote_plus

import ag_ui_langgraph.utils
from asgiref.sync import sync_to_async
from deepagents import create_deep_agent
from langchain_core.messages import (
    BaseMessage,
    ToolMessage,
    convert_to_openai_messages,
)
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import (
    END,
    StateGraph,
)
from langgraph.graph.state import CompiledStateGraph
from mem0 import AsyncMemory

from app.core.agents.base import BaseAgent
from app.core.agents.custom_agui_agent import CustomLangGraphAGUIAgent
from app.core.agents.inventory_deepagent.prompts import (
    build_orchestrator_instructions,
    load_collect_data_agent_prompt,
    load_execution_agent_prompt,
)
from app.core.config import (
    Environment,
    settings,
)
from app.core.database import db
from app.core.logging import logger
from app.core.mcp.client import InventoryMCPClient
from app.core.metrics import llm_inference_duration_seconds
from app.core.middlewares.CopilotKitEmitStateOnUpdate import CopilotKitEmitStateOnUpdateMiddleware
from app.core.middlewares.CopilotKitNoContextMiddleware import CopilotKitNoContextMiddleware
from app.core.middlewares.CopilotKitReadableMiddleware import CopilotKitReadableMiddleware
from app.core.middlewares.stringify_tool_content import StringifyToolContentMiddleware
from app.core.prompts import load_custom_fact_extraction_prompt
from app.schemas import (
    GraphState,
    Message,
)

original_asdict = dataclasses.asdict


def safe_asdict(obj, *, dict_factory=dict):
    try:
        return original_asdict(obj, dict_factory=dict_factory)
    except (TypeError, ValueError):
        # Fallback to shallow copy of fields
        result = []
        for f in dataclasses.fields(obj):
            value = getattr(obj, f.name)
            result.append((f.name, value))
        return dict_factory(result)


ag_ui_langgraph.utils.asdict = safe_asdict
# --- MONKEY PATCH END ---


class InventoryDeepAgent(BaseAgent):
    """Manages the LangGraph Agent/workflow and interactions with the LLM.

    This class handles the creation and management of the LangGraph workflow,
    including LLM interactions, database connections, and response processing.
    """

    def __init__(self):
        """Initialize the LangGraph Agent with necessary components."""
        super().__init__()
        logger.info(
            "langgraph_inventory_deep_agent_initialized",
            model=settings.DEFAULT_LLM_MODEL,
            environment=settings.ENVIRONMENT.value,
        )

    async def _get_mcp_client(self) -> MultiServerMCPClient:
        """Get the MCP client instance."""
        logger.info("mcp_client_initialized", client_class="InventoryMCPClient")
        return InventoryMCPClient().get_client()

    async def create_graph(self) -> Optional[CompiledStateGraph]:
        """Create and configure deep-agent LangGraph workflow.

        Returns:
            Optional[CompiledStateGraph]: The compiled LangGraph instance or None if init fails
        """
        current_llm = self.llm_service.get_llm()
        language = "es"

        mcp_client = await self._get_mcp_client()
        backend_tools = await mcp_client.get_tools()

        read_tools = [tool for tool in backend_tools if tool.name.startswith("read_")]
        action_tools = [tool for tool in backend_tools if tool.name.startswith("action_")]

        logger.info(
            "mcp_tools_loaded",
            read_tools=[t.name for t in read_tools],
            action_tools=[t.name for t in action_tools],
        )

        orchestrator_instructions = build_orchestrator_instructions(
            language=language,
            read_tools=read_tools,
            action_tools=action_tools,
        )

        collect_data_subagent = {
            "name": "collect-data-agent",
            "description": (
                "Delegate data collection to the sub-agent data collector. "
                "Specialized agent for retrieving data from the backend."
            ),
            "tools": [*read_tools],
            "model": self.llm_service.get_model_by_name("xiaomi/mimo-v2-flash"),
            "system_prompt": load_collect_data_agent_prompt() + "\nLanguage: " + language,
            "middleware": [
                StringifyToolContentMiddleware(),
                CopilotKitEmitStateOnUpdateMiddleware(),
            ],
        }

        execution_subagent = {
            "name": "execution-agent",
            "description": (
                "Delegate data execution to the sub-agent data executor. "
                "Specialized agent for executing data in the backend."
            ),
            "tools": [*action_tools],
            "model": self.llm_service.get_model_by_name("xiaomi/mimo-v2-flash"),
            "system_prompt": load_execution_agent_prompt() + "\nLanguage: " + language,
            "middleware": [
                StringifyToolContentMiddleware(),
                CopilotKitEmitStateOnUpdateMiddleware(),
            ],
        }

        if self._agui_agent is None:
            try:
                # Use shared database connection pool
                connection_pool = db.get_pool()
                if not connection_pool:
                    raise Exception("Database connection pool not initialized")

                checkpointer = AsyncPostgresSaver(connection_pool)
                await checkpointer.setup()

                deep_agent = create_deep_agent(
                    model=current_llm,
                    middleware=[
                        CopilotKitNoContextMiddleware(),
                        CopilotKitReadableMiddleware(),
                        StringifyToolContentMiddleware(),
                        CopilotKitEmitStateOnUpdateMiddleware(),
                    ],
                    system_prompt=orchestrator_instructions,
                    subagents=[collect_data_subagent, execution_subagent],
                    checkpointer=checkpointer,
                    name="Inventory Deep Agent",
                )

                self._agui_agent = deep_agent

                logger.info(
                    "graph_created",
                    graph_name="Inventory Deep Agent",
                    environment=settings.ENVIRONMENT.value,
                    has_checkpointer=checkpointer is not None,
                    read_tools_count=len(read_tools),
                    action_tools_count=len(action_tools),
                )
            except Exception as e:
                logger.error("graph_creation_failed", error=str(e), environment=settings.ENVIRONMENT.value)
                if settings.ENVIRONMENT == Environment.PRODUCTION:
                    logger.warning("continuing_without_graph")
                    return None
                raise e

        return self._agui_agent
