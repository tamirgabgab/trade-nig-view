# Lane E2 — Sectors (research/)

Read `lanes/E2-sites.md`; map-find.md ("F7" and "ADDITION 7", item b–c and "The 25 marks by screen"); map-notes.md (the entries of your files:
exact keep and cut lists, and which phrases the tests read); map-names.md (defaults); map-menu.md (design B).
Picture: `v2/sheet-6-sectors.png`.

You own every file of `research/` (code, CSS modules, tests).

1. **The tabs' groups**: ResearchPage passes `groups={{ residuals: 'Quant', events: 'Studies' }}` (a module constant). No tab moves, no id changes.
2. **Names** in the files the sites list names (LANES.md). Benchmarks too (`TA35` for `TA35.TA`), joined lists, tooltips, SVG `<title>`s. The CSV
   keeps the ticker. Screens that can hold only US stocks are not touched.
3. **`data-symbol-menu`** on SectorTreemap's tile, SectorReturns' symbol button, RotationTab's and ResidualsTab's symbol buttons.
4. **Glossary marks** with `Term`, only the first table's headers: ResidualsTab `R²`, `Half-life`, `s-score`; EtfLabTab `Deflated`, `Tracking error`,
   `Active share`; EventResults `q`, `MFE / MAE`. Keep EtfLabTab's `data-digits` attribute and ResidualsTab's comparison on 'R²' working: `Term` takes a
   plain string child and the `<th>` keeps its attributes.
5. **Shorter notes**: RotationTab, PortfolioTab, SectorReturns, EtfLabTab (two), AgentTab, ResidualsTab, SectorMap: per map-notes.md, exactly what it keeps
   and cuts. Every warning, every number of the run and every "against what" stays. Read the sentence left behind: it must stand
   on its own and be true. The guide already holds what is cut (check it does; if a fact is nowhere else, keep it and say so).
6. Tests: the groups are drawn and hidden from the accessibility tree; names; marks. `SectorTabs`, `ResearchPage`, `PortfolioTab`, `EtfLabTab` tests read
   phrases of the notes: those phrases must stay.

`needs`: `e2e/sectors.spec.ts:65` ('TEVA.TA against TA35.TA: ' → 'TEVA.TA against TA35: '), other E2E lines, guide lines that quote a cut sentence.
