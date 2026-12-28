"""What a hindsight search is asked (MX1, ADR 0279): the stocks, the deposits, how often one may
decide, the costs, the tax and where money waits; and the orders it answers with. Plain data:
``route.find`` answers a plan with orders, and ``replay.replay`` carries any orders out."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Literal

from app.planner.capital_gains import Rule
from app.planner.deposit_rules import Rates
from app.planner.deposits import Deposit
from app.planner.equity_rules import SURTAX_CAPITAL_RATE, SURTAX_RATE
from app.planner.market import AssetData, Fees, Taxes

#: The commissions a new plan opens with (the user's, 2026-12-27): 0.08% to buy, 0.06% to sell.
FEES = Fees(buy=0.0008, sell=0.0006)
#: The place of cash beside the plan's stocks: the last row of an array of them.
CASH = -1
#: What cash earns a year unless said otherwise: nothing (the user's, 2026-12-27).
CASH_RATE = 0.0
#: A deposit's interest, not linked (``capital_gains.RULES``, "interest").
DEPOSIT_TAX = 0.15

#: Why a money-market fund is taxed as a security, on its real gain when the base is the law's.
FUND_RULE = Rule(
    "fund_unit",
    "A unit of a mutual fund is a security, and an individual's real capital gain on it is taxed "
    "at no more than 25%",
    "The Income Tax Ordinance, sections 88 ('security') and 91(b)(1), the National Insurance "
    "Institute's copy",
    "https://www.btl.gov.il/Laws1/02_0103_000000.pdf",
    "2026-12-27",
)


@dataclass(frozen=True, slots=True)
class Rhythm:
    """How often one may decide, besides the plan's first day, which always counts."""

    #: Months between two decisions (0: the first day only).
    every: int = 12
    #: The calendar month one of them falls in, on its first trading day (1: January); None: they
    #: are counted from the plan's first day.
    month: int | None = 1
    #: On every deposit's day too.
    deposits: bool = False


@dataclass(frozen=True, slots=True)
class Cash:
    """Where money waits: a money-market fund, a security like the others with no commission, or a
    bank deposit."""

    #: A year, before tax: a number, or a rate for each day (the Bank of Israel's as it was).
    rate: float | Rates = CASH_RATE
    #: A bank deposit: ``DEPOSIT_TAX`` of its nominal interest. Off, a fund: the plan's own tax.
    deposit: bool = False
    #: The account's management fee is taken from it too.
    managed: bool = True
    #: It may not step out of a fee that is more than it earns, and falls (a study fund's, MX9).
    locked: bool = False


#: How the money is split: all of it in the best stock; a share of each stock inside a range, which
#: the search picks; shares given; or the best fixed shares, which the search finds.
Split = Literal["one", "range", "fixed", "best"]
#: What keeps the shares. At a purchase alone (then each stock drifts); with new money, which goes
#: to what is under its share, and nothing is sold; on every switch day, by selling and buying; or
#: on one where some share is off by more than the band.
Keep = Literal["purchase", "money", "always", "band"]
#: The kinds of limit two of which may not go together (``search.CLASHES``).
Limit = Literal[
    "switches", "stocks", "standing", "apart", "invested", "holding", "range", "least", "kept",
    "shares",
]  # fmt: skip


@dataclass(frozen=True, slots=True)
class Limits:
    """What the choice is held to (MX4, ADR 0283). Nothing unless said: the most there is."""

    split: Split = "one"
    #: Each stock's least and most share, by the plan's order (``range``), or its share, in
    #: ``least`` (``fixed``). What they leave is in cash.
    least: tuple[float, ...] = ()
    most: tuple[float, ...] = ()
    #: A range is of each purchase, or (``always``) of the whole account on every switch day.
    keep: Keep = "money"
    band: float = 0.05
    #: The most times the whole account is sold to go elsewhere (None: no limit).
    switches: int | None = None
    #: The most different stocks in the whole plan (0: no limit).
    stocks: int = 0
    #: What is deposited between two buying days buys at once the stock its last one chose for it.
    standing: bool = False
    #: Months at least between two days of trade, which are then any (0: the plan's rhythms).
    apart: int = 0
    #: No waiting in cash once one may buy.
    invested: bool = False

    @property
    def any(self) -> bool:
        """Whether something is limited."""
        return self != Limits(keep=self.keep, band=self.band)


@dataclass(frozen=True, slots=True)
class Surtax:
    r"""The surtax (section 121B, MX9, ADR 0288): with :math:`W` the year's income from elsewhere,
    :math:`H` its threshold and :math:`K` what the plan made in it from capital, it adds

    .. math:: s\,[(W + K - H)^+ - (W - H)^+] + s_K\,(K - H)^+

    as ``income_tax.year_tax`` has it."""

    #: Of each calendar year of the plan, in its own shekels.
    income: Mapping[int, float]
    threshold: Mapping[int, float]
    rate: float = SURTAX_RATE
    capital_rate: float = SURTAX_CAPITAL_RATE

    def of(self, year: int, capital: float) -> float:
        """What ``capital`` income adds to the surtax of ``year``."""
        room = self.threshold[year] - self.income[year]
        above = max(capital - room, 0.0) - max(-room, 0.0)
        return self.rate * above + self.capital_rate * max(capital - self.threshold[year], 0.0)


@dataclass(frozen=True, slots=True)
class Plan:
    assets: Sequence[AssetData]
    deposits: Sequence[Deposit]
    end: date
    buy: Rhythm = Rhythm()
    switch: Rhythm = Rhythm()
    #: The flat monthly fee, like the two below it, ties every shekel to the others: the search
    #: leaves it out and the replay counts it.
    fees: Fees = FEES
    #: The least a purchase or a sale costs, in the stock's own currency.
    least_commission: float = 0.0
    #: Whole shares only, of today's size (a price before a split is per today's share).
    whole_shares: bool = False
    #: Of every sum moved between shekels and dollars. Between two dollar stocks nothing is moved.
    conversion: float = 0.0
    #: The rates and the base are read; each sale is taxed on its day, by itself.
    taxes: Taxes = field(default_factory=Taxes)
    cash: Cash = Cash()
    #: The least and the most a stock is held, in months (0: no limit). The end sells whatever is
    #: held, however short.
    least_months: int = 0
    most_months: int = 0
    limits: Limits = Limits()
    #: The days the rhythms go by once ``deposits`` are put in otherwise (``moved``): counted from
    #: the first of them, and decided on with each. Empty: the deposits' own.
    own_days: tuple[date, ...] = ()
    #: On what the year made. It ties every sale of a year to the others: the search leaves it out,
    #: as it does the flat fee, and the replay counts it.
    surtax: Surtax | None = None

    @property
    def switching(self) -> bool:
        """A stock may be sold before the end."""
        return self.switch.every > 0 or self.switch.deposits

    def moved(self, deposits: Sequence[Deposit]) -> Plan:
        """The plan with its money put in otherwise: it decides on the days it did."""
        own = self.own_days or tuple(d.day for d in self.deposits)
        return replace(self, deposits=deposits, own_days=own)


@dataclass(frozen=True, slots=True)
class Order:
    """On ``day``, after its sales, ``share`` of the money in hand goes into ``asset`` until the
    day ``until``. Into ``CASH`` it waits there, out of reach of the orders before that day."""

    day: int
    asset: int
    until: int
    #: Of the dollars a sale of that day left, not of the shekels. Dollars with no order are
    #: turned into shekels first.
    dollars: bool = False
    share: float = 1.0


@dataclass(frozen=True, slots=True)
class Target:
    """On ``day``, after its sales, the money in hand goes to the stocks that are under their share
    of the account; with ``sell`` what is over its share is sold for it first."""

    day: int
    #: By stock, cash last; they add up to 1.
    weights: tuple[float, ...]
    sell: bool = False
    #: Sell only when some share is off by more than this.
    band: float = 0.0
    #: Its cash is only waiting: the next purchase may use it.
    waits: bool = False
