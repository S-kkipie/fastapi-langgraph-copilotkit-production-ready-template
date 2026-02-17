"""Chatbot API endpoints for handling chat interactions.

This module provides endpoints for chat interactions, including regular chat,
streaming chat, message history management, and chat history clearing.
"""

import json
from typing import List

from ag_ui.encoder import EventEncoder
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from fastapi.responses import StreamingResponse

from app.api.v1.auth import get_current_session, get_session_for_chat
from app.core.agents.inventory_deepagent.graph import InventoryDeepAgent
from app.core.config import settings
from app.core.langgraph.graph import LangGraphAGUIAgentService
from app.core.limiter import limiter
from app.core.logging import logger
from app.core.metrics import llm_stream_duration_seconds
from app.models.session import Session
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    Message,
    RunAgentInputCustom,
    StreamResponse,
)

router = APIRouter()
agent = LangGraphAGUIAgentService()


@router.get("/{path:path}")
async def default_get(_path: str):
    """Default GET endpoint for health checks."""
    return {"status": "ok"}


# @router.post("/chat/stream")
# @limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat_stream"][0])
# async def chat_stream(
#     request: Request,
#     run_input: RunAgentInputCustom,
#     session: Session = Depends(get_session_for_chat),
# ):
#     """Process a chat request using LangGraph with streaming response.

#     Args:
#         request: The FastAPI request object for rate limiting.
#         run_input: The run input containing messages and custom state for the agent.
#         session: The current session from the auth token.

#     Returns:
#         StreamingResponse: A streaming response of the chat completion.

#     Raises:
#         HTTPException: If there's an error processing the request.
#     """
#     try:
#         logger.debug("stream_chat_request_received", headers=request.headers)
#         logger.info(
#             "stream_chat_request_received",
#             session_id=session.id,
#             message_count=len(run_input.messages),
#         )

#         accept_header = request.headers.get("accept")

#         encoder = EventEncoder(accept=accept_header)

#         async def event_generator():
#             async for event in agent.get_stream_response(
#                 input=run_input,
#                 session_id=session.id,
#                 user_id=session.user_id,
#             ):
#                 yield encoder.encode(event)

#         return StreamingResponse(
#             event_generator(),
#             media_type="text/event-stream",
#         )

#     except Exception as e:
#         logger.error(
#             "stream_chat_request_failed",
#             session_id=session.id,
#             error=str(e),
#             exc_info=True,
#         )
#         raise HTTPException(status_code=500, detail=str(e))


inventory_agent = InventoryDeepAgent()


@router.post("/agent/inventory-deep")
@limiter.limit(settings.RATE_LIMIT_ENDPOINTS["chat_stream"][0])
async def chat_stream(
    request: Request,
    run_input: RunAgentInputCustom,
    session: Session = Depends(get_session_for_chat),
):
    """Process a chat request using LangGraph with streaming response.

    Args:
        request: The FastAPI request object for rate limiting.
        run_input: The run input containing messages and custom state for the agent.
        session: The current session from the auth token.

    Returns:
        StreamingResponse: A streaming response of the chat completion.

    Raises:
        HTTPException: If there's an error processing the request.
    """
    try:
        logger.info(
            "stream_chat_request_received",
            session_id=session.id,
            message_count=len(run_input.messages),
        )

        accept_header = request.headers.get("accept")

        encoder = EventEncoder(accept=accept_header)

        async def event_generator():
            async for event in inventory_agent.get_stream_response(
                input=run_input,
                session_id=session.id,
                user_id=session.user_id,
                agent_name="Inventory Deep Agent",
                agent_description="Inventory management agent with data collection and execution sub-agents.",
            ):
                yield encoder.encode(event)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
        )

    except Exception as e:
        logger.error(
            "stream_chat_request_failed",
            session_id=session.id,
            error=str(e),
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail=str(e))
