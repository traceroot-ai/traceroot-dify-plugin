import pytest

from conftest import FakeResponse
from traceroot_client import TracerootError


def signal(signal_id="sig-a", finding_id="f1"):
    return {
        "signal_id": signal_id,
        "title": "Refund promised without approval",
        "status": "open",
        "hit_count": 4,
        "reopen_count": 0,
        "recent_hits": [{"trace_id": "t1", "trace_start_time": "2026-12-01T00:00:00Z", "finding_id": finding_id}],
    }


def result(signal_id, summary):
    return {"detector_id": "d-" + signal_id, "identified": True, "signal_id": signal_id, "summary": summary}


def test_single_signal_finding_gives_summary_and_root_cause(api, run):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal())
    api.routes["/detectors/findings/f1"] = FakeResponse(
        body={
            "summary": "A summary",
            "results": [result("sig-a", "A summary")],
            "rca": {"status": "done", "result": "A cause"},
        }
    )
    out = run("get_signal", signal_id="sig-a")
    assert out["signal"]["latest_summary"] == "A summary"
    assert out["root_cause"] == "A cause"
    assert out["signal"]["details_note"] is None


def test_shared_finding_does_not_hand_over_another_signals_analysis(api, run):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal())
    api.routes["/detectors/findings/f1"] = FakeResponse(
        body={
            "summary": "A summary. B summary",
            "results": [result("sig-a", "A summary"), result("sig-b", "B summary")],
            "signals": [{"signal_id": "sig-a"}, {"signal_id": "sig-b"}],
            "rca": {"status": "done", "result": "B cause"},
        }
    )
    out = run("get_signal", signal_id="sig-a")
    assert out["signal"]["latest_summary"] == "A summary"
    assert out["root_cause"] == ""
    assert out["signal"]["root_cause"] is None
    assert "more than one signal" in out["signal"]["details_note"]


@pytest.mark.parametrize("status", [404, 503])
def test_signal_is_kept_when_the_details_lookup_fails(api, run, status):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal())
    api.routes["/detectors/findings/f1"] = FakeResponse(status, {"detail": "Unavailable"})
    out = run("get_signal", signal_id="sig-a")
    assert out["status"] == "open"
    assert out["signal"]["recent_traces"] == [{"trace_id": "t1", "trace_start_time": "2026-12-01T00:00:00Z"}]
    assert out["root_cause"] == ""
    assert f"HTTP {status}" in out["signal"]["details_note"]


def test_missing_signal_still_fails(api, run):
    api.routes["/signals/nope"] = FakeResponse(404, {"detail": "Signal not found"})
    with pytest.raises(TracerootError, match="Signal not found"):
        run("get_signal", signal_id="nope")


def test_signal_without_a_detector_result_makes_one_request(api, run):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal(finding_id=None))
    out = run("get_signal", signal_id="sig-a")
    assert out["root_cause"] == ""
    assert len(api.calls) == 1
