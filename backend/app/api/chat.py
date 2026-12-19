"""``/api/assistant/chat`` and ``/api/assistant/conversations``: the chat beside every view (XY8
and XY9, ADR 0180).

``POST /assistant/chat`` answers one question as server-sent events (``start``, ``text``,
``tool_call``, ``tool_result``, ``proposal``, ``cost``, ``error``, ``done``). The key check, the
budget, the guard and the conversation's own checks run before the first byte, as problem+json;
after it, a failure is an ``error`` event and the conversation is kept. The answer runs as a task
of its own: Stop (``POST /assistant/chat/{id}/stop``) cancels it, which closes the request to
Anthropic, and a closed page does too. Either way it is saved, with what had arrived.

A proposal's card (XY10) is part of its answer; ``PUT .../proposals/{id}`` keeps what the user did
with it (applied, dismissed, or back to proposed on Undo) in the conversation's messages, refused
while an answer of that conversation streams (its save at the end would overwrite it).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Callable, Coroutine, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

import anyio
import httpx2
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from app.agent.definition import AgentDefinition
from app.api.agents import VARIANTS, variant_key
from app.api.agents import check_definition as check_agent
from app.api.deps import get_meter, get_secrets
from app.api.learn import page_markdown
from app.api.screens import check as check_screen
from app.api.strategies import model_of
from app.api.trials import values as trial_values
from app.api.watchlists import list_watchlists
from app.assistant import chat, proposals
from app.assistant.claude import (
    ERRORS,
    ClaudeChoice,
    ClaudeNotConfiguredError,
    Usage,
    guard,
)
from app.assistant.meter import Ledger
from app.config import Settings, get_settings
from app.errors import ChartLabError
from app.learn_links import fix_links
from app.models.agent import AgentRequest
from app.storage.conversations import Conversation as StoredConversation
from app.storage.conversations import Conversations, Row
from app.tools import catalog

if TYPE_CHECKING:
    import anthropic
    import numpy as np
    import numpy.typing as npt
    from fastapi import FastAPI

    from app.agent.record import Records
    from app.api.agent import ResearchAgent
    from app.data.alerts import AlertService
    from app.data.bar_service import BarService
    from app.data.universe import Universe
    from app.models.bars import Interval
    from app.settings_live import LiveSettings
    from app.storage.documents import DocumentStore

router = APIRouter(tags=["assistant"])

TITLE_CHARS = 80


class ConversationNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "conversation_not_found"


class ConversationBusyError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "conversation_busy"


class ProposalRefusedError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "proposal_refused"


class ChatRequest(ClaudeChoice):
    conversation_id: int | None = Field(default=None, description="null: a new conversation")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8_000)]
    screen: chat.ScreenContext | None = Field(
        default=None, description='What is on the screen while "this screen" is on'
    )


class ChatPart(BaseModel):
    """A piece of an answer: its text, a tool call with its result, or a proposal's card."""

    kind: Literal["text", "tool", "proposal"]
    text: str | None = None
    id: str | None = None
    name: str | None = None
    input: dict[str, Any] | None = None
    ok: bool | None = Field(default=None, description="null: not answered (stopped)")
    result: str | None = Field(default=None, description="Its answer, or its error, as text")
    proposal: proposals.ChatProposal | None = Field(default=None, description="A proposal's card")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    at: int = Field(description="UTC epoch seconds")
    text: str | None = Field(default=None, description="The question (a user's message)")
    screen: bool = Field(default=False, description="The screen's context went with it")
    parts: list[ChatPart] = Field(default_factory=list[ChatPart])
    usage: Usage | None = Field(default=None, description="What the answer cost; null: nothing")
    stopped: bool = False
    error: str | None = None


class ConversationRow(BaseModel):
    id: int
    title: str
    created: int
    updated: int


class Conversation(ConversationRow):
    messages: list[ChatMessage]


class Rename(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=TITLE_CHARS)]


class ProposalState(BaseModel):
    state: Literal["proposed", "applied", "dismissed"]


class Stopped(BaseModel):
    stopped: bool = Field(description="False: no answer of it was streaming")


class StartEvent(BaseModel):
    conversation_id: int
    title: str


class TextEvent(BaseModel):
    text: str


class ToolCallEvent(BaseModel):
    id: str
    name: str
    input: dict[str, Any]


class ToolResultEvent(BaseModel):
    id: str
    ok: bool
    result: str


class CostEvent(BaseModel):
    usage: Usage | None


class ErrorEvent(BaseModel):
    code: str
    detail: str


class DoneEvent(BaseModel):
    message: ChatMessage


class ChatEvents(BaseModel):
    """The ``data`` of each event ``POST /assistant/chat`` streams, by its name (documentation)."""

    start: StartEvent
    text: TextEvent
    tool_call: ToolCallEvent
    tool_result: ToolResultEvent
    proposal: proposals.ChatProposal
    cost: CostEvent
    error: ErrorEvent
    done: DoneEvent


def _store(request: Request) -> Conversations:
    return cast("Conversations", request.app.state.conversations)


def _row(row: Row) -> ConversationRow:
    return ConversationRow(id=row.id, title=row.title, created=row.created, updated=row.updated)


def in_process(app: FastAPI) -> catalog.Send:
    """The catalogue's ``Send`` on the app itself (ASGI, no socket), for a worker thread: each
    request hops back to the event loop. An allowed Host and no Origin, as a local tool."""
    base = f"http://{app.state.allowed_hosts[0]}/api"

    async def request(method: str, url: str, body: Mapping[str, Any] | None) -> tuple[int, Any]:
        transport = httpx2.ASGITransport(app=app, raise_app_exceptions=False)  # a 500, as HTTP
        async with httpx2.AsyncClient(transport=transport, base_url=base) as client:
            r = await client.request(method, url, json=body, headers={"Accept": "application/json"})
        return r.status_code, r.json() if r.content else None

    def send(method: str, url: str, body: Mapping[str, Any] | None) -> tuple[int, Any]:
        return anyio.from_thread.run(request, method, url, body)

    return send


@router.post(
    "/assistant/chat",
    response_class=StreamingResponse,
    responses={
        **ERRORS,
        200: {
            "model": ChatEvents,
            "description": "Server-sent events: each event's name and its data (JSON)",
            "content": {"text/event-stream": {}},
        },
        404: {"description": "No such conversation (problem+json)"},
        409: {"description": "An answer of this conversation is streaming (problem+json)"},
    },
)
async def chat_answer(
    body: ChatRequest,
    request: Request,
    meter: Annotated[Ledger, Depends(get_meter)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> StreamingResponse:
    """One answer to ``text``, streamed; the conversation is kept in ``app.db``."""
    app = cast("FastAPI", request.app)
    client = cast("anthropic.AsyncAnthropic | None", app.state.claude_async)
    if client is None:
        raise ClaudeNotConfiguredError(
            "Claude is off: put ANTHROPIC_API_KEY=<your key> in the .env file at the repo root "
            "and restart the app"
        )
    keys = [*secrets, client.api_key or ""]
    current = cast("LiveSettings", app.state.live).get()
    claude = current.claude
    store, live = _store(request), cast("dict[int, asyncio.Task[None]]", app.state.chat_live)
    plan = meter.plan(chat.TASK, body)
    meter.check()
    if body.conversation_id is not None and body.conversation_id in live:
        raise ConversationBusyError("An answer of this conversation is still streaming: stop it")
    today = datetime.now(UTC).date()
    guard(chat.user_text(body.text, body.screen, today), keys)  # before anything is kept
    send = in_process(app)
    if body.conversation_id is None:
        index = await anyio.to_thread.run_sync(catalog.call, "learn_pages", None, send)
        system = chat.system_text(index)
        guard(system, keys)
        title = body.text.splitlines()[0][:TITLE_CHARS]
        conversation_id = store.create(title, system, claude.chat_kept)
    else:
        conversation_id = body.conversation_id
    found = store.get(conversation_id)
    if found is None:
        raise ConversationNotFoundError(f"No conversation {conversation_id}")
    cards = chat.cards_of(found.display)
    research = research_lines(app, cards)
    prompt = chat.user_text(body.text, body.screen, today, cards, research)
    guard(prompt, keys)  # the cards' and the runs' lines too (a run's error is its text)
    now = int(time.time())
    found.display.append(
        ChatMessage(
            role="user", at=now, text=body.text, screen=body.screen is not None
        ).model_dump()
    )
    found.api.append({"role": "user", "content": [{"type": "text", "text": prompt}]})
    answering = _Answering(
        store,
        found,
        chat.Answer(api=found.api),
        len(found.api) - 1,
        partial(page_markdown, settings),
    )
    await answering.emit("start", {"conversation_id": conversation_id, "title": found.row.title})
    checks = _checks(app, settings, body.screen)
    task = live[conversation_id] = asyncio.create_task(
        answering.respond(
            chat.run(
                client,
                plan,
                found.system,
                answering.answer,
                send,
                keys,
                answering.emit,
                checks,
                claude.chat_tool_calls,
                claude.chat_proposals,
                current.privacy.portfolio_tools,
            ),
            live,
        )
    )
    return StreamingResponse(
        answering.events(task),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _checks(
    app: FastAPI, settings: Settings, screen: chat.ScreenContext | None
) -> proposals.Checks:
    """What a proposal is checked against: the app's own services, read only."""
    state = app.state
    live = cast("LiveSettings", state.live)
    service = cast("BarService", state.bar_service)
    alerts = cast("AlertService", state.alerts)

    def bar_times(symbol: str, interval: Interval) -> npt.NDArray[np.int64]:
        # The chart's own bars (a week's, not its days'), from the cache: anchors are bar opens.
        bars = service.get_bars(
            symbol, interval, limit=100_000, positive=False, seconds=interval.is_seconds
        )
        return bars.frame.time

    def watchlists() -> list[str]:
        store = cast("DocumentStore", state.watchlists)
        return [w.name for w in list_watchlists(cast("Universe", state.universe), store).watchlists]

    agents = cast("DocumentStore", state.agents)
    saved = cast("DocumentStore", state.strategies)
    trials = cast("DocumentStore", state.trials)
    records = cast("Records", state.records)

    def research(req: AgentRequest) -> tuple[str, str]:
        agent = cast("ResearchAgent", state.research_agent)
        most = live.get().claude.chat_research_a_day
        if agent.chat_runs_today() >= most:
            raise proposals.ProposalError(
                f"the chat has started {most} research runs today, the most (Settings > Claude)"
            )
        run_id = agent.new_id()
        return run_id, agent.start(req, run_id=run_id, chat=True).id

    def agent_of(agent_id: str) -> tuple[str, AgentDefinition] | None:
        found = agents.get(agent_id)
        if found is None:
            return None
        return str(found[1]["name"]), AgentDefinition.model_validate(found[1]["definition"])

    def model_symbols(name: str) -> list[str] | None:
        found = saved.get(name)
        model = None if found is None else model_of(name, found[1])
        return None if model is None else model.symbols

    return proposals.Checks(
        universe=cast("Universe", state.universe),
        bar_times=bar_times,
        alert=alerts.check,
        screen=check_screen,
        learn=partial(page_markdown, settings),
        watchlists=watchlists,
        indicators=len(screen.indicators)
        if screen is not None and screen.view == "chart"
        else None,
        research=research,
        agent=agent_of,
        model_symbols=model_symbols,
        check_agent=lambda d: check_agent(d, saved, service),
        records=records.get,
        variants=lambda agent_id: trial_values(trials, VARIANTS, agent_id),
        variant_key=variant_key,
    )


def research_lines(app: FastAPI, cards: list[Any]) -> list[str]:
    """The research runs the conversation started (XY11) and their survivors, for the next
    question: data from the app (the run's state, its proposals' titles and states)."""
    agent = cast("ResearchAgent", app.state.research_agent)
    wanted = {
        c["body"]["run"]: c["id"]
        for c in cards
        if c["kind"] == "research" and c["state"] != "refused" and c.get("body")
    }
    if not wanted:
        return []
    log = agent.log()
    runs = {r.id: r for r in log.runs if r.id in wanted}
    states = {p.id: p for p in log.proposals}
    lines: list[str] = []
    for run_id, card in wanted.items():
        run = runs.get(run_id)
        if run is None:
            lines.append(f"{card} run {run_id}: no longer in the log")
        elif run.finished is None and run.error is None:
            lines.append(f"{card} run {run_id}: still running")
        elif run.error is not None:
            lines.append(f"{card} run {run_id}: ended without a result ({run.error})")
        else:
            got = [states[p] for p in run.proposals if p in states]
            tried = run.family.candidates if run.family is not None else 0
            found = "; ".join(f"{p.id} {p.title!r}: {p.state}" for p in got) or "none survived"
            lines.append(
                f"{card} run {run_id}: finished, {tried} candidates on {run.studied} symbols; "
                f"survivors (watcher proposals on its card): {found}"
            )
    return lines


@dataclass
class _Answering:
    """One answer on its way: its events' queue, and what is saved when it ends."""

    store: Conversations
    found: StoredConversation
    answer: chat.Answer
    start: int  # where its question is in the conversation's messages
    markdown_of: Callable[[str], str | None]
    queue: asyncio.Queue[str | None] = field(default_factory=asyncio.Queue[str | None])

    async def emit(self, kind: chat.Kind, data: Mapping[str, Any]) -> None:
        self.queue.put_nowait(chat.sse(kind, data))

    async def respond(
        self, running: Coroutine[Any, Any, None], live: dict[int, asyncio.Task[None]]
    ) -> None:
        answer, api, row = self.answer, self.found.api, self.found.row
        try:
            await running
        except asyncio.CancelledError:
            answer.stopped = True
        except Exception as exc:  # every failure is the conversation's error event
            code, detail = chat.error_of(exc)
            answer.error = detail
            await self.emit("error", {"code": code, "detail": detail})
        finally:
            nothing = not any(m["role"] == "assistant" for m in api[self.start :])
            if nothing and (answer.stopped or answer.error):
                del api[self.start :]  # nothing came back: the question is not in the history
            message = _shown(answer, self.markdown_of)
            self.found.display.append(message.model_dump())
            self.store.save(row.id, api, self.found.display)
            live.pop(row.id, None)
            await self.emit("done", {"message": message.model_dump(mode="json")})
            self.queue.put_nowait(None)

    async def events(self, task: asyncio.Task[None]) -> AsyncIterator[str]:
        try:
            while (item := await self.queue.get()) is not None:
                yield item
        finally:  # the page closed: stop paying for an answer nobody reads
            if not task.done():
                task.cancel()


def _shown(answer: chat.Answer, markdown_of: Callable[[str], str | None]) -> ChatMessage:
    """The answer as the panel shows it, its links checked against the pages."""
    parts = [ChatPart.model_validate(p) for p in answer.parts]
    for part in parts:
        if part.text is not None:
            part.text = fix_links(part.text, markdown_of)
    return ChatMessage(
        role="assistant",
        at=int(time.time()),
        parts=parts,
        usage=answer.usage,
        stopped=answer.stopped,
        error=answer.error,
    )


@router.post("/assistant/chat/{conversation_id}/stop", response_model=Stopped)
async def chat_stop(conversation_id: int, request: Request) -> Stopped:
    """Stop the answer streaming in this conversation (it is kept with what had arrived)."""
    task = cast("dict[int, asyncio.Task[None]]", request.app.state.chat_live).get(conversation_id)
    if task is None:
        return Stopped(stopped=False)
    task.cancel()
    return Stopped(stopped=True)


@router.put(
    "/assistant/conversations/{conversation_id}/proposals/{proposal_id}",
    response_model=proposals.ChatProposal,
    responses={
        404: {"description": "No such conversation or card (problem+json)"},
        409: {"description": "An answer of it is streaming, or the card was refused"},
    },
)
async def set_proposal(
    conversation_id: int, proposal_id: str, body: ProposalState, request: Request
) -> proposals.ChatProposal:
    """What the user did with a card: applied, dismissed, or proposed again (Undo)."""
    if conversation_id in cast("dict[int, asyncio.Task[None]]", request.app.state.chat_live):
        raise ConversationBusyError("An answer of this conversation is still streaming")
    store = _store(request)
    found = store.get(conversation_id)
    if found is None:
        raise ConversationNotFoundError(f"No conversation {conversation_id}")
    card = next((c for c in chat.cards_of(found.display) if c["id"] == proposal_id), None)
    if card is None:
        raise ConversationNotFoundError(f"No card {proposal_id} in conversation {conversation_id}")
    if card["state"] == "refused":
        raise ProposalRefusedError("A refused card cannot be applied or dismissed")
    card["state"] = body.state
    store.set_display(conversation_id, found.display)
    return proposals.ChatProposal.model_validate(card)


@router.get("/assistant/conversations", response_model=list[ConversationRow])
def conversations(request: Request) -> list[ConversationRow]:
    """The conversations, the newest answer first."""
    return [_row(r) for r in _store(request).list()]


@router.get("/assistant/conversations/{conversation_id}", response_model=Conversation)
def conversation(conversation_id: int, request: Request) -> Conversation:
    found = _store(request).get(conversation_id)
    if found is None:
        raise ConversationNotFoundError(f"No conversation {conversation_id}")
    return Conversation(
        **_row(found.row).model_dump(),
        messages=[ChatMessage.model_validate(m) for m in found.display],
    )


@router.patch("/assistant/conversations/{conversation_id}", response_model=ConversationRow)
def rename_conversation(conversation_id: int, body: Rename, request: Request) -> ConversationRow:
    row = _store(request).rename(conversation_id, body.title.strip())
    if row is None:
        raise ConversationNotFoundError(f"No conversation {conversation_id}")
    return _row(row)


@router.delete("/assistant/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, request: Request) -> None:
    """Delete it; ``restore`` puts it back within the hour."""
    if not _store(request).delete(conversation_id):
        raise ConversationNotFoundError(f"No conversation {conversation_id}")


@router.post("/assistant/conversations/{conversation_id}/restore", response_model=ConversationRow)
def restore_conversation(conversation_id: int, request: Request) -> ConversationRow:
    row = _store(request).restore(conversation_id)
    if row is None:
        raise ConversationNotFoundError(f"No conversation {conversation_id}")
    return _row(row)
