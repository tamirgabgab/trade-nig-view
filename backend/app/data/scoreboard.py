"""Scoreboard: Alpaca's SIP bars against Yahoo's on the bars both have (ADR 0042).

``uv run python -m app.data.scoreboard AAPL [1m|5m|1h]`` reads the cached Alpaca series and
downloads Yahoo's window of the same base interval (30 days of ``1m``, 60 of ``5m``, 730 of ``1h``),
then reports per common bar

* the close difference in basis points, :math:`d_t = 10^4 \\, |C^{A}_t - C^{Y}_t| / C^{Y}_t`
  (both are the consolidated tape: expected within a few basis points);
* the volume ratio :math:`r_t = V^{A}_t / V^{Y}_t` (reported, not asserted: the two count
  late reports and odd lots differently);
* the bars only one side has (a minute without trades, a missing session).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np

from app.models.bars import BarFrame, Interval


@dataclass(frozen=True, slots=True)
class Scoreboard:
    common: int
    only_alpaca: int
    only_yahoo: int
    close_bp_median: float
    close_bp_p99: float
    close_bp_max: float
    volume_ratio_median: float


def compare(alpaca: BarFrame, yahoo: BarFrame) -> Scoreboard:
    """Compare two series on the span both cover (bars outside it are not counted missing)."""
    if len(alpaca) == 0 or len(yahoo) == 0:
        return Scoreboard(0, len(alpaca), len(yahoo), np.nan, np.nan, np.nan, np.nan)
    lo, hi = max(alpaca.time[0], yahoo.time[0]), min(alpaca.time[-1], yahoo.time[-1])
    a = alpaca.take((alpaca.time >= lo) & (alpaca.time <= hi))
    y = yahoo.take((yahoo.time >= lo) & (yahoo.time <= hi))
    _, ia, iy = np.intersect1d(a.time, y.time, return_indices=True)
    if len(ia) == 0:
        return Scoreboard(0, len(a), len(y), np.nan, np.nan, np.nan, np.nan)
    bp = 1e4 * np.abs(a.close[ia] - y.close[iy]) / y.close[iy]
    volume = y.volume[iy] > 0
    ratio = a.volume[ia][volume] / y.volume[iy][volume]
    return Scoreboard(
        common=len(ia),
        only_alpaca=len(a) - len(ia),
        only_yahoo=len(y) - len(ia),
        close_bp_median=float(np.median(bp)),
        close_bp_p99=float(np.percentile(bp, 99)),
        close_bp_max=float(bp.max()),
        volume_ratio_median=float(np.median(ratio)) if len(ratio) else np.nan,
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("Usage: scoreboard SYMBOL [1m|5m|1h]")
        return 2
    # Imported here: app.main imports the API, whose data-quality route imports compare().
    from app.config import get_settings  # noqa: PLC0415
    from app.data.bar_service import BarService  # noqa: PLC0415
    from app.data.cache.bar_cache import BarCache  # noqa: PLC0415
    from app.data.providers.yahoo import INTRADAY_MAX_DAYS, YahooProvider  # noqa: PLC0415
    from app.data.universe import Universe  # noqa: PLC0415
    from app.data.validate import validate_bars  # noqa: PLC0415
    from app.errors import DataUnavailableError  # noqa: PLC0415
    from app.main import build_providers  # noqa: PLC0415

    base = Interval(args[1]) if len(args) > 1 else Interval.MIN1
    settings = get_settings()
    universe = Universe.load(settings.universe_file)
    service = BarService(
        universe, BarCache(settings.chartlab_data_dir / "bars.db"), build_providers(settings)
    )
    info = service.resolve(args[0])
    try:
        cached = service.history(info, base)
    except DataUnavailableError as exc:
        print(f"No {base} bars for {info.symbol}: {exc.detail}")
        return 1
    if cached.source != "alpaca":
        print(f"{info.symbol} {base} comes from {cached.source}: add alpaca to DATA_PROVIDERS")
        return 1
    today = datetime.now(UTC).date()
    raw = YahooProvider().fetch_intraday(
        info, base, today - timedelta(days=INTRADAY_MAX_DAYS[base]), today
    )
    score = compare(cached.frame, validate_bars(raw, symbol=info.symbol)[0])
    print(
        f"{info.symbol} {base}: {score.common} common bars, {score.only_alpaca} only in Alpaca, "
        f"{score.only_yahoo} only in Yahoo"
    )
    print(
        f"close difference (bp): median {score.close_bp_median:.2f}, "
        f"p99 {score.close_bp_p99:.2f}, max {score.close_bp_max:.2f}"
    )
    print(f"volume ratio Alpaca/Yahoo: median {score.volume_ratio_median:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
