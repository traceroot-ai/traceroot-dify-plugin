from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, TracerootError, bounded_int, pick, to_text

STATUSES = ("open", "resolved", "dismissed")


class ListSignalsTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        status = str(tool_parameters.get("status") or "open").strip().lower()
        if status not in (*STATUSES, "all"):
            raise TracerootError("status must be open, resolved, dismissed or all.")
        body = TracerootClient(self.runtime.credentials).get(
            "signals",
            params={
                "limit": bounded_int(tool_parameters, "limit", 20, 1, 100),
                "status": None if status == "all" else status,
            },
        )
        signals = [
            pick(
                item, "signal_id", "title", "status", "hit_count", "reopen_count", "detector_name",
                "first_seen_at", "last_seen_at",
            )
            for item in body.get("data") or []
        ]
        result = {"signals": signals, "total": (body.get("meta") or {}).get("total", len(signals))}
        yield self.create_variable_message("signals", result["signals"])
        yield self.create_variable_message("total", result["total"])
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
