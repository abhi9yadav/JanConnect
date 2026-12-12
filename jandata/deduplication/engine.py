import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.civic import DevelopmentProject


@dataclass
class DedupMatchResult:
    matched_project: Optional[DevelopmentProject]
    match_kind: str  # EXACT_REF | HIGH_SIMILARITY | CANDIDATE_REVIEW | NEW
    similarity_score: float


def normalize_project_title(title: str) -> str:
    cleaned = re.sub(r"\s+", " ", (title or "").lower()).strip()
    cleaned = re.sub(r"[^a-z0-9\u0900-\u097f\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def find_matching_project(
    db: Session,
    *,
    title: str,
    external_reference: Optional[str] = None,
    department: Optional[str] = None,
) -> DedupMatchResult:
    """Match an incoming record against canonical DevelopmentProject records."""
    if external_reference:
        stmt = select(DevelopmentProject).where(
            DevelopmentProject.external_project_reference == external_reference
        )
        if department:
            stmt = stmt.where(DevelopmentProject.department == department)
        exact = db.scalar(stmt)
        if exact is not None:
            return DedupMatchResult(
                matched_project=exact,
                match_kind="EXACT_REF",
                similarity_score=1.0,
            )

    norm_incoming = normalize_project_title(title)
    if not norm_incoming:
        return DedupMatchResult(matched_project=None, match_kind="NEW", similarity_score=0.0)

    best_score = 0.0
    best_proj: Optional[DevelopmentProject] = None
    for proj in db.scalars(select(DevelopmentProject)):
        if department and proj.department and proj.department != department:
            continue
        score = SequenceMatcher(None, norm_incoming, normalize_project_title(proj.project_name)).ratio()
        if score > best_score:
            best_score = score
            best_proj = proj

    if best_proj is not None and best_score >= 0.88:
        return DedupMatchResult(
            matched_project=best_proj,
            match_kind="HIGH_SIMILARITY",
            similarity_score=best_score,
        )
    if best_proj is not None and best_score >= 0.72:
        return DedupMatchResult(
            matched_project=best_proj,
            match_kind="CANDIDATE_REVIEW",
            similarity_score=best_score,
        )
    return DedupMatchResult(matched_project=None, match_kind="NEW", similarity_score=best_score)
