"""Serialization helper tests."""

from __future__ import annotations

from conftest import build_snapshot

from app.services.serialization import to_jsonable


def test_snapshot_is_converted_to_plain_dicts_and_lists():
    payload = to_jsonable(build_snapshot())

    assert isinstance(payload, dict)
    assert payload["collected_at"] == "2026-01-01T12:00:00+00:00"
    assert payload["cpu"]["load_average"] == [1.25, 1.5, 1.75]
    assert payload["disk"]["partitions"][0]["device"] == "/dev/disk3s1s1"
    assert "collected_at" not in payload["cpu"]


def test_plain_values_pass_through():
    assert to_jsonable(5) == 5
    assert to_jsonable("text") == "text"
    assert to_jsonable(None) is None
