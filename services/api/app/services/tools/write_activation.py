"""Activation contrôlée des outils d'écriture.

`allow_write` ne s'active que si `ATHENA_ALLOW_WRITE=true` ET si les
contrôles préalables passent :

- le journal d'audit est configuré et accepte une écriture (sonde) ;
- la table des approbations accepte une écriture (sonde) ;
- la politique de permission refuse une écriture non approuvée.

Si un contrôle échoue, les écritures restent désactivées et la raison
est journalisée. Le résultat est exposé par `GET /tools/config`.
"""

import logging
import os

from app.repositories.actions import probe_audit_log
from app.repositories.approvals import probe_approvals_table
from app.services.tools.base import PermissionLevel


logger = logging.getLogger(__name__)

TRUTHY_VALUES = frozenset({"1", "true", "yes", "on"})


def is_write_requested() -> bool:
    """Lit ATHENA_ALLOW_WRITE (désactivé par défaut)."""

    return os.getenv("ATHENA_ALLOW_WRITE", "").strip().lower() in TRUTHY_VALUES


def _permission_policy_ok(manager) -> bool:
    """Vérifie que la politique refuse une écriture non approuvée."""

    return (
        manager.permissions.is_allowed(PermissionLevel.WRITE, approved=False) is False
        and manager.permissions.is_allowed(PermissionLevel.WRITE, approved=True) is True
    )


def verify_write_prerequisites(
    manager,
    *,
    audit_probe=probe_audit_log,
    approvals_probe=probe_approvals_table,
) -> dict[str, bool]:
    """Exécute tous les contrôles préalables à l'activation des écritures."""

    checks: dict[str, bool] = {}

    checks["audit_configured"] = manager.audit_logger is not None
    checks["permission_policy"] = _permission_policy_ok(manager)

    checks["audit_writable"] = (
        bool(audit_probe()) if checks["audit_configured"] else False
    )
    checks["approvals_writable"] = bool(approvals_probe())

    return checks


def configure_write_access(
    manager,
    *,
    requested: bool | None = None,
    audit_probe=probe_audit_log,
    approvals_probe=probe_approvals_table,
) -> dict:
    """Configure `manager.allow_write` selon la demande et les contrôles.

    Retourne le statut d'activation :
    {"requested": bool, "enabled": bool, "checks": {nom: bool}}.
    """

    if requested is None:
        requested = is_write_requested()

    if not requested:
        manager.allow_write = False
        manager.write_activation = {"requested": False, "enabled": False, "checks": {}}
        return manager.write_activation

    checks = verify_write_prerequisites(
        manager,
        audit_probe=audit_probe,
        approvals_probe=approvals_probe,
    )
    enabled = all(checks.values())

    manager.allow_write = enabled
    manager.write_activation = {
        "requested": True,
        "enabled": enabled,
        "checks": checks,
    }

    if enabled:
        logger.warning(
            "Écritures activées : audit et chaîne d'approbation validés."
        )
    else:
        failed = ", ".join(name for name, ok in checks.items() if not ok)
        logger.warning(
            "Écritures demandées mais désactivées ; contrôles en échec : %s",
            failed,
        )

    return manager.write_activation
