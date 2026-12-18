from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

import json
from datetime import UTC, datetime, timedelta

from traceroot_client import TracerootClient, as_bool, bounded_int, clip, pick, to_text


class ListTracesTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        hours = bounded_int(tool_parameters, "last_hours", 24, 1, 8760)
        filters = []
        if as_bool(tool_parameters.get("only_errors")):
            filters.append({"field": "errors", "op": "gt", "value": 0})
        signal_id = str(tool_parameters.get("signal_id") or "").strip()
        if signal_id:
            filters.append({"field": "signal_id", "op": "eq", "value": signal_id})
        body = TracerootClient(self.runtime.credentials).get(
            "traces",
            params={
                "limit": bounded_int(tool_parameters, "limit", 20, 1, 100),
                "start_after": (datetime.now(UTC) - timedelta(hours=hours)).isoformat(),
                "name": tool_parameters.get("name"),
                "user_id": tool_parameters.get("user_id"),
                "filters": json.dumps(filters) if filters else None,
            },
        )
        traces = []
        for item in body.get("data") or []:
            trace = pick(
                item, "trace_id", "name", "trace_start_time", "duration_ms", "error_count", "span_count",
                "total_input_tokens", "total_output_tokens", "total_cost", "session_id", "user_id", "trace_url",
            )
            trace["input"] = clip(item.get("input"), 500)
            trace["output"] = clip(item.get("output"), 500)
            traces.append(trace)
        result = {"traces": traces, "total": (body.get("meta") or {}).get("total", len(traces))}
        yield self.create_variable_message("traces", result["traces"])
        yield self.create_variable_message("total", result["total"])
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
