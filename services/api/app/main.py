from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.services.memory import get_memories

from app.services.brain import ask_athena

app = FastAPI(
    title="ATHENA API",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


@app.get("/")
def root():
    return {
        "message": "ATHENA online"
    }


@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    response = ask_athena(request.message)

    return {
        "response": response
    }

@app.get("/memories")
def memories():

    memories_list = get_memories()

    return {
        "memories": [
            {"key": key, "value": value}
            for key, value in memories_list
        ]
    }