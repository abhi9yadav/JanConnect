import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Iterable
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.community import User, UserProfile, UserRole

VALID_ROLES = {
    "CITIZEN",
    "CONTRIBUTOR",
    "COMMUNITY_MODERATOR",
    "DATA_REVIEWER",
    "DISTRICT_ADMIN",
    "SUPER_ADMIN",
}

ADMIN_REVIEW_ROLES = {"DATA_REVIEWER", "DISTRICT_ADMIN", "SUPER_ADMIN"}
DISTRICT_ADMIN_ROLES = {"DISTRICT_ADMIN", "SUPER_ADMIN"}

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    n, r, p = 2**14, 8, 1
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, n_s, r_s, p_s, salt_hex, hash_hex = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=32,
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def create_access_token(user: User, roles: list[str], expires_hours: int = 8) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "roles": roles,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        ) from exc


def get_user_roles(db: Session, user_id: UUID) -> list[str]:
    return list(db.scalars(select(UserRole.role_name).where(UserRole.user_id == user_id)))


def create_user_with_role(
    db: Session,
    *,
    email: str,
    password: str,
    display_name: str,
    role_name: str = "CITIZEN",
) -> User:
    role_upper = role_name.upper()
    if role_upper not in VALID_ROLES:
        raise ValueError(f"Invalid role {role_name!r}; expected one of {sorted(VALID_ROLES)}")

    norm_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == norm_email))
    if user is None:
        user = User(
            email=norm_email,
            password_hash=hash_password(password),
            auth_provider="email",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
        db.add(
            UserProfile(
                user_id=user.id,
                display_name=display_name.strip(),
                preferred_language="hi",
            )
        )
    else:
        user.password_hash = hash_password(password)
        user.is_active = True

    existing_role = db.scalar(
        select(UserRole).where(UserRole.user_id == user.id, UserRole.role_name == role_upper)
    )
    if existing_role is None:
        db.add(UserRole(user_id=user.id, role_name=role_upper))
    db.flush()
    return user


class AuthenticatedUser:
    def __init__(self, user: User, roles: list[str]):
        self.user = user
        self.id = user.id
        self.email = user.email
        self.roles = roles

    @property
    def primary_role(self) -> str:
        return self.roles[0] if self.roles else "CITIZEN"


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(creds.credentials)
    user_id = UUID(payload["sub"])
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or missing user account",
        )
    roles = get_user_roles(db, user.id)
    return AuthenticatedUser(user=user, roles=roles)


def require_roles(allowed_roles: Iterable[str]):
    allowed = {r.upper() for r in allowed_roles}

    def dependency(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if not any(r.upper() in allowed for r in current.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current

    return dependency
