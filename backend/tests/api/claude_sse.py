"""Claude's streamed answers for the chat's tests (XY8, ADR 0180): server-sent events in the
Messages API's wire format (``message_start``, ``content_block_*``, ``message_delta``,
``message_stop``), read by the real ``anthropic`` client through a mocked transport. They are
synthetic (no key here): the shapes follow the API reference, the texts and ids are made up.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import anthropic
import httpx2

KEY = "sk-ant-test-chat-0123456789"
USAGE = {"input_tokens": 1_000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 6_000}

Block = dict[str, Any]


def _event(kind: str, data: dict[str, Any]) -> str:
    return f"event: {kind}\ndata: {json.dumps({'type': kind, **data})}\n\n"


def thinking(signature: str = "c2lnbmF0dXJl") -> Block:
    return {"type": "thinking", "signature": signature}


def text(value: str) -> Block:
    return {"type": "text", "text": value}


def tool_use(tool_id: str, name: str, args: dict[str, Any]) -> Block:
    return {"type": "tool_use", "id": tool_id, "name": name, "input": args}


def events(
    blocks: list[Block],
    stop: str = "end_turn",
    output_tokens: int = 200,
    model: str = "claude-opus-5-5",
) -> list[str]:
    """One answer's events, a text in chunks of a few characters, a tool's input in two."""
    start: dict[str, Any] = {
        "id": "msg_chat",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {**USAGE, "output_tokens": 1},
    }
    out = [_event("message_start", {"message": start})]
    for i, block in enumerate(blocks):
        if block["type"] == "thinking":
            first, deltas = (
                {"type": "thinking", "thinking": "", "signature": ""},
                [{"type": "signature_delta", "signature": block["signature"]}],
            )
        elif block["type"] == "text":
            body = block["text"]
            first = {"type": "text", "text": ""}
            deltas = [
                {"type": "text_delta", "text": body[k : k + 7]} for k in range(0, len(body), 7)
            ]
        else:
            first = {**block, "input": dict[str, Any]()}
            raw = json.dumps(block["input"])
            half = len(raw) // 2
            deltas = [
                {"type": "input_json_delta", "partial_json": raw[:half]},
                {"type": "input_json_delta", "partial_json": raw[half:]},
            ]
        out.append(_event("content_block_start", {"index": i, "content_block": first}))
        out += [_event("content_block_delta", {"index": i, "delta": d}) for d in deltas]
        out.append(_event("content_block_stop", {"index": i}))
    out.append(
        _event(
            "message_delta",
            {
                "delta": {"stop_reason": stop, "stop_sequence": None},
                "usage": {"output_tokens": output_tokens},
            },
        )
    )
    out.append(_event("message_stop", {}))
    return out


class Claude:
    """Answers each request with the next queued stream, and keeps the requests' bodies. A
    stream queued with ``hang=True`` stops after its first events and waits (for a Stop)."""

    def __init__(self) -> None:
        self.queue: list[tuple[list[str], bool] | httpx2.Response] = []
        self.bodies: list[dict[str, Any]] = []
        self.closed = 0

    def answer(self, *answers: list[str], hang: bool = False) -> None:
        self.queue += [(a, hang) for a in answers]

    def fail(self, response: httpx2.Response) -> None:
        self.queue.append(response)

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.bodies.append(json.loads(request.content))
        nxt = self.queue.pop(0)
        if isinstance(nxt, httpx2.Response):
            return nxt
        chunks, hang = nxt
        return httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=self._stream(chunks, hang)
        )

    async def _stream(self, chunks: list[str], hang: bool) -> AsyncIterator[bytes]:
        try:
            for i, chunk in enumerate(chunks):
                if hang and i == len(chunks) // 2:
                    await asyncio.sleep(60)  # until the Stop cancels the request
                yield chunk.encode()
        finally:
            self.closed += 1


def client(handler: Callable[[httpx2.Request], Any]) -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
