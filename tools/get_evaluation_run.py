from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from traceroot_client import TracerootClient, pick, required_id, to_text


class GetEvaluationRunTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        body = TracerootClient(self.runtime.credentials).get(
            "evaluation-runs", required_id(tool_parameters, "run_id")
        )
        result = pick(
            body, "evaluation_run_id", "evaluation_id", "evaluation_name", "run_number", "candidate_version",
            "status", "started_at", "completed_at", "dataset_version_id", "result_count", "errored_count",
            "task_error_count", "scorer_error_count", "scores", "metrics", "run_url",
        )
        yield self.create_variable_message("run", result)
        yield self.create_variable_message("status", result["status"] or "")
        yield self.create_variable_message("scores", result["scores"] or [])
        yield self.create_json_message(result)
        yield self.create_text_message(to_text(result))
