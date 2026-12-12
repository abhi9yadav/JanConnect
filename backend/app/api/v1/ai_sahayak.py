import re
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.civic import (
    DevelopmentProject,
    GovernmentNotice,
    GovernmentScheme,
    NoticeLocation, SchemeLocation,
    ProjectLocation,
    Tender,
)
from backend.app.models.geography import GeographicEntity
from jandata.geolocation.importer import get_descendant_entity_ids

router = APIRouter(prefix="/ai", tags=["ai-jan-sahayak"])

STOPWORDS = {
    "what", "which", "where", "when", "how", "is", "are", "the", "in", "my", "for", "of", "to", "a",
    "क्या", "कौन", "कहाँ", "कब", "कैसे", "है", "हैं", "में", "मेरे", "मेरी", "के", "की", "का", "को", "से", "सी", "इस", "पर",
}

BILINGUAL_SYNONYMS: dict[str, list[str]] = {
    "सड़क": ["road", "marg", "highway", "corridor"],
    "road": ["road", "marg", "सड़क"],
    "पानी": ["water", "jal", "submersible", "जलापूर्ति"],
    "जल": ["water", "jal", "जलापूर्ति"],
    "जलापूर्ति": ["water", "submersible", "जलापूर्ति"],
    "अस्पताल": ["hospital", "medical", "nhm", "health"],
    "स्वास्थ्य": ["health", "medical", "nhm"],
    "स्कूल": ["school", "kgbv", "ecce", "education"],
    "विद्यालय": ["school", "kgbv", "विद्यालय"],
    "आवास": ["housing", "awas", "flat", "आवास"],
    "योजना": ["scheme", "yojana", "योजना"],
    "निविदा": ["tender", "nit", "निविदा"],
    "मन्दिर": ["temple", "मन्दिर", "corridor"],
}


class AskAIIn(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    language: Optional[str] = Field(default=None, pattern="^(hi|en)$")
    area_id: Optional[UUID] = None


def _detect_language(question: str, explicit: Optional[str]) -> str:
    if explicit in {"hi", "en"}:
        return explicit
    return "hi" if any("\u0900" <= ch <= "\u097f" for ch in question) else "en"


def _extract_search_terms(question: str) -> list[str]:
    raw_tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", question.lower())
    terms: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        terms.append(tok)
        for syn in BILINGUAL_SYNONYMS.get(tok, []):
            terms.append(syn)
    # Deduplicate preserving order
    seen: set[str] = set()
    return [t for t in terms if not (t in seen or seen.add(t))]


def _score_text(text: str, terms: list[str]) -> int:
    lower = (text or "").lower()
    return sum(1 for t in terms if t in lower)


@router.post("/ask", dependencies=[Depends(rate_limit_dependency("ai_ask", 20, 60))])
def ask_jan_sahayak(body: AskAIIn, db: Session = Depends(get_db)):
    settings = get_settings()
    lang = _detect_language(body.question, body.language)
    terms = _extract_search_terms(body.question)

    scope_ids: set[UUID] = set()
    geo_scope_label = "All published areas"
    if body.area_id is not None:
        ent = db.get(GeographicEntity, body.area_id)
        if ent is None or not ent.is_active or ent.verification_status != "VERIFIED":
            raise HTTPException(404, "Unknown area")
        if ent is not None:
            geo_scope_label = f"{ent.name_en} ({ent.entity_type})"
            scope_ids = set(get_descendant_entity_ids(db, ent.id))

    # Check if user asks where to file a civic grievance
    lower_q = body.question.lower()
    is_grievance_query = any(
        kw in lower_q for kw in ("शिकायत", "complaint", "grievance", "jansunwai", "जनसुनवाई")
    )

    citations: list[dict[str, Any]] = []
    missing_fields_detected = False

    if body.area_id and ent.entity_type == "ASSEMBLY_CONSTITUENCY" and any(
        k in lower_q for k in ("assembly", "constituency", "lok sabha", "विधानसभा", "लोकसभा", "निर्वाचन क्षेत्र")
    ) and not is_grievance_query:
        from backend.app.api.v1.constituencies import directory_rows
        seat = next((r for r in directory_rows(db, None)["items"] if r["id"] == ent.id), None)
        if seat:
            pc = seat["parliament"]
            return dict(grounded=True, language=lang, ai_mode="deterministic_rag",
                        answer=f"{seat['name']} ({seat['code']}) · {seat['district_name']} · "
                               + ("लोकसभा" if lang == "hi" else "Lok Sabha")
                               + f" {pc['code']} — {pc['name']}", uncertainty_note=None,
                        citations=[dict(record_type="GEOGRAPHY", id=str(ent.id), title=ent.name_en,
                                        source_url=url, href=f"/elections/{seat['district_key']}/seat/{seat['code']}")
                                   for url in dict.fromkeys([seat["source"]["url"], seat["mapping_url"]])])

    # 1. Search PUBLISHED DevelopmentProjects
    p_stmt = select(DevelopmentProject).where(DevelopmentProject.publication_state == "PUBLISHED")
    if scope_ids:
        p_stmt = p_stmt.join(ProjectLocation, ProjectLocation.project_id == DevelopmentProject.id).where(
            ProjectLocation.entity_id.in_(scope_ids)
        ).distinct()
    projects = list(db.scalars(p_stmt.order_by(desc(DevelopmentProject.updated_at)).limit(100)))

    scored_items: list[tuple[int, dict[str, Any]]] = []
    for p in projects:
        hay = f"{p.project_name} {p.project_name_hi or ''} {p.description or ''} {p.category} {p.department or ''}"
        score = _score_text(hay, terms) if terms else 1
        if score > 0 or (not terms and body.area_id is not None):
            if p.sanctioned_amount is None or p.actual_expenditure is None:
                missing_fields_detected = True
            scored_items.append(
                (
                    score + 2,
                    {
                        "record_type": "DEVELOPMENT_PROJECT",
                        "id": str(p.id),
                        "title": p.project_name,
                        "status": p.official_status,
                        "document_date": (p.proposed_start_date or p.updated_at.date()).isoformat(),
                        "geographic_scope": geo_scope_label,
                        "last_updated": p.updated_at.isoformat(),
                        "source_url": p.source_references[0].get("source_url") if p.source_references else None,
                        "href": f"/projects/{p.id}",
                        "sanctioned_amount": str(p.sanctioned_amount) if p.sanctioned_amount is not None else None,
                        "tender_value": str(p.tender_value) if p.tender_value is not None else None,
                    },
                )
            )

    # 2. Search PUBLISHED GovernmentNotices
    n_stmt = select(GovernmentNotice).where(GovernmentNotice.publication_state == "PUBLISHED")
    if scope_ids:
        n_stmt = n_stmt.join(NoticeLocation, NoticeLocation.notice_id == GovernmentNotice.id).where(
            NoticeLocation.entity_id.in_(scope_ids)
        ).distinct()
    for n in db.scalars(n_stmt.order_by(desc(GovernmentNotice.published_date)).limit(100)):
        hay = f"{n.title} {n.title_hi or ''} {n.description or ''} {n.notice_type}"
        score = _score_text(hay, terms) if terms else 0
        if score > 0:
            scored_items.append(
                (
                    score + 1,
                    {
                        "record_type": "GOVERNMENT_NOTICE",
                        "id": str(n.id),
                        "title": n.title,
                        "status": "ARCHIVED" if n.is_archived else "ACTIVE",
                        "document_date": n.published_date.isoformat() if n.published_date else None,
                        "geographic_scope": geo_scope_label,
                        "last_updated": n.updated_at.isoformat(),
                        "source_url": n.source_url,
                        "href": "/notices",
                    },
                )
            )

    # 3. Search PUBLISHED GovernmentSchemes
    schemes = select(GovernmentScheme).where(GovernmentScheme.publication_state == "PUBLISHED")
    if scope_ids:
        schemes = schemes.where(GovernmentScheme.external_reference.startswith("national:") |
                                GovernmentScheme.id.in_(select(SchemeLocation.scheme_id).where(
                                    SchemeLocation.entity_id.in_(scope_ids))))
    for s in db.scalars(schemes.limit(100)):
        hay = f"{s.name} {s.name_hi or ''} {s.summary or ''} {s.category}"
        score = _score_text(hay, terms) if terms else 0
        if score > 0 or ("scheme" in lower_q or "योजना" in lower_q):
            scored_items.append(
                (
                    score + 2,
                    {
                        "record_type": "GOVERNMENT_SCHEME",
                        "id": str(s.id),
                        "title": s.name,
                        "status": "PUBLISHED",
                        "document_date": s.last_reviewed_at.date().isoformat() if s.last_reviewed_at else None,
                        "geographic_scope": "India" if (s.external_reference or "").startswith("national:") else geo_scope_label,
                        "last_updated": s.updated_at.isoformat(),
                        "source_url": s.official_application_url or (
                            s.source_references[0].get("source_url") if s.source_references else None),
                        "href": f"/schemes/{s.id}",
                    },
                )
            )

    # 4. Search PUBLISHED Tenders
    tenders = select(Tender).where(Tender.publication_state == "PUBLISHED")
    if scope_ids:
        tenders = tenders.where(Tender.project_id.in_(select(ProjectLocation.project_id).where(
            ProjectLocation.entity_id.in_(scope_ids))))
    for td in db.scalars(tenders.limit(100)):
        hay = f"{td.title} {td.nit_number or ''} {td.department or ''}"
        score = _score_text(hay, terms) if terms else 0
        if score > 0:
            scored_items.append(
                (
                    score,
                    {
                        "record_type": "TENDER",
                        "id": str(td.id),
                        "title": td.title,
                        "status": td.status,
                        "document_date": td.published_date.isoformat() if td.published_date else None,
                        "geographic_scope": geo_scope_label,
                        "last_updated": td.updated_at.isoformat(),
                        "source_url": td.source_url,
                        "href": f"/projects/{td.project_id}" if td.project_id else "/tenders",
                    },
                )
            )

    scored_items.sort(key=lambda pair: pair[0], reverse=True)
    top_matches = [item for _, item in scored_items[:5]]
    citations.extend(top_matches)

    if is_grievance_query:
        grievance_cite = {
            "record_type": "OFFICIAL_PORTAL",
            "id": "up-jansunwai",
            "title": "UP JanSunwai (IGRS) Official Grievance Portal",
            "status": "OFFICIAL_REF",
            "document_date": None,
            "geographic_scope": "Uttar Pradesh",
            "last_updated": None,
            "source_url": "https://jansunwai.up.nic.in/",
            "href": "/demands",
        }
        citations.insert(0, grievance_cite)
        answer = (
            "स्थानीय प्रशासनिक शिकायत दर्ज करने के लिए उत्तर प्रदेश सरकार के आधिकारिक जनसुनवाई (IGRS) पोर्टल "
            "https://jansunwai.up.nic.in/ का उपयोग करें। जनकनेक्ट पर जन माँग (Public Demand) दर्ज करना आधिकारिक सरकारी शिकायत के समतुल्य नहीं है।"
            if lang == "hi"
            else "To file an official grievance, please use the Government of Uttar Pradesh JanSunwai (IGRS) portal at https://jansunwai.up.nic.in/. Submitting a demand on JanConnect is not equivalent to filing an official government grievance."
        )
        return {
            "grounded": True,
            "language": lang,
            "answer": answer,
            "uncertainty_note": None,
            "ai_mode": "deterministic_rag",
            "citations": citations,
        }

    if not top_matches:
        unavailable_msg = (
            "क्षमा करें, आपके प्रश्न के लिए प्रकाशित और सत्यापित सरकारी अभिलेखों में पर्याप्त जानकारी उपलब्ध नहीं है। जनकनेक्ट अपुष्ट या अनुमानित उत्तर नहीं देता।"
            if lang == "hi"
            else "Sufficient verified information is unavailable in published records for this question. JanConnect does not fabricate missing statuses, budgets, or deadlines."
        )
        return {
            "grounded": False,
            "language": lang,
            "answer": unavailable_msg,
            "uncertainty_note": "No matching published Gold records found.",
            "ai_mode": "deterministic_rag",
            "citations": [],
        }

    if lang == "hi":
        lines = [f"प्रकाशित सरकारी अभिलेखों ({geo_scope_label}) के आधार पर {len(top_matches)} संबंधित प्रविष्टियाँ मिलीं:"]
        for idx, m in enumerate(top_matches, start=1):
            lines.append(
                f"{idx}. [{m['record_type']}] {m['title']} — स्थिति: {m['status']}"
                + (f" (दिनांक: {m['document_date']})" if m.get("document_date") else "")
            )
    else:
        lines = [f"Found {len(top_matches)} verified published records for {geo_scope_label}:"]
        for idx, m in enumerate(top_matches, start=1):
            lines.append(
                f"{idx}. [{m['record_type']}] {m['title']} — Status: {m['status']}"
                + (f" (Date: {m['document_date']})" if m.get("document_date") else "")
            )

    uncertainty = (
        (
            "नोट: कुछ अभिलेखों में स्वीकृत बजट या वास्तविक व्यय की जानकारी मूल स्रोत में उपलब्ध नहीं है।"
            if lang == "hi"
            else "Note: Some matched records do not report sanctioned budget or actual expenditure in the source document."
        )
        if missing_fields_detected
        else None
    )

    return {
        "grounded": True,
        "language": lang,
        "answer": "\n".join(lines),
        "uncertainty_note": uncertainty,
        "ai_mode": "llm_rag" if (settings.feature_ai_assistant_enabled and settings.llm_provider != "none") else "deterministic_rag",
        "citations": citations,
    }
