"""Outil de date et heure locales pour ATHENA."""

from datetime import datetime

from app.services.tools.base import BaseTool, PermissionLevel

FRENCH_WEEKDAYS = (
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
)


class DateTimeTool(BaseTool):

    @property
    def name(self) -> str:
        return "current_datetime"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Retourne la date, l'heure locale actuelle, le jour de la semaine "
            "et le fuseau horaire du poste."
        )

    def execute(self, **kwargs) -> dict:
        now = datetime.now().astimezone()

        return {
            "success": True,
            "iso": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "weekday": FRENCH_WEEKDAYS[now.weekday()],
            "timezone": now.tzname() or "",
        }
