"""The ChartLab skills' shared helper (DT15, ADR 0136): standard library only.

Every skill is a thin script over the running app's own API at ``http://127.0.0.1:8000/api``, so it
answers with the screen's numbers (one implementation, CLAUDE.md section 2). This module holds what
they share:

- :class:`Api`: the HTTP calls, each named by a template ("GET /trade-plan") that the script
  declared in its ``ENDPOINTS``; a write goes out only with ``--yes`` (otherwise its request is
  printed and nothing is sent). A call outside the declared set raises before anything is sent.
- "The app is not running" in one line, and an RFC 9457 problem as its title and detail.
- :class:`Formatter`: the twin of ``app.display.fmt`` (ADR 0105, Settings > Numbers and Currency
  read from ``GET /settings``), so a number is written as the screen writes it. Display only: a
  value the API returned is never changed, only written.
- :func:`age`: a price's time and its age in minutes (the clock minus the API's time).
- :func:`screen_parts`: the saved Settings parts each request carries, as the screen sends them
  (DT-D1), so a skill and the screen ask the same question.

Tests replace :data:`SEND` with the app's own ``TestClient`` and :data:`NOW` with a fixed clock.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from decimal import (
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Context,
    Decimal,
)
from pathlib import Path
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener

BASE = "http://127.0.0.1:8000/api"
#: A History Run, the odds or a regime's bootstrap can take a while on long histories.
TIMEOUT_S = 600
NOT_RUNNING = (
    "ChartLab is not running at http://127.0.0.1:8000: start it (desktop shortcut, or "
    ".\\scripts\\dev.ps1) and ask again."
)
TIMED_OUT = (
    f"ChartLab did not answer within {TIMEOUT_S // 60} minutes: it is running but busy (a long "
    "history?). Ask again, or on fewer bars."
)
NOT_ADVICE = "Information from ChartLab's own numbers, not investment advice. Paper only."

Json = Any
Sender = Callable[[str, str, dict[str, Any] | None], tuple[int, Json]]


class NotRunningError(Exception):
    """Nothing answers on the app's address."""


class ProblemError(Exception):
    """The API refused the request (RFC 9457 problem+json)."""

    def __init__(self, status: int, body: Json) -> None:
        problem: dict[str, Any] = cast("dict[str, Any]", body) if isinstance(body, dict) else {}
        self.status = status
        self.title = str(problem.get("title") or f"HTTP {status}")
        self.detail = str(problem.get("detail") or "")
        # A validation error's fields (``app.errors._handle_validation``): each where and why.
        errors = cast("list[dict[str, Any]]", problem.get("errors") or [])
        fields = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in errors)
        text = f"{self.title}: {self.detail}" if self.detail else self.title
        super().__init__(f"{text} ({fields})" if fields else text)


class RefusedError(Exception):
    """The skill cannot go on (a missing input); the message says what to type."""


# Loopback only and never through a proxy: the app runs on this machine.
_OPENER = build_opener(ProxyHandler({}))


def _send(method: str, url: str, body: dict[str, Any] | None) -> tuple[int, Json]:
    data = None if body is None else json.dumps(body).encode()
    request = Request(url, data=data, method=method)  # noqa: S310 - http to 127.0.0.1 only
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with _OPENER.open(request, timeout=TIMEOUT_S) as response:
            raw = response.read()
            try:
                return response.status, json.loads(raw) if raw else None
            except ValueError as error:
                raise RefusedError(f"The answer at {BASE} is not ChartLab's (not JSON).") from error
    except HTTPError as error:
        raw = error.read()
        try:
            return error.code, json.loads(raw) if raw else None
        except ValueError:
            return error.code, None
    except TimeoutError as error:  # running, but slower than TIMEOUT_S
        raise RefusedError(TIMED_OUT) from error
    except (URLError, ConnectionError) as error:
        if isinstance(getattr(error, "reason", None), TimeoutError):
            raise RefusedError(TIMED_OUT) from error
        raise NotRunningError from error


#: The one HTTP function (method, URL under ``BASE``, JSON body): tests swap it.
SEND: list[Sender] = [_send]
#: The clock (UTC epoch seconds): tests fix it.
NOW: list[Callable[[], float]] = [time.time]


def _query(params: dict[str, Any]) -> str:
    def text(item: object) -> str:
        return "true" if item is True else "false" if item is False else str(item)

    return urlencode(
        [
            (key, text(item))
            for key, value in params.items()
            if value is not None
            for item in (cast("list[Any]", value) if isinstance(value, list | tuple) else [value])
        ]
    )


class Api:
    """The app's API, limited to the script's declared endpoints and writes."""

    def __init__(
        self, endpoints: Iterable[str], writes: Iterable[str] = (), yes: bool = False
    ) -> None:
        self.endpoints = frozenset(endpoints)
        self.writes = frozenset(writes)
        self.yes = yes
        #: Every answer, in order (``--json`` prints them as they are).
        self.responses: list[dict[str, Json]] = []
        self._settings: dict[str, Any] | None = None

    def settings(self) -> dict[str, Any]:
        """The saved Settings document (``GET /settings``), read once."""
        if self._settings is None:
            self._settings = cast("dict[str, Any]", self.call("GET /settings")["settings"])
        return self._settings

    def call(
        self,
        template: str,
        path: dict[str, str] | None = None,
        query: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Json:
        """``template`` ("GET /trade-plan", "PUT /alerts/{alert_id}") with its path values."""
        if template not in self.endpoints:
            raise AssertionError(f"{template} is not among the script's ENDPOINTS")
        method, route = template.split(" ", 1)
        if method != "GET" and template not in self.writes and template not in READ_POSTS:
            raise AssertionError(f"{template} writes but is not among the script's WRITES")
        url = route.format(**{k: quote(v, safe="") for k, v in (path or {}).items()})
        url = BASE + url + (f"?{_query(query)}" if query else "")
        status, answer = SEND[0](method, url, body)
        if status >= 400:  # noqa: PLR2004 - HTTP's error range
            raise ProblemError(status, answer)
        self.responses.append({"request": template, "path": path or {}, "response": answer})
        return answer

    def write(
        self, template: str, path: dict[str, str] | None = None, body: dict[str, Any] | None = None
    ) -> Json | None:
        """A write, sent only with ``--yes``; without it the request is printed (None back)."""
        if template not in self.writes:
            raise AssertionError(f"{template} is not among the script's WRITES")
        if not self.yes:
            method, route = template.split(" ", 1)
            url = route.format(**(path or {}))
            shown = "" if body is None else "\n" + json.dumps(body, indent=1, ensure_ascii=False)
            print(
                f"Nothing was sent. With --yes this sends {method} /api{url}{shown}\n"
                "Show the user this request and run again with --yes only after they say yes."
            )
            return None
        return self.call(template, path, body=body)


#: The POSTs that compute without keeping anything of the user's (a read with a body). A
#: History Run and a backtest also count a trial (DT1, B4), and a backtest is kept in Recent runs
#: (XY2, ADR 0173): their skills say so.
READ_POSTS = frozenset(
    {
        "POST /trade-plan/size",
        "POST /odds",
        "POST /setup-history",
        "POST /scan/orb",
        "POST /watchlist/screen",
        "POST /backtest",
        "POST /evaluate/luck",
        "POST /planner/market",
        "POST /planner/withdraw",
        "POST /planner/equity-plan",
    }
)


# --- Numbers, as the screen writes them (the twin of app.display.fmt) ---------------------------

MINUS = "\u2212"
_WIDE = Context(prec=400)
_MODES = {
    "halfExpand": ROUND_HALF_UP,
    "halfEven": ROUND_HALF_EVEN,
    "ceil": ROUND_CEILING,
    "floor": ROUND_FLOOR,
    "trunc": ROUND_DOWN,
}
_SEPARATORS = {"comma": ",", "space": "\u202f", "none": ""}
_COMPACT_FROM = {"off": math.inf, "10K": 1e4, "100K": 1e5, "1M": 1e6, "1B": 1e9}
_COMPACT_KINDS = ("money", "number", "quantity", "count")
_SUFFIXES = {12: "T", 9: "B", 6: "M", 3: "K", 0: ""}
_SHEKEL = ("₪", "ILS", "NIS")
_DOLLAR = ("$", "USD")
_EURO = ("€", "EUR")
_POUND = ("£", "GBP")
PENCE = "GBp"


def _round(value: Decimal, digits: int, mode: str) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-digits), rounding=mode, context=_WIDE)


def _compact(exact: Decimal, mode: str) -> tuple[Decimal, str]:
    power = next((p for p in (12, 9, 6, 3) if abs(exact) >= Decimal(10) ** p), 0)
    rounded = _round(exact.scaleb(-power), 2, mode)
    if abs(rounded) >= 1000 and power < 12:  # noqa: PLR2004 - a unit's 1000, the top unit
        power += 3
        rounded = _round(exact.scaleb(-power), 2, mode)
    return rounded, _SUFFIXES[power]


class Formatter:
    """``fmt(value, kind)`` with the app's Settings > Numbers and Currency (``GET /settings``)."""

    def __init__(self, settings: dict[str, Any]) -> None:
        self.numbers: dict[str, Any] = settings["numbers"]
        self.currency: dict[str, Any] = settings["currency"]

    def _money(self, body: str, currency: str) -> str:
        if currency == PENCE:
            return f"{body}p"
        c = self.currency
        signs = ((_SHEKEL, c["shekel"]), (_DOLLAR, c["dollar"]))
        signs += ((_EURO, c["euro"]), (_POUND, c["pound"]))
        sign = next((set_ for given, set_ in signs if currency in given), currency)
        if sign == "":
            return body
        if c["place"] == "after":
            return f"{body} {sign}"
        return f"{sign} {body}" if sign.isalpha() else f"{sign}{body}"

    def __call__(
        self,
        value: float | None,
        kind: str,
        *,
        signed: bool = False,
        currency: str = "",
        decimals: int | None = None,
        crypto: bool = False,
        rate: float | None = None,
        brackets: bool = False,
    ) -> str:
        """``value`` as the screen shows it; "—" when it is missing or not finite."""
        if (
            value is None
            or isinstance(value, bool)
            or not math.isfinite(value * 100 if kind == "fraction" else value)
        ):
            return "—"
        if kind == "money" and currency in _SHEKEL and rate is not None and rate > 0:
            shekels = self(value, kind, signed=signed, currency=currency)
            dollars = self(value / rate, kind, signed=signed, currency="$")
            main, other = (
                (dollars, shekels)
                if self.currency["home"] == "USD"
                else (
                    shekels,
                    dollars,
                )
            )
            return f"{main} ({other})" if brackets and self.currency["brackets"] else main
        n = self.numbers
        mode = _MODES[n["rounding"]]
        shown = value * 100 if kind == "fraction" else value
        exact = Decimal(repr(float(shown)))
        separator = _SEPARATORS[n["grouping"]]
        suffix = ""
        if value == 0 and n["zero"] == "bare":
            rounded, body = Decimal(0), "0"
        elif kind == "volume" or (
            kind in _COMPACT_KINDS and not crypto and abs(value) >= _COMPACT_FROM[n["compact"]]
        ):
            rounded, suffix = _compact(exact, mode)
            body = f"{abs(rounded).normalize():f}"
            if len(body.split(".")[0]) >= 5:  # noqa: PLR2004 - Intl groups a compact one from 5
                body = f"{abs(rounded).normalize():,f}".replace(",", separator)
        elif kind == "quantity" and crypto:
            digits = 3 - exact.adjusted() if exact != 0 else 0
            rounded = _round(exact, digits, mode)
            body = f"{abs(rounded).normalize():,f}".replace(",", separator)
        else:
            if kind == "price":
                fixed = n["price"] == "fixed"
                digits = n["price_digits"] if fixed else decimals if decimals is not None else 2
            elif kind == "count":
                digits = 0
            else:
                digits = n["digits"]["percent" if kind == "fraction" else kind]
            rounded = _round(exact, digits, mode)
            body = f"{abs(rounded):,.{digits}f}".replace(",", separator)
        unit = "%" if kind in ("percent", "fraction") else " bps" if kind == "bps" else ""
        text = f"{body}{suffix}{unit}"
        if kind == "money":
            text = self._money(text, currency)
        if rounded < 0:
            return f"({text})" if n["negative"] == "parens" else f"{MINUS}{text}"
        return f"+{text}" if signed and n["plus"] and rounded > 0 else text


def units(f: Formatter, value: float | None) -> str:
    """Units as the screen writes them (``unitsNumber``): whole ones as a count, else crypto's."""
    if value is not None and float(value).is_integer():
        return f(value, "count")
    return f(value, "quantity", crypto=True)


def formatter(api: Api) -> Formatter:
    """The formatter of the app's saved settings."""
    return Formatter(api.settings())


def ticks(api: Api) -> dict[str, int]:
    """Every listed symbol's price precision (its tick), by symbol and by display name."""
    out: dict[str, int] = {}
    for info in api.call("GET /symbols"):
        out[info["display"].upper()] = out[info["symbol"].upper()] = int(info["decimals"])
    return out


def decimals_of(api: Api, symbol: str) -> int | None:
    """The symbol's price precision (its tick) from ``GET /symbols``; None when not listed."""
    return ticks(api).get(symbol.upper())


# --- Times ---------------------------------------------------------------------------------------


def when(t: float | int | str | None) -> str:
    """A time the API gave (UTC epoch seconds, or a 'YYYY-MM-DD' bar day) as text, in UTC."""
    if t is None:
        return "—"
    if isinstance(t, str):
        return t
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M UTC")


def age(f: Formatter, t: float | int | str | None, stale: bool = False) -> str:
    """ "as of <time>, <n> min old": the clock minus the API's time (not a market number)."""
    if t is None:
        return "time unknown"
    if isinstance(t, str):
        if len(t) == len("YYYY-MM-DD"):  # a daily bar's day: its close, no clock time
            return f"the close of {t}" + (", stale" if stale else "")
        try:
            t = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return f"as of {t}" + (", stale" if stale else "")
    minutes = max(0, int((NOW[0]() - t) // 60))
    return f"as of {when(t)}, {f(minutes, 'count')} min old" + (", stale" if stale else "")


def age_s(f: Formatter, seconds: float | None) -> str:
    """An age the API gave in seconds, as whole minutes."""
    return "age unknown" if seconds is None else f"{f(seconds // 60, 'count')} min old"


def aged(f: Formatter, seconds: float | None) -> str:
    """An age the API gave in seconds with its clock time, for an answer that gives no time of
    its own: "as of <the clock minus the age>, <n> min old"."""
    return (
        "age unknown"
        if seconds is None
        else f"as of {when(NOW[0]() - seconds)}, {age_s(f, seconds)}"
    )


def fresh_quote(f: Formatter, fresh: dict[str, Any], decimals: int | None) -> str:
    """The Check tab's fresh price (``POST /trade-plan/size``'s ``fresh``) beside its own
    source and age."""
    return (
        f"{f(fresh['price'], 'price', decimals=decimals)} ({fresh['source'] or 'no source'}, "
        f"{aged(f, fresh['age_s'])}{'' if fresh['fresh'] else ', too old to use'})"
    )


# --- Output --------------------------------------------------------------------------------------


def table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    """A Markdown table ("—" for a missing cell); "None." without rows."""
    rows = list(rows)
    if not rows:
        return "None."
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        cells = ["—" if c is None or c == "" else str(c).replace("|", "/") for c in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def yes_no(flag: bool | None) -> str:
    return "—" if flag is None else "yes" if flag else "no"


# --- The Trade plan drawing ----------------------------------------------------------------------


def plan_arguments(parser: argparse.ArgumentParser, *, horizon: bool = True) -> None:
    """The inputs of a plan: the symbol, and what overrides its drawing."""
    parser.add_argument("symbol")
    if horizon:
        parser.add_argument("--interval", required=True, help="the bars, e.g. 5m or 1D")
        parser.add_argument("--h", type=int, required=True, help="the holding time in bars")
    parser.add_argument("--entry", type=float)
    parser.add_argument("--stop", type=float)
    parser.add_argument("--target", type=float)
    parser.add_argument("--time", help="the entry's bar: UTC seconds, or YYYY-MM-DD")


def size_arguments(parser: argparse.ArgumentParser) -> None:
    """The Check tab's own inputs."""
    parser.add_argument("--resting", action="store_true", help="a resting order (else now)")
    parser.add_argument("--account", help="a paper account's id (default: Settings' account)")


# --- The saved Settings parts each request carries, as the screen sends them (DT-D1) ------------

#: The screen's defaults that its requests leave out (``STORAGE_DEFAULTS.history_bars``,
#: ``CALCULATIONS_DEFAULTS.var_levels``).
HISTORY_BARS = 250_000
VAR_LEVELS = [0.9, 0.95, 0.99]
#: The History tab's form while no "my default" is saved (``SETUP_DEFAULTS``).
SETUP_FORM = {"setup": "orb", "minutes": 15, "cost_pct": 0.05, "slippage_bps": 0, "spread": "paid"}
#: Settings > Day trading > Setup history's defaults (``KNOB_DEFAULTS``): the screen falls back to
#: them when near_points is not below far_points (the backend allows them equal).
SETUP_KNOBS = {
    "recent_days_intraday": 60,
    "recent_days_daily": 365,
    "confidence": 0.95,
    "near_points": 5,
    "far_points": 15,
    "min_cell": 20,
    "neither_warn": 0.4,
}


def intraday(interval: str) -> bool:
    """The screen's ``isIntraday``: seconds, minutes or hours (``1M`` is a month)."""
    return interval.endswith(("s", "m", "h"))


def setup_form(settings: dict[str, Any]) -> dict[str, Any]:
    """The History tab's form: the saved "my default", else the app's."""
    return settings["my_defaults"]["setup_history"] or SETUP_FORM


def screen_parts(settings: dict[str, Any], request: str, interval: str = "1D") -> dict[str, Any]:
    """The parts of the saved Settings document (``GET /settings``) that the screen adds to
    ``request``'s body or query on ``interval``'s bars. The document is the backend's, already
    checked, so the screen's sanitizers keep it as it is; only their conversions are done here.

    - ``size``: Sizing and Pre-trade check as ``sizing`` and ``check`` (``useSizeCheck``).
    - ``setup-history``: the History form's costs (``setup_form``), Setup history as ``settings``,
      flat-by, Exit rules' percentiles / 100 as ``exit_quantiles``, the history limit
      (``SetupHistoryPanel``, ``withHistory``).
    - ``odds``: flat-by, Probabilities as ``settings``, What would change it as ``what_if``,
      Settings > Quant as ``quant`` (the residual source and the FDR, QB-D4), the history limit
      (``OddsPanel``, ``withHistory``).
    - ``session``: Same time of day on intraday bars: Session clock's ``k`` and flat-by, Setup
      history's intraday window as ``recent_days`` (``TradePlanPanel``, ``useTradePlan``).
    - ``alerts-plan``: Session clock's ``flat_by`` and ``flat_by_time`` as saved, Alerts' lead as
      ``lead_min`` (``AlertMyPlan``).
    - ``alert``: Alerts' ``rearm_pct``, for a rearm alert (``AlertForm``).
    - ``journal``: flat-by (``RecordDecision``).
    - ``journal-list``: Journal's ``bins``, ``min_bin``, ``min_brier`` and Setup history's
      ``confidence`` (``useJournal``).
    - ``news``: News' bars listed as ``limit`` (``useNews``).
    - ``orb``: Scan and Pre-trade check as ``scan`` and ``check`` (``useScan``).
    - ``risk``: Calculations' VaR levels as ``level``, only when not the default three
      (``useRisk``).

    Flat-by is Session clock's time when it is set to one, on intraday bars only (``flatByOf``);
    None is the close. The history limit is sent only when not the default (``withHistory``).
    """
    dt = settings["day_trading"]
    clock = dt["session_clock"]
    knobs = dt["setup_history"]
    if knobs["near_points"] > knobs["far_points"]:  # sanitizeKnobs: the pair falls back only
        pair = ("near_points", "far_points")
        knobs = knobs | {k: SETUP_KNOBS[k] for k in pair}
    flat_by = clock["flat_by_time"] if clock["flat_by"] == "time" and intraday(interval) else None
    bars = settings["storage"]["history_bars"]
    limit = {} if bars == HISTORY_BARS else {"history_limit": bars}
    form = setup_form(settings)
    exits = dt["exits"]
    levels = sorted(settings["calculations"]["var_levels"])
    parts: dict[str, dict[str, Any]] = {
        "size": {"sizing": dt["sizing"], "check": dt["check"]},
        "setup-history": {
            "cost_pct": form["cost_pct"],
            "slippage_bps": form["slippage_bps"],
            "spread": form["spread"],
            "settings": knobs,
            "flat_by": flat_by,
            "exit_quantiles": [exits["stop_mae_pct"] / 100, exits["target_mfe_pct"] / 100],
            **limit,
        },
        "odds": {
            "flat_by": flat_by,
            "settings": dt["probabilities"],
            "what_if": dt["why"],
            "quant": settings["quant"],
            **limit,
        },
        # The screen offers Same time of day on intraday bars only.
        "session": {
            "same_time": True,
            "k": clock["k"],
            "recent_days": knobs["recent_days_intraday"],
            "flat_by": flat_by,
        }
        if intraday(interval)
        else {},
        "alerts-plan": {
            "flat_by": clock["flat_by"],
            "flat_by_time": clock["flat_by_time"],
            "lead_min": dt["alerts"]["flat_by_lead_min"],
        },
        "alert": {"rearm_pct": dt["alerts"]["rearm_pct"]},
        "journal": {"flat_by": flat_by},
        # DT13's knobs only: the skill prints no lessons, so LP4's min_tag is left to its default.
        "journal-list": {
            **{k: v for k, v in dt["journal"].items() if k != "min_tag"},
            "confidence": knobs["confidence"],
        },
        "news": {"limit": dt["news"]["bars_listed"]},
        "orb": {"scan": dict(dt["scan"]), "check": dt["check"]},
        "risk": {} if levels == VAR_LEVELS else {"level": levels},
    }
    return parts[request]


def size_body(
    args: argparse.Namespace,
    plan: dict[str, Any],
    settings: dict[str, Any],
    *,
    trade: dict[str, Any] | None = None,
    odds_p: float | None = None,
) -> dict[str, Any]:
    """``POST /trade-plan/size``'s request, as the Check tab sends it before a History
    Run (no edge: no Kelly, the evidence ladder thin), with Settings' sizing and check; ``trade``
    is DT8's span (needs the drawing's width in bars), ``odds_p`` an Odds Run's on this drawing."""
    return {
        "symbol": args.symbol,
        "entry": plan["entry"],
        "stop": plan["stop"],
        "target": plan["target"],
        "immediate": not args.resting,
        "model": False,
        "account_id": args.account,
        "edge": None,
        **screen_parts(settings, "size"),
        "trade": trade,
        "odds_p": odds_p,
    }


def trade_span(args: argparse.Namespace, plan: dict[str, Any]) -> dict[str, Any]:
    """DT8's span of the drawn trade (``useTradeSpan``): its entry bar and its width in bars;
    no flat-by, as Same time of day starts off."""
    return {"interval": args.interval, "entry_time": plan["time"], "bars": args.h, "flat_by": None}


def plan_request(args: argparse.Namespace, plan: dict[str, Any]) -> dict[str, Any]:
    """The plan as the Trade plan's tabs send it: the symbol, the bars, the drawing, the horizon,
    no replay cursor."""
    keys = ("time", "entry", "target", "stop")
    return {
        "symbol": args.symbol,
        "interval": args.interval,
        "adjusted": True,
        **{k: plan[k] for k in keys},
        "h": args.h,
        "cursor": None,
    }


def form_setup(
    api: Api, args: argparse.Namespace, plan: dict[str, Any], decimals: int | None
) -> dict[str, Any] | None:
    """The History tab's setup as its form holds it, which the Odds tab and the journal send
    (``SetupHistoryPanel``, mounted with the Trade plan's tabs): the saved "my default" or the
    app's; an opening range on daily bars is the level at the entry on the symbol's tick; a
    strategy is the first of the catalog (saved, then Python files), none without one."""
    form = setup_form(api.settings())
    kind = "level" if form["setup"] == "orb" and not intraday(args.interval) else form["setup"]
    setup: dict[str, Any] = {
        "kind": kind,
        "minutes": form["minutes"],
        "level": None,
        "strategy": None,
    }
    if kind == "level":
        tick = 10 ** (2 if decimals is None else decimals)
        setup["level"] = math.floor(plan["entry"] * tick + 0.5) / tick  # Math.round
    elif kind == "strategy":
        catalog = api.call("GET /strategies")
        picked = [("saved", s["name"]) for s in catalog["saved"]]
        picked += [("python", f["module"]) for f in catalog["python"]]
        if not picked:
            return None
        setup["strategy"] = {"source": picked[0][0], "name": picked[0][1]}
    return setup


def odds_body(
    api: Api, args: argparse.Namespace, plan: dict[str, Any], decimals: int | None
) -> dict[str, Any]:
    """``POST /odds``'s request as the Odds tab sends it: the History tab's setup, a saved model
    only when typed, and Settings' parts."""
    return {
        **plan_request(args, plan),
        "setup": form_setup(api, args, plan, decimals),
        "meta_model": getattr(args, "meta_model", None),
        **screen_parts(api.settings(), "odds", args.interval),
    }


def drawn_plan(api: Api, args: argparse.Namespace) -> dict[str, Any]:
    """The entry, target, stop and entry time: the symbol's last visible Trade plan drawing
    (``GET /drawings/{symbol}``, read only), each overridden by a typed value."""
    plan: dict[str, Any] = {}
    document = api.call("GET /drawings/{symbol}", {"symbol": args.symbol})
    plans = [d for d in document["drawings"] if d["type"] == "trade_plan" and not d["hidden"]]
    if plans:
        entry, target, stop = plans[-1]["points"][:3]
        plan = {
            "time": entry["time"],
            "entry": entry["price"],
            "target": target["price"],
            "stop": stop["price"],
        }
    typed = [k for k in ("time", "entry", "target", "stop") if getattr(args, k) is not None]
    for key in typed:
        plan[key] = bar_time(args.time) if key == "time" else getattr(args, key)
    missing = [k for k in ("time", "entry", "target", "stop") if plan.get(k) is None]
    if missing:
        raise RefusedError(
            f"No Trade plan drawing on {args.symbol}: draw one on the chart, or type "
            + ", ".join(f"--{k}" for k in missing)
            + "."
        )
    if not plans or len(typed) == len(("time", "entry", "target", "stop")):
        plan["source"] = "typed values"
    else:
        plan["source"] = "the drawing" + (f" (typed: {', '.join(typed)})" if typed else "")
    return plan


def bar_time(text: str) -> int:
    """A typed bar time: UTC seconds, or a daily bar's day (its UTC midnight, as the chart's)."""
    if text.isdigit():
        return int(text)
    try:
        return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())
    except ValueError as error:
        raise RefusedError(f"--time {text!r}: type UTC seconds or YYYY-MM-DD.") from error


def plan_summary(f: Formatter, s: dict[str, Any]) -> str:
    """The Trade plan's ``PlanSummary`` as its card shows it."""
    low, high = (s["p_target_bounds"] + [None, None])[:2]
    rows = [
        ("P(the entry fills within h bars)", f(s["p_fill"], "fraction")),
        ("P(target first), filled", f(s["p_target"], "fraction")),
        (
            "  two-level bars to the stop, to the target",
            f"{f(low, 'fraction')}, {f(high, 'fraction')}",
        ),
        ("P(stop first), filled", f(s["p_stop"], "fraction")),
        ("P(neither by the h-th bar), filled", f(s["p_neither"], "fraction")),
        ("E[R] given the fill", f(s["ev_r"], "ratio", signed=True)),
        ("E[return] given the fill", f(s["ev_return"], "fraction", signed=True)),
        ("Mean R when stopped", f(s["loss_r"], "ratio", signed=True)),
        ("Kelly f* (of capital at risk)", f(s["kelly"], "fraction")),
        ("Mean bars to the exit", f(s["bars"], "number")),
        ("Historical paths", f(s["paths"], "count")),
    ]
    return table(["", "Value"], rows)


def watchlist_symbols(api: Api, name: str | None) -> tuple[str, list[str]]:
    """A saved watchlist's symbols, each once, in its order (the newest list when unnamed)."""
    lists = api.call("GET /watchlists")["watchlists"]
    chosen = next((w for w in lists if name is None or w["name"] == name), None)
    if chosen is None:
        names = ", ".join(w["name"] for w in lists)
        raise RefusedError(f"No watchlist named {name!r}. Saved: {names or 'none'}.")
    symbols = [s for section in chosen["sections"] for s in section["symbols"]]
    return chosen["name"], list(dict.fromkeys(symbols))


def json_arg(text: str) -> Any:  # noqa: ANN401 - a request of any schema
    """A request typed as JSON, or the path of a file holding it."""
    try:
        return json.loads(
            text if text.lstrip().startswith(("{", "[")) else Path(text).read_text("utf-8")
        )
    except (ValueError, OSError) as error:
        raise RefusedError(f"--body is neither JSON nor a readable JSON file: {error}") from error


def strategy_of(api: Api, name: str, profile: str) -> dict[str, Any]:
    """A strategy as the Strategy tab sends it: a saved one or an example by its name, or a
    Python file in ``strategies/`` by its module with its parameters' defaults (``profile``)."""
    catalog = api.call("GET /strategies")
    if any(s["name"] == name for s in catalog["saved"]):
        return api.call("GET /strategies/{name}", {"name": name})["strategy"]
    for example in catalog["examples"]:
        if example["name"] == name:
            return example["strategy"]
    for file in catalog["python"]:
        if file["module"] == name:
            return {
                "kind": "python",
                "profile": profile,
                "module": file["module"],
                "description": file["description"],
                "params": {p["name"]: p["default"] for p in file["params"]},
            }
    known = [s["name"] for s in catalog["saved"]] + [e["name"] for e in catalog["examples"]]
    known += [f["module"] for f in catalog["python"]]
    raise RefusedError(f"No strategy named {name!r}. Known: {', '.join(known) or 'none'}.")


# --- The script's frame --------------------------------------------------------------------------


def parser(description: str, *, writes: bool = False) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--json", action="store_true", help="print the API's answers as they are")
    if writes:
        p.add_argument("--yes", action="store_true", help="send the write (the user said yes)")
    return p


def main(
    p: argparse.ArgumentParser,
    run: Callable[[argparse.Namespace, Api], list[str]],
    endpoints: Iterable[str],
    writes: Iterable[str] = (),
    argv: list[str] | None = None,
) -> int:
    """Parse, run, print: 0 done, 1 refused by the API or a missing input, 3 the app is down."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)  # a console's TextIOWrapper
    if reconfigure is not None:
        reconfigure(encoding="utf-8")  # the minus, the shekel, on Windows too
    args = p.parse_args(argv)
    api = Api(endpoints, writes, yes=getattr(args, "yes", False))
    try:
        lines = run(args, api)
    except NotRunningError:
        print(NOT_RUNNING)
        return 3
    except ProblemError as problem:
        print(f"ChartLab refused it: {problem}")
        return 1
    except RefusedError as refused:
        print(str(refused))
        return 1
    if args.json:
        print(json.dumps(api.responses, indent=1, ensure_ascii=False))
    else:
        print("\n".join(lines))
    return 0
