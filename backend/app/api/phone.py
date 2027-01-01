"""``/api/phone`` - Settings > Phone (PH1, ADR 0320): the door's state, a code that pairs a phone,
and the phones that were paired. This computer's alone: none of it is on the door's own list."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.errors import ChartLabError
from app.phone.door import Door

router = APIRouter(tags=["phone"])


class PhoneCode(BaseModel):
    digits: str
    expires: float = Field(description="UTC epoch seconds")


class PairedPhone(BaseModel):
    id: str
    name: str
    paired: float = Field(description="UTC epoch seconds")
    seen: float = Field(description="UTC epoch seconds")


class PhoneState(BaseModel):
    address: str | None = Field(
        description="The computer's name on the private network; null: not set up yet"
    )
    open: bool = Field(description="This process answers the phone")
    code: PhoneCode | None = Field(description="The code a phone may type now")
    phones: list[PairedPhone]


class DoorClosedError(ChartLabError):
    """A code asked for while no phone could reach the page that takes it."""

    status = HTTPStatus.CONFLICT
    code = "phone_door_closed"


class PhoneNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "phone_not_found"


def get_door(request: Request) -> Door:
    return cast("Door", request.app.state.door)


DoorDep = Annotated[Door, Depends(get_door)]


@router.get("/phone", response_model=PhoneState)
def phone_state(door: DoorDep) -> PhoneState:
    code = door.phones.code()
    return PhoneState(
        address=door.address,
        open=door.open,
        code=None if code is None else PhoneCode(digits=code.digits, expires=code.expires),
        phones=[
            PairedPhone(**p.model_dump(include={"id", "name", "paired", "seen"}))
            for p in door.phones.all()
        ],
    )


@router.post("/phone/code", response_model=PhoneState)
def new_code(door: DoorDep) -> PhoneState:
    """A code for five minutes; the one before it is dead."""
    if not door.open:
        raise DoorClosedError("The phone's door is closed: run scripts/phone-setup first")
    door.phones.start()
    return phone_state(door)


@router.delete("/phone/paired/{phone_id}", response_model=PhoneState)
def disconnect(phone_id: str, door: DoorDep) -> PhoneState:
    if not door.phones.disconnect(phone_id):
        raise PhoneNotFoundError("No such phone is paired")
    return phone_state(door)
