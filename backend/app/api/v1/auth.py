from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from backend.app.models.community import PushDevice
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.community import Bookmark, User, UserLocation, UserProfile
from backend.app.models.geography import GeographicEntity
from backend.app.modules.authentication.security import (
    AuthenticatedUser,
    create_access_token,
    create_user_with_role,
    get_current_user,
    get_user_roles,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
users_router = APIRouter(tags=["user-account"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=2, max_length=120)
    preferred_language: str = Field(default="hi", pattern="^(hi|en)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    roles: list[str]


class UserMeOut(BaseModel):
    id: str
    email: str
    display_name: str
    preferred_language: str
    roles: list[str]


class UserLocationIn(BaseModel):
    entity_id: UUID
    is_primary: bool = False


class BookmarkIn(BaseModel):
    target_type: str = Field(..., pattern="^(PROJECT|NOTICE|TENDER|SCHEME|POST|DEMAND)$")
    target_id: UUID


@router.post(
    "/register",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_dependency("auth_register", 10, 60))],
)
def register_citizen(body: RegisterRequest, db: Session = Depends(get_db)):
    norm_email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == norm_email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")

    user = create_user_with_role(
        db,
        email=norm_email,
        password=body.password,
        display_name=body.display_name,
        role_name="CITIZEN",
    )
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is not None:
        profile.preferred_language = body.preferred_language
    db.commit()

    roles = get_user_roles(db, user.id)
    token = create_access_token(user, roles)
    return TokenResponse(access_token=token, email=user.email, roles=roles)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_dependency("auth_login", 20, 60))],
)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if (
        user is None
        or not user.password_hash
        or not verify_password(body.password, user.password_hash)
        or not user.is_active
        or user.deleted_at is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    roles = get_user_roles(db, user.id)
    token = create_access_token(user, roles)
    return TokenResponse(access_token=token, email=user.email, roles=roles)


@router.get("/me", response_model=UserMeOut)
def me(current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current.id))
    return UserMeOut(
        id=str(current.id),
        email=current.email,
        display_name=profile.display_name if profile else current.email,
        preferred_language=profile.preferred_language if profile else "hi",
        roles=current.roles,
    )


@router.delete("/me")
def delete_my_account(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Anonymize and deactivate the authenticated user's account."""
    user = db.get(User, current.id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    user.deleted_at = datetime.now(timezone.utc)
    user.email = f"deleted-{user.id}@anonymized.local"
    user.password_hash = None
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is not None:
        profile.display_name = "Deleted User"
        profile.bio = None
    db.execute(delete(UserLocation).where(UserLocation.user_id == user.id))
    db.execute(delete(Bookmark).where(Bookmark.user_id == user.id))
    db.execute(delete(PushDevice).where(PushDevice.user_id == user.id))
    db.commit()
    return {"status": "deleted", "user_id": str(user.id)}


@users_router.get("/users/me/locations")
def list_my_locations(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list(db.scalars(select(UserLocation).where(UserLocation.user_id == current.id)))
    out = []
    for loc in rows:
        ent = db.get(GeographicEntity, loc.entity_id)
        if ent:
            out.append(
                {
                    "entity_id": str(ent.id),
                    "name_en": ent.name_en,
                    "name_hi": ent.name_hi,
                    "entity_type": ent.entity_type,
                    "is_primary": loc.is_primary,
                }
            )
    return out


@users_router.post("/users/me/locations")
def add_my_location(
    body: UserLocationIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(GeographicEntity, body.entity_id) is None:
        raise HTTPException(status_code=404, detail="Geographic entity not found")
    existing = db.scalar(
        select(UserLocation).where(
            UserLocation.user_id == current.id, UserLocation.entity_id == body.entity_id
        )
    )
    if existing is None:
        db.add(
            UserLocation(
                user_id=current.id, entity_id=body.entity_id, is_primary=body.is_primary
            )
        )
        db.commit()
    return {"entity_id": str(body.entity_id), "followed": True}


@users_router.delete("/users/me/locations/{entity_id}")
def remove_my_location(
    entity_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        delete(UserLocation).where(
            UserLocation.user_id == current.id, UserLocation.entity_id == entity_id
        )
    )
    db.commit()
    return {"entity_id": str(entity_id), "followed": False}


@users_router.get("/bookmarks")
def list_bookmarks(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list(db.scalars(select(Bookmark).where(Bookmark.user_id == current.id)))
    return [
        {
            "id": str(b.id),
            "target_type": b.target_type,
            "target_id": str(b.target_id),
            "created_at": b.created_at.isoformat(),
        }
        for b in rows
    ]


@users_router.post("/bookmarks")
def add_bookmark(
    body: BookmarkIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Bookmark).where(
            Bookmark.user_id == current.id,
            Bookmark.target_type == body.target_type,
            Bookmark.target_id == body.target_id,
        )
    )
    if existing is None:
        db.add(
            Bookmark(
                user_id=current.id, target_type=body.target_type, target_id=body.target_id
            )
        )
        db.commit()
    return {"bookmarked": True}


@users_router.delete("/bookmarks/{target_type}/{target_id}")
def remove_bookmark(
    target_type: str,
    target_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        delete(Bookmark).where(
            Bookmark.user_id == current.id,
            Bookmark.target_type == target_type.upper(),
            Bookmark.target_id == target_id,
        )
    )
    db.commit()
    return {"bookmarked": False}
