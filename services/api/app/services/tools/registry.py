"""Registre des outils autorisés d'ATHENA."""

from app.services.tools.manager import ToolManager
from app.services.tools.system import SystemTool


tool_manager = ToolManager()

tool_manager.register(SystemTool())