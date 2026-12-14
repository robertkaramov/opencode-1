"""Collector factory and platform placeholder tests."""

from __future__ import annotations

import pytest

from app.services.system.base import UnsupportedPlatformError
from app.services.system.factory import create_collector
from app.services.system.linux import LinuxCollector
from app.services.system.macos import MacOsCollector
from app.services.system.windows import WindowsCollector


def test_macos_collector_is_selected_for_darwin():
    assert isinstance(create_collector("Darwin"), MacOsCollector)


def test_factory_defaults_to_current_platform(monkeypatch):
    monkeypatch.setattr("app.services.system.factory.platform.system", lambda: "Darwin")

    assert isinstance(create_collector(), MacOsCollector)


def test_linux_placeholder_raises_unsupported_error():
    collector = create_collector("Linux")

    assert isinstance(collector, LinuxCollector)
    with pytest.raises(UnsupportedPlatformError):
        collector.collect()


def test_windows_placeholder_raises_unsupported_error():
    collector = create_collector("Windows")

    assert isinstance(collector, WindowsCollector)
    with pytest.raises(UnsupportedPlatformError):
        collector.collect()


def test_unknown_platform_raises_unsupported_error():
    with pytest.raises(UnsupportedPlatformError, match="Plan9"):
        create_collector("Plan9")
