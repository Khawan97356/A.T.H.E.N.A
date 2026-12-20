"""Registre des outils autorisés d'ATHENA."""

from app.services.tools.datetime_tool import DateTimeTool
from app.services.tools.docs_tool import DocsSearchTool
from app.services.tools.manager import ToolManager
from app.services.tools.memory_tool import MemorySearchTool
from app.services.tools.system import SystemTool


tool_manager = ToolManager()

tool_manager.register(SystemTool())
tool_manager.register(DateTimeTool())
tool_manager.register(MemorySearchTool())
tool_manager.register(DocsSearchTool())
