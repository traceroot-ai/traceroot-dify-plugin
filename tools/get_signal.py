from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, TracerootError, clip, pick, required_id, to_text


class GetSignalTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        client = TracerootClient(self.runtime.credentials)
        signal_id = required_id(tool_parameters, "signal_id")
        body = client.get("signals", signal_id)
        hits = body.get("recent_hits") or []
        result = pick(
            body, "signal_id", "title", "status", "hit_count", "reopen_count", "detector_name",
            "first_seen_at", "last_seen_at", "resolved_at", "merged_into_id", "rca_state",
        )
        result["recent_traces"] = [pick(hit, "trace_id", "trace_start_time") for hit in hits]
        result["latest_summary"] = None
        result["root_cause"] = None
        result["details_note"] = None
        # The explanation lives on the detector result behind a hit. Loop signals have none.
        detector_hit = next((hit["finding_id"] for hit in hits if hit.get("finding_id")), None)
        if detector_hit:
            try:
                detail = client.get("detectors", "findings", detector_hit)
            except TracerootError as error:
                # The signal itself was read, so keep it and say what is missing.
                result["details_note"] = f"The summary and root cause could not be read: {error}"
            else:
                _add_details(result, detail, signal_id)
        yield self.create_variable_message("signal", result)
        yield self.create_variable_message("status", result["status"] or "")
        yield self.create_variable_message("root_cause", result["root_cause"] or "")
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))


def _add_details(result: dict[str, Any], detail: dict[str, Any], signal_id: str) -> None:
    """Copy the summary and root cause that belong to this signal, and nothing from its neighbours."""
    results = [item for item in detail.get("results") or [] if isinstance(item, dict)]
    own = next((item for item in results if item.get("signal_id") == signal_id), None)
    if own:
        result["latest_summary"] = clip(own.get("summary"), 2000)
    # One trace can raise several signals, and the analysis is written once for all of them.
    signal_ids = {item["signal_id"] for item in results if item.get("signal_id")}
    signal_ids.update(item["signal_id"] for item in detail.get("signals") or [] if item.get("signal_id"))
    analysis = (detail.get("rca") or {}).get("result")
    if signal_ids == {signal_id}:
        result["root_cause"] = clip(analysis, 8000)
    elif analysis:
        result["details_note"] = (
            "The latest trace raised more than one signal and its root cause analysis covers all of them, "
            "so it is left out here. Open the trace in traceroot to read it."
        )
