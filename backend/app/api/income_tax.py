"""``/api/planner/income-tax`` - an employee's year through ES1's engine (ES2, ADR 0107)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_equity_settings
from app.models.settings import Equity
from app.planner.income_tax import (
    DEFAULT_POINTS,
    FIRST_YEAR,
    INSURANCE_KNOWN,
    added_tax,
    assumed,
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
    assumed_cpi_pct: float | None = Field(
        default=None, ge=0, le=10, description="The CPI's yearly rise, %; null: Settings > Equity's"
    )


class IncomeTaxResponse(BaseModel):
    year: int
    #: The amounts were moved by the assumed CPI (a year after the last known one).
    assumed: bool
    income: float
    surtax: float
    insurance: float
    total: float
    net: float
    #: The tax on ``MARGINAL_STEP`` more paid in one month, as a share of it.
    marginal: float
    verified: bool
    #: The assumed CPI this table used, % a year (DEF9).
    assumed_cpi_pct: float | None = None


@router.post("/planner/income-tax", response_model=IncomeTaxResponse)
def income_tax(
    body: IncomeTaxRequest, equity: Annotated[Equity, Depends(get_equity_settings)]
) -> IncomeTaxResponse:
    cpi = equity.assumed_cpi_pct if body.assumed_cpi_pct is None else body.assumed_cpi_pct
    t = tax_year(body.year, assumed(cpi))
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
        assumed_cpi_pct=cpi,
    )
