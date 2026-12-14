"""Linux collector placeholder.

The polling logic in :class:`PsutilCollector` is already cross-platform, so
supporting Linux mostly means deleting the ``collect`` override below after
verifying the disk filters (``/proc``, ``/sys`` and container mounts should be
ignored). Keeping the placeholder makes the intended extension point explicit:
the factory, service, API and UI do not need any changes.
"""

from __future__ import annotations

from app.services.system.base import SystemSnapshot, UnsupportedPlatformError
from app.services.system.psutil_collector import PsutilCollector


class LinuxCollector(PsutilCollector):
    platform_name = "linux"

    def collect(self, process_limit: int = 10) -> SystemSnapshot:
        raise UnsupportedPlatformError(
            "Linux collector is not implemented yet. "
            "Remove this override in app/services/system/linux.py to enable it."
        )
