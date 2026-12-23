import pytest

from conftest import FakeResponse
from tools.get_trace import MAX_SPANS


def span(number, status="OK"):
    message = "Tool timed out" if status == "ERROR" else None
    return {"span_id": f"s{number}", "name": f"step {number}", "status": status, "status_message": message}


@pytest.fixture
def get_trace(api, run):
    def _get_trace(spans):
        api.routes["/traces/t1"] = FakeResponse(body={"trace_id": "t1", "spans": spans})
        return run("get_trace", trace_id="t1")["trace"]

    return _get_trace


def ids(trace):
    return [item["span_id"] for item in trace["spans"]]


def test_failed_steps_past_the_limit_are_kept_in_order(get_trace):
    failed = {5, MAX_SPANS + 10, MAX_SPANS + 49}
    total = MAX_SPANS + 50
    trace = get_trace([span(n, "ERROR" if n in failed else "OK") for n in range(total)])
    # The two late failures take the places of the last two steps that would have fit.
    kept = [*range(MAX_SPANS - 2), MAX_SPANS + 10, MAX_SPANS + 49]
    assert ids(trace) == [f"s{n}" for n in kept]
    assert trace["spans"][-1]["status_message"] == "Tool timed out"
    assert (trace["span_count"], trace["error_count"], trace["spans_left_out"]) == (total, 3, 50)


def test_error_count_covers_failed_steps_that_do_not_fit(get_trace):
    trace = get_trace([span(n, "ERROR") for n in range(MAX_SPANS + 30)])
    assert ids(trace) == [f"s{n}" for n in range(MAX_SPANS)]
    assert (trace["error_count"], trace["spans_left_out"]) == (MAX_SPANS + 30, 30)


@pytest.mark.parametrize("total", [0, 3, MAX_SPANS])
def test_a_trace_within_the_limit_is_returned_whole(get_trace, total):
    trace = get_trace([span(n, "ERROR" if n == 1 else "OK") for n in range(total)])
    assert ids(trace) == [f"s{n}" for n in range(total)]
    assert trace["spans_left_out"] == 0
