"""macOS collector.

macOS exposes several synthetic volumes next to the real ones (for example
``/System/Volumes/Data`` mirrors the APFS container that ``/`` already reports).
They are filtered out here so the dashboard shows physical usage instead of the
same numbers several times.
"""

from __future__ import annotations

from typing import Any

from app.services.system.psutil_collector import PsutilCollector

_EXCLUDED_FILESYSTEMS = {"devfs", "autofs", "tmpfs"}
_EXCLUDED_MOUNT_PREFIXES = ("/System/Volumes/",)


class MacOsCollector(PsutilCollector):
    platform_name = "macos"

    def _is_relevant_partition(self, partition: Any) -> bool:
        if partition.fstype in _EXCLUDED_FILESYSTEMS:
            return False
        if partition.mountpoint.startswith(_EXCLUDED_MOUNT_PREFIXES):
            return False
        return bool(partition.fstype)
