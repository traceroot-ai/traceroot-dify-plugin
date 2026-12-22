from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, TracerootError, clip, pick, required_id, to_text

MAX_LOOKUPS = 3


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
        # The explanation lives on the detector results behind the hits. Loop signals have none.
        finding_ids = list(dict.fromkeys(hit["finding_id"] for hit in hits if hit.get("finding_id")))
        unconfirmed = False
        for position, finding_id in enumerate(finding_ids[:MAX_LOOKUPS]):
            try:
                detail = client.get("detectors", "findings", finding_id)
            except TracerootError as error:
                if position == 0:
                    # The signal itself was read, so keep it and say what is missing.
                    result["details_note"] = f"The summary and root cause could not be read: {error}"
                break
            if position == 0:
                result["latest_summary"] = clip(_own_summary(detail, signal_id), 2000)
            analysis, confirmed = _analysis(detail, signal_id)
            if analysis and confirmed:
                result["root_cause"] = clip(analysis, 8000)
                break
            unconfirmed = unconfirmed or bool(analysis)
        if unconfirmed and not result["root_cause"]:
            result["details_note"] = (
                "A root cause analysis exists for a recent trace, but traceroot's API does not confirm that it "
                "was written for this signal, so it is left out here. Open the signal in traceroot to read it."
            )
        yield self.create_variable_message("signal", result)
        yield self.create_variable_message("status", result["status"] or "")
        yield self.create_variable_message("root_cause", result["root_cause"] or "")
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))


def _own_summary(detail: dict[str, Any], signal_id: str) -> Any:
    """The summary of the detector result that raised this signal, and nothing from its neighbours."""
    for item in detail.get("results") or []:
        if isinstance(item, dict) and item.get("signal_id") == signal_id:
            return item.get("summary")
    return None


def _analysis(detail: dict[str, Any], signal_id: str) -> tuple[Any, bool]:
    """Return the analysis on a detector result, and whether it is known to belong to this signal.

    traceroot marks an analysis as inherited when it is the signal's own, kept on the signal and shown on
    the hits that joined it later. An analysis that ran on the trace itself carries no signal: the hit may
    have been moved from another signal since. So only an inherited analysis on a result that lists this
    signal alone is confirmed.
    """
    rca = detail.get("rca") or {}
    analysis = rca.get("result")
    signal_ids = {item["signal_id"] for item in detail.get("results") or [] if item.get("signal_id")}
    signal_ids.update(item["signal_id"] for item in detail.get("signals") or [] if item.get("signal_id"))
    return analysis, bool(analysis) and rca.get("inherited") is True and signal_ids == {signal_id}
