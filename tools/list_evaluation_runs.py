from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, bounded_int, pick, to_text


class ListEvaluationRunsTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        body = TracerootClient(self.runtime.credentials).get(
            "evaluation-runs",
            params={
                "limit": bounded_int(tool_parameters, "limit", 20, 1, 100),
                "evaluation_id": tool_parameters.get("evaluation_id"),
            },
        )
        runs = [
            pick(
                item, "evaluation_run_id", "evaluation_id", "evaluation_name", "run_number", "candidate_version",
                "status", "started_at", "completed_at", "dataset_version_id",
            )
            for item in body.get("runs") or []
        ]
        result = {"runs": runs, "has_more": bool(body.get("next_cursor"))}
        yield self.create_variable_message("runs", runs)
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
