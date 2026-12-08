"""Verify Cognito access tokens and identify the account that owns data."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from jwt import PyJWKClient

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class Principal:
    sub: str
    role: str


@lru_cache(maxsize=4)
def _jwks_client(issuer: str) -> PyJWKClient:
    return PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_jwk_set=True, lifespan=3600)


def require_portfolio_user(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> Principal:
    """Return the verified Cognito subject and its application role."""
    if settings.environment == "local":
        return Principal(sub="local-owner", role="owner")
    if not all((settings.cognito_user_pool_id, settings.cognito_app_client_id, settings.cognito_allowed_sub)):
        raise HTTPException(status_code=503, detail="Cognito configuration is incomplete")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Sign in required", headers={"WWW-Authenticate": "Bearer"})
    token = authorization[7:]
    issuer = f"https://cognito-idp.{settings.aws_region}.amazonaws.com/{settings.cognito_user_pool_id}"
    try:
        key = _jwks_client(issuer).get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False, "require": ["exp", "iss", "sub", "client_id", "token_use"]},
        )
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired sign-in", headers={"WWW-Authenticate": "Bearer"}) from exc
    if claims.get("token_use") != "access" or claims.get("client_id") != settings.cognito_app_client_id:
        raise HTTPException(status_code=401, detail="Invalid sign-in audience", headers={"WWW-Authenticate": "Bearer"})
    sub = claims["sub"]
    if not isinstance(sub, str) or not sub.strip():
        raise HTTPException(status_code=401, detail="Invalid sign-in subject", headers={"WWW-Authenticate": "Bearer"})
    return Principal(sub=sub, role="owner" if sub == settings.cognito_allowed_sub else "visitor")


def require_owner(principal: Annotated[Principal, Depends(require_portfolio_user)]) -> None:
    if principal.role != "owner":
        raise HTTPException(status_code=403, detail="Owner access required")
