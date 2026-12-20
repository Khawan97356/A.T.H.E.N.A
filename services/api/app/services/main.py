import logging

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.services.tools.registry import tool_manager

from app.services.agents.agent_manager import AgentManager
from app.services.brain import ask_athena, remember
from app.services.health import check_database, check_ollama, check_qdrant
from app.services.memory import (
    delete_memory,
    get_conversations,
    get_memories,
    save_memory,
    search_memories,
    update_memory,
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


class UpdateStepRequest(BaseModel):
    completed: bool


class ToolExecuteRequest(BaseModel):
    arguments: dict = Field(default_factory=dict)
    approved: bool = False


@app.post("/plan")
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


@app.post("/chat")
def chat_endpoint(request: ChatRequest, background_tasks: BackgroundTasks):
    response = ask_athena(request.message)

    # L'extraction tourne après l'envoi de la réponse : elle n'ajoute pas
    # de latence au dialogue.
    background_tasks.add_task(remember, request.message)

    return {
        "response": response,
    }


@app.get("/memories/search")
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


@app.get("/memories")
def memories(limit: int = Query(30, ge=1, le=200)):
    memories_list = get_memories(limit=limit)

    return {
        "memories": [
            {"key": key, "value": value}
            for key, value in memories_list
        ],
    }


@app.post("/memories")
def create_memory_endpoint(payload: MemoryCreateRequest):
    save_memory(payload.key, payload.value)

    return {
        "success": True
    }


@app.put("/memories/{key}")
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


@app.delete("/memories/{key}")
def delete_memory_endpoint(
    key: str):
    deleted = delete_memory(key)

    return {
        "success": deleted
    }


@app.get("/conversations")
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


@app.get("/health")
def health():
    return {
        "database": check_database(),
        "ollama": check_ollama(),
        "qdrant": check_qdrant(),
    }


@app.get("/agents")
def get_agents():
    return {
        "agents": agent_manager.list_agents(),
    }


@app.post("/agents/{name}/run")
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

@app.post("/plans", status_code=201)
def create_saved_plan(request: CreatePlanRequest):
    """Génère un plan avec Qwen et l'enregistre."""

    result = agent_manager.make_plan(request.goal)

    plan_id = save_plan(
        goal=result["goal"],
        steps=result["steps"],
    )

    return get_plan(plan_id)


@app.get("/plans")
def list_saved_plans():
    """Liste les plans enregistrés."""

    return {
        "plans": get_plans()
    }


@app.get("/plans/{plan_id}")
def get_saved_plan(plan_id: int):
    """Récupère un plan et ses étapes."""

    plan = get_plan(plan_id)

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Plan introuvable",
        )

    return plan


@app.patch("/plans/{plan_id}/steps/{step_id}")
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


@app.delete("/plans/{plan_id}")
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

@app.get("/tools")
def list_available_tools():
    """Liste les outils enregistrés et leurs métadonnées."""

    return {
        "tools": tool_manager.list_tools(),
        "details": tool_manager.describe_tools(),
    }


@app.get("/tools/system")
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
def execute_tool_endpoint(name: str, request: ToolExecuteRequest):
    """Exécute un outil enregistré selon son niveau de permission."""

    tool = tool_manager.get(name)

    if tool is None:
        raise HTTPException(
            status_code=404,
            detail=f"Outil inconnu : {name}",
        )

    try:
        result = tool_manager.execute(
            name,
            approved=request.approved,
            **request.arguments,
        )
    except (TypeError, ValueError) as error:
        raise HTTPException(
            status_code=422,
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