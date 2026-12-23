import json
import logging

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from app.security.identity import require_authenticated_user
from app.security.auth import is_local_admin

from app.security.auth import is_auth_enabled, require_api_auth
from app.security.identity import AuthenticatedUser
from app.services.tools.registry import tool_manager
from app.services.tools.security import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    get_allowed_apps,
    get_allowed_commands,
    get_allowed_dirs,
)
from app.repositories.actions import (
    claim_pending_action,
    create_pending_action,
    finalize_pending_action,
    get_pending_action,
    list_action_logs,
    list_pending_actions,
    log_action,
    reject_pending_action,
)

from app.services.agents.agent_manager import AgentManager
from app.services.brain import ask_athena, ask_athena_stream, remember
from app.services.health import check_database, check_ollama, check_qdrant
from app.services.memory import (
    delete_memory,
    get_conversations,
    get_memories,
    save_memory,
    search_memories,
    update_memory,
)
from app.services.vector_store import (
    search_memories_scored as search_semantic_memories,
)
from app.services.voice import (
    MAX_AUDIO_BYTES,
    VoiceDisabledError,
    VoiceUnavailableError,
    get_voice_status,
    synthesize_speech,
    transcribe_audio,
)
from app.services.sessions import (
    SESSION_KEY_PATTERN,
    end_session,
    get_session,
    get_session_conversations,
    get_sessions,
)

from app.repositories.plans import (
    create_plan as save_plan,
    get_plans,
    get_plan,
    update_step,
    delete_plan,
)

logger = logging.getLogger(__name__)

agent_manager = AgentManager()


app = FastAPI(
    title="ATHENA API",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(
        default=None,
        pattern=SESSION_KEY_PATTERN,
    )


class MemoryUpdateRequest(BaseModel):
    value: str = Field(min_length=1, max_length=200)


class MemoryCreateRequest(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    value: str = Field(min_length=1, max_length=200)


class PlanRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=500)


class AgentRunRequest(BaseModel):
    input: str = Field(min_length=1, max_length=500)

class CreatePlanRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=2000)
    steps: list[str] | None = Field(
        default=None,
        min_length=1,
        max_length=10,
    )


class UpdateStepRequest(BaseModel):
    completed: bool


class ToolExecuteRequest(BaseModel):
    arguments: dict = Field(default_factory=dict)
    approved: bool = False


class ActionRequest(BaseModel):
    tool_name: str = Field(min_length=1, max_length=100)
    arguments: dict = Field(default_factory=dict)
    reason: str = Field(default="", max_length=500)


class ActionRejectRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


class VoiceSpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


AUTH_DEPENDENCIES = [Depends(require_api_auth)]


@app.post("/plan", dependencies=AUTH_DEPENDENCIES)
def create_plan(
    request: PlanRequest
):
    return (
        agent_manager.make_plan(
            request.goal
        )
    )


@app.get("/")
def root():
    return {
        "message": "ATHENA online",
    }


@app.post("/chat", dependencies=AUTH_DEPENDENCIES)
def chat_endpoint(request: ChatRequest, background_tasks: BackgroundTasks):
    response = ask_athena(request.message, session_id=request.session_id)

    # L'extraction tourne après l'envoi de la réponse : elle n'ajoute pas
    # de latence au dialogue.
    background_tasks.add_task(remember, request.message)

    return {
        "response": response,
    }


@app.post("/chat/stream", dependencies=AUTH_DEPENDENCIES)
def chat_stream_endpoint(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
):
    """Envoie la réponse d'ATHENA en Server-Sent Events (SSE)."""

    def event_stream():
        for event in ask_athena_stream(
            request.message,
            session_id=request.session_id,
        ):
            payload = json.dumps(event, ensure_ascii=False)
            yield f"data: {payload}\n\n"

    background_tasks.add_task(remember, request.message)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/memories/search", dependencies=AUTH_DEPENDENCIES)
def search_memories_endpoint(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(10, ge=1, le=50),
):
    rows = search_memories(q, limit=limit)

    return {
        "memories": [
            {"key": key, "value": value}
            for key, value in rows
        ],
    }


@app.get("/memories/semantic", dependencies=AUTH_DEPENDENCIES)
def semantic_memories_endpoint(
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(5, ge=1, le=20),
):
    """Retourne les souvenirs Qdrant les plus proches d'une question."""

    try:
        results = search_semantic_memories(q, limit=limit)
    except Exception:
        logger.warning("Recherche Qdrant indisponible", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="Recherche sémantique indisponible (Qdrant ou Ollama).",
        ) from None

    return {
        "memories": results,
    }


@app.get("/memories", dependencies=AUTH_DEPENDENCIES)
def memories(limit: int = Query(30, ge=1, le=200)):
    memories_list = get_memories(limit=limit)

    return {
        "memories": [
            {"key": key, "value": value}
            for key, value in memories_list
        ],
    }


@app.post("/memories", dependencies=AUTH_DEPENDENCIES)
def create_memory_endpoint(payload: MemoryCreateRequest):
    save_memory(payload.key, payload.value)

    return {
        "success": True
    }


@app.put("/memories/{key}", dependencies=AUTH_DEPENDENCIES)
def update_memory_endpoint(
    key: str,
    payload: MemoryUpdateRequest,
):
    updated = update_memory(
        key,
        payload.value,
    )

    return {
        "success": updated
    }


@app.delete("/memories/{key}", dependencies=AUTH_DEPENDENCIES)
def delete_memory_endpoint(
    key: str):
    deleted = delete_memory(key)

    return {
        "success": deleted
    }


@app.get("/conversations", dependencies=AUTH_DEPENDENCIES)
def conversations_endpoint(limit: int = Query(20, ge=1, le=100)):
    rows = get_conversations(limit=limit)

    return {
        "conversations": [
            {
                "message": message,
                "response": response,
                "created_at": created_at.isoformat() if created_at else None,
            }
            for message, response, created_at in rows
        ],
    }


@app.get("/sessions", dependencies=AUTH_DEPENDENCIES)
def sessions_endpoint(limit: int = Query(20, ge=1, le=100)):
    """Liste les sessions de conversation avec leur résumé de fin."""

    return {
        "sessions": get_sessions(limit=limit),
    }


@app.get("/sessions/{session_id}", dependencies=AUTH_DEPENDENCIES)
def session_detail_endpoint(session_id: str):
    """Retourne une session, son résumé et ses échanges."""

    session = get_session(session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Session introuvable.",
        )

    session["conversations"] = get_session_conversations(session_id)

    return session


@app.post("/sessions/{session_id}/end", dependencies=AUTH_DEPENDENCIES)
def end_session_endpoint(session_id: str):
    """Termine une session et enregistre son résumé de fin en base."""

    session = end_session(session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Session introuvable.",
        )

    return session


@app.get("/voice/status", dependencies=AUTH_DEPENDENCIES)
def voice_status_endpoint():
    """État de la voix locale (reconnaissance et synthèse)."""

    return get_voice_status()


@app.post("/voice/transcribe", dependencies=AUTH_DEPENDENCIES)
def voice_transcribe_endpoint(file: UploadFile = File(...)):
    """Transcrit un fichier audio local en texte."""

    audio = file.file.read(MAX_AUDIO_BYTES + 1)

    try:
        return transcribe_audio(audio, filename=file.filename or "audio.wav")
    except VoiceDisabledError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except VoiceUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@app.post("/voice/speak", dependencies=AUTH_DEPENDENCIES)
def voice_speak_endpoint(request: VoiceSpeakRequest):
    """Lit un texte avec la synthèse vocale locale et renvoie un WAV."""

    try:
        audio = synthesize_speech(request.text)
    except VoiceDisabledError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except VoiceUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None

    return Response(content=audio, media_type="audio/wav")


@app.get("/health")
def health():
    return {
        "database": check_database(),
        "ollama": check_ollama(),
        "qdrant": check_qdrant(),
    }


@app.get("/agents", dependencies=AUTH_DEPENDENCIES)
def get_agents():
    return {
        "agents": agent_manager.list_agents(),
    }


@app.post("/agents/{name}/run", dependencies=AUTH_DEPENDENCIES)
def run_agent(name: str, request: AgentRunRequest):
    agent = agent_manager.get(name)

    if agent is None:
        raise HTTPException(
            status_code=404,
            detail=f"Agent inconnu : {name}",
        )

    try:
        result = agent.execute(request.input)
    except Exception:
        logger.warning("Agent %s indisponible", name, exc_info=True)
        raise HTTPException(
            status_code=503,
            detail=f"Agent {name} indisponible",
        ) from None

    return {
        "agent": name,
        "result": result,
    }

@app.post("/plans", status_code=201, dependencies=AUTH_DEPENDENCIES)
def create_saved_plan(request: CreatePlanRequest):
    """Génère un plan avec Qwen (ou reprend ses étapes) et l'enregistre."""

    if request.steps is not None:
        cleaned = [step.strip() for step in request.steps]

        if any(not step for step in cleaned):
            raise HTTPException(
                status_code=422,
                detail="Une étape du plan est vide.",
            )

        if any(len(step) > 500 for step in cleaned):
            raise HTTPException(
                status_code=422,
                detail="Une étape du plan est trop longue.",
            )

        goal = request.goal.strip()

        if len(goal) < 3:
            raise HTTPException(
                status_code=422,
                detail="L'objectif est trop court.",
            )

        result = {
            "goal": goal,
            "steps": cleaned,
        }
    else:
        result = agent_manager.make_plan(request.goal)

    plan_id = save_plan(
        goal=result["goal"],
        steps=result["steps"],
    )

    return get_plan(plan_id)


@app.get("/plans", dependencies=AUTH_DEPENDENCIES)
def list_saved_plans():
    """Liste les plans enregistrés."""

    return {
        "plans": get_plans()
    }


@app.get("/plans/{plan_id}", dependencies=AUTH_DEPENDENCIES)
def get_saved_plan(plan_id: int):
    """Récupère un plan et ses étapes."""

    plan = get_plan(plan_id)

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Plan introuvable",
        )

    return plan


@app.patch("/plans/{plan_id}/steps/{step_id}", dependencies=AUTH_DEPENDENCIES)
def update_saved_step(
    plan_id: int,
    step_id: int,
    request: UpdateStepRequest,
):
    """Modifie l'état d'une étape."""

    updated = update_step(
        plan_id=plan_id,
        step_id=step_id,
        completed=request.completed,
    )

    if not updated:
        raise HTTPException(
            status_code=404,
            detail="Étape introuvable",
        )

    return get_plan(plan_id)


@app.delete("/plans/{plan_id}", dependencies=AUTH_DEPENDENCIES)
def delete_saved_plan(plan_id: int):
    """Supprime un plan."""

    deleted = delete_plan(plan_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Plan introuvable",
        )

    return {
        "success": True
    }

@app.get("/tools", dependencies=AUTH_DEPENDENCIES)
def list_available_tools():
    """Liste les outils enregistrés et leurs métadonnées."""

    return {
        "tools": tool_manager.list_tools(),
        "details": tool_manager.describe_tools(),
    }


@app.get("/tools/system", dependencies=AUTH_DEPENDENCIES)
def get_system_information():
    """Retourne les informations système."""

    try:
        return tool_manager.execute("system_info")

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@app.post("/tools/{name}/execute")
def execute_tool_endpoint(
    name: str,
    request: ToolExecuteRequest,
    user: AuthenticatedUser = Depends(require_api_auth),
):
    """Exécute un outil enregistré selon son niveau de permission."""

    reserved = {"name", "approved", "source", "pending_action_id"}
    if reserved & request.arguments.keys():
        raise HTTPException(status_code=422, detail="Argument réservé interdit.")

    if request.approved and not is_local_admin(user):
        raise HTTPException(
            status_code=403,
            detail="Seul l'administrateur local peut approuver les actions.",
        )

    tool = tool_manager.get(name)

    if tool is None:
        raise HTTPException(
            status_code=404,
            detail=f"Outil inconnu : {name}",
        )

    try:
        result = tool_manager.execute(
            name,
            # Cette route n'approuve jamais : les écritures passent par /actions.
            approved=False,
            **request.arguments,
        )
    except (TypeError, ValueError) as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error
        
    except Exception:
        logger.warning("Outil %s indisponible", name, exc_info=True)
        raise HTTPException(
            status_code=503,
            detail=f"Outil {name} indisponible",
        ) from None

    if not result.get("success", False):
        if result.get("error") == "Permission refusée":
            raise HTTPException(
                status_code=403,
                detail=result["error"],
            )

    return {
        "tool": name,
        "result": result,
    }


@app.get("/tools/config", dependencies=AUTH_DEPENDENCIES)
def get_tools_config():
    """Retourne les dossiers et applications autorisés (métadonnées uniquement)."""

    return {
        "allowed_dirs": [str(path) for path in get_allowed_dirs()],
        "allowed_apps": sorted(get_allowed_apps().keys()),
        "allowed_commands": sorted(get_allowed_commands().keys()),
        "allowed_extensions": sorted(ALLOWED_DOCUMENT_EXTENSIONS),
        "allow_write": tool_manager.allow_write,
        "write_activation": tool_manager.write_activation,
        "sensitive_enabled": False,
        "auth_enabled": is_auth_enabled(),
    }


@app.get("/actions/pending", dependencies=AUTH_DEPENDENCIES)
def list_actions_pending(
    status: str | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200),
):
    """Liste les demandes d'actions en attente de validation (ou filtrées par statut)."""

    if status is not None and status not in (
        "pending",
        "approved",
        "rejected",
        "executing",
        "executed",
        "failed",
        "expired",
    ):
        raise HTTPException(
            status_code=422,
            detail="Statut d'action invalide.",
        )

    return {
        "actions": list_pending_actions(status=status, limit=limit),
    }


@app.post("/actions/request", status_code=201)
def request_action_endpoint(
    request: ActionRequest,
    user: AuthenticatedUser = Depends(require_api_auth),
):
    """Enregistre une demande d'action en attente de validation utilisateur."""

    user = require_authenticated_user(user)

    tool = tool_manager.get(request.tool_name)
    if tool is None:
        raise HTTPException(
            status_code=404,
            detail=f"Outil inconnu : {request.tool_name}",
        )

    pending = create_pending_action(
        tool_name=request.tool_name,
        permission=tool.permission.value,
        arguments=request.arguments,
        reason=request.reason,
        source="api",
        requested_by=user.id,
    )
    log_action(
        tool_name=request.tool_name,
        permission=tool.permission.value,
        arguments=request.arguments,
        approved=False,
        status="pending",
        source="api",
        pending_action_id=pending["id"],
    )
    return pending


@app.post("/actions/{action_id}/approve")
def approve_action_endpoint(
    action_id: int,
    user: AuthenticatedUser = Depends(require_api_auth),
):
    """Valide une action en attente, l'exécute et journalise le résultat."""

    user = require_authenticated_user(user)

    if not is_local_admin(user):
        raise HTTPException(
            status_code=403,
            detail="Seul l'administrateur local peut approuver les actions.",
        )

    claimed = claim_pending_action(
        action_id,
        decided_by=user.id,
    )
    if claimed is None:
        existing = get_pending_action(action_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Action introuvable.")
        raise HTTPException(
            status_code=409,
            detail=f"Action déjà traitée (statut : {existing['status']}).",
        )

    tool_name = claimed["tool_name"]
    arguments = claimed["arguments"] if isinstance(claimed["arguments"], dict) else {}

    tool = tool_manager.get(tool_name)
    if tool is None:
        updated = finalize_pending_action(
            action_id,
            status="failed",
            error=f"Outil inconnu : {tool_name}",
        )
        raise HTTPException(
            status_code=404,
            detail=f"Outil inconnu : {tool_name}",
        )

    try:
        result = tool_manager.execute(
            tool_name,
            approved=True,
            source="approved_action",
            pending_action_id=action_id,
            **arguments,
        )
    except Exception as error:
        updated = finalize_pending_action(
            action_id,
            status="failed",
            error=str(error),
        )
        return {
            "action": updated,
            "result": {"success": False, "error": str(error)},
        }

    final_status = "executed" if result.get("success", False) else "failed"
    updated = finalize_pending_action(
        action_id,
        status=final_status,
        result=result,
        error=result.get("error") if final_status == "failed" else None,
    )
    return {
        "action": updated,
        "result": result,
    }


@app.post("/actions/{action_id}/reject")
def reject_action_endpoint(
    
    action_id: int,
    request: ActionRejectRequest | None = None,
    user: AuthenticatedUser = Depends(require_api_auth),
):
    """Refuse une action en attente et enregistre le refus dans l'audit."""

    user = require_authenticated_user(user)

    if not is_local_admin(user):
        raise HTTPException(
            status_code=403,
            detail="Seul l'administrateur local peut rejeter les actions.",
        )

    reason = request.reason if request is not None else ""
    rejected = reject_pending_action(
        action_id,
        reason=reason,
        decided_by=user.id if user else None,
    )
    if rejected is None:
        existing = get_pending_action(action_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Action introuvable.")
        raise HTTPException(
            status_code=409,
            detail=f"Action déjà traitée (statut : {existing['status']}).",
        )

    log_action(
        tool_name=rejected["tool_name"],
        permission=rejected["permission"],
        arguments=rejected["arguments"],
        approved=False,
        status="rejected",
        source="approved_action",
        pending_action_id=action_id,
        error=reason or "Refusée par l'utilisateur",
    )
    return {"action": rejected}


@app.get("/actions/logs", dependencies=AUTH_DEPENDENCIES)
def get_action_logs_endpoint(
    limit: int = Query(50, ge=1, le=200),
    tool_name: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    """Retourne l'historique d'audit des actions et outils exécutés."""

    return {
        "logs": list_action_logs(
            limit=limit,
            tool_name=tool_name,
            status=status,
        ),
    }