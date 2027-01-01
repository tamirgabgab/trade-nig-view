"""The tool catalogue (XY7, ADR 0179): each read-only tool once, for the MCP server and the chat.

A tool is data: a name, the description the model reads, an input model (its JSON schema is the
tool's), one endpoint of the app's own API, the lists it cuts to ``limit``, the keys it drops and
the numbers it writes as the screen writes them. :func:`call` sends the one request through a
:data:`Send` (the app's ``TestClient`` in the tests, HTTP to 127.0.0.1:8000 in the MCP server, the
app in-process for the chat) and never computes a number: every value is the API's, at full
precision (one implementation, CLAUDE.md section 2).

**Read only.** Every endpoint is in :data:`ALLOWED` (the tools' and the two reads the display needs,
``GET /settings`` and ``GET /symbols``); a test calls each tool and finds ``app.db`` unchanged. The
POSTs that write a trial (``/backtest``, ``/setup-history``, ``/evaluate/luck``) are not tools: a
backtest is read from the saved runs. ``GET /calendar`` is asked without ``symbols``, which would
start a download of their events.

**Numbers** (ADR 0105): beside a dict's numbers, ``display`` holds them as the screen writes them
(``app.display.fmt``, with the saved Settings > Numbers and Currency and the symbol's tick).

**Size:** a tool with ``limit`` keeps that many rows of each list it cuts (the newest first where
the API has an order) and says how many it left out under ``cut``; :func:`render` cuts any answer
over :data:`MAX_CHARS` with a note.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Any, Literal, cast
from urllib.parse import quote, urlencode

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import display
from app.analysis.screen import FIELDS
from app.indicators.catalog import CATALOG
from app.models.bars import Interval
from app.models.screens import FieldId
from app.models.settings import AppSettings

Json = Any
#: ``(method, path and query under /api, JSON body)`` to ``(status, JSON answer)``.
Send = Callable[[str, str, Mapping[str, Any] | None], tuple[int, Json]]

#: An answer longer than this (characters of its JSON) is cut by :func:`render`.
MAX_CHARS = 100_000
#: The reads behind ``display``, not tools of their own.
HELPERS = frozenset({"GET /settings", "GET /symbols"})


class ToolError(Exception):
    """A tool's answer in one line: the app is down or slow, refused it, or the input is wrong."""


class NotRunningError(ToolError):
    """Nothing answers on the app's address (or it did not answer in time)."""


class ProblemError(ToolError):
    """The API refused the request (RFC 9457): its title and detail."""

    def __init__(self, status: int, body: Json) -> None:
        problem = cast("dict[str, Any]", body) if isinstance(body, dict) else {}
        title = str(problem.get("title") or f"HTTP {status}")
        detail = str(problem.get("detail") or "")
        errors = cast("list[dict[str, Any]]", problem.get("errors") or [])
        fields = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in errors)
        text = f"{title}: {detail}" if detail else title
        super().__init__(f"ChartLab refused it: {text}" + (f" ({fields})" if fields else ""))


class InputError(ToolError):
    """The tool's input is not valid (before anything is sent)."""


@dataclass(frozen=True, slots=True)
class Num:
    """How a number is written (``app.display.fmt``'s arguments); ``rate`` names the row's key of
    the day's shekels per dollar (a paper account's total)."""

    kind: display.Kind
    signed: bool = False
    currency: str = ""
    rate: str | None = None


Numbers = Mapping[str, Num]


@dataclass(frozen=True, slots=True)
class Tool:
    """One read of the app's API. Paths are dotted keys, ``*`` for every item; ``answer`` is the
    whole answer (``answer.bars``, ``answer.outputs.*``)."""

    name: str
    description: str
    params: type[BaseModel]
    endpoint: str
    #: The lists cut to ``limit``, and the end each keeps.
    cuts: Mapping[str, Literal["first", "last"]] = field(default_factory=dict[str, Any])
    drop: tuple[str, ...] = ()
    #: A key's number kind wherever it is met, or the kinds read off the request.
    numbers: Numbers | Callable[[BaseModel], Numbers] = field(default_factory=dict[str, Num])
    #: ``limit`` is the API's own query parameter (its newest rows), not cut here.
    api_limit: bool = False
    #: Query parameters every call sends (``settle=false``: the journal's read writes nothing).
    fixed: Mapping[str, str] = field(default_factory=dict[str, str])
    #: Where ``numbers`` apply (an indicator's ``outputs``, not its ``offsets`` of the same names).
    shown_at: str = "answer"

    @property
    def method(self) -> str:
        return self.endpoint.split(" ", 1)[0]

    def schema(self) -> dict[str, Any]:
        return self.params.model_json_schema()


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _limit(default: int, most: int) -> int:
    return Field(default, ge=1, le=most, description=f"Rows at most (default {default})")


Symbol = Annotated[str, Field(min_length=1, max_length=40, description="e.g. 'AAPL', '^GSPC'")]
Symbols = Annotated[list[Symbol], Field(min_length=1, max_length=50)]
PRICE = Num("price")
PERCENT = Num("percent", signed=True)
FRACTION = Num("fraction", signed=True)
SHEKELS = Num("money", currency="₪", rate="rate")
SIGNED_SHEKELS = Num("money", signed=True, currency="₪", rate="rate")
METRICS: Numbers = {
    "net_profit": Num("money", signed=True),
    "total_return": FRACTION,
    "buy_and_hold_return": FRACTION,
    "cagr": FRACTION,
    "volatility": Num("fraction"),
    "sharpe": Num("ratio"),
    "sortino": Num("ratio"),
    "max_drawdown": Num("fraction"),
    "calmar": Num("ratio"),
    "win_rate": Num("fraction"),
    "profit_factor": Num("ratio"),
    "expectancy": Num("money", signed=True),
    "avg_r": Num("ratio", signed=True),
    "exposure": Num("fraction"),
}
#: The screener's value kinds (``app.analysis.screen``) as the screen writes them.
_FIELD_KINDS: Mapping[str, Num] = {
    "price": PRICE,
    "pct": PERCENT,
    "volume": Num("volume"),
    "ratio": Num("ratio"),
    "count": Num("count"),
    "days": Num("number"),
}


class NoParams(_Params):
    pass


class QuotesParams(_Params):
    symbols: Symbols


class BarsParams(_Params):
    symbol: Symbol
    interval: Interval = Interval.D1
    limit: int = _limit(100, 500)


class IndicatorParams(_Params):
    symbol: Symbol
    id: str = Field(description="An indicator id of the chart's catalogue, e.g. 'rsi', 'sma'")
    interval: Interval = Interval.D1
    params: dict[str, float | int | str | bool] = Field(
        default_factory=dict[str, float | int | str | bool],
        description="The indicator's parameters by name; omitted ones take their defaults",
    )
    limit: int = _limit(100, 500)


class RunsParams(_Params):
    limit: int = _limit(20, 50)


class RunParams(_Params):
    run_id: int = Field(ge=1, description="A saved run's id (backtest_runs)")
    limit: int = _limit(20, 200)


class JournalParams(_Params):
    limit: int = _limit(50, 200)


class AlertsParams(_Params):
    limit: int = _limit(50, 200)


class ScreenParams(_Params):
    symbols: Symbols
    fields: Annotated[list[FieldId], Field(min_length=1)]


class CalendarParams(_Params):
    start: date
    end: date
    limit: int = _limit(100, 300)


class NewsParams(_Params):
    symbol: Symbol
    interval: Interval = Interval.D1
    limit: int = Field(20, ge=1, le=50, description="Bars with headlines at most (default 20)")


class PageParams(_Params):
    slug: str = Field(
        pattern=r"^[a-z0-9-]+$", description="A page's slug from learn_pages, e.g. 'rsi'"
    )


def _indicator_numbers(args: BaseModel) -> Numbers:
    """An overlay's outputs are prices (its symbol's tick), a pane's plain numbers."""
    a = cast("IndicatorParams", args)
    spec = CATALOG.get(a.id)
    kind = PRICE if spec is not None and spec.overlay else Num("number")
    return {} if spec is None else {o.name: kind for o in spec.outputs}


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            "watchlists",
            "The user's watchlists in ChartLab: each list's name, its sections and their symbols.",
            NoParams,
            "GET /watchlists",
        ),
        Tool(
            "quotes",
            "The latest price of each symbol: last, change from the previous close (change_pct "
            "in percent), the day's range and the 52-week range, the time (UTC s) and whether it "
            "is stale.",
            QuotesParams,
            "GET /quotes",
            drop=("answer.*.spark",),
            numbers={
                **dict.fromkeys(("last", "day_low", "day_high", "low_52w", "high_52w"), PRICE),
                "change": Num("price", signed=True),
                "change_pct": PERCENT,
            },
        ),
        Tool(
            "bars",
            "The newest OHLCV bars of a symbol on an interval (time: 'YYYY-MM-DD' for daily bars, "
            "UTC seconds intraday), with the data's source, staleness and warnings.",
            BarsParams,
            "GET /bars",
            numbers={
                **dict.fromkeys(("open", "high", "low", "close"), PRICE),
                "volume": Num("volume"),
            },
            api_limit=True,
        ),
        Tool(
            "indicator",
            "One indicator's values on a symbol's newest bars, as the chart computes them: time "
            "and each output (null during the warm-up). Indicator ids and params: learn_pages.",
            IndicatorParams,
            "POST /indicators/compute",
            cuts={"answer.time": "last", "answer.outputs.*": "last"},
            numbers=_indicator_numbers,
            shown_at="answer.outputs",
        ),
        Tool(
            "backtest_runs",
            "The saved backtest runs, newest first: id, when, name, kept, and a summary (symbol, "
            "interval, strategy, total return against buy-and-hold). Open one with backtest_run.",
            RunsParams,
            "GET /backtest/runs",
            cuts={"answer": "first"},
            numbers=METRICS,
        ),
        Tool(
            "backtest_run",
            "One saved backtest run as it was: its request, the strategy's and buy-and-hold's "
            "metrics, the drawdown periods, the months and the first trades (no equity curves).",
            RunParams,
            "GET /backtest/runs/{run_id}",
            cuts={"answer.response.trades": "first"},
            drop=(
                "answer.request.strategy.description",  # a saved model's names its holdout
                *(
                    f"answer.response.{k}"
                    for k in ("time", "equity", "buy_and_hold_equity", "days", "rolling")
                ),
            ),
            numbers=METRICS,
        ),
        Tool(
            "journal",
            "The decision journal: each decision (symbol, side, entry, stop, target, confidence, "
            "note), its outcome in R, and the calibration and lessons over all of them.",
            JournalParams,
            "GET /journal",
            cuts={"answer.entries": "first"},  # newest first
            numbers={
                **dict.fromkeys(("entry", "stop", "target", "fill_price", "exit_price"), PRICE),
                "r": Num("ratio", signed=True),
            },
            fixed={"settle": "false"},  # an outcome joined now is shown, not written
        ),
        Tool(
            "alerts",
            "The alerts and watchers (their rules, state and when they fired) and the newest "
            "lines of the fired log.",
            AlertsParams,
            "GET /alerts",
            cuts={"answer.alerts": "first", "answer.log": "first"},  # the log newest first
            drop=("answer.polled",),
        ),
        Tool(
            "screen_fields",
            "The screener's fields of each symbol on its last closed daily bar (price, change %, "
            "gap %, volume, the 52-week distances, ATR %, the volatility's percentile, the regime, "
            "the sector). 'pending' is true until first computed: ask again in a few seconds.",
            ScreenParams,
            "GET /screens/values",
            numbers={f: _FIELD_KINDS[d.kind] for f, d in FIELDS.items() if d.kind in _FIELD_KINDS},
        ),
        Tool(
            "calendar",
            "The events from start to end (inclusive) for the watchlists' symbols: the market's "
            "days off, the Bank of Israel's decisions, Israel's half-year tax dates, dividends, "
            "splits and earnings.",
            CalendarParams,
            "GET /calendar",
            cuts={"answer.events": "first"},
        ),
        Tool(
            "news",
            "A symbol's newest headlines by bar, with the unusual moves around them.",
            NewsParams,
            "GET /news",
            numbers={"move": PERCENT},
            api_limit=True,
        ),
        Tool(
            "paper_accounts",
            "The paper trading accounts (paper only, no real money): profile, status, capital, "
            "equity and the profit split into the trading and the dollar's move, in shekels.",
            NoParams,
            "GET /accounts",
            # Claude sees no holdout (ADR 0043); the versions' changes are the screen's (ADR 0332).
            drop=("answer.*.trend.holdout", "answer.*.changes"),
            numbers={  # as the account's screen: the capital at the start, the profit signed
                "capital": Num("money", currency="₪"),
                "equity": SHEKELS,
                **dict.fromkeys(("profit", "trading", "dollar"), SIGNED_SHEKELS),
            },
        ),
        Tool(
            "learn_pages",
            "The list of ChartLab's learn pages (indicators, statistics) and the user guide's "
            "chapters (slugs starting 'guide-'): slug and title.",
            NoParams,
            "GET /learn",
        ),
        Tool(
            "learn_page",
            "One learn page or user guide chapter as Markdown (math in LaTeX).",
            PageParams,
            "GET /learn/{slug}",
        ),
    )
}
ALLOWED = frozenset(t.endpoint for t in TOOLS.values()) | HELPERS


# The real portfolio (XY16): personal, so these tools exist only while Settings > Keys & privacy's
# switch is on (CLAUDE.md §10). Each reads; the plan is computed and returned, nothing is written.


class PortfolioPerformanceParams(_Params):
    account_id: int | None = Field(
        None, ge=1, description="One account (portfolio_accounts); omitted: every real account"
    )
    currency: Literal["ILS", "USD"] = "ILS"
    benchmark: str = Field("^SP500TR", max_length=32, description="'' for none")


class PortfolioPlanParams(_Params):
    dimension: Literal["holding", "asset_type", "sector", "currency", "account"] = Field(
        description="The dimension whose saved targets the plan rebalances to"
    )
    mode: Literal["new_money", "with_sales"] = "new_money"
    new_money: float = Field(0.0, ge=0, description="Shekels of new money (0: none)")
    account_id: int | None = Field(None, ge=1, description="The account the new money goes to")


class PortfolioSaleParams(_Params):
    account_id: int = Field(ge=1, description="The account's id (portfolio_accounts)")
    symbol: str = Field(description="A symbol the account holds")
    units: float | None = Field(None, gt=0, description="The units to sell, or give net")
    net: float | None = Field(
        None, gt=0, description="Or the shekels wanted after the fee and the tax"
    )
    price: float | None = Field(
        None, gt=0, description="In the holding's currency; null: the last close"
    )


#: Unsigned, as the Allocation tab writes them (formatFraction).
PORTFOLIO_SHARES: Numbers = dict.fromkeys(("weight", "target", "drift"), Num("fraction"))
PORTFOLIO: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            "portfolio_accounts",
            "The real portfolio's accounts (typed or imported by the user; no broker): each id, "
            "name, currency and kind.",
            NoParams,
            "GET /ledger/accounts",
        ),
        Tool(
            "portfolio_holdings",
            "The real portfolio's holdings: each account's units and first-in-first-out cost per "
            "symbol (in its currency and in shekels), its cash per currency and its funds' "
            "balances.",
            NoParams,
            "GET /ledger/holdings",
            drop=("answer.holdings.*.lots",),
            numbers={
                **dict.fromkeys(("cost", "average_cost", "amount"), Num("money")),
                **dict.fromkeys(("cost_ils", "average_cost_ils"), Num("money", currency="₪")),
            },
        ),
        Tool(
            "portfolio_transactions",
            "The real portfolio's transactions, newest first: day, account, kind, symbol, units, "
            "price, amount, fee and tax (without the user's notes).",
            NoParams,
            "GET /ledger/transactions",
            drop=("answer.*.note", "answer.*.import_id", "answer.*.as_imported"),
        ),
        Tool(
            "portfolio_performance",
            "The real portfolio's value by day, the money put in, and the time- and money-weighted "
            "returns by period against a benchmark.",
            PortfolioPerformanceParams,
            "GET /ledger/performance",
            drop=(
                "answer.days",
                "answer.value",
                "answer.invested",
                "answer.growth",
                "answer.benchmark_growth",
                "answer.falls",
                "answer.below_peak",
            ),
        ),
        Tool(
            "portfolio_allocation",
            "The real portfolio today by holding, asset type, sector, currency and account, in "
            "shekels, each group's weight against its target (fractions).",
            NoParams,
            "GET /ledger/allocation",
            numbers={
                "value": Num("money", currency="₪"),
                "total": Num("money", currency="₪"),
                "drift_value": Num("money", currency="₪"),
                **PORTFOLIO_SHARES,
            },
        ),
        Tool(
            "portfolio_risk",
            "The real portfolio's one-day VaR and ES (normal and historical, fractions of the "
            "covered value), each holding's part, what is left out, the rules with their numbers "
            "against their thresholds, the US assets in dollars against $60,000 (US estate tax; "
            "`checked` false: the country is the app's suggestion) and the idle cash.",
            NoParams,
            "GET /ledger/risk",
        ),
        Tool(
            "portfolio_income",
            "The real portfolio's dividends received by month, the announced ones on today's "
            "units, and the estimated capital-gains tax by year: what a loss is set against is "
            "`losses` (Settings > Tax), and what each security is to the tax is `securities` "
            "(`checked` false: the app's suggestion).",
            NoParams,
            "GET /ledger/income",
            fixed={"fetch": "false"},  # a read starts no download of the held symbols
        ),
        Tool(
            "portfolio_plan",
            "A rebalancing plan to the dimension's saved targets, in whole units with each "
            "account's fees and each sale's tax: a list to read, nothing is sent or written.",
            PortfolioPlanParams,
            "POST /ledger/plan",
        ),
        Tool(
            "portfolio_sale",
            "A sale of a holding tried out: its lots, its fee, what it adds to this year's tax "
            "and to next January's, and the shekels left; with net, the units that needs from "
            "every holding (a list, not advice). An estimate; nothing is sold or written.",
            PortfolioSaleParams,
            "POST /ledger/sale",
        ),
        Tool(
            "portfolio_year_end",
            "The holdings at a loss and what selling each whole one today would take off this "
            "year's tax, alone (`lines`) and together (`together`), the ones that save nothing "
            "with the reason, and the days left. `at_risk`: bought again near today, a loss the "
            "assessing officer may refuse. An estimate and a list, not advice; nothing is sold or "
            "written.",
            NoParams,
            "POST /ledger/year-end",
        ),
    )
}


def portfolio_on(send: Send) -> bool:
    """Settings > Keys & privacy's switch (XY16): whether the portfolio's tools exist now."""
    status, answer = send("GET", "/settings", None)
    if status >= 400:  # noqa: PLR2004 - HTTP's error range
        return False
    privacy = cast("dict[str, Any]", answer)["settings"].get("privacy", {})
    return privacy.get("portfolio_tools") is True


def listed(portfolio: bool) -> dict[str, Tool]:
    """The tools that exist: the portfolio's only with the switch on."""
    return {**TOOLS, **PORTFOLIO} if portfolio else dict(TOOLS)


_PATH = re.compile(r"\{(\w+)\}")


def request(tool: Tool, args: BaseModel) -> tuple[str, str, dict[str, Any] | None]:
    """The tool's one request: ``(method, path and query, body)``. ``symbols`` goes as the API's
    comma-separated text; ``limit`` only where the API takes it."""
    values = args.model_dump(mode="json", exclude_none=True)
    if not tool.api_limit:
        values.pop("limit", None)
    route = tool.endpoint.split(" ", 1)[1]
    names = _PATH.findall(route)
    url = route.format(**{n: quote(str(values.pop(n)), safe="") for n in names})
    if tool.method != "GET":
        return tool.method, url, values
    if isinstance(values.get("symbols"), list):
        values["symbols"] = ",".join(cast("list[str]", values["symbols"]))
    query = urlencode({**values, **tool.fixed}, doseq=True)
    return tool.method, url + (f"?{query}" if query else ""), None


def _found(node: Json, parts: list[str]) -> Iterator[tuple[Json, Any]]:
    """Each ``(container, key)`` the dotted ``parts`` reach in ``node``."""
    head, rest = parts[0], parts[1:]
    if head == "*":
        if isinstance(node, dict):
            keys: list[Any] = list(cast("dict[str, Any]", node))
        else:
            keys = list(range(len(cast("list[Any]", node)))) if isinstance(node, list) else []
    else:
        keys = [head] if isinstance(node, dict) and head in node else []
    for key in keys:
        if rest:
            yield from _found(node[key], rest)
        else:
            yield node, key


def _shape(tool: Tool, answer: Json, limit: int | None) -> dict[str, Any]:
    root: dict[str, Any] = {"answer": answer}
    for path in tool.drop:
        for container, key in list(_found(root, path.split("."))):
            del container[key]
    cut: list[str] = []
    for path, keep in tool.cuts.items():
        for container, key in _found(root, path.split(".")):
            rows = container[key]
            if limit is None or not isinstance(rows, list) or len(cast("list[Any]", rows)) <= limit:
                continue
            n = len(cast("list[Any]", rows))
            container[key] = rows[-limit:] if keep == "last" else rows[:limit]
            note = f"{path.removeprefix('answer.')}: {limit} of {n} kept (the {keep})"
            if note not in cut:  # one line for every output of an indicator
                cut.append(note)
    return {**root, "cut": cut} if cut else root


def _number(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _write(x: object, num: Num, decimals: int | None, rate: object) -> Json:
    if isinstance(x, list):
        return [_write(v, num, decimals, rate) for v in cast("list[Any]", x)]
    if x is not None and not _number(x):
        return None
    return display.fmt(
        cast("float | None", x),
        num.kind,
        signed=num.signed,
        currency=num.currency,
        decimals=decimals if num.kind == "price" else None,
        rate=cast("float", rate) if _number(rate) else None,
        brackets=num.rate is not None,
    )


def _display(node: Json, numbers: Numbers, ticks: Mapping[str, int], symbol: str | None) -> None:
    """Beside each dict's numbers (and lists of numbers), ``display`` as the screen writes them."""
    if isinstance(node, list):
        for item in cast("list[Any]", node):
            _display(item, numbers, ticks, symbol)
        return
    if not isinstance(node, dict):
        return
    row = cast("dict[str, Any]", node)
    # A row's symbol is its own or a part's (a journal entry's decision, beside its outcome).
    own = row.get("symbol")
    if not isinstance(own, str):
        parts = (
            cast("dict[str, Any]", v).get("symbol") for v in row.values() if isinstance(v, dict)
        )
        own = next((p for p in parts if isinstance(p, str)), None)
    symbol = own.upper() if own is not None else symbol
    decimals = ticks.get(symbol) if symbol is not None else None
    shown: dict[str, Json] = {}
    for key, value in cast("dict[str, object]", row).items():
        num = numbers.get(key)
        if num is not None and (_number(value) or isinstance(value, list)):
            rate = row.get(num.rate) if num.rate else None
            shown[key] = _write(cast("Json", value), num, decimals, rate)
        _display(value, numbers, ticks, symbol)
    if shown:
        if "display" in row:
            raise AssertionError(f"'display' is already a key of the answer: {sorted(row)}")
        row["display"] = shown


def _get(send: Send, url: str) -> Json:
    status, answer = send("GET", url, None)
    if status >= 400:  # noqa: PLR2004 - HTTP's error range
        raise ProblemError(status, answer)
    return answer


def call(name: str, arguments: Mapping[str, Any] | None, send: Send) -> dict[str, Any]:
    """Run tool ``name``: ``{"answer": the API's answer, shaped, "cut": what was left out}``."""
    tool = TOOLS.get(name)
    if tool is None and name in PORTFOLIO and portfolio_on(send):
        tool = PORTFOLIO[name]
    if tool is None:  # a portfolio tool with the switch off is no tool at all
        raise InputError(f"No tool {name!r}: the tools are {', '.join(TOOLS)}")
    try:
        args = tool.params.model_validate(dict(arguments or {}))
    except ValidationError as error:
        wrong = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
        raise InputError(f"{name}: {wrong}") from error
    method, url, body = request(tool, args)
    status, answer = send(method, url, body)
    if status >= 400:  # noqa: PLR2004 - HTTP's error range
        raise ProblemError(status, answer)
    limit = getattr(args, "limit", None)
    shaped = _shape(tool, answer, None if tool.api_limit else limit)
    numbers = tool.numbers(args) if callable(tool.numbers) else tool.numbers
    if numbers:
        display.use_settings(AppSettings.model_validate(_get(send, "/settings")["settings"]))
        ticks: dict[str, int] = {}
        if any(n.kind == "price" for n in numbers.values()):
            symbols = cast("list[dict[str, Any]]", _get(send, "/symbols"))
            ticks = {s["symbol"].upper(): s["decimals"] for s in symbols}
        asked = cast("str | None", getattr(args, "symbol", None))
        for container, key in _found(shaped, tool.shown_at.split(".")):
            _display(container[key], numbers, ticks, asked.upper() if asked else None)
    return shaped


def render(result: Json) -> str:
    """The result as JSON text for a model, cut past :data:`MAX_CHARS` with a note."""
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    if len(text) <= MAX_CHARS:
        return text
    return text[:MAX_CHARS] + (
        f"\n[cut: the answer is {len(text):,} characters, over {MAX_CHARS:,}; ask with a "
        "smaller limit]"
    )
