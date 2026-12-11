import pytest

from genai import service


def test_gemini_request_pacing_enforces_minimum_interval(monkeypatch):
    now = [100.0]
    delays = []

    def sleep(delay):
        delays.append(delay)
        now[0] += delay

    monkeypatch.setenv("GEMINI_MIN_REQUEST_INTERVAL_SECONDS", "4.1")
    monkeypatch.setattr(service, "_NEXT_GEMINI_REQUEST_AT", 0.0)
    monkeypatch.setattr(service.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(service.time, "sleep", sleep)

    service._pace_gemini_request()
    now[0] += 1.0
    service._pace_gemini_request()

    assert delays == [pytest.approx(3.1)]


def test_gemini_request_pacing_rejects_negative_interval(monkeypatch):
    monkeypatch.setenv("GEMINI_MIN_REQUEST_INTERVAL_SECONDS", "-1")

    with pytest.raises(ValueError, match="must be non-negative"):
        service._pace_gemini_request()
