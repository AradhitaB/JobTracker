"""FastAPI dependency providers."""
from __future__ import annotations

from typing import Annotated

from fastapi import Cookie, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import CredentialsError
from app.core.security import decode_token
from app.nlp.loader import NLPModels

bearer_scheme = HTTPBearer(auto_error=False)

# Re-export get_db for convenience
DBSession = Annotated[AsyncSession, Depends(get_db)]


def get_nlp(request: Request) -> NLPModels | None:
    """Return the loaded NLP models from app state (None if not available)."""
    return getattr(request.app.state, "nlp", None)


NLPDep = Annotated[NLPModels | None, Depends(get_nlp)]


async def get_current_user_email(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
    access_token: Annotated[str | None, Cookie()] = None,
) -> str:
    """Extract and validate the JWT from Bearer header or cookie."""
    token: str | None = None
    if credentials is not None:
        token = credentials.credentials
    elif access_token is not None:
        token = access_token

    if token is None:
        raise CredentialsError("Not authenticated")

    return decode_token(token, expected_type="access")


CurrentUser = Annotated[str, Depends(get_current_user_email)]
