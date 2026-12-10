r"""The Planner's defaults (DEF8, ADR 0136): one constant per value.

Every default is the value before DEF8, so a run or a plan that names none reads as before.
Settings > Planner fills the forms of a new plan, and a request that sends no worlds, seed, block
or inflation takes Settings' (``app.api.planner``); a run records the values it used, and
a saved plan keeps its own.

* **The worlds** of a simulation: Compare's and Withdraw's, and both phases of a retirement's
  (about twice as slow a world). Compare takes up to ``WORLDS_MAX``; Withdraw and a retirement up to
  ``STUDY_WORLDS_MAX``. Equity's Worlds shares the worlds, the seed and the block (DEF9 gives it its
  own setting).
* **The seed** draws the worlds; the "draw at random" path of a plan's inflation, fill and
  apartment value keeps its own fixed seed (the user's answer 7).
* **The block** of a block bootstrap, in months, up to ``BLOCK_MAX`` everywhere.
* **Inflation**: assumed (an AR(1) of the yearly rate, :math:`\pi_y = \mu + \phi(\pi_{y-1} - \mu)
  + \sigma\varepsilon_y`, ``app.planner.inflation``) or the CBS index.
* **Taxes** of a new plan: the capital gains' (the market account's gains and the savings funds'
  and Withdraw's gains tax) and the dividends'; the betterment tax of an apartment's sale.
* **A retirement**: the age a study fund unlocks 3 years in from, a provident fund as a lump sum
  or an annuity, and a study fund's rate on all it gives before its lock (the top marginal rate).
"""

from __future__ import annotations

from typing import Literal

WORLDS = 1_000
RETIRE_WORLDS = 500
WORLDS_MIN = 10
WORLDS_MAX = 10_000
STUDY_WORLDS_MAX = 5_000
WORLDS_SEED = 1
BLOCK_MONTHS = 12
BLOCK_MAX = 120

InflationMode = Literal["assumed", "historical"]
INFLATION_MODE: InflationMode = "assumed"
INFLATION_MEAN_PCT = 2.5

GAINS_TAX_PCT = 25.0
DIVIDEND_TAX_PCT = 25.0
BETTERMENT_TAX_PCT = 25.0

Provident = Literal["lump_sum", "annuity"]
PROVIDENT: Provident = "lump_sum"
RETIREMENT_AGE = 67
EARLY_STUDY_TAX_PCT = 47.0

#: Compare's Simulate and a retirement's two phases run in the background from this many worlds
#: (0: always, as before DEF8); below it, in the request, with no progress or Cancel.
BACKGROUND_FROM_WORLDS = 0
