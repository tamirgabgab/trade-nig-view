"""``/api/planner/income-tax`` - an employee's year through ES1's engine (ES2, ADR 0107)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.planner.income_tax import (
    DEFAULT_POINTS,
    FIRST_YEAR,
    INSURANCE_KNOWN,
    added_tax,
    tax_year,
    year_tax,
)

router = APIRouter(tags=["planner"])

#: The one-time work income the marginal rate is measured on: a month's extra pay.
MARGINAL_STEP = 1_000.0


class IncomeTaxRequest(BaseModel):
    salary: float = Field(ge=0, le=1e12, description="The year's taxable salary, shekels")
    year: int = Field(ge=FIRST_YEAR, le=2100, description="From the first table (2022)")
    points: float = Field(default=DEFAULT_POINTS, ge=0, le=20, description="Credit points")


class IncomeTaxResponse(BaseModel):
    year: int
    #: The amounts were moved by the assumed 2% CPI (a year after the last known one).
    assumed: bool
    income: float
    surtax: float
    insurance: float
    total: float
    net: float
    #: The tax on ``MARGINAL_STEP`` more paid in one month, as a share of it.
    marginal: float
    verified: bool


@router.post("/planner/income-tax", response_model=IncomeTaxResponse)
def income_tax(body: IncomeTaxRequest) -> IncomeTaxResponse:
    t = tax_year(body.year)
    tax = year_tax(body.salary, t, points=body.points)
    more = added_tax(body.salary, t, one_time=MARGINAL_STEP, points=body.points)
    return IncomeTaxResponse(
        year=body.year,
        assumed=body.year > INSURANCE_KNOWN,
        income=tax.income,
        surtax=tax.surtax,
        insurance=tax.insurance,
        total=tax.total,
        net=body.salary - tax.total,
        marginal=more.total / MARGINAL_STEP,
        verified=t.verified,
    )
