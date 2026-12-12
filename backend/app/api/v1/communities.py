from typing import Optional
from uuid import UUID

from fastapi import BackgroundTasks
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.community import (
    Comment,
    Community,
    CommunityMembership,
    ModerationReport,
    Poll,
    PollVote,
    Post,
    Reaction,
    UserProfile,
)
from backend.app.models.geography import GeographicEntity
from backend.app.api.v1.notifications import emit_notification
from backend.app.modules.authentication.security import AuthenticatedUser, get_current_user
from backend.app.modules.moderation.service import check_and_scrub_text

router = APIRouter(tags=["communities"])


class PostCreateIn(BaseModel):
    post_type: str = Field(default="DISCUSSION", pattern="^(DISCUSSION|QUESTION|ANNOUNCEMENT)$")
    title: str = Field(..., min_length=3, max_length=300)
    body: str = Field(..., min_length=3, max_length=5000)
    linked_project_id: Optional[UUID] = None


class CommentCreateIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)
    parent_comment_id: Optional[UUID] = None


class ReactionIn(BaseModel):
    reaction_type: str = Field(default="UPVOTE", pattern="^(UPVOTE|HELPFUL|SUPPORT)$")


class AbuseReportIn(BaseModel):
    reason_category: str = Field(..., min_length=3, max_length=64)
    details: Optional[str] = Field(default=None, max_length=1000)


class PollCreateIn(BaseModel):
    question: str = Field(..., min_length=5, max_length=400)
    options: list[str] = Field(..., min_length=2, max_length=6)


class PollVoteIn(BaseModel):
    option_index: int = Field(..., ge=0)


@router.get("/communities")
def list_communities(
    entity_id: Optional[UUID] = None,
    community_type: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Community).where(Community.is_active.is_(True))
    if entity_id is not None:
        stmt = stmt.where(Community.entity_id == entity_id)
    if community_type:
        stmt = stmt.where(Community.community_type == community_type.upper())
    if q:
        stmt = stmt.where(Community.name_en.ilike(f"%{q}%") | Community.name_hi.ilike(f"%{q}%"))
    rows = list(db.scalars(stmt.order_by(Community.name_en).offset(offset).limit(limit)))
    return [
        {
            "id": str(c.id),
            "entity_id": str(c.entity_id),
            "slug": c.slug,
            "name_en": c.name_en,
            "name_hi": c.name_hi,
            "community_type": c.community_type,
            "description": c.description,
        }
        for c in rows
    ]


@router.get("/communities/{community_id}")
def get_community(community_id: UUID, db: Session = Depends(get_db)):
    comm = db.get(Community, community_id)
    if comm is None:
        raise HTTPException(status_code=404, detail="Community not found")
    member_count = (
        db.scalar(
            select(func.count(CommunityMembership.id)).where(
                CommunityMembership.community_id == comm.id
            )
        )
        or 0
    )
    post_count = (
        db.scalar(
            select(func.count(Post.id)).where(
                Post.community_id == comm.id, Post.moderation_status == "PUBLISHED"
            )
        )
        or 0
    )
    ent = db.get(GeographicEntity, comm.entity_id)
    return {
        "id": str(comm.id),
        "entity_id": str(comm.entity_id),
        "slug": comm.slug,
        "name_en": comm.name_en,
        "name_hi": comm.name_hi,
        "community_type": comm.community_type,
        "description": comm.description,
        "member_count": member_count,
        "post_count": post_count,
        "entity": {
            "id": str(ent.id),
            "name_en": ent.name_en,
            "name_hi": ent.name_hi,
            "entity_type": ent.entity_type,
        }
        if ent
        else None,
    }


@router.post("/communities/{community_id}/join")
def toggle_join_community(
    community_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comm = db.get(Community, community_id)
    if comm is None:
        raise HTTPException(status_code=404, detail="Community not found")
    existing = db.scalar(
        select(CommunityMembership).where(
            CommunityMembership.community_id == community_id,
            CommunityMembership.user_id == current.id,
        )
    )
    if existing is None:
        db.add(CommunityMembership(community_id=community_id, user_id=current.id, role="MEMBER"))
        db.commit()
        joined = True
    else:
        db.delete(existing)
        db.commit()
        joined = False
    return {"community_id": str(community_id), "joined": joined}


@router.get("/communities/{community_id}/posts")
def list_community_posts(
    community_id: UUID,
    post_type: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if db.get(Community, community_id) is None:
        raise HTTPException(status_code=404, detail="Community not found")
    stmt = select(Post).where(
        Post.community_id == community_id, Post.moderation_status == "PUBLISHED"
    )
    if post_type:
        stmt = stmt.where(Post.post_type == post_type.upper())
    posts = list(db.scalars(stmt.order_by(desc(Post.created_at)).offset(offset).limit(limit)))

    out = []
    for p in posts:
        prof = db.scalar(select(UserProfile).where(UserProfile.user_id == p.author_id))
        comments_count = (
            db.scalar(
                select(func.count(Comment.id)).where(
                    Comment.post_id == p.id, Comment.moderation_status == "PUBLISHED"
                )
            )
            or 0
        )
        reactions_count = (
            db.scalar(
                select(func.count(Reaction.id)).where(
                    Reaction.target_type == "POST", Reaction.target_id == p.id
                )
            )
            or 0
        )
        out.append(
            {
                "id": str(p.id),
                "community_id": str(p.community_id),
                "post_type": p.post_type,
                "title": p.title,
                "body": p.body,
                "linked_project_id": str(p.linked_project_id) if p.linked_project_id else None,
                "author_name": prof.display_name if prof else "Citizen",
                "comments_count": comments_count,
                "reactions_count": reactions_count,
                "created_at": p.created_at.isoformat(),
            }
        )
    return out


@router.post(
    "/communities/{community_id}/posts",
    dependencies=[Depends(rate_limit_dependency("create_post", 15, 60))],
)
def create_community_post(
    community_id: UUID,
    body: PostCreateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(Community, community_id) is None:
        raise HTTPException(status_code=404, detail="Community not found")

    clean_title, t_flag, title_reason = check_and_scrub_text(body.title)
    clean_body, b_flag, flag_reason = check_and_scrub_text(body.body)
    if len(clean_title) < 3 or len(clean_body) < 3:
        raise HTTPException(422, "Please enter a title and post")
    needs_mod = t_flag or b_flag

    post = Post(
        community_id=community_id,
        author_id=current.id,
        post_type=body.post_type,
        title=clean_title,
        body=clean_body,
        linked_project_id=body.linked_project_id,
        moderation_status="PENDING_MODERATION" if needs_mod else "PUBLISHED",
    )
    db.add(post)
    db.flush()

    if needs_mod:
        db.add(
            ModerationReport(
                reporter_id=current.id,
                target_type="POST",
                target_id=post.id,
                reason_category=flag_reason or title_reason or "AUTO_FLAGGED",
                details="Automated screening. Review before publishing.",
                status="OPEN",
            )
        )
    db.commit()
    return {
        "id": str(post.id),
        "moderation_status": post.moderation_status,
        "title": post.title,
    }


@router.get("/posts/{post_id}/comments")
def list_post_comments(post_id: UUID, db: Session = Depends(get_db)):
    parent = db.get(Post, post_id)
    if not parent or parent.moderation_status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Post not found")
    comments = list(
        db.scalars(
            select(Comment)
            .where(Comment.post_id == post_id, Comment.moderation_status == "PUBLISHED")
            .order_by(Comment.created_at)
        )
    )
    out = []
    for c in comments:
        prof = db.scalar(select(UserProfile).where(UserProfile.user_id == c.author_id))
        out.append(
            {
                "id": str(c.id),
                "post_id": str(c.post_id),
                "parent_comment_id": str(c.parent_comment_id) if c.parent_comment_id else None,
                "author_name": prof.display_name if prof else "Citizen",
                "body": c.body,
                "created_at": c.created_at.isoformat(),
            }
        )
    return out


@router.post(
    "/posts/{post_id}/comments",
    dependencies=[Depends(rate_limit_dependency("create_comment", 30, 60))],
)
def create_post_comment(
    tasks: BackgroundTasks,
    post_id: UUID,
    body: CommentCreateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if post is None or post.moderation_status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Post not found")
    clean_body, needs_mod, reason = check_and_scrub_text(body.body)
    if not clean_body:
        raise HTTPException(422, "Empty comment")
    if body.parent_comment_id:
        parent = db.get(Comment, body.parent_comment_id)
        if not parent or parent.post_id != post_id or parent.moderation_status != "PUBLISHED":
            raise HTTPException(404, "Parent comment unavailable")
    comment = Comment(
        post_id=post_id,
        author_id=current.id,
        parent_comment_id=body.parent_comment_id,
        body=clean_body,
        moderation_status="PENDING_MODERATION" if needs_mod else "PUBLISHED",
    )
    db.add(comment)
    if needs_mod:
        db.flush()
        db.add(ModerationReport(reporter_id=current.id, target_type="COMMENT", target_id=comment.id,
            reason_category=reason or "AUTO_FLAGGED", status="OPEN"))
    if not needs_mod and post.author_id != current.id:
        emit_notification(
            db,
            tasks=tasks, user_id=post.author_id,
            category="COMMUNITY_REPLY",
            title=f"New reply on: {post.title[:100]}",
            body=clean_body[:300],
            link_url=f"/community/{post.community_id}/discussion",
        )
    db.commit()
    return {"id": str(comment.id), "moderation_status": comment.moderation_status}


@router.post("/posts/{post_id}/reactions")
def toggle_post_reaction(
    post_id: UUID,
    body: ReactionIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parent = db.get(Post, post_id)
    if not parent or parent.moderation_status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Post not found")
    existing = db.scalar(
        select(Reaction).where(
            Reaction.user_id == current.id,
            Reaction.target_type == "POST",
            Reaction.target_id == post_id,
            Reaction.reaction_type == body.reaction_type,
        )
    )
    if existing is None:
        db.add(
            Reaction(
                user_id=current.id,
                target_type="POST",
                target_id=post_id,
                reaction_type=body.reaction_type,
            )
        )
        db.commit()
        active = True
    else:
        db.delete(existing)
        db.commit()
        active = False

    total = (
        db.scalar(
            select(func.count(Reaction.id)).where(
                Reaction.target_type == "POST", Reaction.target_id == post_id
            )
        )
        or 0
    )
    return {"active": active, "reactions_count": total}


@router.post("/posts/{post_id}/report", dependencies=[Depends(rate_limit_dependency("flag_post", 12, 60))])
def report_post(
    post_id: UUID,
    body: AbuseReportIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parent = db.get(Post, post_id)
    if not parent or parent.moderation_status != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Post not found")
    prior = db.scalar(select(ModerationReport).where(
        ModerationReport.reporter_id == current.id, ModerationReport.target_type == "POST",
        ModerationReport.target_id == post_id, ModerationReport.status == "OPEN"))
    if prior:
        return {"report_id": str(prior.id), "status": prior.status}
    rep = ModerationReport(
        reporter_id=current.id,
        target_type="POST",
        target_id=post_id,
        reason_category=body.reason_category,
        details=body.details,
        status="OPEN",
    )
    db.add(rep)
    db.commit()
    return {"report_id": str(rep.id), "status": rep.status}


@router.get("/communities/{community_id}/polls")
def list_polls(community_id: UUID, db: Session = Depends(get_db)):
    polls = list(
        db.scalars(
            select(Poll).where(Poll.community_id == community_id).order_by(desc(Poll.created_at))
        )
    )
    out = []
    for pl in polls:
        votes = list(db.scalars(select(PollVote).where(PollVote.poll_id == pl.id)))
        counts = [0] * len(pl.options_json)
        for v in votes:
            if 0 <= v.option_index < len(counts):
                counts[v.option_index] += 1
        out.append(
            {
                "id": str(pl.id),
                "question": pl.question,
                "options": pl.options_json,
                "vote_counts": counts,
                "total_votes": len(votes),
            }
        )
    return out


@router.post("/communities/{community_id}/polls", dependencies=[Depends(rate_limit_dependency("create_poll", 5, 60))])
def create_poll(
    community_id: UUID,
    body: PollCreateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.get(Community, community_id) is None:
        raise HTTPException(status_code=404, detail="Community not found")
    options = [opt.strip() for opt in body.options]
    if (len(body.question.strip()) < 5 or any(not opt or len(opt) > 150 for opt in options)
            or len(set(opt.casefold() for opt in options)) != len(options)
            or any(check_and_scrub_text(text)[1] for text in [body.question, *options])):
        raise HTTPException(422, "Use a civic question and distinct options without personal details")
    pl = Poll(
        community_id=community_id,
        author_id=current.id,
        question=body.question.strip(),
        options_json=[opt.strip() for opt in body.options if opt.strip()],
    )
    db.add(pl)
    db.commit()
    return {"id": str(pl.id), "question": pl.question, "options": pl.options_json}


@router.post("/polls/{poll_id}/vote", dependencies=[Depends(rate_limit_dependency("vote_poll", 20, 60))])
def vote_poll(
    poll_id: UUID,
    body: PollVoteIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pl = db.get(Poll, poll_id)
    if pl is None:
        raise HTTPException(status_code=404, detail="Poll not found")
    if body.option_index >= len(pl.options_json):
        raise HTTPException(status_code=400, detail="Invalid option_index")
    existing = db.scalar(
        select(PollVote).where(PollVote.poll_id == poll_id, PollVote.user_id == current.id)
    )
    if existing is None:
        db.add(PollVote(poll_id=poll_id, user_id=current.id, option_index=body.option_index))
    else:
        existing.option_index = body.option_index
    db.commit()
    return {"poll_id": str(poll_id), "option_index": body.option_index}
