"""Prompt loaders for the Inventory Deep Agent."""

import os
from datetime import datetime
from pathlib import Path

from app.core.config import settings

_PROMPTS_DIR = Path(os.path.dirname(__file__))


def _load_prompt(filename: str, **kwargs) -> str:
    """Load a prompt template from a markdown file and interpolate variables.

    Uses simple {key} replacement instead of str.format() to avoid conflicts
    with JSON curly braces in the markdown content.

    Args:
        filename: Name of the .md file in the prompts directory.
        **kwargs: Template variables to interpolate (e.g. language="es").

    Returns:
        Formatted prompt string.
    """
    with open(_PROMPTS_DIR / filename, "r") as f:
        content = f.read()

    for key, value in kwargs.items():
        content = content.replace("{" + key + "}", str(value))

    return content


def load_system_prompt(**kwargs) -> str:
    """Load the main system prompt."""
    return _load_prompt(
        "system.md",
        agent_name=settings.PROJECT_NAME + " Agent",
        current_date_and_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        **kwargs,
    )


def load_inventory_workflow_prompt(*, language: str = "es") -> str:
    """Load the inventory workflow instructions."""
    return _load_prompt("inventory_workflow.md", language=language)


def load_subagent_delegation_prompt(
    *,
    data_collection_tools: str,
    action_tools: str,
    max_concurrent_research_units: int = 3,
) -> str:
    """Load the sub-agent delegation instructions."""
    return _load_prompt(
        "subagent_delegation.md",
        data_collection_tools=data_collection_tools,
        action_tools=action_tools,
        max_concurrent_research_units=max_concurrent_research_units,
    )


def load_collect_data_agent_prompt() -> str:
    """Load the collect-data sub-agent prompt."""
    return _load_prompt("collect_data_agent.md")


def load_execution_agent_prompt() -> str:
    """Load the execution sub-agent prompt."""
    return _load_prompt("execution_agent.md")


def build_orchestrator_instructions(
    *,
    language: str = "es",
    read_tools: list,
    action_tools: list,
    max_concurrent_research_units: int = 3,
) -> str:
    """Build the full orchestrator system prompt (workflow + delegation).

    Args:
        language: Language code for the agent.
        read_tools: List of read tools from MCP.
        action_tools: List of action tools from MCP.
        max_concurrent_research_units: Max parallel data collection sub-agents.

    Returns:
        Combined orchestrator instructions string.
    """
    workflow = load_inventory_workflow_prompt(language=language)
    delegation = load_subagent_delegation_prompt(
        data_collection_tools="\n".join(tool.description for tool in read_tools),
        action_tools="\n".join(tool.description for tool in action_tools),
        max_concurrent_research_units=max_concurrent_research_units,
    )
    return workflow + "\n\n" + "=" * 80 + "\n\n" + delegation
