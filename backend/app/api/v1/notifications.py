import logging
import os
import httpx
from fastapi import BackgroundTasks
from pydantic import Field
from backend.app.models.community import PushDevice
from backend.app.core.rate_limit import rate_limit_dependency
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.community import Notification, NotificationPreference, UserLocation
from backend.app.modules.authentication.security import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])

NOTIFICATION_CATEGORIES = [
    "ISSUE_UPDATE",
    "NEW_DEVELOPMENT_RECORD",
    "PROJECT_STATUS_CHANGE",
    "NEW_SCHEME",
    "SCHEME_DEADLINE",
    "COMMUNITY_REPLY",
    "RECORD_CORRECTION",
    "WEEKLY_SUMMARY",
]


class DeviceIn(BaseModel):
    token: str = Field(max_length=256, pattern=r"^(Exponent|Expo)PushToken\[[a-zA-Z0-9_-]{8,220}\]$")
    enabled: bool


@router.put("/device", dependencies=[Depends(rate_limit_dependency("register_device", 10, 60))])
def register_device(body: DeviceIn, current=Depends(get_current_user), db: Session = Depends(get_db)):
    device = db.get(PushDevice, body.token)
    if body.enabled:
        if device:
            device.user_id = current.id
        else:
            db.add(PushDevice(token=body.token, user_id=current.id))
    elif device and device.user_id == current.id:
        db.delete(device)
    db.commit()
    return {"enabled": body.enabled}


def send_push(token, category):
    headers = {}
    if os.getenv("EXPO_ACCESS_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["EXPO_ACCESS_TOKEN"]
    try:
        resp = httpx.post("https://exp.host/--/api/v2/push/send", timeout=6, headers=headers,
            json={"to": token, "title": "JanConnect", "channelId": "civic", "sound": "default",
                  "body": "Your report was reviewed" if category == "ISSUE_UPDATE" else "New community reply",
                  "data": {"category": category}})
        resp.raise_for_status()
        if resp.json()["data"]["status"] != "ok":
            raise ValueError
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        logging.getLogger(__name__).warning("Expo push request failed for %s", category)


class PreferenceUpdateIn(BaseModel):
    category: str
    in_app_enabled: bool = True
    push_enabled: bool = False


def is_notification_enabled(db: Session, user_id: UUID, category: str) -> bool:
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == user_id,
            NotificationPreference.category == category,
        )
    )
    return True if pref is None else pref.in_app_enabled


def emit_notification(
    db: Session,
    *,
    user_id: UUID,
    category: str,
    title: str,
    body: str,
    link_url: Optional[str] = None,
    tasks: Optional[BackgroundTasks] = None,
) -> Optional[Notification]:
    if tasks is not None and db.scalar(select(NotificationPreference.push_enabled).where(
            NotificationPreference.user_id == user_id, NotificationPreference.category == category)):
        for token in db.scalars(select(PushDevice.token).where(PushDevice.user_id == user_id)):
            tasks.add_task(send_push, token, category)
    if not is_notification_enabled(db, user_id, category):
        return None
    notif = Notification(
        user_id=user_id,
        category=category,
        title=title[:255],
        body=body,
        link_url=link_url,
        is_read=False,
    )
    db.add(notif)
    return notif


def notify_area_followers(
    db: Session,
    *,
    entity_ids: list[UUID],
    category: str,
    title: str,
    body: str,
    link_url: Optional[str] = None,
) -> int:
    if not entity_ids:
        return 0
    follower_ids = set(
        db.scalars(
            select(UserLocation.user_id).where(UserLocation.entity_id.in_(entity_ids))
        )
    )
    sent = 0
    for uid in follower_ids:
        if emit_notification(
            db, user_id=uid, category=category, title=title, body=body, link_url=link_url
        ):
            sent += 1
    return sent


@router.get("")
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=40, ge=1, le=100),
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.user_id == current.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = list(db.scalars(stmt.order_by(desc(Notification.created_at)).limit(limit)))
    return [
        {
            "id": str(n.id),
            "category": n.category,
            "title": n.title,
            "body": n.body,
            "link_url": n.link_url,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != current.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"id": str(notif.id), "is_read": True}


@router.get("/preferences")
def get_preferences(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved = {
        p.category: p
        for p in db.scalars(
            select(NotificationPreference).where(NotificationPreference.user_id == current.id)
        )
    }
    return [
        {
            "category": cat,
            "in_app_enabled": saved[cat].in_app_enabled if cat in saved else True,
            "push_enabled": saved[cat].push_enabled if cat in saved else False,
        }
        for cat in NOTIFICATION_CATEGORIES
    ]


@router.put("/preferences")
def update_preference(
    body: PreferenceUpdateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cat = body.category.upper()
    if cat not in NOTIFICATION_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Unsupported category: {cat}")
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current.id,
            NotificationPreference.category == cat,
        )
    )
    if pref is None:
        pref = NotificationPreference(
            user_id=current.id,
            category=cat,
            in_app_enabled=body.in_app_enabled,
            push_enabled=body.push_enabled,
        )
        db.add(pref)
    else:
        pref.in_app_enabled = body.in_app_enabled
        pref.push_enabled = body.push_enabled
    db.commit()
    return {
        "category": pref.category,
        "in_app_enabled": pref.in_app_enabled,
        "push_enabled": pref.push_enabled,
    }
