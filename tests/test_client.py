import pytest

import traceroot_client
from conftest import FakeResponse
from traceroot_client import TracerootClient, TracerootError, bounded_int


@pytest.mark.parametrize(
    "url",
    [
        "https://traceroot.example.com",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://[::1]:8000",
        "http://10.0.0.5",
        "http://192.168.1.20:8000",
        "http://traceroot-api:8000",
        "http://host.docker.internal:8000",
    ],
)
def test_base_url_accepted(url):
    TracerootClient({"api_key": "k", "base_url": url})


@pytest.mark.parametrize("url", ["http://traceroot.example.com", "http://8.8.8.8", "ftp://traceroot.example.com"])
def test_plain_http_to_a_remote_host_is_refused_before_any_request(api, url):
    with pytest.raises(TracerootError, match="https://"):
        TracerootClient({"api_key": "k", "base_url": url}).get("whoami")
    assert api.calls == []


@pytest.mark.parametrize("url", ["http://[::1", "http://::1]:8000", "https://[traceroot.example.com]"])
def test_a_malformed_base_url_is_refused_with_a_clear_message(url):
    with pytest.raises(TracerootError, match="not a valid address"):
        TracerootClient({"api_key": "k", "base_url": url})


def test_request_is_a_get_with_the_key_and_no_redirects(api):
    api.routes["/api/v1/public/whoami"] = FakeResponse(body={"project_id": "p"})
    assert TracerootClient({"api_key": "k"}).get("whoami") == {"project_id": "p"}
    url, kwargs = api.calls[0]
    assert url == "https://app.traceroot.ai/api/v1/public/whoami"
    assert kwargs["headers"]["Authorization"] == "Bearer k"
    assert kwargs["allow_redirects"] is False
    assert kwargs["stream"] is True


def test_redirect_is_reported_and_not_followed(api):
    api.routes["/whoami"] = FakeResponse(302, headers={"Location": "https://elsewhere.example.com"})
    with pytest.raises(TracerootError, match="redirects"):
        TracerootClient({"api_key": "k"}).get("whoami")
    assert len(api.calls) == 1


def test_answer_over_the_size_limit_is_refused(api, monkeypatch):
    monkeypatch.setattr(traceroot_client, "MAX_RESPONSE_BYTES", 1024 * 1024)
    api.routes["/traces/t1"] = FakeResponse(raw=b'{"spans": "' + b"x" * (2 * 1024 * 1024) + b'"}')
    with pytest.raises(TracerootError, match="larger than 1 MB.*without inputs and outputs"):
        TracerootClient({"api_key": "k"}).get("traces", "t1")


def test_reading_stops_once_the_limit_is_passed(monkeypatch):
    served = []

    class Endless(FakeResponse):
        def iter_content(self, chunk_size=65536):
            while True:
                served.append(chunk_size)
                yield b"x" * chunk_size

    assert traceroot_client._read(Endless(), 200000) is None
    assert len(served) == 4


def test_error_detail_is_passed_on(api):
    api.routes["/traces/nope"] = FakeResponse(404, {"detail": "Trace not found"})
    with pytest.raises(TracerootError, match=r"HTTP 404\): Trace not found"):
        TracerootClient({"api_key": "k"}).get("traces", "nope")


@pytest.mark.parametrize("value,expected", [(5, 5), ("5", 5), (5.0, 5), (None, 20), ("", 20)])
def test_whole_numbers_are_accepted(value, expected):
    assert bounded_int({"limit": value}, "limit", 20, 1, 100) == expected


@pytest.mark.parametrize("value", [3.5, "3.5", 1.5, "abc", 0, 101, True])
def test_fractions_and_out_of_range_numbers_are_refused(value):
    with pytest.raises(TracerootError, match="whole number from 1 to 100"):
        bounded_int({"limit": value}, "limit", 20, 1, 100)
