"""Decode bounded stream messages in JSON, JSONL, CSV, or Protobuf."""

from __future__ import annotations

import base64
import csv
import io
import json
from collections.abc import Callable
from typing import Any, cast
from urllib.parse import quote, urlparse

import httpx

from advp.ingest.files import IngestError, InvalidSourceError

MESSAGE_FORMATS = {"auto", "json", "jsonl", "csv", "protobuf"}


class MessageFormatError(IngestError):
    code = "message_format_error"
    status_code = 422


def _normalize(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        records = [item for item in payload if isinstance(item, dict)]
        return records or [{"value": payload}]
    return [{"value": payload}]


def _require_text(value: bytes | str | None) -> str:
    if value is None:
        return ""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value


def _protobuf_class(
    descriptor_b64: str | None,
    message_type: str | None,
) -> type[Any]:
    if not descriptor_b64 or not message_type:
        raise MessageFormatError(
            "protobuf messages require a descriptor set and message type",
            hint="Provide a base64 FileDescriptorSet and the full message type name.",
        )
    try:
        from google.protobuf import descriptor_pb2, descriptor_pool, message_factory  # type: ignore[import-untyped]
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise MessageFormatError(
            "protobuf runtime is unavailable",
            hint="Install the backend protobuf dependency.",
        ) from exc
    try:
        raw = base64.b64decode(descriptor_b64, validate=True)
    except (ValueError, TypeError) as exc:
        raise MessageFormatError(
            "protobuf descriptor set is not valid base64",
            hint="Paste the base64-encoded FileDescriptorSet.",
        ) from exc
    descriptor_set = descriptor_pb2.FileDescriptorSet()
    try:
        descriptor_set.ParseFromString(raw)
        pool = descriptor_pool.DescriptorPool()
        for file_descriptor in descriptor_set.file:
            pool.Add(file_descriptor)
        descriptor = pool.FindMessageTypeByName(message_type)
    except Exception as exc:
        raise MessageFormatError(
            f"protobuf descriptor could not be loaded: {exc}",
            hint="Check the descriptor set and message type name.",
        ) from exc
    return cast(type[Any], message_factory.GetMessageClass(descriptor))


def _registry_schema(
    base_url: str,
    subject: str,
    *,
    timeout: float = 10.0,
) -> dict[str, Any]:
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidSourceError(
            "schema registry URL must use http or https",
            hint="Use a Confluent-compatible registry endpoint.",
        )
    url = f"{base_url.rstrip('/')}/subjects/{quote(subject, safe='')}/versions/latest"
    try:
        response = httpx.get(url, timeout=timeout)
    except httpx.HTTPError as exc:
        raise MessageFormatError(
            f"schema registry request failed: {exc}",
            hint="Check the registry URL and network access.",
        ) from exc
    if response.status_code == 404:
        raise MessageFormatError(
            f"schema registry subject was not found: {subject}",
            hint="Check the subject name and registry address.",
        )
    if response.status_code >= 400:
        raise MessageFormatError(
            f"schema registry returned {response.status_code}",
            hint="Check registry credentials and subject permissions.",
        )
    payload = response.json()
    if not isinstance(payload, dict):
        raise MessageFormatError("schema registry response was not a JSON object")
    return {
        "schema": payload.get("schema"),
        "schema_type": str(payload.get("schemaType") or "JSON").upper(),
        "id": payload.get("id"),
    }


def build_decoder(
    decode: dict[str, Any] | None,
) -> Callable[[bytes | str | None], list[dict[str, Any]]]:
    """Resolve stream decode options once and return a message decoder."""
    options = decode or {}
    message_format = str(options.get("message_format") or "auto").lower()
    if message_format not in MESSAGE_FORMATS:
        raise InvalidSourceError(
            f"unsupported message format: {message_format}",
            hint=f"Choose one of: {', '.join(sorted(MESSAGE_FORMATS))}.",
        )

    registry_url = options.get("schema_registry_url")
    registry_subject = options.get("schema_registry_subject")
    registry_schema: dict[str, Any] | None = None
    if registry_url and registry_subject:
        registry_schema = _registry_schema(str(registry_url), str(registry_subject))
        if registry_schema["schema_type"] == "PROTOBUF" and message_format != "protobuf":
            raise MessageFormatError(
                "registry protobuf schemas need an explicit descriptor set",
                hint="Use a base64 FileDescriptorSet and message type for protobuf subjects.",
            )
        if message_format == "auto":
            message_format = "protobuf" if registry_schema["schema_type"] == "PROTOBUF" else "json"

    proto_class = (
        _protobuf_class(
            options.get("protobuf_descriptor_b64"),
            options.get("protobuf_message_type"),
        )
        if message_format == "protobuf"
        else None
    )
    delimiter = str(options.get("csv_delimiter") or ",")
    if len(delimiter) != 1:
        raise InvalidSourceError("CSV delimiter must be a single character")

    def decode_message(value: bytes | str | None) -> list[dict[str, Any]]:
        text = _require_text(value)
        if message_format == "protobuf":
            assert proto_class is not None
            payload_bytes = value if isinstance(value, bytes) else text.encode("latin-1")
            message = proto_class()
            try:
                message.ParseFromString(payload_bytes)
            except Exception as exc:
                raise MessageFormatError(
                    f"protobuf message could not be decoded: {exc}",
                    hint="Check the descriptor set, message type, and message bytes.",
                ) from exc
            from google.protobuf.json_format import MessageToDict  # type: ignore[import-untyped]

            return _normalize(MessageToDict(message, preserving_proto_field_name=True))
        if message_format == "csv":
            reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
            rows = [dict(row) for row in reader]
            if not rows:
                raise MessageFormatError(
                    "CSV message has no data rows",
                    hint="Send a header row followed by at least one data row.",
                )
            return rows
        if message_format == "jsonl":
            records: list[dict[str, Any]] = []
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    records.extend(_normalize(json.loads(line)))
                except json.JSONDecodeError as exc:
                    raise MessageFormatError(
                        f"JSONL message is invalid: {exc}",
                        hint="Each line must be a JSON object or array.",
                    ) from exc
            return records
        if message_format == "json":
            try:
                return _normalize(json.loads(text))
            except json.JSONDecodeError as exc:
                raise MessageFormatError(
                    f"JSON message is invalid: {exc}",
                    hint="Send JSON objects or arrays of objects.",
                ) from exc
        try:
            return _normalize(json.loads(text))
        except json.JSONDecodeError as exc:
            if registry_schema is not None and registry_schema["schema_type"] == "JSON":
                raise MessageFormatError(
                    "message does not match the registry JSON schema",
                    hint="Ensure messages are JSON objects.",
                ) from exc
            return [{"value": text}]

    return decode_message
