"""One LLM client module (per `dev-llm`): Ollama behind an interface, structured tool calls.

Graph nodes receive this client; they never import the Ollama SDK directly. Per-call usage
(model, tokens, latency) is recorded to a manifest so a run can replay without spending again.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx


@dataclass(frozen=True)
class Usage:
    """One LLM call's cost and provenance."""

    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class Manifest:
    """Append-only usage log. A run replays from it (recorded responses, free)."""

    path: Path | None = None
    entries: list[Usage] = field(default_factory=list)

    def record(self, usage: Usage, response: dict[str, Any] | None = None) -> None:
        self.entries.append(usage)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(
                {"usage": usage.__dict__, "response": response},
                default=str,
            )
            with self.path.open("a") as f:
                f.write(line + "\n")


def chat_payload(
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    images: list[str] | None,
) -> dict[str, Any]:  # Any: Ollama's JSON request body
    """The `/api/chat` request. Images ride on the last message, which is the observation."""
    out_messages = list(messages)
    if images and out_messages:
        out_messages[-1] = {**out_messages[-1], "images": images}
    payload: dict[str, Any] = {"model": model, "messages": out_messages, "stream": False}
    if tools:
        payload["tools"] = tools
    return payload


class LLMClient(Protocol):
    """The interface every graph node sees. A provider implements it."""

    def call(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
    ) -> tuple[dict[str, Any], Usage]:
        """One call. Returns (message_dict, usage). The message has `content` and `tool_calls`."""
        ...


@dataclass
class OllamaClient:
    """Calls a local Ollama server's `/api/chat` with tool support."""

    model: str
    host: str = "127.0.0.1"
    port: int = 11434
    manifest: Manifest | None = None
    timeout_s: float = 120.0
    transport: httpx.BaseTransport | None = None  # tests pass a mock; None is the network

    def __post_init__(self) -> None:
        self._url = f"http://{self.host}:{self.port}/api/chat"

    def call(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
    ) -> tuple[dict[str, Any], Usage]:
        """One chat call. Images attach to the last user message as base64 PNG strings."""
        payload = chat_payload(self.model, messages, tools, images)
        start = time.perf_counter()
        with httpx.Client(timeout=self.timeout_s, transport=self.transport) as client:
            resp = client.post(self._url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        latency = time.perf_counter() - start
        message = data.get("message", {})
        usage = Usage(
            model=self.model,
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            latency_s=latency,
            tool_calls=message.get("tool_calls", []),
        )
        if self.manifest is not None:
            self.manifest.record(usage, response=message)
        return message, usage


@dataclass
class FakeLLMClient:
    """A scripted LLM for tests and the prototype: returns canned tool calls in order."""

    script: Iterator[dict[str, Any]] | list[dict[str, Any]]
    model: str = "fake"
    manifest: Manifest | None = None
    _iter: Iterator[dict[str, Any]] | None = None

    def __post_init__(self) -> None:
        if isinstance(self.script, list):
            self._iter = iter(self.script)
        else:
            self._iter = self.script

    def call(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
    ) -> tuple[dict[str, Any], Usage]:
        assert self._iter is not None
        try:
            message = next(self._iter)
        except StopIteration:
            # Default to "halt" once the script runs out.
            message = {"role": "assistant", "content": "halt", "tool_calls": []}
        usage = Usage(model=self.model, prompt_tokens=0, completion_tokens=0, latency_s=0.0)
        if self.manifest is not None:
            self.manifest.record(usage, response=message)
        return message, usage


__all__ = ["FakeLLMClient", "LLMClient", "Manifest", "OllamaClient", "Usage"]
