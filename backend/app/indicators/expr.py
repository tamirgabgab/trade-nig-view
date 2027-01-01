r"""Expression: one line drawn from a text of the expression language (NT3, ADR 0166).

The value at bar :math:`t` is the expression's (``app.analysis.expr_eval``, which documents every
function and its formula), computed by the registry's own indicators on the chart's bars: no
second implementation. A true/false expression is drawn as :math:`1` (true) and :math:`0`
(false), a gap where it is undecided. NaN during the expression's warm-up (its look-back less
one bar); a value at :math:`t` reads bars :math:`\le t` only.

Two indicators share it: **Expression** in its own pane and **Expression (on price)** on the
price scale. ``calendar`` and ``zone`` = ``auto`` take the chart symbol's exchange
(``for_symbol``), passed to the indicators inside (``calendar``, ``rvol``) and to ``days_to``.
A saved expression (``$name``) is written out before it gets here (the chart's settings do it
through ``/api/expressions/check``); hour and minute are NaN on daily bars.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from typing import TYPE_CHECKING

from app.analysis.expr import ExpressionError
from app.data.trading_calendar import CALENDARS
from app.indicators import calendar
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec, ParamValue
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.symbols import SymbolInfo

if TYPE_CHECKING:
    from app.analysis.expr_eval import Compiled, Context


def _eval():  # noqa: ANN202 - the module
    """``app.analysis.expr_eval``, imported on first use: it reads the catalog, which holds these
    two indicators."""
    from app.analysis import expr_eval  # noqa: PLC0415 - see above

    return expr_eval


DEFAULT = "close"


@lru_cache(maxsize=256)
def compiled(text: str) -> Compiled:
    """``text`` compiled for any bars (1m: hour and minute allowed; NaN on daily bars)."""
    if "$" in text:
        raise ExpressionError(
            text.index("$") + 1, "a saved expression ($name) is written out before it is drawn"
        )
    return _eval().compile_expression(text, Interval.MIN1)


def computed(spec_id: str, params: Mapping[str, ParamValue]) -> tuple[str, ...]:
    """The indicators that one computes: itself, or those of the Expression indicator's formula."""
    text = params.get("expression")
    return (spec_id,) if text is None else compiled(str(text)).indicators


def _bound(params: Params) -> dict[str, ParamValue]:
    """What the inner indicators take from the symbol: this one's calendar and zone."""
    return {k: params[k] for k in ("calendar", "zone") if params[k] != "auto"}


def context(frame: BarFrame, params: Params) -> Context:
    """What the expression reads on ``frame``: each inner indicator computed once."""
    own = _bound(params)
    done: dict[tuple[str, str], Mapping[str, FloatArray]] = {}

    def ind(spec_id: str, raw: Mapping[str, object]) -> Mapping[str, FloatArray]:
        spec = _eval().catalog.CATALOG[spec_id]
        names = {p.name for p in spec.params}
        bound = {k: v for k, v in own.items() if k in names and raw.get(k, "auto") == "auto"}
        asked = {**raw, **bound}
        key = (spec_id, repr(sorted(asked.items())))
        if key not in done:
            done[key] = spec.run(frame, asked)
        return done[key]

    cal = str(params["calendar"])
    return _eval().Context(frame, ind, "weekdays" if cal == "auto" else cal)


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    return {"value": compiled(str(params["expression"]))(context(frame, params))}


def for_symbol(params: dict[str, ParamValue], info: SymbolInfo) -> dict[str, ParamValue]:
    return calendar.for_symbol(params, info)


def _spec(spec_id: str, name: str, overlay: bool) -> IndicatorSpec:
    return IndicatorSpec(
        id=spec_id,
        version=1,
        name=name,
        short_name="Expr",
        category="structure",
        overlay=overlay,
        inputs=(),
        params=(
            ParamSpec("expression", "text", DEFAULT, "Expression"),
            ParamSpec(
                "calendar",
                "enum",
                "auto",
                "Calendar",
                options=("auto", *CALENDARS),
                option_labels=(
                    "By exchange",
                    "NYSE",
                    "TASE (weekdays)",
                    "Monday to Friday",
                    "Every day",
                ),
            ),
            ParamSpec(
                "zone",
                "enum",
                "auto",
                "Time zone",
                options=("auto", *calendar.ZONES),
                option_labels=("By exchange", "New York", "Jerusalem", "UTC"),
            ),
        ),
        outputs=(OutputSpec("value", "Value", "line", "#2962FF" if overlay else "#FF9800"),),
        warmup=lambda p: compiled(str(p["expression"])).lookback - 1,
        compute=compute,
        learn_slug="expression",
        description="Any expression of prices, indicators and functions as one line "
        "(true/false as 1/0).",
        lookback=lambda p: compiled(str(p["expression"])).history,
        for_symbol=for_symbol,
    )


SPEC = _spec("expr", "Expression", overlay=False)
PRICE_SPEC = _spec("expr_price", "Expression (on price)", overlay=True)
