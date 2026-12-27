"""What a hindsight search is asked (MX1, ADR 0279): the stocks, the deposits, how often one may
decide, the costs, the tax and where money waits; and the orders it answers with. Plain data:
``route.find`` answers a plan with orders, and ``replay.replay`` carries any orders out."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from app.planner.capital_gains import Rule
from app.planner.deposit_rules import Rates
from app.planner.deposits import Deposit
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
