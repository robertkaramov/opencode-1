from __future__ import annotations

import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.services.system.base import (
    CpuMetrics,
    DiskIoMetrics,
    DiskMetrics,
    DiskPartition,
    MemoryMetrics,
    ProcessInfo,
    SystemSnapshot,
)


def build_snapshot(process_count: int = 12) -> SystemSnapshot:
    processes = [
        ProcessInfo(
            pid=1000 + index,
            name=f"process-{index}",
            user="tester",
            cpu_percent=48.0 - index * 3.0,
            memory_percent=max(0.5, 12.0 - index * 0.8),
            rss_bytes=(12 - index) * 1024 * 1024,
        )
        for index in range(process_count)
    ]

    root = DiskPartition(
        device="/dev/disk3s1s1",
        mount_point="/",
        filesystem="apfs",
        total_bytes=500 * 1024**3,
        used_bytes=250 * 1024**3,
        free_bytes=250 * 1024**3,
        percent=50.0,
    )
    return SystemSnapshot(
        platform="macos",
        hostname="test-host",
        collected_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
        cpu=CpuMetrics(
            percent=42.5,
            per_core_percent=[10.0, 75.0],
            physical_cores=2,
            logical_cores=4,
            frequency_mhz=3200.0,
            load_average=(1.25, 1.5, 1.75),
        ),
        memory=MemoryMetrics(
            total_bytes=16 * 1024**3,
            used_bytes=8 * 1024**3,
            available_bytes=8 * 1024**3,
            percent=50.0,
            swap_total_bytes=2 * 1024**3,
            swap_used_bytes=512 * 1024**2,
            swap_percent=25.0,
        ),
        disk=DiskMetrics(
            partitions=[root],
            total_bytes=root.total_bytes,
            used_bytes=root.used_bytes,
            free_bytes=root.free_bytes,
            percent=root.percent,
            io=DiskIoMetrics(read_bytes_per_sec=1024.0, write_bytes_per_sec=2048.0),
        ),
        processes=processes,
    )


class FakeCollector:
    platform_name = "macos"

    def __init__(self, snapshot=None, error=None):
        self.snapshot = snapshot or build_snapshot()
        self.error = error
        self.calls = 0

    def collect(self, process_limit: int = 10) -> SystemSnapshot:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return replace(self.snapshot, processes=self.snapshot.processes[:process_limit])


@pytest.fixture
def fake_collector() -> FakeCollector:
    return FakeCollector()


def login(client, username: str = "admin", password: str = "admin"):
    """Sign the test client in as the bootstrap administrator."""
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


@pytest.fixture
def app(fake_collector):
    return create_app("testing", collector=fake_collector)


@pytest.fixture
def anonymous_client(app):
    return app.test_client()


@pytest.fixture
def client(app):
    test_client = app.test_client()
    assert login(test_client).status_code == 302
    return test_client
