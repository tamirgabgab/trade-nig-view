"""The Equity tab's and the chart's Equity compare defaults (DEF9, ADR 0137): one constant each.

Every default is the value before DEF9, so a plan or a run that names none reads as before.
Settings > Equity fills a new plan's forms and a chart's panel when it first opens; a request
that sends no worlds, seed, block or assumed CPI takes Settings' (``app.api.equity_plan``,
``app.api.equity_worlds``); a run returns what it used.

* **The base**: the salary's growth, National Insurance on the work part, what a lot's cost is
  linked to until its sale (the share's currency, or the CPI; ES7, ADR 0275) and the index (the
  credit points are ``app.planner.income_tax.DEFAULT_POINTS``); the plans start ``START_YEARS_BACK``
  years before this year, in ``START_MONTH``. The salary is at most ``SALARY_MAX`` a month.
* **ESPP and RSU**: the terms and the sale (the 24 months and the $25,000 are law,
  ``app.planner.equity_rules``). The ESPP's discount and offering are also the chart panel's
  discount and lookback (the ``espp_price`` indicator keeps its own registry defaults).
* **Worlds**: the worlds, the seed and the block have the Planner's values
  (``app.models.planner``) but their own settings; the years and the model's stock.
* **The assumed CPI** moves the tax tables of the years after the known ones (2 % a year), for an
  Equity plan and the tax table; a world moves them by its own CPI.
* **The chart's panel**: the rates are the law's (``CAPITAL_RATE``, ``TOP_RATE``) as percents, and
  the Sweep's range, step, holding and metric.
"""

from __future__ import annotations

from typing import Literal

GROWTH_PCT = 0.0
INSURANCE = True
INDEX_SYMBOL = "SPY"
SALARY_MAX = 1_000_000.0
START_YEARS_BACK = 5
START_MONTH = 1

Linkage = Literal["currency", "cpi"]
LINKAGE: Linkage = "currency"

Leftover = Literal["carry", "fraction", "refund"]
Track = Literal["102", "3i"]
PeriodStart = Literal["purchase", "offering"]
Sale = Literal["quick", "capital", "hold", "keep"]
GrantIn = Literal["value", "shares"]
VestEvery = Literal[1, 3, 12]

CONTRIBUTION_PCT = 15.0
DISCOUNT_PCT = 15.0
OFFERING_MONTHS = 6
LIMIT = True
LEFTOVER: Leftover = "carry"
TRACK: Track = "102"
PERIOD_START: PeriodStart = "purchase"
SALE: Sale = "capital"
HOLD_YEARS = 3

GRANT = 10_000.0
GRANT_IN: GrantIn = "value"
GRANTS = 5
VEST_YEARS = 4
CLIFF_MONTHS = 12
VEST_EVERY: VestEvery = 3

WorldsMode = Literal["history", "simulate"]
WorldsMethod = Literal["bootstrap", "model"]
WORLDS_MODE: WorldsMode = "simulate"
WORLDS_METHOD: WorldsMethod = "bootstrap"
WORLDS_YEARS = 10
STOCK_MEAN_PCT = 7.0
STOCK_SD_PCT = 30.0

ASSUMED_CPI_PCT = 2.0

CompareUnit = Literal["money", "percent", "annual"]
COMPARE_AMOUNT = 10_000.0
COMPARE_UNIT: CompareUnit = "percent"
COMPARE_NET = True
SWEEP_MONTHS_BACK = 60
SWEEP_STEP = 5.0

#: The display's: the concentration's reference line, the values shown first, the opening view.
CONCENTRATION_PCT = 10.0
Values = Literal["real", "nominal"]
VALUES: Values = "real"
OpenView = Literal["espp", "rsu", "together", "worlds", "last"]
OPEN_VIEW: OpenView = "espp"
