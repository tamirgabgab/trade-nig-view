"""``/api/planner/constant``: the pair at constant rates (CR2, ADR 0277): its inputs as axes, the
parts that add up to the answer, and the answer along one axis with every point the two are equal
at."""

from __future__ import annotations

from dataclasses import replace
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, FiniteFloat

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.planner import filled
from app.api.scenario import (
    LeadRange,
    ScenarioRequest,
    compare_error,
    lead_ranges,
    scenario_spec,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner import constant, constant_data, study
from app.planner.data import Macro, MacroMemo
from app.planner.market import PlanError, TaxBase, TaxTiming
from app.planner.notes import Assumption, Noted

router = APIRouter(tags=["planner"])

AxisName = Literal[
    "market", "dividend", "appreciation", "loan_rate", "inflation", "rent_growth",
    "price", "equity", "months", "rent", "vacancy", "maintenance", "selling",
    "gains_tax", "dividend_tax", "purchase_tax", "betterment_tax", "income",
    "deposit_fee", "management_fee", "monthly_fee", "buy_fee", "sell_fee",
    "refinance_month", "refinance_rate", "refinance_cost",
]  # fmt: skip
Unit = Literal["rate", "money", "months"]
Group = Literal["Rates", "Apartment", "Taxes", "Account fees", "Refinancing"]

#: Each axis's label, unit and group.
AXES: dict[AxisName, tuple[str, Unit, Group]] = {
    "market": ("Market return", "rate", "Rates"),
    "dividend": ("Of it, dividends", "rate", "Rates"),
    "appreciation": ("Apartment appreciation", "rate", "Rates"),
    "loan_rate": ("Loan rate", "rate", "Rates"),
    "inflation": ("Inflation", "rate", "Rates"),
    "rent_growth": ("Rent growth", "rate", "Rates"),
    "price": ("Price", "money", "Apartment"),
    "equity": ("Equity", "money", "Apartment"),
    "months": ("Holding time", "months", "Apartment"),
    "rent": ("Rent a month", "money", "Apartment"),
    "vacancy": ("Vacancy", "rate", "Apartment"),
    "maintenance": ("Maintenance a year", "rate", "Apartment"),
    "selling": ("Selling costs", "rate", "Apartment"),
    "gains_tax": ("Capital gains tax", "rate", "Taxes"),
    "dividend_tax": ("Dividend tax", "rate", "Taxes"),
    "purchase_tax": ("Purchase tax", "rate", "Taxes"),
    "betterment_tax": ("Betterment tax", "rate", "Taxes"),
    "income": ("Other income that year", "money", "Taxes"),
    "deposit_fee": ("Deposit fee", "rate", "Account fees"),
    "management_fee": ("Management fee a year", "rate", "Account fees"),
    "monthly_fee": ("Monthly fee", "money", "Account fees"),
    "buy_fee": ("Buy commission", "rate", "Account fees"),
    "sell_fee": ("Sell commission", "rate", "Account fees"),
    "refinance_month": ("Refinanced after", "months", "Refinancing"),
    "refinance_rate": ("New loan rate", "rate", "Refinancing"),
    "refinance_cost": ("Cost, of the balance", "rate", "Refinancing"),
}
PARTS = {
    "sale": "Sale after its costs",
    "loan": "Loan left, with its early fee",
    "betterment_tax": "Betterment tax",
    "purchase": "Equity and purchase costs",
    "payments": "Mortgage payments",
    "refinance": "Refinancing cost",
    "owner_costs": "Owner costs",
    "rent": "Rent",
    "fees": "Account fees",
    "dividend_tax": "Dividend tax",
    "gains_tax": "Capital gains tax",
    "surtax": "Surtax",
}


class ConstantRequest(ScenarioRequest):
    values: dict[AxisName, FiniteFloat] = Field(
        default={}, description="The axes moved from the plan's value (held inside their ranges)"
    )
    axis: AxisName = Field(default="market", description="What the curve runs along")
    tax_base: Literal["nominal", "real", "law"] | None = Field(
        default=None, description="What both accounts' gains tax is charged on; null: as planned"
    )
    refinance: bool = Field(default=False, description="Borrow the loan again on the way")
    surtax: bool = Field(default=False, description="Charge the surtax in the year of the sale")


class ConstantAxisOut(BaseModel):
    id: AxisName
    label: str
    unit: Unit
    group: Group
    low: float
    high: float
    step: float
    value: float
    plan: float


class PartOut(BaseModel):
    key: str
    label: str
    value: float


class ConstantSideOut(BaseModel):
    wealth: float
    wealth_real: float = Field(description="In shekels of the first day")
    xirr: float | None


class CurvePointOut(BaseModel):
    value: float
    difference: float


class ConstantOut(Noted):
    apartment: Literal["x", "y"] = Field(description="The option that has the apartment")
    axes: list[ConstantAxisOut]
    axis: AxisName = Field(description="What the curve runs along (the market's when not there)")
    tax_base: TaxBase = Field(description="What the market option's gains tax is charged on")
    x: ConstantSideOut
    y: ConstantSideOut
    spent: float = Field(description="What each puts in before the end")
    difference: float = Field(description="The end value of x minus that of y")
    difference_real: float
    parts: list[PartOut] = Field(
        description="What adds up to the difference: every flow grown to the end at the market's "
        "return, and what the fees and taxes took"
    )
    plain: float = Field(description="The difference without the refinancing and the surtax")
    engine: float = Field(description="``plain`` on Compare's own engine at the same rates")
    refinance_gain: float | None = Field(
        description="What the refinancing adds to the apartment's side; null: none"
    )
    curve: list[CurvePointOut]
    solutions: list[float] = Field(description="Every point of the axis the two are equal at")
    ranges: list[LeadRange] = Field(description="Who leads on each stretch of the axis")


def _notes(body: ConstantRequest, basis: constant_data.Basis) -> list[str]:
    accounts = basis.beside.account, basis.against.account
    yearly = any(a is not None and a.taxes.timing is TaxTiming.YEARLY for a in accounts)
    notes = [
        "Every rate is constant: one that was a path starts at its average yearly rate over the "
        "plan, a track's rate at its average over the months held",
        "The market is one asset in shekels: by the law its gain is linked to the CPI, where a "
        "dollar asset's follows the dollar",
    ]
    if yearly:
        notes.append("The gains tax is charged once, at the end, though the plan taxes as it goes")
    if len(body.more) > 0:
        notes.append("Only the two options compared share the money here, not every option")
    if body.refinance:
        notes.append(
            "A refinancing borrows every track's balance again for the months it has left; an "
            "early-repayment commission is only what its cost says"
        )
    if body.surtax:
        notes.append(
            "The surtax is charged on the sale's year alone. An apartment's gain joins it when the "
            f"sale is not exempt and above {constant.HOME_SURTAX_FROM:,.0f} shekels, by "
            "accountants' summaries: the law's own text was not read"
        )
    return [Assumption(note) for note in notes]


def _answer(
    body: ConstantRequest,
    basis: constant_data.Basis,
    picked: constant_data.Picked,
    macro: Macro,
    warnings: list[str],
) -> ConstantOut:
    case = constant_data.case(basis, picked)
    out = constant.run(case)
    plain = replace(case, refinance=None, income=None)
    # x minus y, whichever of them has the apartment.
    sign = 1 if basis.first else -1
    axis: AxisName = body.axis if body.axis in picked.axes else "market"
    curve = constant_data.curve(basis, picked, axis)
    ranges = [replace(s, leader=s.leader * sign) for s in curve.leads]
    deflate = (1.0 + case.inflation) ** (-len(out.against_money) / 12.0)
    apartment, market = (
        ConstantSideOut(wealth=wealth, wealth_real=wealth * deflate, xirr=xirr)
        for wealth, xirr in zip(
            (out.apartment, out.market), constant.returns(case, out), strict=True
        )
    )
    return ConstantOut(
        apartment="x" if basis.first else "y",
        axes=[
            ConstantAxisOut(
                id=name,
                label=label,
                unit=unit,
                group=group,
                low=found.low,
                high=found.high,
                step=found.step,
                value=picked[name],
                plan=found.plan,
            )
            for name, (label, unit, group) in AXES.items()
            if (found := picked.axes.get(name)) is not None
        ],
        axis=axis,
        tax_base=case.against.taxes.base,
        x=apartment if basis.first else market,
        y=market if basis.first else apartment,
        spent=float(out.against_money.sum()),
        difference=sign * out.difference,
        difference_real=sign * out.difference * deflate,
        parts=[
            PartOut(key=key, label=PARTS[key], value=sign * value)
            for key, value in constant.parts(case, out).items()
            if abs(value) >= study.EQUAL
        ],
        plain=sign * constant.run(plain).difference,
        engine=sign * constant_data.engine_difference(basis, plain, macro),
        refinance_gain=None
        if case.refinance is None
        else sign * (out.difference - constant.run(replace(case, refinance=None)).difference),
        curve=[CurvePointOut(value=v, difference=sign * d) for v, d in curve.points],
        solutions=study.crossings(ranges),
        ranges=lead_ranges(ranges),
        warnings=list(dict.fromkeys([*warnings, *_notes(body, basis)])),
    )


@router.post("/planner/constant", response_model=ConstantOut)
def constant_rates(
    body: ConstantRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> ConstantOut:
    """The pair with every rate constant: the answer, its parts, and the answer along one input."""
    body = filled(body, planner)
    memo = MacroMemo(macro)
    try:
        spec, warnings, _ = scenario_spec(body, service, memo, universe)
        basis = constant_data.basis(spec, memo)
        picked = constant_data.pick(
            basis,
            {str(name): value for name, value in body.values.items()},
            base=None if body.tax_base is None else TaxBase(body.tax_base),
            refinance=body.refinance,
            surtax=body.surtax,
        )
        return _answer(body, basis, picked, memo, warnings)
    except PlanError as exc:
        raise compare_error(exc) from exc
