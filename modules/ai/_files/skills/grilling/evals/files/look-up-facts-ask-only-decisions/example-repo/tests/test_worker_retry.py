import pytest

from src.queue import worker


def test_retries_until_success(monkeypatch):
    calls = []

    def flaky(payload):
        calls.append(payload)
        if len(calls) < 3:
            raise worker.TransientError("boom")
        return "ok"

    monkeypatch.setitem(worker.HANDLERS, "flaky", flaky)
    monkeypatch.setattr(worker.time, "sleep", lambda s: None)
    assert worker.run_job({"id": 1, "type": "flaky", "payload": {}}) == "ok"
    assert len(calls) == 3


def test_gives_up_after_three_attempts(monkeypatch):
    def always_fails(payload):
        raise worker.TransientError("boom")

    monkeypatch.setitem(worker.HANDLERS, "bad", always_fails)
    monkeypatch.setattr(worker.time, "sleep", lambda s: None)
    with pytest.raises(worker.TransientError):
        worker.run_job({"id": 2, "type": "bad", "payload": {}})
