"""``/api/inbox`` - the notification centre (UT4, ADR 0189): the newest messages with the unread
count (the page polls it, so two windows agree), a message from the page (its error toasts and
toasts with Undo or Show: kind ``app`` only), read, and clear."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.storage.inbox import Inbox, Kind, Link, Message, NewMessage

router = APIRouter(tags=["inbox"])


def get_inbox(request: Request) -> Inbox:
    return cast("Inbox", request.app.state.inbox)


Store = Annotated[Inbox, Depends(get_inbox)]


class InboxList(BaseModel):
    messages: list[Message] = Field(description="Newest first")
    unread: int = Field(description="Unread messages of every kind")
    more: bool = Field(description="Older ones are kept and not listed")


class AppMessage(BaseModel):
    """A toast the page keeps (kind ``app``: a backend kind is refused)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=500)
    link: Link | None = None


class ReadIn(BaseModel):
    ids: list[int] | None = Field(default=None, max_length=1000, description="Null: every one")


@router.get("/inbox", response_model=InboxList)
def list_inbox(
    store: Store, kind: Annotated[Kind | None, Query(description="None: every kind")] = None
) -> InboxList:
    messages, unread, more = store.list(kind)
    return InboxList(messages=messages, unread=unread, more=more)


@router.post("/inbox", status_code=HTTPStatus.NO_CONTENT)
def add_message(body: AppMessage, store: Store) -> Response:
    store.add([NewMessage(kind="app", title=body.title, link=body.link)])
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.post("/inbox/read", status_code=HTTPStatus.NO_CONTENT)
def mark_read(body: ReadIn, store: Store) -> Response:
    store.mark_read(body.ids)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/inbox", status_code=HTTPStatus.NO_CONTENT)
def clear_inbox(store: Store) -> Response:
    store.clear()
    return Response(status_code=HTTPStatus.NO_CONTENT)
