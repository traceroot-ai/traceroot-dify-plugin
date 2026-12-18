import dify_plugin  # noqa: F401  Loads first, as main.py does, so its network patches are in place.

import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dify_plugin.entities.tool import ToolInvokeMessage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import traceroot_client  # noqa: E402


class FakeResponse:
    def __init__(self, status=200, body=None, headers=None, raw=None):
        self.status_code = status
        self.headers = headers or {}
        self._raw = raw if raw is not None else json.dumps(body if body is not None else {}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def iter_content(self, chunk_size=65536):
        for start in range(0, len(self._raw), chunk_size):
            yield self._raw[start : start + chunk_size]


class FakeApi:
    """Stands in for the traceroot API. Routes map a path ending to a FakeResponse."""

    def __init__(self):
        self.routes = {}
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        for ending, response in self.routes.items():
            if url.endswith(ending):
                return response
        return FakeResponse(404, {"detail": "Not found"})


@pytest.fixture
def api(monkeypatch):
    fake = FakeApi()
    monkeypatch.setattr(traceroot_client.requests, "get", fake.get)
    return fake


@pytest.fixture
def run():
    def _run(module, credentials=None, **parameters):
        tool_class = next(
            value
            for name, value in vars(importlib.import_module(f"tools.{module}")).items()
            if name.endswith("Tool") and name != "Tool"
        )
        tool = tool_class.__new__(tool_class)
        tool.runtime = SimpleNamespace(credentials=credentials or {"api_key": "test-key"})
        tool.response_type = ToolInvokeMessage
        variables = {}
        for message in tool._invoke(parameters):
            if message.type.value == "variable":
                variables[message.message.variable_name] = message.message.variable_value
        return variables

    return _run
