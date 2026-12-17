import logging

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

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

logger = logging.getLogger(__name__)

agent_manager = AgentManager()


app = FastAPI(
    title="ATHENA API",
    version="0.2.0",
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
