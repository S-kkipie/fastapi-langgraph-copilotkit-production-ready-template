"""This file contains the CustomLangGraphAGUIAgent class."""

from typing import Any, List

from copilotkit.langgraph_agui_agent import LangGraphAGUIAgent
from langchain_core.messages import BaseMessage


class CustomLangGraphAGUIAgent(LangGraphAGUIAgent):
    """Custom LangGraphAGUIAgent to inject long term memory into context."""

    def langgraph_default_merge_state(self, state: dict, messages: List[BaseMessage], input: Any) -> dict:
        """Override to add long term memory to CopilotKit context."""
        merged_state = super().langgraph_default_merge_state(state, messages, input)

        # Extract memory from input (which is RunAgentInputCustom)
        input_state = {}
        if hasattr(input, "state"):
            input_state = input.state if isinstance(input.state, dict) else {}
        elif isinstance(input, dict):
            input_state = input.get("state", {})

        long_term_memory = input_state.get("long_term_memory")

        if long_term_memory:
            copilot_data = merged_state.get("copilotkit", {})
            context = copilot_data.get("context", [])

            # Avoid duplicating if already present? The user request implies injection.
            # Assuming context is a list of dicts with description/value
            context.append({"description": "Long Term Memory", "value": str(long_term_memory)})

            copilot_data["context"] = context
            merged_state["copilotkit"] = copilot_data

        return merged_state
