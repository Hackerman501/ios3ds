"""
ios3ds-cydia: Cydia/Substrate enhancement tools for ios3ds

This package provides:
- cydia_update_daemon: Package update notification daemon
- cydia_repo_manager: Repository management CLI
- substrate_compat: Substrate tweak compatibility database
- conflict_detector: Automatic tweak conflict detection
- tlsfix_integration: TLSFix integration for sandboxed apps
"""

__version__ = "1.0.0"
__author__ = "ios3ds project"

from .cydia_update_daemon import UpdateDaemon, install_daemon, uninstall_daemon
from .cydia_repo_manager import RepoManager
from .substrate_compat import CompatDatabase, BUILTIN_COMPAT
from .conflict_detector import ConflictDetector, KNOWN_CONFLICTS, CRITICAL_HOOKS
from .tlsfix_integration import TLSFixIntegration, PATCH_SPECS

__all__ = [
    "UpdateDaemon",
    "install_daemon",
    "uninstall_daemon",
    "RepoManager",
    "CompatDatabase",
    "BUILTIN_COMPAT",
    "ConflictDetector",
    "KNOWN_CONFLICTS",
    "CRITICAL_HOOKS",
    "TLSFixIntegration",
    "PATCH_SPECS",
]