import pytest

from conftest import FakeResponse
from traceroot_client import TracerootError


@pytest.mark.parametrize("parameters", [{"last_hours": 1.5}, {"limit": 3.5}])
def test_list_traces_refuses_fractions(api, run, parameters):
    with pytest.raises(TracerootError, match="whole number"):
        run("list_traces", **parameters)
    assert api.calls == []


def test_get_trace_trims_steps_and_long_text(api, run):
    spans = [{"span_id": str(n), "name": "step", "input": "x" * 5000} for n in range(250)]
    api.routes["/traces/t1"] = FakeResponse(body={"trace_id": "t1", "trace_url": "https://app/t1", "spans": spans})
    out = run("get_trace", trace_id="t1", include_io=True)
    assert out["trace"]["span_count"] == 250
    assert out["trace"]["spans_left_out"] == 50
    assert len(out["trace"]["spans"][0]["input"]) < 2100
    assert out["trace_url"] == "https://app/t1"
