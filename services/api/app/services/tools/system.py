"""Informations système ATHENA."""

import os
import platform
import shutil

from app.services.tools.base import (
    BaseTool,
    PermissionLevel,
)


def _read_memory_info() -> dict[str, float]:
    """Lit la RAM totale et disponible depuis /proc/meminfo (Linux)."""
    try:
        values: dict[str, int] = {}
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith(("MemTotal:", "MemAvailable:")):
                    key, raw_value = line.split(":", 1)
                    values[key] = int(raw_value.strip().split()[0])

        total_kb = values.get("MemTotal")
        available_kb = values.get("MemAvailable")

        if not total_kb or available_kb is None:
            return {}

        return {
            "memory_total_gb": round(total_kb / (1024 ** 2), 2),
            "memory_available_gb": round(available_kb / (1024 ** 2), 2),
        }
    except OSError:
        return {}


class SystemTool(BaseTool):

    @property
    def name(self) -> str:
        return "system_info"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Récupère les informations réelles du système local : "
            "système d'exploitation, architecture, processeurs, mémoire "
            "et espace disque."
        )

    def execute(self, **kwargs) -> dict:
        disk = shutil.disk_usage("/")
        disk_total_gb = round(disk.total / (1024 ** 3), 2)
        disk_free_gb = round(disk.free / (1024 ** 3), 2)
        disk_used_percent = (
            round((disk.used / disk.total) * 100, 1)
            if disk.total > 0
            else 0.0
        )

        result = {
            "success": True,
            "system": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "cpu_count": os.cpu_count(),
            "disk_total_gb": disk_total_gb,
            "disk_free_gb": disk_free_gb,
            "disk_used_percent": disk_used_percent,
        }
        result.update(_read_memory_info())

        return result
