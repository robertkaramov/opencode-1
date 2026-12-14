"""MetricsService caching, error handling and sampler tests."""

from __future__ import annotations

import time

from conftest import FakeCollector

from app.services.metrics import MetricsService


def test_first_snapshot_is_collected_and_cached():
    collector = FakeCollector()
    service = MetricsService(collector, sampler_enabled=False)

    first = service.get_snapshot()
    second = service.get_snapshot()

    assert first is not None
    assert second is first
    assert collector.calls == 1


def test_force_refresh_collects_again():
    collector = FakeCollector()
    service = MetricsService(collector, sampler_enabled=False)

    service.get_snapshot()
    service.get_snapshot(force_refresh=True)

    assert collector.calls == 2


def test_collection_error_is_exposed_and_does_not_raise():
    collector = FakeCollector(error=RuntimeError("boom"))
    service = MetricsService(collector, sampler_enabled=False)

    assert service.get_snapshot() is None
    assert service.last_error == "boom"


def test_top_process_limit_is_forwarded_to_collector():
    collector = FakeCollector()
    service = MetricsService(collector, top_process_limit=3, sampler_enabled=False)

    snapshot = service.get_snapshot()

    assert snapshot is not None
    assert len(snapshot.processes) == 3


def test_sampler_thread_fills_cache_and_can_be_stopped():
    collector = FakeCollector()
    service = MetricsService(collector, refresh_seconds=1.0, sampler_enabled=True)

    service.ensure_started()
    service.ensure_started()

    deadline = time.monotonic() + 3.0
    while service.peek() is None and time.monotonic() < deadline:
        time.sleep(0.02)

    service.stop()

    assert service.peek() is not None
    assert collector.calls >= 1
