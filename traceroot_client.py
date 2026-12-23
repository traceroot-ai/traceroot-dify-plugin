"""Read-only client for the traceroot public API."""

import ipaddress
import json
import socket
from typing import Any
from urllib.parse import quote, urlsplit

import requests

DEFAULT_BASE_URL = "https://app.traceroot.ai"
API_PREFIX = "/api/v1/public"
TIMEOUT_SECONDS = (10, 60)
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
LOCAL_SUFFIXES = (".localhost", ".local", ".internal")


class TracerootError(Exception):
    """An error whose message is safe to show to the person running the tool."""


class TracerootClient:
    def __init__(self, credentials: dict[str, Any]) -> None:
        self._api_key = str(credentials.get("api_key") or "").strip()
        if not self._api_key:
            raise TracerootError("The traceroot API key is missing. Add it in the plugin's authorization settings.")
        self._base_url = _clean_base_url(credentials.get("base_url"))

    def get(self, *path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self._base_url + API_PREFIX + "".join("/" + quote(part, safe="") for part in path)
        query = {key: value for key, value in (params or {}).items() if value not in (None, "")}
        try:
            with requests.get(
                url,
                params=query,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Accept": "application/json",
                    "User-Agent": "traceroot-dify-plugin",
                },
                timeout=TIMEOUT_SECONDS,
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.status_code != 200:
                    raise TracerootError(_explain(response.status_code, response.headers, _read(response, 65536)))
                raw = _read(response, MAX_RESPONSE_BYTES)
        except requests.Timeout:
            raise TracerootError("traceroot did not answer in time. Try again, or ask for fewer items.") from None
        except requests.RequestException:
            raise TracerootError(f"Could not reach traceroot at {self._base_url}. Check the base URL.") from None
        if raw is None:
            raise TracerootError(
                f"The answer from traceroot is larger than {MAX_RESPONSE_BYTES // (1024 * 1024)} MB. "
                "Ask for fewer items, or read the trace without inputs and outputs."
            )
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise TracerootError(f"{self._base_url} did not answer like a traceroot API. Check the base URL.")
        return body


def _read(response: requests.Response, limit: int) -> bytes | None:
    """Read the decoded body, or return None once it grows past the limit."""
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_content(chunk_size=65536):
        size += len(chunk)
        if size > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _clean_base_url(value: Any) -> str:
    url = str(value or "").strip().rstrip("/") or DEFAULT_BASE_URL
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise TracerootError("The base URL must start with https:// or http://, for example https://app.traceroot.ai.")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise TracerootError("The base URL must not contain a login, a query or a fragment.")
    if parts.scheme == "http" and not _is_local(parts.hostname):
        raise TracerootError(
            "The base URL must start with https://. Plain http:// is accepted only for an address on your own "
            "machine or private network."
        )
    return url


def _is_local(host: str) -> bool:
    """True for an address that stays on this machine or a private network."""
    host = host.lower().rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." in host:
            return host.endswith(LOCAL_SUFFIXES)
        try:
            # The system also reads a lone number (decimal, 0x hex, leading-0 octal) as an IPv4 address.
            address = ipaddress.ip_address(socket.inet_aton(host))
        except OSError:
            return True
    return address.is_loopback or address.is_private or address.is_link_local


def _explain(status: int, headers: Any, raw: bytes | None) -> str:
    if status == 401:
        return "traceroot rejected the API key. Create a new project API key and update the plugin's authorization."
    if status == 429:
        wait = headers.get("Retry-After", "")
        return "traceroot's rate limit was reached." + (f" Try again in {wait} seconds." if wait.isdigit() else "")
    if 300 <= status < 400:
        return "The base URL redirects to another address. Use the final address of your traceroot API."
    detail = ""
    try:
        body = json.loads(raw or b"")
        if isinstance(body, dict) and isinstance(body.get("detail"), str):
            detail = body["detail"][:300]
    except ValueError:
        pass
    return f"traceroot returned an error (HTTP {status})" + (f": {detail}" if detail else ".")


def required_id(parameters: dict[str, Any], name: str) -> str:
    value = str(parameters.get(name) or "").strip()
    if not value or value in (".", ".."):
        raise TracerootError(f"{name} is required.")
    return value


def bounded_int(parameters: dict[str, Any], name: str, default: int, low: int, high: int) -> int:
    value = parameters.get(name)
    if value in (None, ""):
        return default
    try:
        if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
            raise ValueError
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        raise TracerootError(f"{name} must be a whole number from {low} to {high}.") from None
    if not low <= number <= high:
        raise TracerootError(f"{name} must be a whole number from {low} to {high}.")
    return number


def as_bool(value: Any) -> bool:
    return value.strip().lower() in ("true", "1", "yes") if isinstance(value, str) else bool(value)


def clip(value: Any, limit: int) -> Any:
    """Shorten long text so one trace cannot overflow a model's context."""
    if isinstance(value, str) and len(value) > limit:
        return value[:limit] + f"... [{len(value) - limit} more characters]"
    return value


def pick(record: dict[str, Any], *names: str) -> dict[str, Any]:
    return {name: record.get(name) for name in names}


def to_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)
