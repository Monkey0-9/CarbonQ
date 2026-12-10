"""Authentication routes: register, login, token refresh, identity."""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from carbonq.api.rate_limit import limiter
from carbonq.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_user_record,
    hash_password,
    require_identity,
    verify_password,
)
from carbonq.db.models import User
from carbonq.db.session import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])

# auto_error=False so a client that posts its refresh token in the body still
# works when no Authorization header is present.
_refresh_bearer = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    home_region: str = "IN-KA"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    # Long-lived credential for POST /auth/refresh. Optional for backwards
    # compatibility with older clients that only read access_token.
    refresh_token: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    home_region: str = Field(min_length=2, max_length=32)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=str(payload.email)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        email=str(payload.email),
        password_hash=hash_password(payload.password),
        role="USER",
        home_region=payload.home_region,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    uid = str(user.id)
    return TokenResponse(
        access_token=create_access_token(uid, "USER"),
        refresh_token=create_refresh_token(uid, "USER"),
        user_id=uid,
        role="USER",
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=str(payload.email)).first()
    stored = str(user.password_hash) if user is not None and user.password_hash is not None else ""
    if user is None or stored == "" or not verify_password(payload.password, stored):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if user.is_active is False:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    uid, role = str(user.id), str(user.role or "USER")
    return TokenResponse(
        access_token=create_access_token(uid, role),
        refresh_token=create_refresh_token(uid, role),
        user_id=uid,
        role=role,
    )


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("30/minute")
def refresh_token(
    request: Request,
    payload: Optional[RefreshRequest] = Body(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_refresh_bearer),
    db: Session = Depends(get_db),
):
    """Exchange a long-lived refresh token for a fresh access token.

    Deliberately *not* guarded by ``require_identity``: that dependency rejects
    an expired access token, which is exactly the state a sleeping laptop wakes
    up in. The refresh token is validated for its own, longer horizon and its
    ``typ`` claim, so a short-lived access token cannot be replayed here.
    """
    raw = (payload.refresh_token if payload else None) or (
        credentials.credentials if credentials else None
    )
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required (body field or bearer token).",
        )

    claims = decode_token(raw, expected_type=REFRESH_TOKEN_TYPE)
    subject = str(claims.get("sub", ""))
    if not subject or subject == "dev-anonymous":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Anonymous development identities cannot refresh tokens.",
        )

    user = get_user_record(db, subject)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.is_active is False:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    uid, role = str(user.id), str(user.role or "USER")
    return TokenResponse(
        access_token=create_access_token(uid, role),
        refresh_token=create_refresh_token(uid, role),
        user_id=uid,
        role=role,
    )


@router.get("/me")
def me(identity: dict = Depends(require_identity), db: Session = Depends(get_db)):
    if identity.get("sub") == "dev-anonymous":
        return {"user_id": "dev-anonymous", "role": "USER", "mode": "development-legacy"}
    user = get_user_record(db, str(identity["sub"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {
        "user_id": str(user.id),
        "email": user.email,
        "role": user.role,
        "home_region": user.home_region,
    }


@router.patch("/me")
def update_me(
    payload: ProfileUpdateRequest,
    identity: dict = Depends(require_identity),
    db: Session = Depends(get_db),
):
    """Persist the caller's profile preferences server-side."""
    if identity.get("sub") == "dev-anonymous":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Anonymous development identities cannot persist profile settings.",
        )
    user = get_user_record(db, str(identity["sub"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.home_region = payload.home_region
    db.commit()
    db.refresh(user)
    return {
        "user_id": str(user.id),
        "email": user.email,
        "role": user.role,
        "home_region": user.home_region,
    }
