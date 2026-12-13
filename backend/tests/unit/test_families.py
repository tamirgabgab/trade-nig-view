"""The families of B7b on intraday bars (B7b): a planted intraday momentum found by the
opening-range breakout and lost by the reversion to VWAP; every family's signals on its profile's
bars; long histories cut without a change in the numbers."""

from __future__ import annotations

import statistics

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest import leaderboard as lb
from app.backtest.engine import Settings
from app.backtest.families import FAMILIES, Family, families_of
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.signals import IndicatorSource, rule_signals
from app.data.resample import aggregate, resample
from app.models.bars import BarFrame, Interval
from app.models.symbols import SymbolInfo
from tests.golden.beta_model import frame_of, planted

DAY = PROFILES[ProfileId.DAY]
SETTINGS = Settings(
    capital=100_000, cost=0.0005, decide_after=5, reversal_window=12, slippage=0.0003
)


def five_minute(seed: int, sessions: int, momentum: float) -> BarFrame:
    """``sessions`` of 78 five-minute bars (weekdays from 2018-01-01, 14:30 UTC); after its first
    30 minutes a session drifts ``momentum`` sigmas a bar the way those minutes went."""
    rng = np.random.default_rng(seed)
    start = np.datetime64("2018-01-01")
    days = np.busday_offset(start, np.arange(sessions), roll="forward").astype(np.int64)
    t = (days[:, None] * 86_400 + 52_200 + np.arange(78)[None, :] * 300).ravel()
    sigma = 0.0015
    r = rng.normal(0, sigma, (sessions, 78))
    r[:, 6:] += momentum * sigma * np.sign(r[:, :6].sum(axis=1))[:, None]
    close = 100 * np.exp(np.cumsum(r.ravel()))
    open_ = np.concatenate(([100.0], close[:-1]))
    wick = np.abs(rng.normal(0, sigma / 2, (2, close.size)))
    frame = BarFrame.from_columns(
        time=t,
        open=open_,
        high=np.maximum(open_, close) * (1 + wick[0]),
        low=np.minimum(open_, close) * (1 - wick[1]),
        close=close,
        volume=np.full(close.size, 1e5),
    )
    return frame.with_session(np.repeat(days, 78))


def info(symbol: str) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol, display=symbol, name=symbol, type="index", group="T", exchange="NYSE"
    )


def intraday(frame: BarFrame, interval: Interval, symbol: str) -> lb.Listing:
    """``frame`` (5m) as ``interval`` decision bars, its sessions as the daily context."""
    assert frame.session is not None
    daily = aggregate(frame, frame.session).with_session(None)
    daily = BarFrame.from_columns(
        time=np.unique(frame.session) * 86_400,
        open=daily.open,
        high=daily.high,
        low=daily.low,
        close=daily.close,
        volume=daily.volume,
    )
    bars = frame
    if interval == Interval.H1:  # 12 five-minute bars an hour, from each session's open
        keys = frame.session * 100 + (np.arange(len(frame)) % 78) // 12
        hourly = aggregate(frame, keys)
        bars = hourly.with_session(np.unique(keys) // 100)
    context = {Interval.D1: daily, Interval.H1: bars}
    profile = PROFILES[ProfileId.SWING if interval == Interval.H1 else ProfileId.DAY]
    return lb.Listing(
        info(symbol),
        IndicatorSource(
            bars, interval, lambda iv: context[iv], profile.context_intervals, info(symbol)
        ),
    )


def daily(profile: ProfileId, symbol: str) -> lb.Listing:
    frame = synthetic_bars(Scenario.REVERSAL, 1, 2000)
    interval = PROFILES[profile].decision_intervals[0]
    bars = resample(frame, interval)
    allowed = PROFILES[profile].context_intervals
    return lb.Listing(
        info(symbol),
        IndicatorSource(bars, interval, lambda iv: resample(frame, iv), allowed, info(symbol)),
    )


def planted_stock() -> lb.Listing:
    """A technology stock whose residual against SPY and XLK mean-reverts (QB1), with them."""
    y, m, s = planted(2000, 3)
    stock = SymbolInfo.model_validate(
        {**info("S3").model_dump(), "type": "stock", "sector": "Information Technology"}
    )
    peers = {"SPY": frame_of(m), "XLK": frame_of(s)}
    frame = frame_of(y)
    return lb.Listing(
        stock,
        IndicatorSource(
            frame,
            Interval.D1,
            lambda iv: resample(frame, iv),
            PROFILES[ProfileId.POSITION].context_intervals,
            stock,
            lambda symbol, _iv: peers[symbol],
        ),
    )


def median_sharpe(family: Family, listings: list[lb.Listing]) -> float:
    holdout = lb.holdout_start(listings)
    walked = lb.walk(
        list(family.points("long")), listings, DAY, Interval.MIN5, SETTINGS, holdout, 0.25,
        1 / 12, key=str,
    )  # fmt: skip
    return statistics.median(r.metrics.sharpe or 0.0 for r in walked.runs if r.metrics)


def test_a_planted_intraday_momentum_rewards_the_breakout_and_punishes_the_reversion() -> None:
    listings = [intraday(five_minute(seed, 250, 0.3), Interval.MIN5, f"S{seed}") for seed in (1, 2)]
    by_id = {f.id: f for f in families_of(ProfileId.DAY)}
    breakout = median_sharpe(by_id["opening_range_breakout"], listings)
    reversion = median_sharpe(by_id["vwap_reversion"], listings)
    assert breakout > 2
    assert reversion < -2


def test_without_the_momentum_the_breakout_has_none() -> None:
    listings = [intraday(five_minute(seed, 250, 0.0), Interval.MIN5, f"S{seed}") for seed in (1, 2)]
    family = next(f for f in families_of(ProfileId.DAY) if f.id == "opening_range_breakout")
    assert median_sharpe(family, listings) < 1  # costs, no edge


def test_the_breakout_enters_on_the_first_bar_after_the_range() -> None:
    """V1a-6: the range is known at the close of its last bar, so a close above it on the next bar
    is a cross (before, the range reached that bar with ``NaN`` the bar before, and no cross)."""
    listing = intraday(five_minute(4, 40, 0.0), Interval.MIN5, "S4")
    family = next(f for f in families_of(ProfileId.DAY) if f.id == "opening_range_breakout")
    _, strategy = next(iter(family.points("long")))  # a 5-minute range: the session's first bar
    signals = rule_signals(strategy, listing.source)
    f = listing.frame
    firsts = np.arange(78, len(f), 78)  # the data's first bar has no bar length known yet
    above = firsts[f.close[firsts + 1] > f.high[firsts]]
    assert len(above) > 5
    assert signals.long_entry[above + 1].all()


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.id)
def test_every_family_signals_on_its_profiles_bars(family: Family) -> None:
    if family.profile in (ProfileId.DAY, ProfileId.SWING):
        frame = five_minute(3, 300, 0.1)  # the daily regime needs 252 sessions
        interval = Interval.MIN5 if family.profile == ProfileId.DAY else Interval.H1
        listing = intraday(frame, interval, "S3")
    elif family.id == "residual_reversion":
        listing = planted_stock()
    else:
        listing = daily(family.profile, "S3")
    for side in ("long", "short", "both"):  # the last: both sides have an entry
        _, strategy = next(iter(family.points(side)))
        signals = rule_signals(strategy, listing.source)
        assert len(signals.long_entry) == len(listing.frame)
        if side == "long":
            assert not signals.short_entry.any()
        if side == "short":
            assert not signals.long_entry.any()
    if not family.id.startswith("forecast"):  # a forecast needs a longer history to fit
        assert signals.long_entry.any() or signals.short_entry.any()


def test_long_histories_are_cut_without_a_change(monkeypatch: pytest.MonkeyPatch) -> None:
    listings = [intraday(five_minute(seed, 120, 0.3), Interval.MIN5, f"S{seed}") for seed in (1, 2)]
    family = next(f for f in families_of(ProfileId.DAY) if f.id == "opening_range_breakout")
    holdout = lb.holdout_start(listings)

    def walked() -> lb.Walked:
        points = list(family.points("long"))[:4]
        return lb.walk(points, listings, DAY, Interval.MIN5, SETTINGS, holdout, 0.1, 0.05, key=str)

    whole = walked()
    monkeypatch.setattr(lb, "LONG", 1_000)  # 9,360 bars: cut 2,000 bars before each span
    monkeypatch.setattr(lb, "WARM", 2_000)
    cut = walked()
    assert [c.values for c in cut.windows] == [c.values for c in whole.windows]
    for a, b in zip(whole.runs, cut.runs, strict=True):
        assert a.equity is not None
        assert b.equity is not None
        np.testing.assert_allclose(b.equity, a.equity, rtol=1e-9)
        assert a.sharpes.keys() == b.sharpes.keys()
        np.testing.assert_allclose(list(b.sharpes.values()), list(a.sharpes.values()), rtol=1e-9)


def test_a_limit_axis_zero_is_the_market_order() -> None:
    """AG1a: the order axis carries the order type as a number: 0 is the market order at the next
    open (the sibling family's own entry), any other value the limit's distance in ATRs."""
    family = next(f for f in FAMILIES if f.id == "rsi_pullback_limit")
    plain = next(f for f in FAMILIES if f.id == "rsi_pullback")
    market_order = family.at("both", [4, 0])
    assert market_order.entry.kind == "market"
    same = plain.at("both", [4, 10]).model_copy(update={"description": market_order.description})
    assert market_order == same  # the pullback family's point, order and all
    limit = family.at("long", [4, 0.25])
    assert (limit.entry.kind, limit.entry.bars) == ("limit", 3)
    assert limit.entry.offset is not None
    assert limit.entry.offset.value == 0.25
    assert not limit.short.entry


def test_every_profile_has_a_limit_and_a_stop_family() -> None:
    for profile in ProfileId:
        kinds = {f.strategy.entry.kind for f in families_of(profile)}
        assert {"market", "limit", "stop"} <= kinds, profile


def test_each_order_type_of_a_window_is_a_trial_and_the_walk_trades_the_chosen_one() -> None:
    """The leaderboard walks the order type forward: every point (the market order and each
    limit distance) is traded in sample on each window and recorded as a trial, and the model
    is one of them."""
    family = next(f for f in FAMILIES if f.id == "rsi_pullback_limit")
    listings = [daily(ProfileId.POSITION, "S1")]
    points = [p for p in family.points("long") if p[0][0] == 4]  # one RSI length, 4 orders
    assert [v[1] for v, _ in points] == [0, 0.25, 0.5, 1]
    position = PROFILES[ProfileId.POSITION]
    holdout = lb.holdout_start(listings)
    walked = lb.walk(
        points, listings, position, Interval.D1, SETTINGS, holdout, 2, 1,
        key=lambda s: s.entry.model_dump_json(),
    )  # fmt: skip
    assert walked.windows
    (run,) = walked.runs
    assert len(run.sharpes) == 4 * len(walked.windows)  # each order type, each window
    assert walked.values in [v for v, _ in points]
    assert walked.model is not None
    assert walked.model.entry.kind in ("market", "limit")


def test_the_residual_familys_short_side_mirrors_the_long_at_every_point() -> None:
    """QB-D15: at each point the short enters over -entry and exits under -exit; the short-only
    grid walks the same 16 points (not the first one alone)."""
    family = next(f for f in FAMILIES if f.id == "residual_reversion")
    both = list(family.points("both"))
    assert len(both) == len(list(family.points("short"))) == 16
    for values, s in both:
        entry, exit_ = values
        assert s.long.entry[0][0].right.value == entry
        assert s.short.entry[0][0].right.value == -entry
        assert s.short.exit[0][0].right.value == -exit_
    for values, s in family.points("short"):
        assert s.short.entry[0][0].right.value == -values[0]
        assert not s.long.entry
