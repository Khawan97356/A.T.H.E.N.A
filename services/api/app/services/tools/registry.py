"""Registre des outils autorisés d'ATHENA."""

from app.repositories.actions import log_action
from app.services.tools.apps_tool import OpenAppTool
from app.services.tools.command_tool import RunCommandTool
from app.services.tools.datetime_tool import DateTimeTool
from app.services.tools.docs_tool import DocsSearchTool
from app.services.tools.files_tool import (
    CreateFileTool,
    CreateFolderTool,
    OrganizeFilesTool,
    ReadDocumentTool,
    SearchFilesTool,
)
from app.services.tools.manager import ToolManager
from app.services.tools.memory_tool import MemorySearchTool
from app.services.tools.system import SystemTool
from app.services.tools.write_activation import configure_write_access


tool_manager = ToolManager(audit_logger=log_action)

# Outils en lecture (exécutables directement)
tool_manager.register(SystemTool())
tool_manager.register(DateTimeTool())
tool_manager.register(MemorySearchTool())
tool_manager.register(DocsSearchTool())
tool_manager.register(SearchFilesTool())
tool_manager.register(ReadDocumentTool())

# Outils d'écriture (nécessitent validation utilisateur)
tool_manager.register(CreateFolderTool())
tool_manager.register(CreateFileTool())
tool_manager.register(OrganizeFilesTool())
tool_manager.register(RunCommandTool())

# Outils sensibles (nécessitent validation utilisateur)
tool_manager.register(OpenAppTool())

# Activation contrôlée : allow_write ne passe à True que si ATHENA_ALLOW_WRITE=true
# et si les contrôles d'audit et d'approbation réussissent.
configure_write_access(tool_manager)
