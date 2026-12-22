import pytest

from conftest import FakeResponse
from traceroot_client import TracerootError


def hit(trace_id, finding_id):
    return {"trace_id": trace_id, "trace_start_time": "2026-12-01T00:00:00Z", "finding_id": finding_id}


def signal(signal_id="sig-a", hits=None):
    return {
        "signal_id": signal_id,
        "title": "Refund promised without approval",
        "status": "open",
        "hit_count": 4,
        "reopen_count": 0,
        "rca_state": "done",
        "recent_hits": hits if hits is not None else [hit("t1", "f1")],
    }


def result(signal_id, summary):
    return {"detector_id": "d-" + signal_id, "identified": True, "signal_id": signal_id, "summary": summary}


def finding(results, cause, inherited):
    return FakeResponse(
        body={
            "results": results,
            "signals": [{"signal_id": item["signal_id"]} for item in results],
            "rca": {"status": "done", "result": cause, "inherited": inherited},
        }
    )


def test_the_signals_own_analysis_is_returned(api, run):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal())
    api.routes["/detectors/findings/f1"] = finding([result("sig-a", "A summary")], "A cause", inherited=True)
    out = run("get_signal", signal_id="sig-a")
    assert out["signal"]["latest_summary"] == "A summary"
    assert out["root_cause"] == "A cause"
    assert out["signal"]["details_note"] is None


def test_shared_finding_does_not_hand_over_another_signals_analysis(api, run):
    api.routes["/signals/sig-a"] = FakeResponse(body=signal())
    api.routes["/detectors/findings/f1"] = finding(
        [result("sig-a", "A summary"), result("sig-b", "B summary")], "B cause", inherited=False
    )
    out = run("get_signal", signal_id="sig-a")
    assert out["signal"]["latest_summary"] == "A summary"
    assert out["root_cause"] == ""
    assert out["signal"]["root_cause"] is None
    assert "does not confirm" in out["signal"]["details_note"]


def test_hit_moved_from_another_signal_does_not_bring_that_signals_analysis(api, run):
    # The hit opened signal A and its trace was analysed for A. It was then moved to B: the detector
    # result now lists only B, while the analysis recorded on it is still the one written for A.
    api.routes["/signals/sig-b"] = FakeResponse(body=signal("sig-b", [hit("t-new", "f-moved"), hit("t-old", "f-b")]))
    api.routes["/detectors/findings/f-moved"] = finding([result("sig-b", "B summary")], "A cause", inherited=False)
    api.routes["/detectors/findings/f-b"] = finding([result("sig-b", "B summary")], "B cause", inherited=False)
    out = run("get_signal", signal_id="sig-b")
    assert out["root_cause"] == ""
    assert "A cause" not in str(out["signal"])
    assert "does not confirm" in out["signal"]["details_note"]


def test_an_older_hit_can_supply_the_signals_own_analysis(api, run):
    api.routes["/signals/sig-b"] = FakeResponse(body=signal("sig-b", [hit("t-new", "f-moved"), hit("t-old", "f-b")]))
    api.routes["/detectors/findings/f-moved"] = finding([result("sig-b", "B summary")], "A cause", inherited=False)
    api.routes["/detectors/findings/f-b"] = finding([result("sig-b", "B summary")], "B cause", inherited=True)
    out = run("get_signal", signal_id="sig-b")
    assert out["root_cause"] == "B cause"
    assert out["signal"]["details_note"] is None


def test_lookups_are_capped(api, run):
    hits = [hit(f"t{n}", f"f{n}") for n in range(8)]
    api.routes["/signals/sig-a"] = FakeResponse(body=signal(hits=hits))
    for n in range(8):
        api.routes[f"/detectors/findings/f{n}"] = finding([result("sig-a", "A summary")], "A cause", inherited=False)
    run("get_signal", signal_id="sig-a")
    assert len(api.calls) == 4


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
    api.routes["/signals/sig-a"] = FakeResponse(body=signal(hits=[hit("t1", None)]))
    out = run("get_signal", signal_id="sig-a")
    assert out["root_cause"] == ""
    assert len(api.calls) == 1
