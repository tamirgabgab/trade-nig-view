"""Claude explains a recommendation in words (AG7, ADR 0098), from the numbers its ticket shows.

**What is sent** (``facts``): the ticket's fields as the board shows them, by name: the action, the
order, the exits, the size, the position held, the forecast and its calibration (AG5), the
context and the out-of-sample evidence. **Never sent**: the symbol, its name, any date or time,
the holdout's return (ADR 0043), and the meta-label filter's line (its last refit learnt from the
holdout's trades too).

**Numbers come from the card only.** Claude writes each number as a placeholder, ``{p_up}``, which
the Agents view fills with the value as the card shows it; a digit anywhere else in the text, or a
placeholder that is not a fact, rejects the answer (one repair round, ``claude.checked``). So the
explanation cannot hold a number the card does not.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from functools import cache
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from app.agent.recommend import Ticket
    from app.api.evaluation import BoardCalibration

Fact = float | str | bool

#: Each fact a ticket may give, and what it is (the system prompt's legend). Numbers in the units
#: the card shows them; a fact the ticket does not have is left out.
LEGEND: dict[str, str] = {
    "action": "buy, sell_short, reverse (close, then enter the other side), close or hold",
    "side": "the side the ticket leaves the position on: long, short or flat",
    "reason": "why a close: exit (its exit rule), time (its time stop), opposite, session",
    "waiting": "true: the order was made at an earlier close and is still resting",
    "in_sample": "true: the last bar is within the data the model was chosen on",
    "provisional": "true: the last bar may still change (not final yet)",
    "close": "the last closed bar's close (price)",
    "order_kind": "market, limit, stop, stop_limit, limit_on_open or limit_on_close",
    "order_price": "a limit's limit or a stop's stop (price)",
    "order_limit": "a stop-limit's limit (price)",
    "time_in_force": "how long a priced order rests: day, bars or gtc",
    "order_bars": "with time_in_force bars: how many",
    "reference": "the entry's price the size and the exits are computed from",
    "stop": "the stop (price)",
    "target": "the target (price)",
    "second_target": "the second target, for what the first leaves (price)",
    "first_share": "the % of the units the first target closes",
    "trailing": "the trailing stop's level now (price)",
    "break_even": "the price that moves the stop to the entry",
    "time_stop_bars": "bars after which the position is closed",
    "capital": "the dollars the ticket is sized on (the board's over its count of tickets)",
    "units": "the entry's units",
    "value": "units times the reference price, dollars",
    "risk": "the dollars lost at the stop",
    "unsized": "true: the capital cannot size this entry",
    "held_side": "the position held: long or short",
    "entry_price": "the position's entry price",
    "held_bars": "bars since its entry",
    "held_change": "the last close against the entry, by its side, %",
    "horizon": "the bars ahead the forecast looks",
    "p_up": "the forecast's probability the close is higher after horizon bars, %",
    "expected": "the forecast's expected move over horizon bars, % (a log return)",
    "expected_value": "the expected value after costs, % (the side times expected, less costs)",
    "regime": "the market regime now: trend, random (a random walk) or reversion (mean reversion)",
    "volatility_percentile": "today's volatility against its history, percentile",
    "news_count": "headlines on the last closed bar",
    "news_unusual": "true: an unusual number of headlines",
    "news_ratio": "the headlines against the usual (a ratio)",
    "deflated_sharpe": "the model's out-of-sample Deflated Sharpe on this symbol (0 to 1)",
    "trials": "the configurations tried that it is deflated by",
    "beat": "true: out of sample, its net annual return was above buy-and-hold's",
    "track_bars": "its out-of-sample record, bars",
    "min_track_bars": "MinTRL: the bars its Sharpe needs to stand above its trials' best",
    "calibration_horizon": "the bars ahead the forecast's calibration checks",
    "calibration_n": "forecasts checked since the profile's live account started",
    "calibration_brier": "their Brier score (lower is better)",
    "calibration_brier_base": "the base rate's Brier score over the same",
    "history_n": "forecasts checked before the account started",
    "history_brier": "their Brier score",
    "history_brier_base": "the base rate's Brier score over them",
}

INTRO = """\
You explain one recommendation of ChartLab, a personal app whose saved trading models recommend \
orders on paper (nothing here trades real money). The user reads it beside the recommendation's \
card, which shows the same facts.

You get the card's facts as JSON. Explain in English, in at most 120 words of plain text, why the \
model recommends this: what its order and exits are, what the forecast, the context and the \
evidence say, and what speaks against it or makes it uncertain (a weak or uncalibrated forecast, \
a short record, a last bar within the data the model was chosen on, a bar not final yet). Explain; \
do not predict, promise or advise. Use only these facts: no outside knowledge of any market.

Write every number as its fact's name in braces, e.g. {p_up}: the app fills in the value as the \
card shows it. Never write a digit yourself, not even in a word ("two" is fine, "2" is not). A \
fact missing from the JSON is not known: do not mention it. Answer with the JSON object of the \
schema: `text`.

The facts:
"""

PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


class DraftText(BaseModel):
    """Claude's answer, as the schema it must follow (the explanation, or a review's text)."""

    model_config = ConfigDict(extra="forbid")

    text: str


def check_placeholders(
    text: str, facts: Mapping[str, object], limit: int = 2_000, where: str = "text"
) -> str:
    """``text`` if every number in it is a placeholder of a fact: a ``ValueError`` naming the
    first unknown placeholder or the first stray digit (Claude's answer is sent back once)."""
    if not text.strip():
        raise ValueError(f"{where}: empty")
    if len(text) > limit:
        raise ValueError(f"{where}: at most {limit} characters")
    unknown = sorted({k for k in PLACEHOLDER.findall(text) if k not in facts})
    if unknown:
        raise ValueError(f"{where}: {{{unknown[0]}}} is not one of the facts")
    stray = re.search(r"\d", PLACEHOLDER.sub("", text))
    if stray:
        at = stray.start()
        raise ValueError(
            f"{where}: a digit outside a placeholder near {text[max(at - 20, 0) : at + 20]!r}: "
            "write every number as {fact}"
        )
    return text


def facts(ticket: Ticket, calibration: BoardCalibration | None) -> dict[str, Fact]:
    """The ticket's facts as the card shows them (module docstring): no symbol, date, holdout or
    filter; a fact the ticket lacks is left out."""
    t = ticket
    out: dict[str, Fact | None] = {
        "action": t.action,
        "side": {1: "long", -1: "short"}.get(t.side, "flat"),
        "reason": t.reason or None,
        "in_sample": t.in_sample,
        "provisional": t.provisional,
        "close": t.close,
        "reference": t.reference,
        "unsized": t.unsized,
        "regime": t.regime,
        "volatility_percentile": t.volatility_percentile,
        "expected_value": t.expected_value,
    }
    if (o := t.order) is not None:
        out |= {
            "waiting": o.waiting,
            "order_kind": o.kind,
            "order_price": o.price,
            "order_limit": o.limit,
            "time_in_force": o.time_in_force,
            "order_bars": o.bars,
        }
    if (x := t.exits) is not None:
        out |= {
            "stop": x.stop,
            "target": x.target,
            "second_target": x.second_target,
            "first_share": x.first_share,
            "trailing": x.trailing,
            "break_even": x.break_even,
            "time_stop_bars": x.time_stop_bars,
        }
    if (s := t.size) is not None:
        out |= {"capital": s.capital, "units": s.units, "value": s.value, "risk": s.risk}
    if (h := t.held) is not None:
        out |= {
            "held_side": h.side,
            "entry_price": h.entry_price,
            "held_bars": h.bars,
            "held_change": 100 * h.change,
        }
    if (f := t.forecast) is not None:
        out |= {"horizon": f.horizon, "p_up": f.p_up, "expected": f.expected}
    if (n := t.news) is not None:
        out |= {"news_count": n.count, "news_unusual": n.unusual, "news_ratio": n.ratio}
    if (e := t.evidence) is not None:
        out |= {
            "deflated_sharpe": e.deflated_sharpe,
            "trials": e.trials,
            "beat": e.beat,
            "track_bars": e.track_bars,
            "min_track_bars": e.min_track_bars,
        }
    if calibration is not None and calibration.model is not None:
        out["calibration_horizon"] = calibration.horizon
        for prefix, c in (("calibration", calibration.forward), ("history", calibration.history)):
            if c.enough.ok:
                out |= {f"{prefix}_n": c.n, f"{prefix}_brier": c.brier}
                out[f"{prefix}_brier_base"] = c.brier_base
    return {k: v for k, v in out.items() if v is not None}


@cache
def system() -> str:
    """The cached block: the same for every request of this version of the app."""
    return INTRO + "\n".join(f"- {k}: {v}" for k, v in LEGEND.items())


@cache
def text_schema() -> dict[str, Any]:
    """``DraftText`` as structured output takes it."""
    from anthropic import transform_schema  # noqa: PLC0415 - the SDK adds ~1 s to the app's start

    return transform_schema(DraftText)
