"""Authentication and authorization endpoints for the API.

This module provides endpoints for session management and token verification.
"""

import uuid
from typing import List

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Request,
)
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.limiter import limiter
from app.core.logging import (
    bind_context,
    logger,
)
from app.models.session import Session
from app.schemas.auth import (
    SessionResponse,
)
from app.schemas.chat import RunAgentInputCustom
from app.services.database import DatabaseService
from app.utils.auth import (
    verify_token,
)
from app.utils.sanitization import (
    sanitize_string,
)

router = APIRouter()
security = HTTPBearer()
db_service = DatabaseService()


class User(BaseModel):
    """Simple User model representing an externally authenticated user."""

    id: str = Field(..., description="The user's unique identifier (from external provider)")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> User:
    """Get the current user ID from the token.

    Args:
        credentials: The HTTP authorization credentials containing the JWT token.

    Returns:
        User: The user extracted from the token.

    Raises:
        HTTPException: If the token is invalid or missing.
    """
    try:
        # Sanitize token
        token = sanitize_string(credentials.credentials)

        # Verify token and get user_id (sub)
        # Note: In a real Clerk integration, verify_token should use JWKS
        user_id = verify_token(token)
        if user_id is None:
            logger.error("invalid_token", token_part=token[:10] + "...")
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Bind user_id to logging context for all subsequent logs in this request
        bind_context(user_id=user_id)

        return User(id=user_id)
    except ValueError as ve:
        logger.error("token_validation_failed", error=str(ve), exc_info=True)
        raise HTTPException(
            status_code=422,
            detail="Invalid token format",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_session(
    session_id: str,
    user: User = Depends(get_current_user),
) -> Session:
    """Get an existing session checking ownership.

    This dependency is strict: it requires the session to exist and belong to the user.
    Use this for operations that require an existing session (GET, DELETE).
    """
    return await get_session_for_user(session_id, user.id)


async def get_session_for_chat(
    run_input: RunAgentInputCustom,
    user: User = Depends(get_current_user),
) -> Session:
    """Get or create a session for chat interactions.

    This dependency extracts the thread_id from the run configuration.
    If the session exists, it validates ownership.
    If the session does not exist, it creates it and assigns it to the user.
    """
    # Extract session_id (thread_id) from the run input
    # Note: RunAgentInput structure has thread_id
    session_id = run_input.thread_id

    if not session_id:
        raise HTTPException(status_code=422, detail="Thread ID is required")

    sanitized_session_id = sanitize_string(session_id)

    # Check if session exists
    session = await db_service.get_session(sanitized_session_id)

    if session:
        # Validate ownership
        if session.user_id != user.id:
            logger.warning("session_access_denied", session_id=session_id, user_id=user.id, owner_id=session.user_id)
            raise HTTPException(status_code=403, detail="Not authorized to access this session")
        return session
    else:
        # Create new session
        logger.info("creating_dynamic_session", session_id=session_id, user_id=user.id)
        try:
            session = await db_service.create_session(
                session_id=sanitized_session_id,
                user_id=user.id,
                name="New Chat",  # Default name
            )
            return session
        except Exception as e:
            logger.error("dynamic_session_creation_failed", error=str(e), session_id=session_id)
            raise HTTPException(status_code=500, detail="Failed to create session")


# Helper to verify session ownership
async def get_session_for_user(session_id: str, user_id: str) -> Session:
    sanitized_session_id = sanitize_string(session_id)
    session = await db_service.get_session(sanitized_session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this session")
    return session


@router.patch("/session/{session_id}/name", response_model=SessionResponse)
async def update_session_name(session_id: str, name: str = Form(...), user: User = Depends(get_current_user)):
    """Update a session's name.

    Args:
        session_id: The ID of the session to update
        name: The new name for the session
        user: The authenticated user

    Returns:
        SessionResponse: The updated session information
    """
    try:
        session = await get_session_for_user(session_id, user.id)
        sanitized_name = sanitize_string(name)

        # Update the session name
        session = await db_service.update_session_name(session.id, sanitized_name)

        return SessionResponse(session_id=session.id, name=session.name)
    except ValueError as ve:
        logger.error("session_update_validation_failed", error=str(ve), session_id=session_id, exc_info=True)
        raise HTTPException(status_code=422, detail=str(ve))


@router.delete("/session/{session_id}")
async def delete_session(session_id: str, user: User = Depends(get_current_user)):
    """Delete a session for the authenticated user.

    Args:
        session_id: The ID of the session to delete
        user: The authenticated user

    Returns:
        None
    """
    try:
        session = await get_session_for_user(session_id, user.id)

        # Delete the session
        await db_service.delete_session(session.id)

        logger.info("session_deleted", session_id=session.id, user_id=user.id)
    except ValueError as ve:
        logger.error("session_deletion_validation_failed", error=str(ve), session_id=session_id, exc_info=True)
        raise HTTPException(status_code=422, detail=str(ve))


@router.get("/sessions", response_model=List[SessionResponse])
async def get_user_sessions(user: User = Depends(get_current_user)):
    """Get all session IDs for the authenticated user.

    Args:
        user: The authenticated user

    Returns:
        List[SessionResponse]: List of session IDs
    """
    try:
        sessions = await db_service.get_user_sessions(user.id)
        return [
            SessionResponse(
                session_id=sanitize_string(session.id),
                name=sanitize_string(session.name),
            )
            for session in sessions
        ]
    except ValueError as ve:
        logger.error("get_sessions_validation_failed", user_id=user.id, error=str(ve), exc_info=True)
        raise HTTPException(status_code=422, detail=str(ve))
