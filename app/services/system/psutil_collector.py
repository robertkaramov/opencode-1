"""Shared collector implementation built on top of :mod:`psutil`.

The class is intentionally platform-neutral: macOS support inherits from it as
is, while future Linux/Windows collectors can either reuse it directly or
override only the platform-specific pieces (disk filtering, extra sensors,
etc.). CPU percentages for processes are derived from ``cpu_times`` deltas, so
collecting a snapshot never blocks for a sampling interval.
"""

from __future__ import annotations

import logging
import platform
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import psutil

from app.services.system.base import (
    CpuMetrics,
    DiskIoMetrics,
    DiskMetrics,
    DiskPartition,
    MemoryMetrics,
    ProcessInfo,
    SystemSnapshot,
)

logger = logging.getLogger(__name__)


class PsutilCollector:
    """Cross-platform CPU/RAM/disk/process collector."""

    platform_name = "generic"

    def __init__(self) -> None:
        # cpu_percent(interval=None) reports usage since the previous call, so
        # the first call has to be a priming one.
        psutil.cpu_percent(interval=None, percpu=True)
        self._process_cpu_times: Dict[int, float] = {}
        self._last_process_sample_at: Optional[float] = None
        self._last_disk_io: Optional[Tuple[float, float, float]] = None

    def collect(self, process_limit: int = 10) -> SystemSnapshot:
        sampled_at = time.monotonic()
        return SystemSnapshot(
            platform=self.platform_name,
            hostname=platform.node() or "unknown",
            collected_at=datetime.now(timezone.utc),
            cpu=self._collect_cpu(),
            memory=self._collect_memory(),
            disk=self._collect_disk(sampled_at),
            processes=self._collect_processes(process_limit, sampled_at),
        )

    # -- CPU ---------------------------------------------------------------
    def _collect_cpu(self) -> CpuMetrics:
        per_core = [round(value, 1) for value in psutil.cpu_percent(interval=None, percpu=True)]
        overall = round(sum(per_core) / len(per_core), 1) if per_core else 0.0

        frequency = self._collect_frequency()
        return CpuMetrics(
            percent=overall,
            per_core_percent=per_core,
            physical_cores=psutil.cpu_count(logical=False) or 0,
            logical_cores=psutil.cpu_count(logical=True) or len(per_core),
            frequency_mhz=frequency,
            load_average=self._collect_load_average(),
        )

    @staticmethod
    def _collect_frequency() -> Optional[float]:
        try:
            frequency = psutil.cpu_freq()
        except (NotImplementedError, OSError):
            return None
        if frequency is None or frequency.current <= 0:
            return None
        return round(frequency.current, 0)

    @staticmethod
    def _collect_load_average() -> Optional[Tuple[float, float, float]]:
        try:
            one, five, fifteen = psutil.getloadavg()
        except (AttributeError, OSError):
            return None
        return (round(one, 2), round(five, 2), round(fifteen, 2))

    # -- Memory ------------------------------------------------------------
    def _collect_memory(self) -> MemoryMetrics:
        virtual = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return MemoryMetrics(
            total_bytes=virtual.total,
            used_bytes=virtual.used,
            available_bytes=virtual.available,
            percent=round(virtual.percent, 1),
            swap_total_bytes=swap.total,
            swap_used_bytes=swap.used,
            swap_percent=round(swap.percent, 1),
        )

    # -- Disk --------------------------------------------------------------
    def _collect_disk(self, sampled_at: float) -> DiskMetrics:
        partitions: List[DiskPartition] = []
        for partition in psutil.disk_partitions(all=False):
            if not self._is_relevant_partition(partition):
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except OSError:
                continue
            if usage.total <= 0:
                continue
            partitions.append(
                DiskPartition(
                    device=partition.device,
                    mount_point=partition.mountpoint,
                    filesystem=partition.fstype,
                    total_bytes=usage.total,
                    used_bytes=usage.used,
                    free_bytes=usage.free,
                    percent=round(usage.percent, 1),
                )
            )

        partitions.sort(key=lambda item: (item.mount_point != "/", item.mount_point))
        primary = next((item for item in partitions if item.mount_point == "/"), None)
        if primary is None and partitions:
            primary = partitions[0]

        return DiskMetrics(
            partitions=partitions,
            total_bytes=primary.total_bytes if primary else 0,
            used_bytes=primary.used_bytes if primary else 0,
            free_bytes=primary.free_bytes if primary else 0,
            percent=primary.percent if primary else 0.0,
            io=self._collect_disk_io(sampled_at),
        )

    def _is_relevant_partition(self, partition: Any) -> bool:
        return bool(partition.fstype)

    def _collect_disk_io(self, sampled_at: float) -> Optional[DiskIoMetrics]:
        try:
            counters = psutil.disk_io_counters()
        except (OSError, RuntimeError):
            return None
        if counters is None:
            return None

        previous = self._last_disk_io
        self._last_disk_io = (counters.read_bytes, counters.write_bytes, sampled_at)
        if previous is None:
            return DiskIoMetrics(read_bytes_per_sec=0.0, write_bytes_per_sec=0.0)

        elapsed = sampled_at - previous[2]
        if elapsed <= 0:
            return DiskIoMetrics(read_bytes_per_sec=0.0, write_bytes_per_sec=0.0)

        return DiskIoMetrics(
            read_bytes_per_sec=round(max(0.0, counters.read_bytes - previous[0]) / elapsed),
            write_bytes_per_sec=round(max(0.0, counters.write_bytes - previous[1]) / elapsed),
        )

    # -- Processes ---------------------------------------------------------
    def _collect_processes(self, process_limit: int, sampled_at: float) -> List[ProcessInfo]:
        previous_times = self._process_cpu_times
        elapsed = (
            sampled_at - self._last_process_sample_at
            if self._last_process_sample_at is not None
            else 0.0
        )
        current_times: Dict[int, float] = {}
        processes: List[ProcessInfo] = []

        for proc in psutil.process_iter():
            try:
                with proc.oneshot():
                    pid = proc.pid
                    cpu_times = proc.cpu_times()
                    cpu_total = cpu_times.user + cpu_times.system
                    rss_bytes = proc.memory_info().rss
                    name = proc.name()
                    user = proc.username()
                    memory_percent = proc.memory_percent()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

            current_times[pid] = cpu_total
            cpu_percent = 0.0
            if elapsed > 0 and pid in previous_times:
                cpu_percent = max(0.0, (cpu_total - previous_times[pid]) / elapsed * 100.0)

            processes.append(
                ProcessInfo(
                    pid=pid,
                    name=name or "unknown",
                    user=user,
                    cpu_percent=round(cpu_percent, 1),
                    memory_percent=round(memory_percent, 1),
                    rss_bytes=rss_bytes,
                )
            )

        self._process_cpu_times = current_times
        self._last_process_sample_at = sampled_at

        processes.sort(key=lambda item: (item.cpu_percent, item.rss_bytes), reverse=True)
        return processes[: max(0, process_limit)]
