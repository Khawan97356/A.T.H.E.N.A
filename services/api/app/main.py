"""Point d'entrée de l'API.

Lancement, depuis services/api :

    uvicorn app.main:app --reload
"""

from app.services.main import app
from app.services.knowledge.router import router as knowledge_router
from fastapi import Depends
from app.security.auth import get_current_user

__all__ = ["app"]

app.include_router(knowledge_router)


@app.get("/auth/me")
def current_user(
    username: str = Depends(get_current_user),
):
    return {
            "username": "Khawan",
            "authenticated": True,
            }