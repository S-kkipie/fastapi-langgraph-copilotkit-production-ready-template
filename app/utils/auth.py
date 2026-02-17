"""This file contains the authentication utilities for the application."""

import os
import re
import time
from datetime import (
    UTC,
    datetime,
    timedelta,
)
from typing import Optional

from jose import (
    JWTError,
    jwt,
)

from app.core.config import settings
from app.core.logging import logger
from app.utils.sanitization import sanitize_string


def verify_token(token: str) -> Optional[str]:
    """Verify a JWT token and return the thread ID.

    Args:
        token: The JWT token to verify.

    Returns:
        Optional[str]: The thread ID if token is valid, None otherwise.

    Raises:
        ValueError: If the token format is invalid
    """
    if not token or not isinstance(token, str):
        logger.warning("token_invalid_format")
        raise ValueError("Token must be a non-empty string")

    token_same_origin = token
    token_cross_origin = token.replace("Bearer ", "", 1) if token else None

    logger.debug(
        "Token same origin: %s",
        f"{token_same_origin[:20]}..." if token_same_origin else "NONE",
    )
    logger.debug(
        "Token cross origin: %s",
        f"{token_cross_origin[:20]}..." if token_cross_origin else "NONE",
    )

    token = token_same_origin or token_cross_origin
    if not token:
        logger.debug("No token to verify, returning None")
        return None

    try:
        decoded = jwt.decode(
            token,
            settings.CLERK_PEM_PUBLIC_KEY,
            algorithms=["RS256"],
            options={
                "verify_aud": False,  # crítico para Clerk
            },
        )

        logger.debug(
            "Token verified, decoded sub: %s",
            decoded.get("sub"),
        )

        # ---- exp / nbf ----
        now = int(time.time())
        exp = decoded.get("exp")
        nbf = decoded.get("nbf")

        logger.debug(
            "Token exp: %s, nbf: %s, currentTime: %s",
            exp,
            nbf,
            now,
        )

        if (exp and exp < now) or (nbf and nbf > now):
            logger.debug("Token expired or not yet valid")
            return None

        # ---- azp ----
        azp = decoded.get("azp")
        logger.debug("Token azp: %s", azp)

        if azp and settings.BASE_URL and azp != settings.BASE_URL:
            logger.debug("Invalid azp claim")
            return None

        logger.debug(
            "Auth successful for userId: %s",
            decoded.get("sub"),
        )

        return decoded.get("sub")

    except JWTError as e:
        logger.error("token_verification_failed", error=str(e))
        return None
