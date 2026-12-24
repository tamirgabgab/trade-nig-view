"""The leaderboard's four profiles on your own bars, beside the board (BT0, BT1, ADR 0258).

Run on the user's machine, from ``backend/``, ChartLab running or not::

    uv run python ../scripts/bt_real_run.py                        # every profile
    uv run python ../scripts/bt_real_run.py position long_term     # some of them

Each profile walks forward twice, on its default symbols and on the Diversified ETFs, with
Settings > Calculations' rate on idle cash and its share of holding's fall. Every row is then read
by both roles: does its account beat holding's return, and does it cut risk (a better Sharpe with
a smaller fall)?

It runs on a copy of the board that is deleted at the end: the last run on the screen, the saved
models and the accounts stay as they are. What it does write is the count of configurations tried
on each symbol, as any run does: the Deflated Sharpe of the next run knows of these. Missing daily
bars are downloaded like the app's; Day and Swing need the 5-minute and hourly bars of
``scripts/backfill``, and a list without them is left out with the reason.

The report is saved to ``data/bt-real-run.txt`` after every run (Ctrl+C keeps what is done). It
holds no amount, no holding and no number of the holdout: that part of the history stays unseen
until a model is saved from the board itself.
"""

from __future__ import annotations

import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.api import leaderboard as lb
from app.backtest.account import AgainstHolding, passes
from app.backtest.family_returns import FamilyReturns
from app.backtest.profiles import PROFILES, ProfileId
from app.config import get_settings
from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.cache.spread_cache import SpreadCache
from app.data.spread_profile import SpreadProfiles
from app.data.spread_service import SpreadService
from app.display import fmt
from app.errors import ChartLabError
from app.main import build_providers
from app.models.calc import Calc
from app.settings_live import started
from app.storage.added_symbols import script_universe
from app.storage.documents import DocumentStore

OUT = Path(__file__).resolve().parents[1] / "data" / "bt-real-run.txt"
POLL_SECONDS = 5.0
#: The quickest first: daily and weekly bars, then hourly, then 5-minute.
ORDER = (ProfileId.LONG_TERM, ProfileId.POSITION, ProfileId.SWING, ProfileId.DAY)


@dataclass(frozen=True)
class Sources:
    """What a run reads, and the count of trials it adds to."""

    service: BarService
    spreads: SpreadProfiles
    trials: DocumentStore


def walk(
    profile: ProfileId,
    config: lb.LeaderboardConfig,
    sources: Sources,
    say: Callable[[str], None],
    poll: float = POLL_SECONDS,
) -> lb.RunOut:
    """One run of ``profile`` on a board of its own, deleted at the end."""
    with tempfile.TemporaryDirectory(prefix="chartlab-bt-") as folder:
        board = DocumentStore(Path(folder) / "board.db", "leaderboard", ChartLabError)
        returns = FamilyReturns(Path(folder) / "returns")
        jobs = lb.Jobs()
        try:
            lb.start_run(
                profile, config, board, jobs, sources.trials, sources.service, sources.spreads,
                returns,
            )  # fmt: skip
            while jobs.running() is not None:
                done, total = jobs.progress(profile) or (0, 0)
                say(f"{done} of {total} windows")
                time.sleep(poll)
            found = lb.read_run(board, profile)[1] or {}
            return lb._run_out(found, False, None)  # pyright: ignore[reportPrivateUsage]
        finally:
            jobs.stop_all()
            board.close()


def _yes(value: bool) -> str:
    return "yes" if value else "no"


def _pair(mine: float | None, held: float | None, kind: str) -> str:
    return f"{fmt(mine, kind)} / {fmt(held, kind)}"  # type: ignore[arg-type]


def account_cells(a: AgainstHolding, fall_pct: int) -> list[str]:
    m, h = a.strategy, a.buy_and_hold
    return [
        _pair(m.cagr, h.cagr, "fraction"),
        _pair(a.after_tax, a.hold_after_tax, "fraction"),
        _pair(m.sharpe, h.sharpe, "ratio"),
        _pair(m.max_drawdown, h.max_drawdown, "fraction"),
        _yes(passes("beat", fall_pct, a)),
        _yes(passes("risk", fall_pct, a)),
    ]


HEAD = [
    *("#", "Row", "DSR", "Survives", "Trades"),
    *("Return a year / holding", "After tax / holding", "Sharpe / holding", "Fall / holding"),
    *("Beats", "Cuts risk"),
]


def table(rows: Sequence[Sequence[str]]) -> list[str]:
    wide = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return ["  ".join(c.ljust(w) for c, w in zip(r, wide, strict=True)).rstrip() for r in rows]


def report(run: lb.RunOut) -> list[str]:
    """A run in the report: out of sample only (never the holdout, ADR 0043)."""
    c = run.config
    lines = [
        *(f"  not loaded: {s} ({why})" for s, why in run.skipped.items()),
        f"  read up to {run.holdout or 'none'}, where the holdout starts; {run.done} of "
        f"{run.total} windows",
    ]
    if run.status != "done":
        return [*lines, f"  SKIP: {run.error or run.status}"]
    judged = [r for r in run.rows if r.account is not None]
    if not judged:
        return [*lines, "  SKIP: no symbol has the bars of one window: run scripts/backfill"]
    cells = [
        [
            fmt(r.rank, "count"),
            r.name,
            fmt(r.median_dsr, "ratio"),
            f"{r.survives}/{r.tested}",
            fmt(r.trades, "count"),
            *account_cells(r.account, c.risk_fall_pct),
        ]
        for r in judged
        if r.account is not None
    ]
    counts = [sum(row[k] == "yes" for row in cells) for k in (-2, -1)]
    return [
        *lines,
        *(f"  {line}" for line in table([HEAD, *cells])),
        f"  {counts[0]} of {len(cells)} rows beat holding; {counts[1]} cut risk (a better Sharpe, "
        f"at most {fmt(c.risk_fall_pct, 'count')}% of holding's fall)",
    ]


def configs(
    profile: ProfileId, calc: Calc, fall_pct: int, etfs: Sequence[str]
) -> dict[str, lb.LeaderboardConfig]:
    """The profile's defaults, on both symbol lists."""
    base = lb.DEFAULTS[profile]
    settings = base.settings.model_copy(update={"calc": calc})
    base = base.model_copy(update={"settings": settings, "risk_fall_pct": fall_pct})
    return {
        "default symbols": base,
        "Diversified ETFs": base.model_copy(update={"symbols": list(etfs)}),
    }


def main(argv: Sequence[str] | None = None) -> int:
    asked = list(sys.argv[1:] if argv is None else argv)
    unknown = set(asked) - {p.value for p in ORDER}
    if unknown:
        print(f"Unknown profile: {', '.join(sorted(unknown))}. Use {', '.join(ORDER)}.")
        return 2
    live, settings = started(get_settings())  # Settings as the app reads them
    data = settings.chartlab_data_dir
    providers = build_providers(settings)
    spreads = SpreadCache(data / "bars.db")
    sources = Sources(
        BarService(
            script_universe(settings.universe_file, data / "app.db"),
            BarCache(data / "bars.db"),
            providers,
            refresh_ttl_s=live.refresh_ttl_s,
            minute_ttl_s=live.minute_ttl_s,
        ),
        SpreadProfiles(SpreadService(providers, spreads).source, spreads),
        DocumentStore(data / "app.db", "trials", ChartLabError),
    )
    c = live.get().calculations
    calc = Calc(risk_free_pct=c.risk_free_pct, cash_interest=c.cash_interest)
    paid = f"earns {fmt(calc.risk_free_pct, 'percent')} a year" if calc.cash_interest else "earns 0"
    lines = [
        "ChartLab: the leaderboard on real bars, beside the board (BT1)",
        f"Idle cash {paid}. Out of sample, after costs; each row's symbols on one account.",
        "Tax is an estimate for information. The holdout is not in this file.",
    ]
    OUT.parent.mkdir(exist_ok=True)
    for profile in [p for p in ORDER if not asked or p.value in asked]:
        for name, config in configs(profile, calc, c.risk_fall_pct, lb.DIVERSIFIED_ETFS).items():
            title = f"{PROFILES[profile].label}, {name}"
            clock = time.monotonic()
            print(f"\n{title}", flush=True)
            run = walk(profile, config, sources, lambda s: print(f"  {s}", flush=True))
            found = [
                "",
                f"== {title} ({time.monotonic() - clock:.0f} s): {', '.join(config.symbols)}",
                *report(run),
            ]
            print("\n".join(found[2:]), flush=True)
            lines += found
            OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
