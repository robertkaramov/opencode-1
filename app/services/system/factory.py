"""Platform detection and collector instantiation."""

from __future__ import annotations

import platform
from typing import Dict, Optional, Type

from app.services.system.base import SystemCollector, UnsupportedPlatformError
from app.services.system.linux import LinuxCollector
from app.services.system.macos import MacOsCollector
from app.services.system.windows import WindowsCollector

_COLLECTORS: Dict[str, Type[SystemCollector]] = {
    "Darwin": MacOsCollector,
    "Linux": LinuxCollector,
    "Windows": WindowsCollector,
}


def create_collector(system_name: Optional[str] = None) -> SystemCollector:
    """Return the collector matching ``system_name`` (defaults to the host OS)."""
    name = system_name or platform.system()
    collector_class = _COLLECTORS.get(name)
    if collector_class is None:
        supported = ", ".join(sorted(_COLLECTORS))
        raise UnsupportedPlatformError(
            f"No metrics collector registered for platform '{name}'. Supported platforms: {supported}."
        )
    return collector_class()
