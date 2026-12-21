"""Point d'entrée de l'API.

Lancement, depuis services/api :

    uvicorn app.main:app --reload
"""

from app.services.main import app

__all__ = ["app"]
