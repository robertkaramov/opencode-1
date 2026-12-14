"""Windows collector placeholder.

Same story as the Linux collector: the shared psutil implementation already
covers the basics, while platform specifics (drive letters, ``C:\\`` as the
primary volume, Windows services) will be added in this module later.
"""

from __future__ import annotations

from app.services.system.base import SystemSnapshot, UnsupportedPlatformError
from app.services.system.psutil_collector import PsutilCollector


class WindowsCollector(PsutilCollector):
    platform_name = "windows"

    def collect(self, process_limit: int = 10) -> SystemSnapshot:
        raise UnsupportedPlatformError(
            "Windows collector is not implemented yet. "
            "Remove this override in app/services/system/windows.py to enable it."
        )
