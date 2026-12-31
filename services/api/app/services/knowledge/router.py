"""Endpoints FastAPI du Knowledge Engine ATHENA."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.security.auth import get_current_user
from app.services.knowledge.drift import detect_document_drift
from app.services.knowledge.learning import KnowledgeLearningEngine
from app.services.knowledge.postgres_store import PostgresKnowledgeStore
from app.services.knowledge.sources import create_knowledge_source
from app.services.knowledge.verification import Evidence, VerificationStatus

router = APIRouter(
    prefix="/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(get_current_user)],
)


class SourceInput(BaseModel):
    title: str
    url: str
    source_type: str = "web"
    content_sha256: str | None = None


class EvidenceInput(BaseModel):
    source: SourceInput
    supports_claim: bool
    excerpt: str


class LearnRequest(BaseModel):
    claim: str
    evidences: list[EvidenceInput] = Field(default_factory=list)
    min_sources: int = 2


class ReviseRequest(BaseModel):
    claim: str
    status: VerificationStatus
    explanation: str | None = None


class DriftRequest(BaseModel):
    file_path: str
    allowed_directory: str
    recorded_sha256: str | None = None
    excerpt: str | None = None


@router.post("/learn")
def learn_knowledge(payload: LearnRequest):
    """Vérifie une affirmation et la persiste avec ses preuves."""
    try:
        evidences = [
            Evidence(
                source=create_knowledge_source(
                    title=item.source.title,
                    url=item.source.url,
                    source_type=item.source.source_type,
                    content_sha256=item.source.content_sha256,
                ),
                supports_claim=item.supports_claim,
                excerpt=item.excerpt,
            )
            for item in payload.evidences
        ]
        result = KnowledgeLearningEngine().learn_persistent(
            payload.claim,
            evidences,
            min_sources=payload.min_sources,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "knowledge_id": result.knowledge_id,
        "revision_id": result.revision_id,
        "evidence_ids": result.evidence_ids,
        "status": result.verification.status.value,
        "supporting_sources": result.verification.supporting_sources,
        "contradicting_sources": result.verification.contradicting_sources,
        "explanation": result.verification.explanation,
    }


@router.get("/{knowledge_id}")
def get_knowledge(knowledge_id: str):
    """Retourne la dernière révision d'une connaissance."""
    try:
        record = PostgresKnowledgeStore().get(knowledge_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if record is None:
        raise HTTPException(status_code=404, detail="Connaissance introuvable.")
    return record


@router.get("/{knowledge_id}/history")
def get_knowledge_history(knowledge_id: str):
    """Retourne l'historique complet des révisions d'une connaissance."""
    try:
        return PostgresKnowledgeStore().history(knowledge_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{knowledge_id}/evidence")
def get_knowledge_evidence(
    knowledge_id: str,
    include_history: bool = Query(default=False),
):
    """Retourne les preuves d'une connaissance (dernière révision ou historique)."""
    try:
        return PostgresKnowledgeStore().get_evidence(
            knowledge_id,
            include_history=include_history,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{knowledge_id}/revise")
def revise_knowledge(knowledge_id: str, payload: ReviseRequest):
    """Ajoute une nouvelle révision sans écraser l'historique."""
    try:
        revision_number = PostgresKnowledgeStore().revise(
            knowledge_id,
            payload.claim,
            payload.status,
            explanation=payload.explanation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {
        "knowledge_id": knowledge_id,
        "revision_number": revision_number,
    }


@router.post("/drift")
def check_document_drift(payload: DriftRequest):
    """Vérifie si un document local a changé par rapport à une empreinte SHA-256."""
    try:
        report = detect_document_drift(
            payload.file_path,
            allowed_directory=payload.allowed_directory,
            recorded_sha256=payload.recorded_sha256,
            excerpt=payload.excerpt,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "file_path": report.file_path,
        "recorded_sha256": report.recorded_sha256,
        "current_sha256": report.current_sha256,
        "has_drifted": report.has_drifted,
        "excerpt_present": report.excerpt_present,
    }
