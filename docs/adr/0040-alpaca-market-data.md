# ADR 0040 — Alpaca's market data, data only (A0)

- Status: Accepted (2026-11-28)

## Context
The user asked for deeper and finer US market data than Yahoo gives (Phase A, `docs/ALPACA_PLAN.md`). Alpaca sells
market data and is also a broker, and CLAUDE.md section 10 said "no broker APIs or credentials". The first probe
(2026-11-28, the user's paper-only account on the free Basic plan) showed that the paper keys read the consolidated
tape (SIP) back to 2016, up to 15 minutes ago, at 200 calls a minute; IEX (one exchange, 4.7 % of AAPL's volume in
the probe) starts only in July 2020. The user approved the data-only amendment and answered the questions before A0
and A1 (2026-11-28): delete the Yahoo-collected intraday bars once Alpaca takes a symbol over; a recent window on the
first open and older pages on scroll-back; the newest 15 minutes from Yahoo, drawn faded; a backfill command for the
symbols the user names; hand-made payloads in the public repository and real recordings only on the user's machine;
the stream checks in A3.

## Decision
- **CLAUDE.md section 10 amended:** a broker's market-data API only (`data.alpaca.markets`,
  `stream.data.alpaca.markets`). No trading, account or order endpoint, no Alpaca SDK (it ships the trading and broker
  clients): plain HTTP with the project's `httpx2`.
- **Enforced by a test** (`backend/tests/unit/test_alpaca_safety.py`): `backend/app`, `backend/tests`,
  `backend/pyproject.toml`, `scripts`, `frontend/src` and `.github` may name no Alpaca host other than the two data hosts, no
  import of `alpaca`, no `alpaca-py` dependency and no trading path (`/v2/orders`, `/v2/account`, `/v2/positions`,
  `/v2/watchlists`, `/v2/assets`). `docs/` is not scanned: it names the trading hosts on purpose. The test also
  checks that the scan reaches the scripts and catches each kind of violation.
- **Keys:** `ALPACA_API_KEY_ID` and `ALPACA_API_SECRET_KEY` in `Settings` as `SecretStr`, empty meaning none (as
  `.env.example` writes them); they never appear in the settings' text or JSON (tested with sentinel values).
  `scripts/alpaca-keys.ps1` opens `.env` for the user to paste them.
- **The Windows scripts share `scripts/_alpaca.ps1`:** it reads the keys from `.env`, calls
  `https://data.alpaca.markets` only, never throws on an HTTP error, and `Assert-NoAlpacaKeys` refuses to print or
  save any text that contains a key.
  - `alpaca-probe.ps1` measures what the keys can read and how the data looks (feeds and depth, the 15-minute rule,
    bar anchoring, bars cut by `end`, the half day, paging, split adjustment, trades, quotes, snapshots) and saves
    the report to `data/alpaca-probe.txt`.
  - `record-alpaca.ps1` saves real response bodies to `data/alpaca-recordings/` (gitignored): the repository is
    public and Alpaca's data comes from the exchanges, so it is not redistributed there. Committed tests use
    hand-made payloads of the same shape; a test on the real recordings runs where they exist (A1).
- **No `ALPACA_FEED` setting** (the plan had one): history is always SIP; IEX is never stored (`ALPACA_PLAN.md`,
  "Data sources by time").

## Consequences
- Alpaca stays off until A1 adds its provider and the user lists `alpaca` in `DATA_PROVIDERS`.
- Every real Alpaca call runs on the user's machine (the data hosts are blocked from the cloud session); the cloud
  builds against the probe's report and hand-made payloads.
