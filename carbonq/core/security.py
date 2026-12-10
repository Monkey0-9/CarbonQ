"""Authentication, authorization, and RBAC.

Roles: USER < RESEARCHER < ADMIN. Identity is derived from the signed JWT —
never from a client-supplied ``user_id``. In development, legacy anonymous
user_ids are tolerated; in staging/production a bearer token is required.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from carbonq.core.config import get_settings

ROLE_RANK = {"USER": 0, "RESEARCHER": 1, "ADMIN": 2}

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"pbkdf2_sha256$200000${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, _, salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
        return secrets.compare_digest(candidate, digest)
    except Exception:
        return False


def create_access_token(user_id: str, role: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "typ": ACCESS_TOKEN_TYPE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, s.JWT_SECRET, algorithm=s.JWT_ALGORITHM)


def create_refresh_token(user_id: str, role: str) -> str:
    """Mint a long-lived token accepted only by ``/auth/refresh``.

    A 15-minute access token cannot be used to refresh itself: once a laptop
    sleeps past expiry, ``/auth/refresh`` would see an expired bearer and the
    session could never recover. The refresh token has its own, longer horizon.
    """
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "typ": REFRESH_TOKEN_TYPE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=s.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, s.JWT_SECRET, algorithm=s.JWT_ALGORITHM)


def decode_token(token: str, expected_type: Optional[str] = ACCESS_TOKEN_TYPE) -> dict:
    """Decode and verify a token, optionally enforcing its token type.

    Tokens issued before token typing existed carry no ``typ`` claim and are
    treated as access tokens, so a legacy access token can never masquerade as
    a refresh token.
    """
    s = get_settings()
    try:
        claims = jwt.decode(token, s.JWT_SECRET, algorithms=[s.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired"
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        ) from exc

    if expected_type is not None:
        actual_type = claims.get("typ", ACCESS_TOKEN_TYPE)
        if actual_type != expected_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid token type: expected {expected_type}",
            )
    return claims


def get_current_identity(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> Optional[dict]:
    """Return token identity, or None for anonymous (dev-legacy) callers."""
    if credentials is None:
        return None
    return decode_token(credentials.credentials)


def require_identity(identity: Optional[dict] = Depends(get_current_identity)) -> dict:
    env = get_settings().APP_ENV
    if identity is None:
        if env == "development":
            return {"sub": "dev-anonymous", "role": "USER"}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required: bearer token missing",
        )
    if env != "development" and identity.get("sub") == "dev-anonymous":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Development anonymous identity forbidden in non-development environments",
        )
    return identity


def require_role(*roles: str):
    def _check(identity: dict = Depends(require_identity)) -> dict:
        if identity.get("role") not in roles and ROLE_RANK.get(identity.get("role", ""), -1) < max(
            ROLE_RANK.get(r, 99) for r in roles
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return identity

    return _check


def resolve_user_id(claimed_user_id: Optional[str], identity: Optional[dict]) -> str:
    """Server-side identity wins. Anonymous dev callers may pass a user_id only in development."""
    env = get_settings().APP_ENV
    if env != "development":
        if identity is None or identity.get("sub") == "dev-anonymous":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required: anonymous access forbidden in non-development environments",
            )
        if (
            claimed_user_id
            and claimed_user_id != identity["sub"]
            and identity.get("role") != "ADMIN"
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="user_id does not match authenticated identity",
            )
        return str(identity["sub"])

    if identity is not None and identity.get("sub") != "dev-anonymous":
        if claimed_user_id and claimed_user_id != identity["sub"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="user_id does not match authenticated identity",
            )
        return str(identity["sub"])
    if not claimed_user_id:
        return "dev-anonymous"
    return claimed_user_id


def get_user_record(db: Session, user_id: str):
    from carbonq.db.models import User

    return db.query(User).filter_by(id=user_id).first()
