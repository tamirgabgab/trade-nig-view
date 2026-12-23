# Round FL1, the lanes: read this after RULES.md, before your lane's brief

The foundation is already in the tree you work in. Read each piece before you use it (all under `frontend/src`):

| Piece | What it does |
|---|---|
| `components/symbolName.ts` | `symbolName(symbol)`: the name on screen (`^GSPC` → `SPX`); the symbol itself while the list loads and for one it lacks. `setSymbolNames(list)` is called by `useSymbols`' query; tests that need a name call it (`test/setup.ts` clears it after each). |
| `components/copyText.ts` | `copyText(text, shown = text)`: clipboard with a toast and an error. |
| `components/useSymbolItems.ts` | `useSymbolItems()` → `(symbol) => MenuItem[]`: the symbol menu's items. |
| `api/market.ts` | `useSymbolQuote(symbol \| null, background = false)`: one symbol's quote with its live price, `data` only when it is that symbol's (null asks nothing). Quotes are keyed by the sorted set. |
| `components/Term.tsx` | `<Term note?>Label</Term>`: the label as a glossary link with its definition on hover/focus when the exact label is in `TERMS` (`learnLinks.ts`), else plain text (`note` then becomes a `title`). |
| `components/Tabs.tsx` | props `groups` (a group's first tab → its name) and `groupClassName`. |
| `store/uiStore.ts` | `openModal('alert', symbol)` leaves the symbol in `symbolSeed`; `recentCommands`, `noteCommand(id)`. |
| `api/today.ts`, `api/markets.ts`, `api/schema.ts` | `spark` (the last closes) on Today's movers, Markets' stock rows and the Screener's hits. |

## Names: the rule for every file you own

- Wherever the app itself WRITES a symbol on screen (text, title, tooltip, aria-label, an option's label, a toast, a printed
  report), it writes `symbolName(symbol)`; a list is `list.map(symbolName).join(', ')`.
- The ticker stays in: values, keys, React keys, addresses, callbacks, `data-*` attributes, requests, CSV contents, file names,
  what an input holds, what the user typed (Portfolio's ledger, the Planner), a stored text, and a sentence from the backend.
- One word a place: no hook, no component, no helper of your own, no `useMemo`. If a hand-written lookup
  (`info?.display ?? symbol`) stands there, `symbolName` replaces it, and an import used for nothing else goes.
- An accessible name and its visible text stay equal, or the name contains the text.
- Your lane's sites file lists every place found; the lines are of an older commit. Then grep your own files once more for a
  symbol that still reaches the screen raw (`{symbol}`, `.symbol}`, `${symbol}`, `.symbol)`, `.join(`), and fix those too.

## Glossary marks (`Term`)

Only the places your sites file names. The label's text must not change by one character. A header that sorts, or a label inside
a button or a link, is never marked (a link inside a button is invalid). Check that nothing reads the text of the split element
(tests use `getByText`; `toHaveTextContent` on the parent is the fix).

## The symbol menu's carriers

`data-symbol-menu={symbol}` on the existing button or tile that stands for one symbol: one attribute, nothing else. The menu
itself is mounted once at the root by somebody else; do not test it in your lane beyond the attribute's presence where a test
already reads that button.

## Working tree

You work in the git worktree named in your lane's brief, not in /home/user/trade-nig-view. All paths you edit are inside it.
Its `frontend/node_modules` links to the main one, so vitest, eslint, prettier and tsc run from `<worktree>/frontend` as usual.
Never run `npm install` there. `npm run typecheck` must be clean at the end: in your worktree every file is yours or unchanged,
so an error is yours (except where your brief says a missing piece comes from another lane).
