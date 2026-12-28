# The interface steps still open after the triage of 2026-12-28

421 of the 535 `[ממשק]` steps of `HANDOFF.md` are not wholly asserted by a test. What is missing in each, and whether a script on the
E2E data can check it (`script`) or a person has to look (`eye`). A step is closed when a test asserts what is missing. Notes say where the step, not the code, is outdated.

| Step | How | Missing | Note |
|---|---|---|---|
| 246 | script | ? opens the list on Markets, Sectors, Planner and Agents (asserted on the chart only); Ctrl+S and Esc are listed under Every view |  |
| 248 | script | no symbol watermark on the small charts of the grid; the one-line legend and hover on charts 2 to 4 (only chart 1 is asserted) |  |
| 249 | script | the $ inside Risk's Position field; 0 in Position itself gives the error under it |  |
| 250 | script | the Details column header "ES on the position ($)" |  |
| 251 | script | the first Tab of the page lands on Skip to content and shows it; the arrows, Home and End on the real drawing toolbar (the hook is tested on a stand-in bar) |  |
| 252 | script | the Backfill table scrolls both ways inside its own frame (region "Backfill table") and its header stays at the top |  |
| 254 | script | the anchor menu stays at the top of the panel while it scrolls | Folding and "Long-term" uncut (the polish check covers every text of the panel) are held. |
| 256 | script | with no strategy: the line "Choose a strategy in Build first." is shown with the sections' spacing; after a Leaderboard run the table's header passes under the anchor menu, not over it | The z-order is asserted for the Portfolio (portfolio.spec, UI2), not for the Strategy tab. |
| 262 | script | positions: the four cards in the left column, the tabs ESPP, RSU, Together, Worlds at the top of the right one, which is not empty |  |
| 263 | script | a Withdraw run itself puts its chip in the top bar and ends, seen from the chart, with "Withdraw done" and Show (asserted on a hand-made run named Compare) | The step is outdated in one point: Run history on a typed capital is a plain request with no chip; only both phases' Run history, a Simulate from the threshold of worlds and Model risk run as jobs (PlannerWithdraw.tsx, study()). |
| 265 | script | an Agents side panel (Start an account, New paper agent) closes on Back while the page stays (the router is tested, the panel wiring through useEscape is not) |  |
| 266 | script | the foot of a recommendation reads "data to DD/MM/YYYY" | TicketView.tsx, footer. |
| 267 | script | a preview swatch for each theme; the rendered sizes growing together on screen | The step is outdated: the sizes are 90, 100, 110, 125 and 140%, there is no 120% (settingsStore TEXT_SCALES). |
| 268 | eye | nothing cut or overlapping, every view in Light and in Dark | scripts/look-matrix takes the pictures for this look; axe runs on every screen in Dark. |
| 269 | script | the order of the Strategies headings with "How the engine works" last; the "Narrow windows" paragraph; the heading "A button is missing from the top bar"; top-toolbar.png shows the whole bar | All the texts are in the files today (strategies.md:661, chart.md:34, troubleshooting.md:187); only the picture needs a look. |
| 10 | script | on screen: "N entry orders expired unfilled, M cancelled" in the results, and the line "Enters with …" in the Strategy tab |  |
| 15 | script | the sentence itself: the real rate uses only the published CPI, the CPI charts are dated by their month |  |
| 16 | script | the glossary has the entry Real rate | The example is 1.46 then 1.18 (the step's own remark). The entry is in the file (glossary.md:522); no test names it. |
| 18 | script | the two option texts of Tax timing on screen, the first chosen at first |  |
| 19 | script | the ten column headers of Tax by year, and its CSV button |  |
| 24 | script | the column headers (Above the ceiling, Tax, Fees, Net value, Yearly return net, Against the account) | The provident fund's ceiling is 81,711, as the step's remark says. |
| 32 | script | the note "Age … on the switch day"; Study fund before its lock shows 47 at first (47 is asserted in the request) |  |
| 33 | script | all of it on Run history: its heading ends in ", both phases" (the screen is asserted on Simulate only) |  |
| 35 | script | the columns "On the switch day" and "Sold that day, net" | The values behind them are asserted in the API (test_each_vehicle_alone_beside_the_account). |
| 36 | script | after the click the Sustainable amount column is filled on screen |  |
| 37 | script | the box is unticked at first and is not shown once a mean is typed; the worlds are wider with it (the test asserts only that they differ) |  |
| 38 | script | the downloaded files (each start or world, the share still paying, the income by year) hold the columns drawn_share and source | The API gives both fields (test_starts_past_the_data_draw_their_later_months); no test reads the files. |
| 40 | script | on each tab of Agents the ? opens that tab's section | There are seven tabs today, each with its section (AgentsPage.tsx, GUIDE). |
| 42 | script | the heading "No edge found: hold the index" on screen (agents.spec checks it only in the branch where its own model has no edge) |  |
| 50 | script | the chart with its two lines (With the filter, Without) from 100, and the line with the holdout's first day and the rule's hash | The Scale select is held by the walk. |
| 51 | script | the cells "N trades: x earned, y not" and "N of M taken", and the last row's name "Now (the recommendations’)" | Windows with no filter are one line now, not rows (BT5). |
| 52 | script | the ±2 standard deviations band around each curve is drawn |  |
| 53 | script | the line's model and EPV as written, and "Its trades are being walked …" while the card is computed (the change to the ready line without a click is asserted) |  |
| 54 | script | on screen: the scheduled run's board has no line until Refresh or a changed field, then it has one |  |
| 61 | script | the four profile cards say "No account"; ₪ per $ on the account, with its date (in the tooltip) |  |
| 62 | script | Amount ₪ of Start an account shows 100,000 and 1,000,000 whole (measured only on Start a portfolio, the same field) |  |
| 66 | script | the header of a portfolio of two models joins their names with " + " |  |
| 67 | script | on screen: the Portfolios navigation with two of them, the error of a used name and the message of weights over 100% |  |
| 71 | script | the words "Nothing to reconcile yet: it has not run" after Reconcile now (the E2E accepts any alert or a report) |  |
| 82 | script | the journal shows the pause row beside the resume row | Retire asks for a reason in a dialog now (BT4). |
| 83 | script | the equity chart beside buy-and-hold, and Show trades on the chart: the chart on that symbol with the trades drawn |  |
| 84 | script | a second model shows Weights (Equal, Fixed, Risk parity and the rest); Use limits shows the profiles' limits | Remove on a chosen model and the Use limits box are held by the walk; the rest is under "manual" in controls.json, which nothing walks. |
| 85 | script | a forward agent has the Reconciliation tab and a replay has not; an account's tab says it runs once a day |  |
| 86 | script | on screen: a forward agent has the band and the Track record tab, a replay has not | The tab is called Track record now (UX6). |
| 104 | script | the gov.il links among the sources of the two pages | The sections (Where it comes from, Limits) are asserted; the links are in both files today. |
| 106 | script | the button names in the four pages are the ones on the screen | The second half is outdated: circular 22/2002 was read in the official PDF (tax-years.md, "Where it comes from", read 2026-12-22) and nothing calls it unverified, on the pages or in the results of Withdraw. |
| 108 | script | "The five views" has a row Agents; Getting started links to Troubleshooting and the Glossary | The Agents row is there today (getting-started.md, "The five views"). |
| 110 | script | the section has its picture, and the card's section has the Meta-label filter line | Both are in agents.md today (lines 212 and 330). |
| 112 | script | the section "Reading a recommendation" links to the learn page of that name | The link is there today (agents.md:149, learn:reading-a-recommendation) and test_guide.py resolves it; no test asks for it. |
| 113 | script | its ten numbered steps | The heading is held by the links to it from Settings and Troubleshooting. The file has steps 1 to 10 today. |
| 114 | script | the two pictures are shown | The heading is A rate path. One picture is in it, the other under Compare (planner.md:77 and :654). |
| 115 | script | the Planner chapter explains Tax timing / Tax by year and Savings vehicles | Both are in planner.md today, as bullets of Market (lines 162-186), not sections. |
| 116 | script | the Planner chapter explains the two phases and shows planner-retirement.png | Both are in planner.md today (Withdraw, line 793). |
| 124 | script | the link opens in a new tab, and is hidden when the bar is under 960 px |  |
| 125 | script | on the real chart with RSI and MACD, after the window gets shorter each legend and its ✕ are inside their own pane |  |
| 129 | script | right alignment, and no spinner arrows | Same field as 249; both rules are in NumberInput.module.css, which no test reads. |
| 132 | script | a guide picture is as wide as the drawer allows and is not cut |  |
| 133 | script | ? on About opens the guide at its About section; the NOTICE file at the root (it is there) |  |
| 134 | script | under 900 px the results are below the form, the page scrolls to them and they do not cover it |  |
| 135 | script | the date fields of Apartment, Compare and Withdraw fill their column |  |
| 136 | script | the words "As of" are visible (the field is found by its accessible name only) |  |
| 137 | script | the Reviews tab has padding around its content, as the other tabs |  |
| 138 | script | the words Start and End are visible above the dates (the fields are found by their accessible names only) |  |
| 139 | script | the same on Start an account (its button is disabled in that test: no saved model with an edge) |  |
| 146 | script | on Compare: the bar at 5000 worlds, Cancel stops it, and Simulate runs again at once (asserted on Withdraw only) |  |
| 148 | script | the two pages name Lump sum or Annuity, 3 years, 81,711, pro rata and the rate on the whole amount | The pages were edited since with official sources (read 2026-12-26); pro rata (retirement.md:166) and 81,711 (savings-vehicles.md:33) are there today. |
| 150 | script | on every screen: at most one filled primary button; Delete and Retire outlined red, filled only in the question |  |
| 151 | script | $ on AAPL and ₪ on TEVA.TA inside Risk › Position, Trade plan › Account and Strategy › Capital and Money | Only the sign of a currency code is asserted (NumberInput.test, currencySign); no test puts a Tel Aviv symbol on the chart and reads the fields' unit. |
| 152 | script | on the backtest itself: with 0 in Capital, Run backtest does not run and the focus goes to the field (asserted for the leaderboard's form) |  |
| 153 | script | Swing picked in Strategy is also picked in Recommendations, the Leaderboard and Reviews | Outdated in one point: Agents moves to the newest saved model's profile when the current one has no model (UX6, Settings › General can turn it off), so with no Swing model Recommendations will not stay on Swing. |
| 157 | script | every field of Market shows its unit (₪, %, bps) inside it, with its label above |  |
| 159 | script | $ inside Capital of Recommendations and of New paper agent, ₪ inside Amount; the labels above the fields of New paper agent |  |
| 160 | script | Recommendations with no saved model: Open the leaderboard opens the Strategy tab; Reviews with none and Claude on: Review the … profile | Start an account is disabled, with its reason beside it, until a model with an edge is saved (UX6). |
| 161 | script | in the app: Buy and Sell on the recommendations, Synthetic and Halted wherever they show, and the boxed KPIs of an account and an agent |  |
| 165 | script | no date in another form on any screen; the weekday in the Data window under the crosshair | Outdated in one point: the page of a day has the weekday in its title too (WV6, DayPage.tsx), and the format is a setting. |
| 166 | script | the colours (data-dir up, down, flat) of these numbers: the key numbers and the Performance table, an account's Since start, Today and Profit columns, a paper agent's Since start, Buy-and-hold and Change |  |
| 167 | script | the legend's words "−1 (orange) … +1 (blue)" |  |
| 168 | script | At 1280x800: every heatmap tile is whole and above the symbol card; the watchlist's Chg% column is not cut | Default strength Normal still tops at 40%; Settings now also has Subtle 25% and Strong 60% (DEF3). |
| 169 | script | The legend's number is in the text colour with the line's colour on the small swatch beside it; the RSI pane's axis labels on a finer-tick symbol, on screen | The 2-digit rule itself is asserted as a helper (paneDecimals), used by both the legend and the engine's axis. |
| 170 | script | The ? at the end of each view's header; the view names seen as words (not only accessible names) at narrow and wide widths |  |
| 171 | script | Agents (Accounts tab and picked profile) and Sectors (tab) are as left after a visit to another view; a Planner Run's results still shown on return; old data refetched on return |  |
| 172 | script | Alt+Shift+1 to 5 to each of the five views (only 8 is pressed in a test); ? on the views other than the chart; the magnifier icon in the palette | Outdated detail: since FL1 the empty palette starts with Recent (the last commands), then the views. Alt+Shift now goes to 9. |
| 173 | script | The dot in the real top bar on each view, green, and red with the words 'API down' beside it when the server stops | Step's detail outdated: 'API' / 'API offline data' is the accessible name; the tooltip reads 'Backend v0.1.0 (OFFLINE=1, fixtures only)' (asserted by the unit test). |
| 174 | script | Each theme's tile has its small preview (background, Aa, candles) and its name on one line, Amber terminal too | smoke.spec and themes.spec only pick themes by label text. A script can measure the label's height and the preview's presence; its look needs an eye. |
| 175 | script | Indicators and Replay show their icon only at 1280 and their word from 1440 |  |
| 176 | script | At 1920: the Returns table up to 1600 px wide; Markets' index tiles and Agents' account cards fill the row; Israel over time's charts have 4 to 6 labelled levels with grid lines, labels beside and not on the line | The correlation matrix 'larger' was a comparison with the version before UX5: no longer checkable. The Israel charts were rebuilt on the page-chart kit since (UT6, ADR 0193). page-charts.spec asserts the kit's zoom and PNG, not the levels. |
| 177 | script | At 960 px the Chart grid menu opens to the left, inside the window |  |
| 179 | script | The strategy list's group names Models and My strategies; the paper agent's own tab named Track record |  |
| 181 | script | Start an account disabled in the saved-model box because the profile has a live account (asserted in the start panel only); the reason in the button's tooltip; clicking an enabled Start an account from the leaderboard | A model that cuts risk may now start an account too (BT1). |
| 182 | script | The same after picking a profile with no model, leaving Agents and coming back (asserted on a first opening only) | Settings › General can now turn this move off (DEF3). |
| 183 | script | Esc on New paper agent; the focus back on the opening button after Esc (asserted after Create only) | 'The detail of a recommendation' is no longer a panel: the ticket stands beside the list (agents/Recommendations.tsx has no useEscape), so that clause is gone. |
| 185 | script | A real Compare › Simulate and a Withdraw simulation left running on the chart: the chip, the end, the toast with Show (the unit test tracks a made-up run with the same id) |  |
| 186 | script | Each part a card with a heading and no fieldset frame; each track opens with the words 'Track 1' and a line above it | A layout remark: computed borders can be checked by a script, the look needs a glance. |
| 187 | script | On the Apartment tab itself: Go to the field beside the Equity error, which focuses Equity and scrolls to it |  |
| 188 | script | Reset inputs with Undo on the Apartment tab |  |
| 190 | eye | The Planner's notes are one or two sentences each | A remark on wording, not a behaviour: worth closing without a walk. The guide and the learn pages hold the details (their links are checked by test_guide.py and test_learn_pages.py). |
| 192 | script | The menu stays at the top while the tab scrolls; the click scrolls the section into view; Backtest open and Evaluate and Ideas folded at first |  |
| 193 | script | The profile described in one line; Decides on, Context and Overnight listed in the popover (only the trade cap is read) |  |
| 194 | script | A rule of a saved strategy or example changed (the tag comes) and put back as it was (the tag goes) |  |
| 197 | script | The popover's words on the walk-forward and the holdout, its link 'Why so strict', and no long paragraph under the table |  |
| 198 | script | The link 'How ideas are tested' to the guide's Strategies chapter; 'No ideas yet.' in Ideas; where the two lines stand (under the anchors, at the bottom) |  |
| 199 | script | The section's text: the five sections, the anchors, what a reload keeps | Read today: docs/guide/strategies.md 'The Strategy tab' says all three. Safe to close on that. |
| 202 | script | Agents opened from #/agents/reviews/day stays on Day when another profile has the newest saved model; the address #/research/map is rewritten to #/sectors/map |  |
| 203 | script | Forward goes back to where Back left (no test calls goForward) |  |
| 204 | script | In a real browser: Back closes Settings, the palette and Start an account with the page unmoved; after Esc one Back leaves; palette to Planner, Settings, one Back | The router's rules are asserted with a mocked history only. |
| 206 | script | The first Tab after a load shows Skip to content and the next Skip to the side panel; on another page Enter puts the focus on its title |  |
| 207 | script | The same keys on the real drawing toolbar (→ on Trend line, on Cross cursor) and rail; the ? dialog showing the Tabs, Toolbars and Alt+← rows |  |
| 209 | script | The header row stays in view with the surface behind it while a long table scrolls: Trades, Data quality, Planner tables, an account's Journal | One global rule (styles/global.css, thead th sticky); no test scrolls a table. |
| 210 | script | The drawdown stands in a strip of its own at the bottom, about a quarter of the height, on a paper agent's page | Outdated detail: since BT5 the drawdown's ticks are round numbers down from 0, not 0%, the middle and the deepest. |
| 211 | script | The headers Units, Amount ($) and Beyond (units); a bare number in the units cells of an agent's positions and journal |  |
| 212 | script | A skeleton of bars while the indicator preview loads; Data quality's headers on one line; no numbers in Relative strength's sentence under the chart; the 1x1 grid button's icon is a rectangle |  |
| 213 | script | The guide's words on Skip links, Links, the address with reload and Back, and the drawing toolbar's keyboard | Read today: getting-started.md 'Help inside the app' and chart.md 'Views' and 'The drawing toolbar' say all of it. Safe to close on that. |
| 215 | script | The open More menu lies inside the window (the inside-the-window test is of the Snapshot menu at 1440) | More now also holds Hide amounts, Show keyboard shortcuts and Demo steps at 1280. |
| 216 | script | At about 1100 px Create alert and fullscreen are in More while Compare and Replay are still in the bar; from 850 to 1279 px no toolbar button is cut or covered (only the page's own overflow is measured, at 5 widths) and Settings stays in it | Save as default chart was added to the end of the menu since (DEF4). |
| 218 | script | One chart made low by an open results panel keeps the full legend and the watermark | The code still says so (ChartArea.tsx: small = several && smallBox). |
| 219 | script | No symbol watermark on a small chart of the grid ('Synthetic' stays); the market dot in the small line; O, H and L (not only C) in the synced charts |  |
| 220 | script | The button's words with a compared symbol ('2 indicators, 1 compared'); a second click folds again; the other charts stay folded; the RSI pane is untouched |  |
| 221 | script | The dragged split after a reload of the page | A double click now goes back to Settings › Chart's split, half at first (DEF4). |
| 222 | script | The sections' text: what is in More at each width, the phone, the lines between the charts, the small chart's legend | Read today: chart.md 'The top toolbar' and 'Several charts' say all of it. Safe to close on that. |
| 225 | script | National Insurance and health, and the net, in the line; the link 'Income tax' under the card opens the page in the drawer | Outdated: 'Not verified' is no longer shown (ES7, ADR 0275), and its absence is asserted. |
| 226 | script | The badge on the symbol card and in the chart's legend; the stocks and the salary still there after a reload |  |
| 227 | script | ESPP Price added from the dialog's Structure group: its effective discount in the legend, the dashed line and the band up to the price, and the dotted line after RSU line is ticked | A script can read the legend and the line styles; the drawing itself needs a glance. |
| 228 | script | The marks drawn on the chart (Buy, Capital track, the lookback window, the cost, the break-even); the pane's three names Regular, ESPP and RSU; 43.17% from a salary of 25,000 | The marks are drawn on the canvas: a script needs the engine's state or a pixel check. The tab is in More tabs › Analysis since UT2. |
| 229 | script | The 'Equity sweep' chip and the progress with Cancel while it runs; the Sale line drawn on the chart |  |
| 230 | script | At a salary of 400,000 the Refunded card grows; the link 'ESPP' under the plan's card |  |
| 231 | script | The table's 24 months end column on screen; the link 'RSU' under the card |  |
| 232 | script | The link 'Section 102' in the Both plans card |  |
| 233 | script | The title with 200 worlds and 'block bootstrap'; all four cards and four charts; the line at the default 10%; the histogram and End values; Nominal shows larger amounts |  |
| 234 | script | The link 'Simulated worlds' under the card |  |
| 236 | script | The numbers of the four worked examples recomputed by the engine (58 shares at $85, ₪22,711.91; 200 shares with 50 at the cliff, ₪720; section 102's split); the banner 'Checked against the official sources' on each | Read today: the banner and all these numbers are in the pages. No test recomputes them, unlike the Planner's other learn pages (tests/unit/planner/test_learn_examples.py): a gap worth one pytest. |
| 237 | script | The list 'What each part answers' with the four links, and the Market section's picture named planner-market-equity | Read today: both are in docs/guide/planner.md (it links five pages). Safe to close on that. |
| 238 | script | At most 2 decimals on the Equity tab's four views with results on screen (digits.spec reads the Planner's first tab only) | The Sale rate ₪/$ column shows 3 decimals on purpose (3.500, ADR 0105's exception for the exchange rate): the step's 'every number' is outdated there. |
| 240 | script | Area keeps the High source, filled; back on Candles the MSFT line returns to the close |  |
| 241 | script | Two charts of a 1x2 grid, each with a source of its own | The reload is asserted on High rather than Low; the same field. |
| 242 | script | In the app: Price found under Structure, added twice as High and Low, two lines with the bar's high and low in the legend; the four averages in its Source list |  |
| 243 | script | The guide's words: the Source items under Chart type, and Price in the list of Structure indicators | The learn page's half is asserted (price is in V2_PAGES: Formula, Defaults, How to read it, Exercise). Read today: chart.md 'Chart type' and indicators-and-analysis.md line 272 have both. Safe to close on that. |
| 519 | script | The table of 11 steps, each with a learn page and a guide section; the pages' example numbers (0.50R, 1.51R, 40% on 40 and 1,000 entries, a skill of 5%, 91 of 100) against the code; a limits section and a guide link on every DT page | Read today: all the numbers and the 11 rows are there. Outdated: not every page's section is called Limits (trade-sizing: Pitfalls; odds: What it does not tell you; odds-why: What it does not say). |
| 520 | script | The section 'Day trading: where to start' opens the desk chapter with seven steps | Read today: docs/guide/desk.md has it, seven linked steps; scan.png, news.png, alert-my-plan.png and settings-day-trading.png exist. Safe to close on that. |
| 521 | script | The list's group name 'Built-in daily rules (read only)'; a built-in rule backtested on AAPL 1D from the tab; the refusal's words 'is a built-in strategy' on screen |  |
| 522 | script | The words 'Not open yet', 'Range forming' and 'Expired' on screen (their states are asserted in the API) | The tab is in More tabs › Market since UT2, not pinned on the rail. |
| 523 | script | The open tab asks again by itself at a 5m close (the timing is asserted as a function, not wired to the tab) | With a stubbed scan and a fake clock no market hours are needed. |
| 525 | script | A Side picked in the tab stays when Settings changes it | The unit test's title claims it ('until it is changed here'), its body does not check it. |
| 528 | script | The earnings headlines of the last days under the form; no form on an ETF; the names of the three When choices |  |
| 529 | script | With a tag hidden in Settings the count per bar, the marks on the chart and the event study stay as they were |  |
| 531 | script | Another symbol takes the list of reasons away | The code does it (DeskStepBody.tsx: <DeskTrigger key={symbol}>). |
| 533 | script | The ATR's value in the form; 'low / high' disabled on 1D; the words of the refusal with the default 15 minutes |  |
| 534 | script | Stop at least × the spread set to 1 lets the tight stop pass; Save as my default pressed in the exit form itself then listed in Settings › My defaults |  |
| 535 | script | On screen: the flat-by hour and the bars left, the 'Since …' column's header, the 5% and 95% rows; ± bars = 5 raises the number of paths shown |  |
| 536 | script | the fix in the message ("draw the entry earlier, or turn Same time of day off") and the message on screen; the shorter horizon shown on the Plan tab once flat-by is 15:30 |  |
| 537 | script | the rows All history, Since..., Random bar and Random bar, recent on screen; the t beside the lift; the level rounded to the symbol's tick; a real Run of the History tab itself (only the Desk's is in E2E) |  |
| 538 | script | with Commission = 0 the break-even falls and "configurations tried" becomes 2 (the tests change the horizon or the flat-by, not the commission) |  |
| 540 | script | the form's Run with a strategy picked, and with one of DT6's built-in daily rules (the API test runs the user's example file) |  |
| 541 | script | a history firing still open is closed on the last bar that ends by 15:30 (only fewer entries is asserted, and the clock's own last-bar rule in its unit tests) |  |
| 542 | script | moving the entry shows "The entry moved since the History tab's Run: Run it again." |  |
| 543 | script | the entry listed in Settings > My defaults > Setup history; Interval confidence set to 99% in Settings reaches a Run and widens the interval; the Near field itself refusing a value past Far; Reset section and Undo on the Day trading section |  |
| 547 | eye | the word "Kept" on screen; on 5m bars the Session clock enters the sources (only its input is unit-tested) | test_odds.py's docstring says the E2E 5m bars are too short for a month's volatility, so the 5m clause needs longer bars than the E2E data has (the real app, or a synthetic symbol). |
| 548 | script | after the model's Meta-label filter card is opened (its walk done), the source enters the next Run |  |
| 549 | script | Least events typed in Settings reaches the Run; Reset section brings 50 back | The step is outdated on one point: the ranges read "Least residuals" (min_residuals, odds.py _ranges), not Least events, so Least events = 10000 alone leaves them; the test sets both. |
| 550 | script | the Settings fields (Calibration = Isotonic, Least points in an isotonic end block) typed on screen and sent with the Run |  |
| 551 | script | the size line's other parts on screen (Long N at ..., -$... at the stop, "bound by ...") and the badge Thin | The tab is called Check today, not Size & check. |
| 552 | script | the table Evidence criteria on screen, with PBO "Skipped" |  |
| 553 | script | on screen: "Sized at it, the worse price for a long/short", and the sentence that explains a size of 0 under the minimum reward to risk | The E2E prices are old, so the check needs a stubbed fresh price or a vitest on SizeAnswer. |
| 556 | script | picking a paper account in the Account field sends it and the line names its equity and cash; "(no stop: 1-day 99% VaR)" beside a counted position without a stop, on screen and in the API |  |
| 557 | script | changing a row's symbol, weight and the Budget on screen; the table's Units, Bound by and Last price (age) columns and the word dropped |  |
| 560 | script | a change in Settings > Sizing or Pre-trade check moves the open Check tab at once (the request takes the store, no test changes it while the tab is open) | All the default numbers named are held by the recorded settings document (nt7_settings_before.json). |
| 565 | script | the four fields edited on screen; Close searched = 1 narrows the range shown; no DT11 or DT4 number moves with it (the test compares with and without the card, not two values of the field) |  |
| 568 | script | on screen in the Alerts tab: the word Expired, the button "Delete expired (n)", and "late, due <time>" in the log |  |
| 569 | script | the four fields edited in Settings > Day trading > Alerts; Flat-by minutes before changed from 5 and sent by Alert my plan |  |
| 571 | script | the decision's frozen line on screen: the prices on the tick, the units beside DT4's, the evidence level and PASS or BLOCK (the API's record of them is asserted) |  |
| 575 | script | the Odds step after a Run made on the Desk: Done, "The Odds Run is of this drawing and this bar" |  |
| 576 | script | the badge Skipped on screen (the rule that sets it is asserted) |  |
| 577 | script | a step unticked in Settings > Desk steps shown makes the counter "x of y steps done" smaller (the test hides steps through the store and does not read the counter) |  |
| 578 | script | the link "how the desk works" opens the Learn page day-trade-desk; the ? opens the guide's Desk chapter and its picture loads | Only the generic mechanisms are tested: a dialog's ? (GuideButton.test.tsx) and a chapter's picture path (LearnPage.test.tsx). |
| 587 | script | at 800 px high the section list scrolls to About; Settings' own ? opens the open section's heading in the guide's Settings chapter | There are 23 sections today (settingsIndex.ts SECTIONS: also Quant, Portfolio, Tax, Notifications); the step (19) and its OP3 remark (22) are the outdated ones. |
| 588 | script | `log` offers "Log level · Keys & privacy" |  |
| 591 | script | under Always: removing one drawing or one alert, the Planner's Reset inputs, and loading a scenario ask first | The code asks in all of them (askFirst in scenarioState.ts, PlannerScenarios.tsx, drawingRemoval.ts, alertChanges.ts). |
| 596 | script | the text keeps its size at Comfortable; Motion = Reduced with a system that asks for none stops the CSS animations; the outline is really thicker under Focus ring = Bold (only the attribute is asserted) |  |
| 597 | script | the candles (without colours of your own) and the Theme previews turn too; the Correlation pair moves to purple/teal in the app under Blue up; an error stays red; Gain and loss text = Bold makes the text heavier |  |
| 598 | script | Font and Chart text applied on screen at once (the app's font family, the chart's axis size, Follow text size); Watchlist heatmap Off, Subtle and Strong on the watchlist's tiles | The fallback of a font that is not installed is the browser's own (a CSS font list). |
| 600 | script | Grid lines = Off, Crosshair = Magnet to close, and that the change reaches every open chart of a grid at once |  |
| 601 | script | Reset chart view (Alt+R) shows the set number of bars; a range button (1M) keeps the set right margin; the field marks 80 as invalid |  |
| 602 | script | the dashed line drawn on a 5m or 1h chart once the switch is on, a stock's by its exchange and BTC's by UTC, and none on 1D (ChartArea.tsx passes them; no test turns it on) |  |
| 604 | script | the grid at 60% from Settings in the browser and after a double click; Small chart off gives a small chart its full legend; Small chart under width = 900 folds a 640 px chart |  |
| 607 | script | the default chart's type, source and scale shown and changed in the section; Reset all puts it back too, with Undo |  |
| 611 | script | the watchlist, the Data window and a backtest's KPIs written again at once after the dialog closes (only the legend is asserted) | (2.34) assumes the rounding "half to even" left from the step before; with the default rounding it is (2.35). |
| 612 | script | the price axis and the crosshair's label with 4 digits, and back to the symbol's tick | The axis and the crosshair are drawn on the canvas: read them through the engine's price format. |
| 613 | script | the same in the watchlist's change column and the legend (no minus, red; then the plain text colour with the minus) |  |
| 615 | script | a new agent note written with the saved number settings (brackets) |  |
| 618 | script | on screen after the change, without a reload: the Data window, a trades table and a date field's placeholder and typing in YYYY-MM-DD |  |
| 619 | script | the Planner's Rate scenario > Period from field shows Nov 2026, and a date field on screen takes 11/20/2026 under MM/DD/YYYY |  |
| 623 | script | the relative time in the alerts, the news, Practice, Recommendations and the reviews; the full time on hover; the refresh every minute (EventTime has no test) |  |
| 625 | script | the Planner's and the Agents' amounts and the fields' unit change at once on those pages; a new agent note in the same form |  |
| 626 | script | the cards of Market plan, Equity and a paper account in dollars with the shekels in brackets; Reset section on Currency |  |
| 627 | script | the six fields on screen with their default values (15 s, 60 s, 60 s, 5 s, 200, 7) | The values themselves are held by the recorded settings document; only the binding of the fields is open. |
| 628 | script | switched on in Settings, the legend's News marks is pressed (and the other way); Earnings headlines shown = 5 shows five on the News tab | NewsToggle.tsx reads and writes the same field, news.marks. |
| 631 | script | the watchlist asks for prices every 5 s once it is set; the buttons "Use .env's (...)" of Other bars cached and Bank of Israel series kept; Backfill from shows 2016 with no comma |  |
| 633 | script | the card's hover text "Dollar rate: the Bank of Israel (Yahoo after its last day)..."; Reset inputs puts an older plan on Settings' source; the paper accounts and Evaluation stay on the official rate whatever Settings says |  |
| 634 | script | on screen: Standard deviation = Sample (n - 1), Seed 0, Held out 30, Trades a leaderboard row needs 30, and the six VaR boxes with the three ticked at first | The step is outdated on one number: the risk-free rate is 2% since BT1 (settings.py NEW_RISK_FREE_PCT, demo step 2090), with "Idle cash earns this rate" ticked. |
| 636 | script | the same line under the results of Sweep, Walk-forward and Research (CalcNote is there in code, no test reads it) | Outdated since BT1: with "Idle cash earns this rate" on (the default) the line reads "Idle cash earns 4.00% a year...", and the CAGR and the equity do move; they stay the same only with it off, which is what the API test asserts. |
| 638 | script | the words "Redrawn 500 times from seed 7." under Evaluate > Luck |  |
| 639 | script | the Risk tab's Confidence offers only the chosen levels and its tables show them; a my default with a level not chosen opens on the nearest in the tab |  |
| 640 | script | on screen with Held out = 20: "80%" in Ideas and "the last 20% of the span" in How the leaderboard ranks; the changed holdout (not another field) turns Resume into Run; "(40 needed)" on a new run; Reset section | The last clause (a new run with no "computed with" line) is outdated since BT1, see 635. |
| 641 | script | the other fields on screen with their defaults (Capital, Commission, A coin's commission, Slippage, per unit, per fill, Auction fills, Sizing and its value) | The numbers are held by the recorded document and by the frontend = backend test; only the binding of the fields is open. |
| 642 | script | Reset to app default puts More costs back too (Short borrow and the slippage by range) |  |
| 643 | script | Save as my default on BTC writes A coin's commission and leaves the stock's |  |
| 644 | script | after a reload the Strategy tab and the Leaderboard both open on Swing; an open strategy or an address wins |  |
| 645 | script | the groups and the fields on screen with these values | Outdated: Gains tax and Dividend tax moved to Settings > Tax > Rates (RM0, TaxSettings.tsx); Planner > Taxes keeps only the early study-fund tax, and a group "What counts as better" was added. |
| 647 | script | the message "Saved as my default; also in Settings › Planner." |  |
| 650 | script | on the Withdraw tab: the two pairs of buttons; Retire's Save writes only its four fields (retirement age, provident fund, early study-fund tax, worlds) and not Simulate's | Today an old scenario without Withdraw settings leaves the Withdraw form as it is, still following Settings where it did. |
| 651 | script | the seven groups and the other fields on screen with these values | Every number the step names is in the recorded document; only the binding of the fields is open. |
| 653 | script | the message "Saved as my default; also in Settings › Equity." |  |
| 656 | script | The panel's Save as my default and Reset to app default buttons, on the Compare and on the Sweep tab (only the function under them is tested); a saved layout with an open panel keeps its own values after Settings changed. |  |
| 658 | script | The four groups on the screen with their values (only Recommendations a board = 5 is read on the screen; the rest are held as defaults of the document, not as the fields shown). | The step is outdated in one place: Background always is on at first (AgentsSettings.tsx, NT1), so Background from and Background hours are hidden until it is off; their defaults are still 15 and 9. |
| 659 | script | With Limits of = Day the fields shown are Day's (Positions 8, Daily loss 2, Kill switch 10); GAM refused below Down to linear below. | 2.6 is typed in the test, not 2.5; both round to 3. |
| 660 | script | On the screen: the Capital (1/3) term of a ticket, over 3 times in Capital split (shown with Risk parity), a stored board that keeps its numbers after the settings changed, and the Filter card and line that go and come back with the switch. |  |
| 661 | script | The same buttons and starting values in New paper agent; Target volatility % from Settings in Start a portfolio; the running account's hash and P&L compared before and after. |  |
| 663 | script | On the screen: every task's Model and Effort and Longest answer = 16,000 at first; the text No key in .env: Claude is off in Settings › Claude; a pick beside Review now leaves Settings as it was (needs a key or a stubbed /api/assistant). | Today there are seven tasks: the chat was added. |
| 667 | script | The words of the Claude row: symbols and numbers, never a key, only when asked (app/privacy.py). | Seven destinations and four keys today (Telegram, NT1); the exact list of hosts is asserted, and backend/tests/unit/test_alpaca_safety.py holds that there is no other Alpaca host. The Claude row now also names the chat's context and the journal's notes. |
| 670 | script | Dashed kept through the panel to a new EMA's line; the same default when added from the command palette or the chart's menu; the default chart not moved. |  |
| 671 | script | Reset to defaults goes back to my 20 when there is one (tested only with none: 9); in Settings, Length refuses 0 and 5001, a line's colour, and Undo after Delete of an indicator (tested on a drawing). |  |
| 675 | script | Save as my default on the Trade plan's Account 25,000 and Risk % 0.5, a new Trade plan drawing that opens with them, and the Trade plan group in My defaults with Delete, its question and Undo. | No test saves the trade_plan entry; the buttons themselves are the Risk tab's (MyDefaultButtons). |
| 676 | script | After the reset only Trade plan stays listed in My defaults, and its Delete works with Undo (with 675). |  |
| 680 | script | Each key's size; the folds go back too; the settings and the layouts are as they were after Forget; Reset section of Storage. |  |
| 687 | script | At 375 px, Comfortable and 140%: the sections Numbers, Dates & time, Day trading, Quant, Portfolio, Notifications and My defaults, and the Planner's tabs other than Equity. | Every section the step names is held; Agents, Claude, Calculations, Backtests, Market data, Storage and Currency too. |
| 688 | script | A heading for each section of the dialog, in its order, each with a picture; my default in the two other chapters. | Read today: docs/guide/settings.md has the 23 sections of SECTIONS (settingsIndex.ts) in the same order; General (its picture is the chapter's first) and My defaults have no picture of their own. A test comparing SECTIONS with the chapter's headings would close it. |
| 713 | script | The columns Constant, same bars and Skill drawn for every source in the Out of sample table. |  |
| 714 | script | Reset section puts the confidence back to 95. |  |
| 722 | script | The texts of the pages and of the two documents. | Read today, all there: docs/indicators/odds.md:115 (Beating it, or luck, with the formula), docs/indicators/setup-history.md:134 (a gap through the stop), docs/adr/0144-dt-review-open-items.md, docs/DT_REVIEW.md:73. Can be closed on that reading. |
| 869 | script | The section's own content: the four steps, the list Reading the verdicts and the paragraph on p and q, BH against BY. | Read today, all there in docs/guide/research.md:10-61 with the step's words. The links are held by the test. |
| 874 | script | The member count falls with 2020; 2020 and back to 2016 downloads nothing again; a research-only member is not found by the symbol search or the ORB scan. |  |
| 877 | script | asserted below the screen only | The two ends are tested apart (the setting stored, the run's method written); no test runs Recompute under BY. |
| 879 | script | The words Below its range, Inside and No range yet; p and q with 3 digits in a row; a factor with \|t\| ≥ 2 marked; an error of the series shown as a message. | Outdated in the step: QB10 fixed QB-D9, a research-only stock's factor card no longer fails. |
| 881 | script | The row Correlation with its sector in a ticket (after a Relations run), and the Factor exposure card in the backtest's Calendar and in a paper account. | The code is there (TicketView.tsx, BacktestPanel.tsx, AccountDetail.tsx); no test draws any of the three. The E2E data has no factor ETFs, so the cards name the missing ones. |
| 883 | script | Typing 40 in Shortest half-life while Longest is 30 saves nothing; Reset section gives 60, 2, 30 and 1.25. |  |
| 884 | script | The indicator added on NVDA's chart: its name, XLK in its legend or settings, and the levels at ±1.25 and ±0.5 (registry: residual_mr.py:134). |  |
| 885 | script | asserted below the screen only | Held at the API (the save and the refusal), not on the screen; the family's name comes from families.py:353. |
| 886 | script | The words Not enough data in the table when a Sharpe is missing; the counts with a thousands comma (1,000 daily returns: Covariance window = 1000). |  |
| 887 | script | VaR and ES are larger at 99% than at 95%. |  |
| 888 | script | On the screen: the Weekly returns note, the sentence that Hybrid on weekly returns is Ledoit-Wolf, the words a guide with a shrunk mean or covariance, and that it goes when there is no tangency. | The Ledoit-Wolf sentence shows only with Covariance = Hybrid (PortfolioTab.tsx). |
| 889 | script | Reset section of Quant; the Weights list of Start a portfolio (ERC, HRP and Capped minimum variance in it, Equal chosen at first). |  |
| 890 | script | SPY's own row reads The benchmark; every method's name on the screen; Not enough data where a Sharpe is missing. |  |
| 892 | script | Cancel pressed on the screen during the run: the progress goes and no error shows. | len(configs(3.0)) is 67 today, as in the step. |
| 893 | script | Most in one symbol refuses a typed 0; the set QQQ against its members (not in the E2E universe: its members are few). | Outdated in the step: the set TA35 against Tel Aviv was removed (QB-D17). |
| 895 | script | The four fields at first on the screen (BH, q 0.10, α 0.05, block 21) and the words the family's FDR in the explanations. |  |
| 896 | script | All three inside a sweep's result: the line The best point against buy-and-hold, the family's paragraph, and Other settings after a change of q (the sweep's tests use an answer without a family). |  |
| 897 | script | In Luck & skill: the line Against buy-and-hold with its verdict, and Other settings after a change. |  |
| 898 | script | The Survives column, Family in the detail, Tests on each symbol's family, Run tests the same rows again after a change of α, and Its family in a ticket. | Only the CSV column survives is asserted (Leaderboard.test.tsx). All the texts are in LeaderboardBoard.tsx and TicketView.tsx. |
| 899 | script | The columns p and Among the sources with their words (Beats the constant, Not shown better, Not tested) on the screen. |  |
| 901 | script | The fact Test with the method, its q and the cost a side, and the survivorship line, on the screen. | The share that differs from the Universe tab's is the user's decision (QB-D3, kept as it is, ADR 0159): nothing is waiting any more. |
| 905 | script | The headers Their return, net and Trading stocks, gross; the table scrolls; the text No stored board has reached its horizon yet (true on the E2E data after a run). |  |
| 906 | script | The recommendations' tickets and the paper accounts read the same before and after a ranking run. |  |
| 907 | script | The family Versus a benchmark with its three indicators, and ADX and DMI, 12-1 Momentum, 52-Week High Nearness, Keltner Channels, Supertrend and RVOL listed in the Indicators dialog and drawn on AAPL. | The formulas are held by golden models (test_golden_qb6.py). |
| 908 | script | On the chart: ADX's levels at 20 and 25, Supertrend green under and red over the price, the squeeze background and Mark squeeze that takes it off. |  |
| 911 | script | The index quant page opens from Ctrl+K; each study number names its source. | Read today: docs/indicators/quant.md links the 18 pages, and residual-mean-reversion.md:133 has Avellaneda and Lee's numbers with their source. |
| 934 | script | The axis text Entry: s-score under (short: over minus it) on the leaderboard (families.py:356). |  |
| 935 | script | The commission, the slippage and the 1% borrow written in the ETF lab's Paper only note; · Ruined in the Portfolio tab; Not enough data on the screen for a missing Sharpe. | The Paper only note is the ETF lab's; the Portfolio tab writes the same costs under its constrained table. |
| 941 | script | The note drawn in the Portfolio tab with Set = Tel Aviv 35 (the E2E data gives it: TEVA.TA alone). |  |
| 943 | script | The note without a rate drawn in the tab (the same paragraph as 941's: with 941 closed on the screen, this one is held too). |  |
| 992 | script | S over a split and H over a half day that is a bar of the chart, both as circles above the bar; no H on a crypto symbol (tested on a symbol off the NYSE). | A unit test on useChartMarks holds it; the canvas itself is not readable by a script. |
| 993 | script | The colour of a decision's arrow: green for a gain, red for a loss, blue while open; the decision's row marked in the Journal. |  |
| 1001 | script | asserted below the screen only | Held in the alert service, where Create alert's answer is made; the form's error line shows any refusal. |
| 1005 | script | 24/12 Early close, 25/12 Christmas and 1/1 New Year's Day by name and day; the key Alt+Shift+6. | The same table is held on November 2026. |
| 1006 | script | The Watchlist filter; the chart opens at the event's own day (the E2E checks the symbol only). |  |
| 1007 | script | The time of the computation in the line above the table; the key Alt+Shift+7. | Open screener is behind More tabs on the rail today. The left-out list shows the short name (SPX). |
| 1010 | script | The words Stopped: only the symbols reached so far (the unit test's answer is not partial). |  |
| 1016 | script | Swing's Context line 4h, 1D, 1W, 1M (once its bar has closed) in About the Swing profile, and 4h (closed bars) in the editor. | Swing's intervals in the code are 4h, 1D, 1W and 1M, as in the step. |
| 1018 | script | After the click the account's Journal tab is open with that row marked. |  |
| 1019 | script | The Setup column in an account's Journal, with the strategy's name (AccountDetail.tsx:491). |  |
| 1022 | script | The saved screens in the exported file, and an import that merges them by name. |  |
| 1023 | script | The table's title and its rows. | Read today: docs/guide/getting-started.md:106 has the table with ten rows, a row an addition (not a row a round), each with its place and its links. The links are held by the test. |
| 1025 | script | The two sentences of the guide. | Read today, both there: docs/guide/chart.md:225 (a spread's level of exactly 0 re-arms once the price is back across zero) and docs/guide/chart.md:1302 (the screener on dividend-adjusted prices). Can be closed on that reading. |
| 1117 | script | The rows each template fills in the form, and that they can be edited, for the lined-up averages, 52-week high + RVOL and Keltner squeeze release. | Moving averages lined up (SMA) gives five rows today, not four: 20 > 50, 50 > 200 and one for each average rising (watcherTemplates.ts:24). |
| 1119 | script | The field typed to 10 in Settings is saved and then used by Create watcher in the app: the dialog shows "over the cap of 10"; back to 1,000. (The refusal is tested on the API with an injected setting.) | Defaults 1,000 / 3 / 06:00 and the three controls are held; only the path from the screen field to the refusal is not. |
| 1123 | script | In the Screener: after a save the row itself shows the written-out text; rsi(14) with "is true" shows "a number is not true or false: compare it (e.g. > 0)" on screen. |  |
| 1124 | script | The Watchers list line "· strategies/breakout_weekly_trend.py, both entry". | The refusal reads "reads the future" today. The list line comes from alertText.ts:28, which no test renders for a strategy. |
| 1126 | script | Ctrl+K "Open watch board" and the Watchers tab's "Open the board" lead to the board; Board prices every (s) shows 2; Start-up view offers Watch board. |  |
| 1127 | script | On screen: a click on a column header sorts the rows; Filter by watcher filters them (both held only as pure functions). | Outdated text: since LK8 (ADR 0219) Distance is in the condition's own units with σ and ATR, not in %, and there is a Blocking column. |
| 1131 | script | Settings shows the default values (Long, 10 Bars, check-ins 1h, 1d, 1w, 20, 0.02 / 0.10 / 0.05, SPY, ^TA125.TA, BTC-USD); the empty text of Records ("No record yet."). | The default of every field but the check-ins list is compared with the API's; the values on screen are not read. |
| 1132 | script | With "A Python strategy" the own plan has no Side and no Exit condition; the watcher form's own plan shows Side, Horizon, Counted in, Benchmark, Stop and Target, and the three exit conditions. |  |
| 1133 | script | The text "Waiting for the next bar’s open" of a trade in the state "waiting". | The firing itself needs live bars; the backend tests play it on a clock, so only the text is left (a stubbed answer). |
| 1135 | script | On screen: "exit … at the target"; a record's R with its interval and "target first" (computed in test_the_record_by_hand_and_too_few, not rendered). |  |
| 1136 | script | Cancel during a run of the study; the Newey-West, median and MFE / MAE cells of "Each horizon"; Settings shows Default horizon 10 and Occurrences at least 20. |  |
| 1137 | script | On screen: Variant offers the three swept values; 1h bars add Hours; the research universe locks Bars at 1D and its survivorship note shows. |  |
| 1138 | script | The buttons on screen: Download CSV of the summary and of the occurrences, and Delete the saved study. |  |
| 1140 | script | Settings shows the default values: Holdout 30, Candidates 1,000, Finalists 20, Proposals 5, Horizon 10, Run every night off, Nightly set = The research universe, Telegram on. | The defaults are in quantSettings.ts (QUANT_DEFAULTS); no test names them. |
| 1147 | script | The page opened from the Learn list with its seven-row table and links (test_learn_links_resolve holds the links; no test opens these pages). | Static text, read today in the files and as the step says; nothing is left for a judgement. Safe to close by reading the page once with a script. |
| 1148 | script | The page's text as opened: the order of precedence, the three-valued table, what is refused. | Static text, read today in docs/indicators/expression.md: all there (with more since LK6 and LK11). The logic itself is asserted in test_the_expressions_worked_example. |
| 1149 | script | The chapter "Notifications and watchers" in the Learn list, opened, with its six steps. | Static text, read today in the file: six steps, each with a link, and the section on the daily limit. The Agent step links to Agents now, not Sectors. |
| 1489 | script | On screen: under the crosshair 30 bars back Lagging span equals the close 25 bars later; Displacement 1 in the settings puts it on the close of the last bar and 26 restores it; the colours of the three lines (blue, red, green). | The drawing is held in parts (fill in two colours, the tail ahead, the offsets); a glance at the picture is optional. |
| 1490 | script | The colours: SAR blue, Aroon Up orange and Aroon Down blue (psar.py:87, aroon.py:61-62; no test names them). |  |
| 1491 | script | OBV on SPX shows its volume note, its line at 0; Smoothing None takes the CCI-based MA off the pane; the colours of CCI (blue) and its MA (yellow). |  |
| 1493 | script | The RVol column (Volume ÷ 20-day mean) on screen; the hover "Last closed bar DD/MM/YYYY"; the table scrolls sideways when its columns are wider than the panel. |  |
| 1495 | script | A second click on the day closes its note; the visible heading is "Note of DD/MM/YYYY" (the tests read the group's ISO label). |  |
| 1496 | script | Day note with a day already picked in the calendar opens that day's note (JournalPanel.tsx:94), not today's. |  |
| 1499 | script | The Unkeep button on screen (its API is held); line A full and line B dashed. |  |
| 1502 | script | The report also holds the equity chart with its drawdown strip, the five deepest drawdowns, the rolling Sharpe and volatility and the months; from a dark theme; the charts are vector in the PDF; a plain Ctrl+P prints the screen. | The test already makes the PDF with page.pdf(), so a script can read the rest; the browser's own print dialog needs Windows only for a look. |
| 1523 | script | Alt+Shift+9 and Ctrl+K "Open portfolio" open the page; the dialog shows "An account named Brokerage exists" for a second one. |  |
| 1524 | script | The tag Closed with its hover in the Transactions table; the refused delete of the second buy said on screen with the sale's number. |  |
| 1527 | script | With another file the saved mapping is picked from "Saved mapping" and maps it; the button Undo import in the Imports list (the tests use the toast's Undo) and its refusal on screen. |  |
| 1529 | script | The chart's two lines by name, "Value (ILS)" and "Put in", and the warning of cash below 0 on screen for a ledger with no deposit; the columns From the prices / From the dollar gone in USD. |  |
| 1531 | script | Remove basket on screen puts the fixed value between the balances back; after the save the chart's value moves with SPY and the dollar (held in the backend only). |  |
| 1532 | script | A second price on the same day replaces the first; "Used as" reads "A check" on screen for an account with securities. |  |
| 1533 | script | The dialog opened again shows the saved 10 and 0.1. | The dialog has two more fields since RM: Israel's tax at a sale, and A US broker holds it. |
| 1534 | script | By Sector: a security with no sector is in the row Unclassified (allocation.py:124); no test reads it. |  |
| 1536 | script | asserted below the screen only | Outdated text: the "documented limit" is partly gone; the plan's tax now counts what the year already realized (test_a_sales_tax_counts_what_the_year_already_realized). |
| 1537 | script | The table "Each holding's part" on screen, its parts adding up to the VaR. | There are seven rules today, not five: Drift and US assets were added since (test_the_risk_lists_its_rules). |
| 1538 | script | On screen: the dividends by month under "By month"; the Remove button of the carried loss takes it out of 2025. |  |
| 1539 | script | On the drawn chart: green and red arrows and the dotted line (ChartEngine.ts:1105); a click on Object tree › Markers › My real trades and cost (held only for the Calendar events group, chart-marks.spec.ts). |  |
| 1540 | script | On screen: Rename, Add a section, Delete and + are off with their reason, prices and columns fill in, the Scan runs over the list; the copy keeps a symbol sold later in the ledger. | A symbol sold in full leaves the account's list: asserted (BBB in the first test). |
| 1544 | script | Run on the plan filled from a real ledger; the amount in the message. |  |
| 1546 | script | The chart of the net worth against the portfolio alone; the choice "The Planner's Home tab" takes the tab's apartment as it is. |  |
| 1548 | script | The starting numbers shown in the fields: Smallest trade 1,000, Largest fee 1, and the thresholds 70, 40, 30 and 60 (20 and the VaR level 95 are asserted through the Risk tab). | The step is partly outdated: since RM0 "Capital gain" is in Settings › Tax (frontend/src/components/settingsIndex.ts: Capital gain, tax), not in Rebalancing plan. The section also gained "A group farther from its target than", Messages, Theses and Goals. Every field name is held by the guide walk. |
| 1549 | script | VaR level 99 makes the VaR on the Risk tab larger at once; One holding above 90 turns Largest holding to Within. | Capital gain is now in Settings › Tax and is put back by that section's Reset section, not by Portfolio's. |
| 1551 | script | On screen: the options of Into (they are the API's tradable accounts), and the words of the delete question ("...and the targets by account if they name it"). | Every rule is asserted in the API; the text is in frontend/src/portfolio/PortfolioPage.tsx. |
| 1252 | script | Copy image puts the same picture on the clipboard; no crosshair in the image while the pointer is on the chart (Alt+S). | The line in the image, still selected, without its handles, is asserted. |
| 1253 | script | the whole step | The code leaves the draft and the replay pick out of the image; no test takes a picture in the middle of a drawing or of a replay pick. Comparing two PNGs, as drawings.spec does, would do it. |
| 1267 | script | Each rail button's tooltip shows whole on its left; the mouse wheel scrolls the rail when many buttons are pinned. | The step is partly outdated: since UT2 the default rail fits 1280×800 with nothing to scroll (rail.spec asserts 0 px); it scrolls only with more buttons pinned. |
| 1269 | script | The pointer over the equity chart: the readout does not move the chart; the axis labels whole with large amounts (a capital in the millions). |  |
| 1274 | script | While it computes, Recompute is blocked with its reason ("Computing now: the progress is above."). | The reason is in frontend/src/research/RelationsTab.tsx (blocked). |
| 1276 | script | Each page's header wraps to a second line with no button cut; the tab names stay on one line that scrolls. | The test's title says the header wraps, its body asserts only the page's width. |
| 1281 | script | The groups' headings (Market, Analysis, ...) are visible beside the names. | All the rest is asserted. |
| 1283 | script | Move down (and that the last one's is disabled); the rail on screen takes the new order. | The buttons are named "Move Alerts up", not "Move up". |
| 1285 | script | The browser's Forward returns to the next view with its address (Back is asserted). |  |
| 1286 | script | Settings › Appearance › Motion on Reduced (the tests set the system's wish, not the setting) gives no fade, and the side panel's content does not slide. | App puts the setting on the root as data-reduced, and both the fade and the CSS read it; no test asserts that attribute. |
| 1287 | script | the whole step | The widths right after a change of tab are asserted (sidepanel.spec), the slide is not: a script can read the content's running animation (getAnimations) and that the panel's width has none. How it feels is for the eye. |
| 1304 | script | A double click on the edge returns Desk to its first width (asserted for the learn panel and in the store, not for a tab of the side panel). |  |
| 1305 | script | Scan and the Journal wide: two columns, and Lessons across both (two columns are asserted for Strategy only). |  |
| 1307 | script | Dragging the line with the mouse, the down arrow, and the line's place after a reload. |  |
| 1308 | script | Esc on the line itself closes the lower tab; Esc in the Rename field of a saved run in Strategy below cancels the rename and leaves the tab. | Esc from Close, and that a key in the content is left to it, are asserted. |
| 1311 | script | Back in a wide window the lower tab returns. | All the rest is asserted. |
| 1326 | script | In the browser: symbols opened from the search, the watchlist and the board enter Recent, and the list is there after a reload. | The order, no repeats, and its going away on typing are asserted; the server keeps the list, no test reloads the page. |
| 1327 | script | After Clear recent the group and the button are gone from the dialog (the test reads the store only). |  |
| 1328 | script | On the chart: the colour and the width set in the floating toolbar, then the next line drawn has them, also after a reload. |  |
| 1330 | script | A long note with a second line: one line under the legend, cut, with the whole text in the tooltip; the Hebrew stands on the right. |  |
| 1331 | script | After Delete note it is gone from Symbol details and from the watchlist row too (only the legend is asserted); Edit note… opens the dialog with the text. |  |
| 1334 | script | The heading "Seasonality: log return per day", the column headers, and that "how it is tested" opens the learn page. |  |
| 1335 | script | On screen: the same tables on 5m; the heading turns to simple with the range's Returns; ADJ off moves the numbers a little; no flicker at each replay step; the words "No seasonality: ..." on AAPL-SPY. |  |
| 1336 | script | What is drawn: the histogram on the right in the two colours, the POC line and the darker 70%, and that it changes with a scroll and a zoom. | The numbers, the quarter width and "nothing without volume" are asserted; a script can compare pixels, how it looks is for the eye. |
| 1337 | script | On 5m the profiles are drawn (only the 1D "none" is asserted through the chart); a fast scroll on 1m stays smooth. | The smoothness on the user's own long 1m history is for the eye; a frame-time budget on the E2E bars can be scripted. |
| 1338 | script | The profile after a reload and on another interval; Hide all drawings hides it; moving a point computes it again; two clicks instead of a drag. |  |
| 1354 | script | The four starting numbers on screen (8, 5, 10, 200), and the refusal of 0 and 30 in Tool calls an answer. | The step is outdated on one point: a number out of range is no longer moved into the range; since UX2 it stays as typed with its error under it and is not saved (NumberField). Not a bug. |
| 1356 | script | The field in Settings › Indicators & drawings moves it, and the open search shows three, then no Recent (the test works on the store). |  |
| 1360 | script | Export ahead: its four choices, that another one moves the link's end, and that it is kept after a reload. | 12 months ("1 year") is the app's start value, so the step as written cannot tell a kept choice from the default: a script should pick another. |
| 1364 | script | A run of the research agent takes both settings (4 gives fours, Pairs 100% gives no triples); the values 3 and 60% on screen. |  |
| 1365 | script | The new run counts by the new number of bins (its result differs); 10 at first and the limits 5 to 20 on screen; the note that the run is stale on the Ranking tab. |  |
| 1368 | script | The time on the row. | All the rest is asserted (the store keeps only a toast with an action, so "Saved as my default" is not kept as "Copied" is not). |
| 1373 | script | A real failure in the page (Copy price with the clipboard refused) reaches the bell; one while the backend is off is not kept. | The E2E posts the messages itself. frontend/src/api/inbox.ts drops a post that fails. |
| 1396 | script | The holdings by the size of their move, each with its change in the security's currency and in percent; Open portfolio opens the page. |  |
| 1397 | script | Open data quality (the side panel), Open accounts (Agents › Accounts) and Open proposals (Sectors › Agent). | Since ER4 a block with nothing new has no button of its own: its name in the line "Nothing new in:" opens the same place. |
| 1401 | script | The choice Today: the next opening is on Today (asserted with Markets). |  |
| 1418 | script | The value axis takes the range's own values; a zoom inside one year shows the window's first and last day on the Israel charts. |  |
| 1419 | script | The point under the pointer stays in its place (the zoom is around it). | In, out, ⌘ and the plain wheel are asserted. |
| 1421 | script | Zoom, Reset zoom and Download PNG on the five Planner charts; the axis in months once zoomed to a few. | The readouts of all five are held by the snapshot (one parameterised test, "on fixed data"). |
| 1422 | script | The frame (readout, zoom, PNG) on Rolling, the Agents' Rolling Sharpe, Residuals, Relations, Breadth, Relative strength and Event results; Scale on the line under the Equity's title. | Asserted on Performance, the Equity and Correlation. The others import the same frame. |
| 1423 | script | Frontier and Rotation: a readout and Download PNG are there and a drag does not zoom; the Frontier's readout is of the nearest point by volatility. |  |
| 1424 | script | the whole step | A comparison with the screens before UT6, which nobody can make by eye now. What can be checked: these four charts have no Reset zoom and no Download PNG, and none of them imports the shared frame (components/pageChart), as ADR 0193 says. |
| 1443 | script | In the app: after a reload and a new run the fold is still closed. | The memory is general.planner_seen of the settings document; the model accepts it (backend/tests/unit/planner/test_notes.py), no test reloads the page. |
| 1444 | script | The sentence on the Apartment tab after Run (only the function that writes it is asserted). |  |
| 1445 | script | The three sentences on the Compare tab, and the order: sentence, chart (or map, or distribution), cards. |  |
| 1446 | script | The two sentences on the Withdraw tab itself (the order of the rest is asserted). |  |
| 1447 | script | The sentences on the Equity tab (ESPP, RSU and the worlds), and Assumptions (1) with "Dividends are not modelled" under them. |  |
| 1454 | script | The dates also show with the pointer only over the strip, and stand on the side that has room, or inside a wide box. |  |
| 1455 | script | "Loading older bars…" stands above the strip, not on it; the box is narrower once the line is longer. |  |
| 1458 | script | Ticked again, the strip returns. | All the rest is asserted: one more line in navigator.spec closes it. |
| 1484 | script | the whole step | The light themes have their own darker warning colour (UT9). styles/tokens.test.ts asserts 4.5:1 on every surface for the text, muted, accent, gain and loss colours, but not for --color-warning-text: adding it to that list replaces the look, given that no module writes warning words with --color-warning. |
| 1560 | script | The card "What counts as better" comes after The two options; Present value, Certainty-equivalent income and Worst year's income are grey too; at End value the CSV has no objective columns and no card by the objective. |  |
| 1561 | script | On the Compare tab: the two cards by the objective and their difference, and the words "score equal by net worth averaged over time". | There are three new cards, not two: one an option and the difference (frontend/src/planner/PlannerScenario.tsx). |
| 1562 | script | On the Compare tab: Met or Missed on each option's card, and the line that says the breakevens stay the End value's. |  |
| 1564 | script | With Average on the Compare tab: the P and the Median difference cards "by net worth averaged over time"; x_objective and y_objective in the windows' CSV, and not there at End value. | The API scores each window; the cards and the columns are in frontend/src/planner/PlannerStudy.tsx, with no test. |
| 1565 | script | The way back in one session: a run at Average and then one at End value puts the Measure on End value, real; the option's words "By the objective: net worth averaged over time". |  |
| 1567 | script | On screen: Risk aversion γ appears for the objective, and the plan shows a "Certainty-equivalent income" card equal to the monthly amount at γ 0, lower at γ 2 with lean years. |  |
| 1568 | script | The "By the objective" section with its histogram after Run history and Simulate; for Reaching a goal the "x% of the starts met the goal" line; the objective column in Two plans side by side. | Only the backend scores are asserted (evidence); nothing on screen is. |
| 1570 | script | Choosing the objective in Settings › Planner moves Compare and Withdraw to it; a saved then loaded scenario brings its own objective back. |  |
| 1571 | script | Only the card’s own link: that a click on "What counts as better" opens this page. |  |
| 1573 | script | The Kind option reads "Resampled copy of a symbol"; an old copy opened for edit shows Method Permutation and Unit Day. |  |
| 1577 | script | On screen: Block 1000 with Unit Month shows "No preview: …" with the explanation in months. |  |
| 1578 | script | Rescaled σ opens at 18; after Create symbol the chart’s Statistics tab shows a yearly return near 7% and a σ near 18%. |  |
| 1580 | script | On the chart: the price axis and the legend show the low price with its digits, not 0.00. |  |
| 1581 | script | On screen: the method written for each fitted parameter; the σ row equal for the source and the twin. | The tests use AAPL; the E2E data has no SPY. |
| 1582 | script | The quick switch of Fit source (the evidence is of the resampled copy’s Source): Fit from and Fit to are the last symbol’s; Create symbol after a fit from the dialog. |  |
| 1586 | script | On screen, a target rule at its defaults: the first card is Lasts or The plan fails, and Injected shows ₪0.00. | "Same numbers before and after" is a one-time regression check, held by the recorded baselines. |
| 1588 | script | The chart’s line text "The plan fails in month 13" (and the card’s date 15/02/2031 for this very plan). |  |
| 1592 | script | On screen, after Run history and Simulate on a target: the cards Targets that last ("… to any higher", two numbers, None), Injected, median with its explanation, and Lasts in; the worlds’ CSV has the column injected_real. |  |
| 1593 | script | With a target rule in both phases: the button "Find each vehicle’s targets that last" and the vehicles table’s column Targets that last (asserted for a fixed amount only). |  |
| 1597 | script | The three options’ names in the Withdrawal rule select. | The rules themselves are asserted, and the guide walk selects each; only the option texts are not. |
| 1598 | script | On screen: Initial rate opens at 5, and a run of ₪1,200,000 shows an income of ₪5,000 in the first month. |  |
| 1607 | script | On screen: with Find the capital needed ticked, the card Capital needed. |  |
| 1608 | script | On screen: the box Find the capital needed is absent under What the Market tab’s plan accumulated; the note shown on the page. |  |
| 1609 | script | Typing another Born on in the Needs and income card changes Until age (asserted for the default birth date only). |  |
| 1612 | script | The six options’ names in Compare’s Simulation method select. |  |
| 1613 | script | The heading after Simulate names "stationary blocks" and "single months" (asserted for block bootstrap, Monte Carlo and K2’s family only). |  |
| 1614 | script | Ticking the box shows the two Rescaled fields (7 and 16); the median at 20 is above, and at 0 below, that of a run without the rescale (only 20 above 0 is asserted). |  |
| 1615 | script | ν is shown for Student-t only and Skew α for skew-normal only; the market’s 5% percentile with Student-t ν=3 is lower than with normal. |  |
| 1616 | script | The other five fields on screen with their values; Bear stays 99 lowers the market’s 5% percentile much. |  |
| 1618 | script | The note above Simulate "Each world starts with the crisis …"; the table’s median and 5% rows and its columns Without the crisis / With it first; the progress starting again for the second run. |  |
| 1619 | script | On screen: Crisis starts with its calendar, and a Simulate with a typed window ending in the With and without the crisis table. |  |
| 1621 | script | The six options’ names in The worlds’ market; the With and without the crisis table on the Withdraw tab with its Median left, real and 5% percentile left, real rows. |  |
| 1622 | script | On the Withdraw tab itself, with both phases ticked: the whole sentence in place of the select (the component test passes a text of its own). |  |
| 1626 | script | The three options’ names in Each deposit is bought. |  |
| 1627 | script | On screen: Path return 5, Above the CPI ticked and At most 3; the line "The rule set N deposits; …" under the table. |  |
| 1629 | script | On screen: the four Buy the dip fields; the table with the columns Buy the dip and As typed and the row Net value, with the cash; the line "N of M saving days bought. Cash left …". |  |
| 1630 | script | A fall of 99: with a one-off deposit the plan runs and says "0 of M saving days bought"; without it, the error "No fall came that buys…"; the Market account row of the vehicles table without the cash. |  |
| 1631 | script | The In yearly steps box on screen; the "A glide path: each deposit buys the weights of its day, …" line under Assumptions. |  |
| 1632 | script | The warning "Value averaging sold ₪X above its path before the withdrawals: …" (value averaging, every year, Sell above the path). |  |
| 1633 | script | The notes "Buy the dip on every realization: …" and "The vehicles get the amounts value averaging decided for the account". |  |
| 1635 | script | A click on the Deposit rules link under the table opens the page. |  |
| 1643 | script | Pair to study is absent with two options; the values of Every option do not move when the pair changes. |  |
| 1645 | script | The table Every option ranked on the page after Run history with three options (asserted on the component alone). |  |
| 1647 | script | The table on the page after Simulate with three options; the third and fourth series’ colours differ from A’s and B’s in both themes. |  |
| 1650 | script | The pair A and C on the page gives the Rent card two rents, with the tooltip "Both rents multiplied alike". |  |
| 1666 | script | While it draws: the button reads "Drawing the map…", with a progress bar and Cancel. |  |
| 1667 | script | On screen: Cancel in the middle of the drawing stops it, and Compare’s results stay. |  |
| 1668 | script | After an edit of the form and Compare, the map is gone until it is drawn again. |  |
| 1669 | script | Pointing at a month reads that month in both charts (only the last month’s readout is asserted); the 50% line of the odds is marked. |  |
| 1670 | script | The note’s text under the odds chart: "By net worth averaged over time…", and for a goal or a slope that the odds follow the real net worth. |  |
| 1671 | script | Over history: Colour by offers Market return (chosen), Inflation and Start year; the legend with the ranges and the diagonal; a point’s readout starts with "The start of …". |  |
| 1672 | script | The page scrolls to the Net worth along the plan chart after the click. |  |
| 1673 | script | After Simulate: the two monthly charts are on the page, and Colour by offers Market return and Inflation only. |  |
| 1675 | script | On the page with three options: the third option’s dashed median, the P(best) by month chart, and the scatter of the pair chosen in Pair to study. |  |
| 1676 | eye | Zoom, Reset zoom and Download PNG on these Planner charts themselves (a script can do it); that the map, the fan and the waterfall read well in a light theme, with a light grey tie (the eye). | The step is outdated on one point: the wheel zooms only with Ctrl held (a plain wheel scrolls the page), by the kit’s own test. The four charts use that shared kit (ChartFrame). |
| 1677 | script | A click on each of the four links under the charts opens its page. |  |
