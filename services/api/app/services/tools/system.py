"""Informations système ATHENA."""

import platform
import shutil

from app.services.tools.base import (
    BaseTool,
    PermissionLevel,
)


class SystemTool(BaseTool):

    @property
    def name(self) -> str:
        return "system_info"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    def execute(self, **kwargs) -> dict:

        disk = shutil.disk_usage("/")

        return {
            "success": True,
            "system": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "disk_total_gb": round(
                disk.total / (1024 ** 3),
                2,
            ),
            "disk_free_gb": round(
                disk.free / (1024 ** 3),
                2,
            ),
        }
