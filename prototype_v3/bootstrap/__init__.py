"""bootstrap — DI container and settings (PR-21).

Per ARCHITECTURE.md §RQ-8.
"""

from prototype_v3.bootstrap.container import Container, build_container
from prototype_v3.bootstrap.settings import BootstrapSettings

__all__ = ["BootstrapSettings", "Container", "build_container"]
