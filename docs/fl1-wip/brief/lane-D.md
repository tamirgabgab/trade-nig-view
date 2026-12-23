# Lane D — the window: its title, its own window, a page on the second screen, the palette's Recent

Read map-window.md whole (design (a), (b), (c), defaults, risks) and `lanes/D-sites.md`; map-find.md, "ADDITION 8".
Pictures: `v2/sheet-7-window.png`, `v2/sheet-8-second-screen.png`.

You own: new `components/WindowTitle.tsx` + test, `components/GeneralSettings.tsx`, `components/CommandPaletteSearch.tsx`,
`components/CommandPalette.test.tsx`, `components/commands.ts` + test, `components/usePaletteCommands.ts`, `routes.ts` (+ its test),
`store/layoutSync.ts` + test, `store/notify.ts` (+ test), `scripts/_common.ps1`, `scripts/dev.ps1`, `scripts/install-shortcut.ps1`,
`.github/workflows/ci.yml` (the Windows step only), `frontend/public/manifest.webmanifest`, `frontend/index.html`.

1. **Title.** `VIEW_NAME` in routes.ts; `WindowTitle` returns React's `<title>` with ONE string child. The quote comes from
   `useSymbolQuote(view === 'chart' ? symbol : null, true)` (LANES.md; the map's `useTitleQuote`). Chart: `(3) NVDA 834.34 +2.85% · ChartLab`,
   with `symbolName`, `formatPrice` by the symbol's decimals, `format(changePct, 'percent', { signed: true })`; no quote yet `NVDA · ChartLab`; a page
   `Portfolio · ChartLab`. The unread prefix is the bell's own text (`99+`): reuse its helper if there is one, else share one. NEVER an amount or
   a holding. No `setAppBadge`. It is mounted in App.tsx by the stitch, not by you.
2. **A window of its own.** `Get-AppBrowser` and `Open-Page` in `_common.ps1` exactly as in the map; used at the three `Start-Process $AppUrl` of
   `dev.ps1`. This script starts the user's app every day: EVERY failure must end in today's `Start-Process $Url`, and nothing may
   throw out of `Open-Page` except that last line as today. Texts of `dev.ps1`'s help and `install-shortcut.ps1` say "its own window".
   There is no PowerShell here (try `command -v pwsh`; do not install anything): read the code twice, keep it valid for Windows PowerShell
   5.1 (no `??`, no ternary, no `&&`), ASCII only as the other scripts are.
   ci.yml: the Windows one-process step also calls `Get-AppBrowser` (prints what it found, must not fail when it finds none) and
   checks that `/manifest.webmanifest` is served as `application/manifest+json`.
3. **Manifest**: as in the map, with one SVG icon; `<link rel="manifest">` in index.html. No service worker, no PNG.
4. **A page in a new window**: palette group "New window", `Open portfolio in a new window` for every view but the chart, keywords
   'second screen monitor', `window.open('/' + formatRoute({ view, tab: <that page's tab> ?? null, profile: null }), '_blank', 'popup,noopener')`.
   Check formatRoute's own output so the address has one `#/`. Not listed before something is typed, and never in Recent's way.
5. **Two windows do not overwrite each other's layout**: the `seen` guard in layoutSync.ts as in the map (c) 2, with its tests.
6. **One window rings**: `chime()` in notify.ts rings in one window only. Two windows of the app on the same browser both hear the alert:
   use `navigator.locks` (a lock name per event moment, `ifAvailable`, held a few seconds, so that only the first window plays) and ring
   as today where the API is missing (jsdom, plain http on another host). The smallest code that is right when one window is
   hidden, when a window closes while it holds the lock, and when two different alerts come a second apart. Tests with a stub.
7. **Recent in Ctrl+K**: `filterCommands(commands, query, recent = [])`; on an empty query a "Recent" group first, ids that no longer exist
   dropped, those ids out of the featured list, `hint: c.hint ?? c.group`; `CommandPaletteSearch` reads `recentCommands` and calls `noteCommand(id)` on
   a pick unless the group is 'On the chart' (these ids belong to one chart).

`needs`: App.tsx's mount line for WindowTitle; which E2E specs read `document.title` or the palette's first group; guide lines.
