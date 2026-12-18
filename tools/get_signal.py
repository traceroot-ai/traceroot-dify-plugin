from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, clip, pick, required_id, to_text


class GetSignalTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        client = TracerootClient(self.runtime.credentials)
        body = client.get("signals", required_id(tool_parameters, "signal_id"))
        hits = body.get("recent_hits") or []
        result = pick(
            body, "signal_id", "title", "status", "hit_count", "reopen_count", "detector_name",
            "first_seen_at", "last_seen_at", "resolved_at", "merged_into_id", "rca_state",
        )
        result["recent_traces"] = [pick(hit, "trace_id", "trace_start_time") for hit in hits]
        result["latest_summary"] = None
        result["root_cause"] = None
        # The explanation lives on the detector result behind a hit. Loop signals have none.
        detector_hit = next((hit["finding_id"] for hit in hits if hit.get("finding_id")), None)
        if detector_hit:
            detail = client.get("detectors", "findings", detector_hit)
            result["latest_summary"] = clip(detail.get("summary"), 2000)
            result["root_cause"] = clip((detail.get("rca") or {}).get("result"), 8000)
        yield self.create_variable_message("signal", result)
        yield self.create_variable_message("status", result["status"] or "")
        yield self.create_variable_message("root_cause", result["root_cause"] or "")
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
