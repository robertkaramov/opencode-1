"""Platform-agnostic contracts and data structures for system metrics.

Every operating system support is implemented as a :class:`SystemCollector`
subclass (see ``macos.py`` for the reference implementation). The rest of the
application only depends on the data classes and the protocol defined here, so
adding Windows or Linux support does not touch routes, services or templates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Protocol, Tuple


class UnsupportedPlatformError(RuntimeError):
    """Raised when no collector is registered for the current platform."""


@dataclass(frozen=True)
class CpuMetrics:
    percent: float
    per_core_percent: List[float]
    physical_cores: int
    logical_cores: int
    frequency_mhz: Optional[float] = None
    load_average: Optional[Tuple[float, float, float]] = None


@dataclass(frozen=True)
class MemoryMetrics:
    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float
    swap_total_bytes: int
    swap_used_bytes: int
    swap_percent: float


@dataclass(frozen=True)
class DiskPartition:
    device: str
    mount_point: str
    filesystem: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


@dataclass(frozen=True)
class DiskIoMetrics:
    read_bytes_per_sec: float
    write_bytes_per_sec: float


@dataclass(frozen=True)
class DiskMetrics:
    """Disk usage.

    ``total_bytes``/``used_bytes``/``free_bytes``/``percent`` describe the
    primary volume (``/`` on macOS). ``partitions`` contains every mount point
    that is meaningful for the platform.
    """

    partitions: List[DiskPartition]
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float
    io: Optional[DiskIoMetrics] = None


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    user: Optional[str]
    cpu_percent: float
    memory_percent: float
    rss_bytes: int


@dataclass(frozen=True)
class SystemSnapshot:
    """Point-in-time view of the machine, ready to be serialized."""

    platform: str
    hostname: str
    collected_at: datetime
    cpu: CpuMetrics
    memory: MemoryMetrics
    disk: DiskMetrics
    processes: List[ProcessInfo] = field(default_factory=list)


class SystemCollector(Protocol):
    """Interface every platform collector must implement."""

    platform_name: str

    def collect(self, process_limit: int = 10) -> SystemSnapshot:
        """Return a fresh snapshot of the system."""
        ...
