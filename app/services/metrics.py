"""System metrics collection and caching."""

from __future__ import annotations

import atexit
import logging
import threading
from typing import Optional

from app.services.system.base import SystemCollector, SystemSnapshot

logger = logging.getLogger(__name__)


class MetricsService:
    """Keeps the latest snapshot warm in a background sampler thread.

    Dashboards request snapshots much more often than they need fresh system
    calls, and process CPU usage requires two samples separated in time. A
    single sampler thread solves both issues: HTTP handlers only read the cached
    snapshot and never block on ``psutil``.
    """

    def __init__(
        self,
        collector: SystemCollector,
        refresh_seconds: float = 2.0,
        top_process_limit: int = 10,
        sampler_enabled: bool = True,
    ) -> None:
        self._collector = collector
        self._refresh_seconds = max(1.0, float(refresh_seconds))
        self._top_process_limit = max(1, int(top_process_limit))
        self._sampler_enabled = sampler_enabled

        self._state_lock = threading.Lock()
        self._collect_lock = threading.Lock()
        self._snapshot: Optional[SystemSnapshot] = None
        self._last_error: Optional[str] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    @property
    def platform_name(self) -> str:
        return self._collector.platform_name

    @property
    def last_error(self) -> Optional[str]:
        with self._state_lock:
            return self._last_error

    def peek(self) -> Optional[SystemSnapshot]:
        """Return the cached snapshot without triggering a collection."""
        with self._state_lock:
            return self._snapshot

    def ensure_started(self) -> None:
        """Start the sampler thread once; safe to call on every request."""
        if not self._sampler_enabled:
            return
        with self._state_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run, name="metrics-sampler", daemon=True
            )
            self._thread.start()
        atexit.register(self.stop)

    def get_snapshot(self, force_refresh: bool = False) -> Optional[SystemSnapshot]:
        snapshot = self.peek()
        if snapshot is not None and not force_refresh:
            return snapshot
        self.refresh()
        return self.peek()

    def refresh(self) -> None:
        """Collect a fresh snapshot; failures are logged and exposed via ``last_error``."""
        with self._collect_lock:
            try:
                snapshot = self._collector.collect(process_limit=self._top_process_limit)
            except Exception as error:  # a bad collector must not kill the sampler
                logger.exception("System metrics collection failed")
                with self._state_lock:
                    self._last_error = str(error)
                return
            with self._state_lock:
                self._snapshot = snapshot
                self._last_error = None

    def stop(self) -> None:
        with self._state_lock:
            thread = self._thread
            self._thread = None
        if thread is None:
            return
        self._stop_event.set()
        thread.join(timeout=self._refresh_seconds + 1.0)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            self.refresh()
            self._stop_event.wait(self._refresh_seconds)
