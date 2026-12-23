# F3 — shared pieces for headings and definitions (one tree, /home/user/trade-nig-view)

You own (under frontend/src/components): `Tabs.tsx`, `Tabs.module.css`, `Tabs.test.tsx`, new `floatAt.ts`, `DatePicker.tsx`,
`GlossaryTerm.tsx`, `GlossaryTerm.module.css`, new `GlossaryTerm.test.tsx`, new `Term.tsx`, `learnLinks.ts`, `learnPages.test.tsx`,
`LearnDrawer.test.tsx`; and `docs/indicators/glossary.md`. Read map-find.md whole; it holds the design and the drafts.

1. **`Tabs` gets one optional prop pair**: `groups?: Partial<Record<T, string>>` (a group's first tab → the group's name) and
   `groupClassName?: string` beside `tabClassName`. Before that tab it draws `<span aria-hidden="true">` with the name. The
   tablist's roles, arrows, one Tab stop and every tab's accessible name stay. Default look (horizontal strip, Sectors): a 1 px
   line and the name in the caption size, muted; below 1280 px (the breakpoint `Toolbar.module.css` already uses) the name is
   hidden and the line stays. With `groupClassName` the caller's class replaces the default one (the Settings dialog will bring
   its own small vertical heading), so keep the two independent.
2. **`floatAt`** moves out of `DatePicker.tsx` into `components/floatAt.ts` with a width argument; DatePicker uses it, no change in
   behaviour.
3. **`GlossaryTerm`**: props `{ term, note?, children }`. Link, dotted underline and click as today. The definition is a small child
   mounted only while the link is hovered or focused, and only that child calls `useLearnPage`. It is drawn through a portal to
   `document.body`, `position: fixed`, `--z-tooltip`, placed by `floatAt`, 320 px wide, inside the window at every edge.
   `aria-describedby` only while shown. `note` (a header's present title text) is a first line above the definition. Never two
   tooltips: no `title` on the link. In `th` and `dt` the link inherits the colour. No underline in print. Esc closes the box
   while the link has the focus (WCAG 1.4.13) if that costs a line or two; the box must not take the pointer's events.
4. **`Term`**: `Term({ children, note }: { children: string; note?: string })` is a `GlossaryTerm` when the label is in `TERMS`, else
   the plain text (then `note` goes to a `title` on a span, as the headers do today, so no information is lost).
5. **`TERMS`** in `learnLinks.ts`: the exact labels of the map (section "ADDITION 7", item c) → entry ids.
6. **glossary.md**: the twelve entries of the map and the longer Kelly entry, in their letters' sections, in the page's own
   style (no TeX in a first paragraph: the parser does not strip it). Check every sentence against the learn page it links to
   and correct the draft where it is wrong; the reader is an engineer, plain and exact. The intro's first lines mention that the
   app's headers and cards show these definitions on hover.
7. Tests: the group mark is hidden from the accessibility tree and the arrows skip it; every id in TERMS is an entry of the
   glossary; nothing in the DOM and no request before a hover; note + definition on hover and on focus; a label outside TERMS is
   plain text; the box stays inside the window; `LearnDrawer.test.tsx`'s two descriptions now need a hover first.

Also run `backend/tests/unit/test_learn_pages.py` (it reads the glossary's links), `DatePicker.test.tsx`, `ChancesTable.test.tsx`,
`verdictPanels.test.tsx`, `RiskDetails.test.tsx`, `VolatilityDetails.test.tsx`.
You do NOT mark any label on a screen: other agents do that with `Term` later.
