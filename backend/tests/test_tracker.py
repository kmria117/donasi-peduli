import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_log.tracker import LogEntry, MemoryLogTracker

def test_log_entry_is_immutable():
    entry = LogEntry("127.0.0.1", "/api/programs", 200)

    with pytest.raises(AttributeError):
        entry.status_code = 404

def test_record_log_increases_total():
    tracker = MemoryLogTracker()

    tracker.record_log(LogEntry("127.0.0.1", "/api/programs", 200))
    tracker.record_log(LogEntry("127.0.0.2", "/api/donations", 404))

    assert tracker.total == 2

def test_frequency_by_status():
    tracker = MemoryLogTracker()

    tracker.record_log(LogEntry("127.0.0.1", "/api/programs", 200))
    tracker.record_log(LogEntry("127.0.0.2", "/api/donations", 404))
    tracker.record_log(LogEntry("127.0.0.3", "/api/programs", 200))

    frequency = tracker.get_frequency_by_status()

    assert frequency[200] == 2
    assert frequency[404] == 1

def test_summary_contains_endpoint_and_unique_ips():
    tracker = MemoryLogTracker()

    tracker.record_log(LogEntry("127.0.0.1", "/api/programs", 200))
    tracker.record_log(LogEntry("127.0.0.1", "/api/donations", 404))
    tracker.record_log(LogEntry("127.0.0.2", "/api/recipients", 500))

    result = tracker.summary()

    assert result["total"] == 3
    assert result["unique_ips"] == 2
    assert "/api/programs" in result["endpoints"][200]
    assert "/api/donations" in result["endpoints"][404]
    assert "/api/recipients" in result["endpoints"][500]