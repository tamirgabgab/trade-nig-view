"""The system prompt of the strategy assistant (C1, ADR 0039; the rules part also C3's, ADR 0043).

The guide (the strategy model, the profiles, the indicators, the Python contract as
``python_loader`` states it) and the universe's symbols, sent as one block the API caches (prompt
caching). The request's own context (the chart, today) goes in the user turn, after it.
"""

from __future__ import annotations

from functools import cache

from app.backtest import python_loader
from app.backtest.profiles import PROFILES
from app.data.universe import Universe
from app.indicators.benchmark import benchmark_param
from app.indicators.catalog import CATALOG
from app.indicators.registry import ParamSpec

GUIDE = """\
You turn a trader's description into a strategy for ChartLab, a personal app that backtests \
strategies on past data. It is paper research: nothing here trades real money.

Answer with the JSON object of the schema:
- understood: what you understood the strategy to be, in the language the user wrote in.
- assumptions: each choice the text left open and you made (lengths, thresholds, exits, the \
profile, the dates), in that language. Prefer the indicators' defaults when the text names none.
- questions: what the user should settle before trusting the result, in that language; empty \
when nothing is open.
- name: a short name to save the strategy under (at most 60 characters, no slashes).
- rules: the strategy as rules (below), or null when rules cannot express it.
- python: only when rules cannot express it, a Python file (below); else null. Give exactly one of \
rules and python.
- run: the symbol, decision interval and first and last dates to test on; null for each one the \
text does not name (the chart's symbol, the profile's default interval, the whole history).

A later message may correct your answer: change what it asks for, keep the rest.

"""

#: The strategy model, the profiles and the indicators: shared by C1 and the ideas of C3.
RULES = """\
## Rules
- The app decides at a bar's close and fills at the next bar's open. A value at bar t uses bars up \
to t only: never write a rule that needs a later bar.
- A side (long, short) enters when any of its entry groups holds; a group holds when all of its \
conditions hold. Exit groups work the same way. Filters gate the entries of both sides (not the \
exits). Both sides may trade; leave a side without entries when the text speaks of one side only. \
Give at least one entry group.
- A condition is left, op, right. An operand is one of: {indicator, output} (an index into \
`indicators` and one of that indicator's outputs), {price} (open, high, low or close), {value} \
(a number) or {values} (a set of numbers, only on the right of `in`). `ago` = k reads a price or \
an indicator k bars earlier ("RSI below its value 5 bars ago"); it is 0 for numbers.
- op: gt, lt, crosses_above / crosses_below (below or equal on the previous bar and above on this \
one, or the mirror), eq (equal, for whole numbers such as the calendar's), in (one of the set).
- indicators: each {id, params, interval}. params lists only the parameters that differ from the \
defaults, as name and value pairs. interval null means the decision bars; else one of the \
profile's context intervals, whose value reaches a decision bar once its own bar has closed.
- Fills: a side's entry_fill and exit_fill are next_open (the default). They may be open or close \
(this bar's open or close: "buy on Monday at the open, sell on Wednesday at the close") only when \
every operand of those rules is the calendar indicator or a number; for entries the filters too. \
Rules that read a price or any other indicator are known at the close only: next_open.
- exits: on_opposite (leave when the other side's entry fires; default true), stop, target and \
trailing ({kind: percent or atr, value}: percent of the entry price, or ATR multiples of \
atr_length bars), time_stop_bars (leave after that many bars held).
- max_trades: the trade cap per the profile's period; null keeps the profile's default.
- sizing: {kind, value, var_cap}, never more than the equity: equity (value % of the equity; 100, \
the default, is all of it), units (value units), money (value in the symbol's currency), risk \
(the units that lose value % of the equity at exits.stop; needs a stop) or volatility (value % a \
year of target volatility over the forecast's); var_cap caps the position's one-bar 99% VaR at \
that % of the equity (null: none). Keep the default unless the text speaks of position size. \
forecast (a volatility size only) stays har, the forecast from the daily bars; har_rv, the \
forecast from the realized variance of the 5m bars, only when the text asks for realized \
volatility on the daily bars of a US stock or ETF.
- The calendar indicator (id calendar) gives weekday (Monday = 1 ... Sunday = 7), day (of the \
month), month (1 to 12), hour and minute (intraday bars only, the exchange's time zone by \
default), trading_day (1 on the month's first trading day) and trading_days_left (0 on its last).

## Profiles
{profiles}

## Indicators (id: parameters with defaults and ranges; outputs)
{indicators}"""

PYTHON = """

## Python files (only when rules cannot express the strategy)
The file is saved to strategies/<module>.py only after the user has read it, and it runs inside \
the app without a sandbox: use numpy on `bars`, `params` and `ind` only. No other imports, no \
files, no network, no subprocesses, no eval or exec. Its contract:

{contract}"""


BENCHMARKS = benchmark_param()


def _param(p: ParamSpec) -> str:
    default = str(p.default).lower() if isinstance(p.default, bool) else p.default
    text = f"{p.name}={default}"
    if p.options == BENCHMARKS.options:  # the universe: no symbol names (reviews send none)
        return f"{text} (auto | a symbol of the universe)"
    if p.options:
        return f"{text} ({' | '.join(p.options)})"
    if p.min is not None and p.max is not None:
        return f"{text} [{p.min:g}..{p.max:g}]"
    return text


@cache
def rules() -> str:
    """The strategy model, the profiles and the indicators of this version of the app."""
    profiles = "\n".join(
        f"- {p.id} ({p.label}): {p.description} Decision intervals "
        f"{', '.join(p.decision_intervals)} (the first is the default); context intervals "
        f"{', '.join(p.context_intervals) or 'none'}; trade cap {p.default_max_trades} a "
        f"{p.cap_period}; {'holds overnight' if p.overnight else 'flat at the session close'}."
        for p in PROFILES.values()
    )
    indicators = "\n".join(
        f"- {s.id} ({s.name}): {', '.join(_param(p) for p in s.params) or 'no parameters'}; "
        f"outputs {', '.join(o.name for o in s.outputs)}"
        + ("; intraday bars only" if s.intraday_only else "")
        for s in CATALOG.values()
    )
    # Not str.format: the guide's own braces ({price}, ...) are text.
    return RULES.replace("{profiles}", profiles).replace("{indicators}", indicators)


@cache
def guide() -> str:
    """The cached block of C1: the same for every request of this version of the app."""
    contract = python_loader.__doc__ or ""  # the contract, as the loader states it
    return GUIDE + rules() + PYTHON.replace("{contract}", contract)


def symbols(universe: Universe) -> str:
    """The symbols a run may name."""
    return "## Symbols (symbol: display name, name, exchange)\n" + "\n".join(
        f"- {s.symbol}: {s.display}, {s.name}, {s.exchange}" for s in universe.symbols
    )
