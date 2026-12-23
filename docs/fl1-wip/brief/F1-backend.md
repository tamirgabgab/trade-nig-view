# F1 — backend and API types (one tree, /home/user/trade-nig-view)

You own: `backend/app/data/universe.py`, `backend/app/data/follow_ups.py`, `backend/app/notify/service.py`, `backend/app/main.py`,
`backend/app/api/{today,markets,screens}.py`, `backend/app/models/screens.py`, `backend/app/ui.py`, the backend tests of these,
`frontend/src/api/schema.ts` + `frontend/src/api/openapi.json` (generated only), `frontend/src/api/markets.ts`,
`frontend/src/api/markets.test.ts`, and ONLY the typed fixture in `frontend/src/markets/Movers.test.tsx`.

1. **A pair is named by its legs' short names** (map-names.md, "PAIRS", and its tests_touched). One private helper in `Universe`,
   used in both places a pair's SymbolInfo leaves it. `SPX/QQQ`, not `^GSPC/QQQ`. The saved definition, the symbol
   (`SYN:^GSPC_QQQ`), the long name and the API's shape stay. The separator is taken from the pair's own display. A leg the
   universe does not know keeps its ticker (no error). Test: a pair with ^GSPC is listed and resolved as SPX/..., its symbol and
   legs unchanged; a difference pair (A-B) keeps its minus.
2. **Three messages from the backend** (map-names.md, "THREE MESSAGES", the first two; the third is in the frontend and not
   yours): `follow_ups.py` names the symbol and its benchmark by display, with a small `_name` that falls back to the ticker when
   the symbol is unknown, and keeps the ticker in the tuple's link element; the Notifier takes a `name: Callable[[str], str]`
   beside `decimals`, stores the name with the queued row, and writes it in the title; rows queued before the change have none and
   keep the ticker. `main.py` passes it, and must not raise for an unknown symbol.
3. **`spark`: the last closes of a row** (map-menu.md, F): `Mover.spark` in api/today.py = the quote's own spark;
   `StockRow.spark` in api/markets.py = the last SPARK closes of the frame it already has, exactly as IndexTile does;
   `ScreenHit.spark` in models/screens.py with default `[]` (stored results have none), filled in api/screens.py from the closes
   of the run's own frame, already cut to the last CLOSED bar (never a forming bar, ADR 0161). No new read, no new request.
   Say in each field's docstring or comment what it holds, in the style around it.
   Tests: test_today, test_markets, test_screens (last 20 closed closes; an old stored result without spark still parses);
   `test_xy4_unchanged.py` and `test_nt3_unchanged.py` compare whole recorded rows: strip `spark` there with a one-line reason,
   as the file already does for other added fields if it does; never re-record the fixture.
4. **`.webmanifest` → `application/manifest+json`** in `backend/app/ui.py`'s `_TYPES`, with its test in `test_ui.py`.
5. Then run `./scripts/gen-api.sh` once, and make `frontend/src/api/markets.ts` read `spark` (`[]` when absent) into its
   StockRow type, with a case in `markets.test.ts`; add `spark: []` to the typed fixture of `Movers.test.tsx` so tsc is green.
   `frontend/src/api/today.ts` is not parsed field by field: check what a missing field would do there and report it.
6. Check that nothing of Claude's tools changes: `backend/app/tools` reads none of these rows (grep, and run
   `tests/unit/test_broker_safety.py`, `test_alpaca_safety.py` and the tools' tests).

Run the backend tests you touched plus `tests/api/test_today.py tests/api/test_markets.py tests/api/test_screens.py
tests/api/test_pair_symbols.py tests/api/test_xy4_unchanged.py tests/api/test_nt3_unchanged.py tests/unit/test_notify_service.py
tests/unit/test_follow_up_service.py tests/unit/test_ui.py`, ruff, ruff format, pyright, and the two frontend test files.
