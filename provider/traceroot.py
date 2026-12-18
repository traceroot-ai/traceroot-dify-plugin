from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from traceroot_client import TracerootClient, TracerootError


class TracerootProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        try:
            identity = TracerootClient(credentials).get("whoami")
        except TracerootError as error:
            raise ToolProviderCredentialValidationError(str(error)) from None
        if not identity.get("project_id"):
            raise ToolProviderCredentialValidationError("This address did not answer like a traceroot API.")
