"""Local structured inference and request-addressed recording/replay."""

from __future__ import annotations

import http.client
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol
from urllib.parse import urlsplit

from .domain import digest, read_json


class ModelError(RuntimeError):
    pass


@dataclass(frozen=True)
class Completion:
    content: str
    input_tokens: int
    output_tokens: int
    elapsed_ms: float

    def __post_init__(self) -> None:
        if (
            not isinstance(self.content, str)
            or any(type(x) is not int or x < 0 for x in (self.input_tokens, self.output_tokens))
            or type(self.elapsed_ms) not in {int, float}
            or not math.isfinite(self.elapsed_ms) or self.elapsed_ms < 0
        ):
            raise ValueError("Invalid model completion metadata")


class Model(Protocol):
    def complete(self, request: dict[str, Any]) -> Completion: ...


def request(
    model: str,
    prompt: str,
    payload: str,
    fields: dict[str, dict[str, Any]],
    seed: int,
    temperature: float,
    schema_name: str,
) -> dict[str, Any]:
    return {
        "model": model, "seed": seed, "temperature": temperature, "max_tokens": 384,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": payload},
        ],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": schema_name, "strict": True, "schema": {
                "type": "object", "additionalProperties": False,
                "properties": fields, "required": list(fields),
            },
        }},
    }


class LocalChat:
    def __init__(self, endpoint: str) -> None:
        parsed = urlsplit(endpoint)
        if (
            parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username or parsed.password or parsed.fragment or parsed.query
        ):
            raise ValueError("Use a loopback HTTP model endpoint such as http://127.0.0.1:8097/v1")
        self.host = parsed.hostname
        self.port = parsed.port or 80
        self.path = parsed.path.rstrip("/") + "/chat/completions"

    def complete(self, request: dict[str, Any]) -> Completion:
        start = perf_counter()
        connection = http.client.HTTPConnection(self.host, self.port, timeout=60)
        try:
            connection.request("POST", self.path, json.dumps(request, ensure_ascii=False).encode(), {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise ModelError(f"Local model returned HTTP {response.status}")
            raw = response.read(262145)
            if len(raw) > 262144:
                raise ModelError("Local model response exceeded 256 KiB")
            data = json.loads(raw)
            choice = data["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ModelError("The local model did not finish a complete response")
            return Completion(
                choice["message"]["content"], data["usage"]["prompt_tokens"],
                data["usage"]["completion_tokens"], round((perf_counter() - start) * 1000, 2),
            )
        except (ValueError, TypeError, IndexError, KeyError, OSError, http.client.HTTPException) as error:
            raise ModelError(f"Local model response error: {error}") from error
        finally:
            connection.close()


class Tape:
    def __init__(
        self, path: Path, live: Model | None = None, provenance: dict[str, str] | None = None,
    ) -> None:
        self.path = path
        self.live = live
        self.provenance = provenance or {}
        self.entries: dict[str, dict[str, Any]] = {}
        if path.exists():
            data = read_json(path)
            if data["format"] != 1:
                raise ValueError("Unsupported capture format")
            if live is not None and data["provenance"] != self.provenance:
                raise ValueError("Capture provenance changed. Record to a fresh file.")
            self.provenance = data["provenance"]
            self.entries = data["responses"]
        elif live is None:
            raise ValueError(f"Missing model capture: {path}")

    def complete(self, request: dict[str, Any]) -> Completion:
        key = digest(request)
        if key in self.entries:
            return Completion(**self.entries[key])
        if self.live is None:
            raise ModelError(f"No recorded response for request {key[:12]}. Record the changed inputs.")
        completion = self.live.complete(request)
        self.entries[key] = asdict(completion)
        self.save()
        return completion

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({"format": 1, "provenance": self.provenance, "responses": self.entries},
                       ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)
