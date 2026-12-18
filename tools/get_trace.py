from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, as_bool, clip, pick, required_id, to_text

MAX_SPANS = 200


class GetTraceTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        include_io = as_bool(tool_parameters.get("include_io"))
        body = TracerootClient(self.runtime.credentials).get(
            "traces",
            required_id(tool_parameters, "trace_id"),
            params={"fields": "core,usage,io" if include_io else "skeleton"},
        )
        all_spans = body.get("spans") or []
        spans = []
        for item in all_spans[:MAX_SPANS]:
            span = pick(
                item, "span_id", "parent_span_id", "name", "span_kind", "span_start_time", "span_end_time", "status",
                "model_name", "input_tokens", "output_tokens", "cost",
            )
            span["status_message"] = clip(item.get("status_message"), 1000)
            if include_io:
                span["input"] = clip(item.get("input"), 2000)
                span["output"] = clip(item.get("output"), 2000)
            spans.append(span)
        result = pick(body, "trace_id", "name", "trace_start_time", "session_id", "user_id", "trace_url")
        if include_io:
            result["input"] = clip(body.get("input"), 4000)
            result["output"] = clip(body.get("output"), 4000)
        result["span_count"] = len(all_spans)
        result["spans_left_out"] = len(all_spans) - len(spans)
        result["spans"] = spans
        yield self.create_variable_message("trace", result)
        yield self.create_variable_message("trace_url", result["trace_url"] or "")
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
