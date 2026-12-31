# ארכיון הדמו: צעדים שנסגרו

הצעדים של "דמו שממתין לסוף" ב-`HANDOFF.md` שנסגרו, כמו שהם, לפי המסלול שלהם ובאותם מספרים. מתחת לכל צעד כתוב מה סגר אותו. המיון נעשה ב-OP3 (2026-12-20, ‏ADR 0210):
- **בדיקה:** בדיקה אוטומטית (E2E, ‏vitest או pytest) שמבצעת את הצעד ומאמתת את התוצאה שלו. שם הבדיקה מופיע ליד הצעד.
- **CI:** בלוק "הבדיקות על Windows", שה-CI מריץ בכל push (ב-ubuntu וב-Windows).
- **כפול:** צעד אחר ברשימה בודק את אותו הדבר. המספר שלו מופיע ליד הצעד.
- **הוסר:** סבב מאוחר יותר הסיר או החליף את מה שהצעד מתאר.
- **הכנה:** צעד הכנה של מסלול שלא נשאר בו צעד פתוח.
‏1585 עד 1588 משמשים גם את XY18 וגם את TY1: התגית מבדילה ביניהם.

## מסלול Phase UX: להתחיל כאן (‏UX0 עד UX11, ‏UX13 ו-ADR 0117; תשובת המשתמש לפני UX13)

245. ‏[UX0] בפינה של הגרף אין לוגו. בסרגל התחתון, מימין, יש הקישור "Charts by TradingView". ב-Settings › About מופיעים ההודעה, הקישור והרישיון.
   **נסגר (בדיקה):** frontend/src/chart/ChartEngine.test.ts::draws no attribution logo (attributionLogo false); frontend/src/components/BottomBar.test.tsx::ends with the chart library's attribution link; frontend/src/components/AboutSettings.test.tsx::shows the attribution notice, the link to TradingView and the licence
247. ‏[UX11, ‏UX13] חלון ברוחב 1440 ומעלה: ‏Undo, ‏Redo, הנושא וה-snapshot נמצאים בסרגל. בחלון צר יותר הם עוברים לתפריט **More** (⋯). ‏Esc סוגר את התפריט, והפוקוס חוזר לכפתור.
   **נסגר (בדיקה):** frontend/src/components/TopToolbar.test.tsx::shows the chart's controls on the chart only (Undo, Redo, Take a snapshot, Switch to light theme in the bar); frontend/src/components/MoreMenu.test.tsx::is not there when the bar has room for every button (1440); frontend/src/components/MoreMenu.test.tsx::holds what the width leaves out, in order (1280: Undo, Redo, theme, shortcuts, Copy image, Download PNG); frontend/src/components/MoreMenu.test.tsx::Esc closes it and gives the focus back to the button; frontend/e2e/multichart.spec.ts::a small chart: one legend line, its indicators folded; More holds what the bar leaves out (More under 1440 with Undo, Esc gives focus back, no More at 1440)
253. ‏[UX13] בזמן Backfill שרץ (צעד ה-backfill ברשימה הקיימת), הצ'יפ "Backfill N%" בסרגל העליון פותח את Data quality, ולא את Settings.
   **נסגר (בדיקה):** frontend/src/components/RunStatus.test.tsx::the Backfill chip opens its table, the Data quality tab (UX13) (click opens the chart view with sidebarTab quality)
255. ‏[UX8] לבחור את ה-Example ‏MA 20/50 ו-Run backtest: המספרים מופיעים רק בפאנל התוצאות. לשנות פרמטר ולרענן (F5): ה-toast ‏"Draft restored · Discard" והתג "Unsaved changes".
   **נסגר (בדיקה):** frontend/e2e/strategy.spec.ts::Strategy tab: a profile, an example and a Python file, their signals, save and reload (Hindsight ceiling in the Results panel, no Backtest/Performance table in the tab); frontend/e2e/strategy.spec.ts::C0: a calendar rule built in the editor, filled at its own open and close (Unsaved changes, reload shows the Draft restored status and Unsaved changes); frontend/src/store/strategyStore.test.ts::says a draft was restored, and Discard goes back to the saved version
257. ‏[UX6] ‏Save על שורה ב-Leaderboard: ‏"Saved as …" ושלושה כפתורים: See its recommendations, ‏Start an account, ‏Open in the tab.
   **נסגר (בדיקה):** frontend/src/components/Leaderboard.test.tsx::saves a row as the next version and opens it in the tab (Saved as, Open in the tab); frontend/src/components/Leaderboard.test.tsx::after Save: its recommendations, and Start an account only on a model with an edge (UX6); frontend/e2e/strategy.spec.ts::B7a: a leaderboard run in the background, ranked, its top saved and opened
261. ‏[UX7] ‏Compare: לכל אפשרות יש סיכום, ותרחיש שמור יכול להיות אפשרות B.
   **נסגר (בדיקה):** frontend/src/planner/PlannerCompare.test.tsx::says what each option holds and lists the inputs that differ (UX7); frontend/src/planner/PlannerScenarios.test.tsx::loads one option of a scenario as option B, option A as it is (UX7)
264. ‏[UX6] ‏Agents נפתח על הפרופיל של המודל השמור האחרון. בלי מודל שמנצח buy-and-hold, ‏Start an account מושבת, ולידו שורה שמסבירה למה.
   **נסגר (בדיקה):** frontend/src/agents/AgentsPage.test.tsx::opens on the newest model's profile when the current one has none; frontend/e2e/number-fields.spec.ts::every money field shows 10,000,000 whole at ${width} px (Start an account disabled, with the text beats buy-and-hold: save one)
270. ‏[UX13] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npm run e2e -- --trace off e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏Chart

8. ‏[AG3, UG6–UG7] ‏`?` על הגרף: בשורה Redo מופיעים `Ctrl+Y` וגם `Ctrl+Shift+Z`, ומתחת לטבלה "On a Mac, Cmd stands for Ctrl.". ה-`?` של הדיאלוג פותח את Reference → Keyboard shortcuts, עם אותה טבלה כמו בדיאלוג.
   **נסגר (בדיקה):** frontend/src/components/ShortcutsDialog.test.tsx::opens with ?, lists the shortcuts, closes with Esc and gives focus back (Ctrl+Shift+Z and 'On a Mac, Cmd stands for Ctrl.'); frontend/src/components/shortcuts.test.ts::lists every shortcut of the registry, in its order, and no other (the guide Reference's Keyboard shortcuts table equals the registry the dialog renders, incl. Redo `Ctrl+Y` `Ctrl+Shift+Z`); frontend/src/components/GuideButton.test.tsx (a dialog's ? opens its guide section) with ShortcutsDialog guide='guide-reference#keyboard-shortcuts' checked by backend/tests/unit/test_guide.py::test_every_section_a_question_mark_opens_is_a_heading; smoke.spec.ts::? lists the keyboard shortcuts (on the chart)

## ‏Chart › Strategy (בסרגל הצד)

9. ‏[AG1a] ‏Strategy → Leaderboard של כל פרופיל: המשפחות "by a limit" ו-"by a stop" מופיעות ומדורגות.
   **נסגר (בדיקה):** backend/tests/api/test_leaderboard.py::test_families_defaults_and_no_run (the API's families per profile: Position has rsi_pullback_limit and channel_breakout_stop, Day vwap_reversion_limit and opening_range_stop, Long-term 7 families) and ::test_a_planted_edge_is_found_and_saves_as_v1_then_v2 (14 ranked rows: 7 families x 2 sides); backend/tests/unit/test_families.py::test_every_profile_has_a_limit_and_a_stop_family
11. ‏[AG1a] ‏backtest של אסטרטגיה ישנה (market) נותן בדיוק את המספרים שהיו לפני.
   **נסגר (בדיקה):** backend/tests/api/test_backtest.py::test_a_priced_entry_order_counts_what_it_missed (a market strategy: 0 expired, 0 cancelled, and the explicit market entry == the default run); backend/tests/golden/test_backtest_golden.py::test_the_engine_equals_its_golden_model (market orders against the scalar golden model)

## ‏Markets

13. ‏[M2–M3] ‏Markets → Israel, החלק "Israel over time": שבעה גרפים קטנים (ריבית בנק ישראל, ריבית ריאלית, אינפלציה ל-12 חודשים, שינוי חודשי במדד, ‏USD/ILS, ומשכנתאות חדשות צמודות ולא צמודות), עם בחירת טווח. מעבר עם העכבר מציג ערך ותאריך.
   **נסגר (בדיקה):** backend/tests/api/test_markets.py::test_the_macro_history_from_the_offline_snapshots (the seven series in order: boi_rate, real_rate, inflation, cpi_monthly, usd_ils_boi, mortgage_fixed_cpi, mortgage_fixed_unlinked); frontend/src/markets/MacroHistoryCard.test.tsx::charts each series with its last value, and asks for another range; e2e/markets.spec.ts::the market overview (Israel over time: Range 'Since 1994', the hover reads '10.00% (27/01/1994)')
14. ‏[M2–M3] בגרף Real rate, ריחוף מעל מדרגה: היא נופלת ב-16 בחודש (כשהמדד של החודש הקודם ידוע) או ביום של החלטת ריבית, אף פעם לא קודם.
   **נסגר (בדיקה):** backend/tests/unit/macro/test_derived.py::test_the_real_rate_takes_the_known_month_and_no_other (moves on the 16th or on a decision's day, never before), ::test_later_prints_never_change_the_value_on_a_day, ::test_a_month_is_known_from_the_16th_of_the_next_one; e2e/markets.spec.ts (Real rate: −2.13% on 16/09/2026)

## ‏Planner › Market

17. ‏[M2–M3] ‏Planner → Market → Inflation: לסמן "Use a rate and inflation scenario". הצעד הראשון מתמלא בריבית ובאינפלציה של היום. להוסיף צעד ("Add a step"), למשל מחודש 24 ריבית 3.25 ואינפלציה 5.
   **נסגר (בדיקה):** e2e/planner.spec.ts::a rate and inflation scenario in every tab (checks 'Use a rate path', Step 1 fills with today's 0.25 rate and 2.4 inflation, 'Add a step' adds step 2). Label renamed from 'Use a rate and inflation scenario' to 'Use a rate path' (UX6)
20. ‏[M4–M5] ‏Tax base → "By the law (CPI for ₪ assets, USD/ILS for dollar ones, capped)": נכס שקלי צמוד למדד ונכס דולרי לשער.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_tax_years.py::test_by_the_law_at_the_end_a_gain_below_inflation_is_not_taxed_nor_a_loss (₪ asset by the CPI, capped; dollar asset by USD/ILS); PlannerMarket.test.tsx::taxes every year on request (selects base 'law', sent base: 'law'); backend/tests/api/test_planner_tax_years.py::test_each_choice_says_what_it_simplifies ('By the law' note). Field now named 'Taxed on'
21. ‏[M4–M5] לסמן "Rebalance to the weights every year (with the tax by year)". התיבה כבויה כשהמס בסוף.
   **נסגר (בדיקה):** PlannerMarket.test.tsx::taxes every year on request (Rebalance checkbox disabled until Tax timing is 'yearly', then sent rebalance: true); backend/tests/api/test_planner_tax_years.py::test_a_plan_taxed_every_year_has_a_row_a_year (rebalancing sells before the end) and ::test_rebalancing_needs_the_tax_by_year
22. ‏[M4–M5] לסמן "Count a loss as a tax shield": מס שלילי על הפסד, עם הערה שזה לא החוק.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_tax_years.py::test_a_loss_counted_as_a_shield_returns_its_tax (tax −500 on a loss); backend/tests/api/test_planner_tax_years.py::test_each_choice_says_what_it_simplifies (shield: 'not the law' in the notes)
23. ‏[M4–M5] ב-Assets, העמודה Withheld %, למשל 25 לנכס אמריקאי: המס על הדיבידנד בישראל יורד עד גובה הזיכוי.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_tax_years.py::test_the_tax_withheld_abroad_is_credited_up_to_israels; PlannerMarket.test.tsx::taxes every year on request (types 25 in 'Withheld abroad 1', sent withheld_abroad_pct 25). Column now 'Withheld'
25. ‏[M4–M5] לשים 0 בכל עמלה ובכל מס: של החשבון (מס רווחי הון, מס דיבידנד, דמי הפקדה, עמלות קנייה ומכירה ודמי חשבון) ושל שתי הקופות (דמי ניהול, דמי הפקדה ומס). ארבע השורות שוות.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_vehicles.py::test_without_tax_and_fees_the_three_are_the_same_money (study fund, provident lump sum and provident annuity all equal the account's net value); backend/tests/api/test_planner_vehicles.py::test_without_tax_and_fees_the_three_are_the_same_money

## ‏Planner › Compare

28. ‏[M2–M3] מתחת לתוצאות יש "With and without the rate and inflation scenario": טבלה של עם ובלי, ושני גרפים (הריבית והמדד של התרחיש מול ההיסטוריה).
   **נסגר (בדיקה):** e2e/planner.spec.ts::a rate and inflation scenario in every tab (region 'With and without the rate path', its table of 5 rows, the two images: Bank of Israel rate % and CPI, the scenario against history). Heading renamed from '... the rate and inflation scenario' (UX6)
29. ‏[M2–M3] לבחור "A period of history, moved to the plan’s start" ו-Period from 2008-01: ‏Compare רץ. תקופה מאוחרת מדי (למשל 2020-01 לתוכנית ארוכה) נדחית בהודעה "The period from 2020-01 covers … months".
   **נסגר (בדיקה):** e2e/planner.spec.ts::a rate and inflation scenario in every tab (Path 'period', Period from 2008-01: Compare runs; 2020-01: alert 'The period from 2020-01 covers', no results); backend/tests/api/test_rates_scenario.py::test_a_period_too_short_for_the_plan_is_refused

## ‏Planner › Withdraw

30. ‏[M2–M3] ‏Withdraw (עם תוכנית מ-Market), ‏Study ו-Simulate: רצים עם התרחיש. בלי תרחיש, כל מספר זהה למה שהיה לפני הסבב.
   **נסגר (בדיקה):** backend/tests/api/test_rates_scenario.py::test_every_reader_takes_the_scenarios_path (withdraw, withdraw/study, withdraw/simulate and withdraw with the Market plan run 200 on the scenario's path) and ::test_withdraw_continues_a_handed_over_plans_scenario...; backend/tests/api/test_planner_baseline.py::test_no_scenario_moves_no_number (every answer equals the recording; its numbers date from M3 1c98040a, before M6 d4f283f8; the UX4 re-record 63e264d5 moved no number, only warning texts)
31. ‏[M4–M5] ‏Compare ו-Withdraw (עם תוכנית מ-Market) רצים עם Every year. ‏Withdraw מקבל את ה-lots אחרי המס של השנה האחרונה, עם ההפסד שנצבר, בלי מס כפול.
   **נסגר (בדיקה):** backend/tests/api/test_planner_tax_years.py::test_the_withdrawals_pay_no_tax_twice (Withdraw takes the lots after the last year's tax: taken and tax equal the Market plan's) and ::test_compare_takes_the_tax_by_year (Compare run, study and simulate)
39. ‏[M6] בלי התיבה "Run the deposit years in every realization": כל מספר של Withdraw (‏Run, ‏Run history, ‏Simulate) זהה למה שהיה לפני.
   **נסגר (בדיקה):** backend/tests/api/test_planner_baseline.py::test_no_scenario_moves_no_number and backend/tests/api/test_planner_baseline_tax.py::test_no_new_choice_moves_no_number (withdraw, withdraw/study, withdraw/simulate and the Market plan's withdraw equal the recording; its numbers were recorded at M3 1c98040a and M4 e329feb2, before M6 d4f283f8; the UX4 re-record 63e264d5 changed 0 of 36,384 + 11,642 numbers, only 5 warning texts)

## ‏Agents › Recommendations

43. ‏[AG1b] ‏As of יום עבר: הלוח של אותו יום.
   **נסגר (בדיקה):** e2e/agents.spec.ts::AG1b-AG4 (As of 30/06/2005: 'as of 30/06/2005'); backend/tests/api/test_recommendations.py::test_a_past_days_board_reads_only_the_bars_closed_then
44. ‏[AG3] כרטיס בלי גודל: הטקסט "No size" מונה את כל הסיבות (אין יחידה, תחזית תנודתיות, ‏VaR, ‏stop).
   **נסגר (בדיקה):** frontend/src/agents/ticketText.test.ts::an entry with no size names every cause the engine has (NO_SIZE, the text of the card's 'No size:' line: buys no unit, volatility forecast, VaR cap, stop for a size by risk)
45. ‏[AG4] מתחת לכרטיסים: Portfolio עם Equal ו-Risk parity, וטבלה של Symbol, ‏Weight, ‏Amount, ‏Units ו-Cut by, ו-Cash left.
   **נסגר (בדיקה):** frontend/src/agents/BoardPortfolio.test.tsx::shows the capital over the tickets, equally or by risk parity, with the limit that cut (rows: symbol, weight, amount, units, 'per-symbol limit'; Cash left; the Risk parity radio); backend test_recommendations.py::test_a_planted_edge_ranks_first (equal and risk_parity portfolios)
60. ‏[AG7] בלי `ANTHROPIC_API_KEY`: במקום הכפתור כתוב "Claude is off: …", וכל השאר עובד כמו קודם.
   **נסגר (בדיקה):** frontend/src/agents/TicketWhy.test.tsx::says how to turn Claude on, and nothing breaks without it ('Claude is off, so it cannot explain a recommendation', no Explain button); e2e/agents.spec.ts::AG1b-AG4 runs the rest of the Agents screen with Claude off (Reviews tab 'Claude is off, so it cannot review', paper agent, unconditional; the ticket's own note there is inside `if (edge)`)

## ‏Agents › Accounts

63. ‏[AG4] ב-Start an account, מתחת לסכום מופיעות המגבלות של הפרופיל (Exposure 100, ‏Per symbol 25, ‏Positions 12, ‏Daily loss off, ‏Kill switch 20). אפשר לכבות מגבלה בתיבת הסימון שלה או לשנות את הערך.
   **נסגר (בדיקה):** frontend/src/agents/StartAccountPanel.test.tsx::starts the chosen model with the shekels and the limits (Positions 12, 'Daily loss: off', a limit turned on/off by its checkbox, sent exposure 100, per symbol 25, positions 12); backend/tests/api/test_agent_settings.py (Position kill switch 20 by default)
74. ‏[AG3] בלי מפתחות: מופיעה ההערה "No SIP access", וההשוואה עצמה עובדת.
   **נסגר (בדיקה):** frontend/src/agents/ReconciliationTab.test.tsx::a proposal names the profile and changes nothing; no SIP access is said; backend/tests/api/test_reconcile.py::test_on_the_same_bars_every_decision_is_the_same (no keys: every fill NO_TAPE, tape false, the report made)
75. ‏[AG3] בטאב Journal של החשבון: מספר השורות לפני ההשוואה ואחריה זהה. ההשוואה לא כותבת ליומן.
   **נסגר (בדיקה):** backend/tests/api/test_reconcile.py::test_on_the_same_bars_every_decision_is_the_same (the journal read after reconciling equals the rows before)

## ‏Agents › Paper agents

87. ‏[AG8] ‏replay של 2005–2006 על מודל שהנתונים שלו מגיעים מאוחר יותר: בכותרת של ה-agent מופיע הסימון "In-sample" (בריחוף: "Bars up to …: those results are not forward evidence").
   **נסגר (בדיקה):** e2e/agents.spec.ts::AG1b-AG4 (a replay of 2005-2006 on the model's data: 'In-sample' with title 'Bars up to ...: those results are not forward evidence')
88. ‏[AG8] ‏agent ‏forward שהתחיל בעבר: ה-Evaluation שלו סופר רק את ה-sessions שאחרי הנתונים של המודל שלו.
   **נסגר (בדיקה):** backend/tests/api/test_evaluation.py::test_a_forward_agent_started_on_its_model_s_data_counts_from_the_session_after_it
89. ‏[AG0] דרך ה-API (‏`http://localhost:8000/docs` או PowerShell): לשמור אסטרטגיה, ליצור agent מסוג replay על AAPL ו-SPY ‏(2020–2021), להריץ עד 2020-12-31 ואז עד הסוף. ה-equity שווה להרצת watchlist על אותן מניות.
   **נסגר (בדיקה):** backend/tests/api/test_agents.py::test_an_agent_on_symbols_is_their_watchlist_portfolio (equity equals the watchlist run) and ::test_a_run_appends_what_became_known_and_a_look_back_nothing (AAPL and SPY to 2020-12-31 then to the end: the same events as one run)
90. ‏[AG0] ‏`GET /api/agents/{id}/journal`: שורת start, ‏orders ו-fills לפי סדר הסגירה, ושורת run לכל ריצה.
   **נסגר (בדיקה):** backend/tests/api/test_agents.py::test_a_run_appends_what_became_known_and_a_look_back_nothing (a start row first, a run row ending each run, rows in order by seq)
91. ‏[AG0] ‏PUT אחרי ההתחלה מחזיר 409. ריצה אחורה (cursor מוקדם) לא כותבת כלום.
   **נסגר (בדיקה):** backend/tests/api/test_agents.py::test_a_started_agent_refuses_any_change (PUT after the start: 409 agent_started) and ::test_a_run_appends_what_became_known... (a run back to an earlier cursor appends nothing)
92. ‏[AG0] ‏agent מסוג forward רץ עד הנר האחרון שנסגר.
   **נסגר (בדיקה):** backend/tests/api/test_agents.py::test_a_forward_agent_runs_to_the_clock (runs to the last closed bar)
93. ‏[AG1b] מחיקה של agent עם אישור בשם.
   **נסגר (בדיקה):** e2e/agents.spec.ts::AG1b-AG4 (Delete: the confirmation names 'E2E replay', 'Delete E2E replay' removes it)

## ‏Settings (גלגל השיניים)

100. ‏[M0–M1] ‏Settings → Data: הגיבוי האחרון של app.db ושל bars.db, כמה נשמרים ואיפה, ו-Back up now. לחיצה מוסיפה גיבוי לרשימה.
   **נסגר (בדיקה):** frontend/src/components/DataSettings.test.tsx::shows none yet, then the backup Back up now made (app.db and bars.db 'none yet', 'N backups in <folder>', Back up now adds one); backend/tests/api/test_backups.py::test_backups_none_then_one_after_back_up_now. Now under Settings › Storage

## ‏Learn pages (סמל הספר, או Ctrl+K)

102. ‏[AG8] חמשת דפי המושגים החדשים נפתחים: "Paper trading and forward testing", ‏"Reading a recommendation", ‏"Backtest vs live: why they differ", ‏"Risk limits and the kill switch" ו-"Meta-labeling".
   **נסגר (בדיקה):** backend/tests/unit/test_learn_pages.py::test_planner_pages_are_registered (the five AG8 pages are in the app's CONCEPT_PAGES, served by /api/learn) and ::test_planner_page_has_its_sections... (each with every section)
105. ‏[M6] ‏"Retirement in two phases": הנוסחה, הדוגמה (‏1,127, ‏1,000 ו-1,887), המקורות והמגבלות.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_learn_examples.py::test_retirement_example (1,127, 1,000 and 1,887 computed and shown on the page); backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections... (formula, sources and limits)

## מחוץ לאפליקציה

120. ‏[M7] ‏`docs/PHASE_M_REVIEW.md`: טבלת העקרונות, מה תוקן, ושש ההחלטות הפתוחות (התקרה של קופת הגמל, הצעת ה-₪200,000, המהירות של שני השלבים, התראה על nightly אדום, ושתי הבחירות של הריבית הריאלית).
   **נסגר (הוסר):** The six open decisions were settled by the user on 2026-12-04 and built in M8 (ADR 0102): docs/PHASE_M_REVIEW.md 'The user's decisions (2026-12-04)' rows 5 (ceiling 81,711 field), 6 (wait for the ₪200,000 law), 11 (speed), 12 (issue on a red nightly), 13 (Fisher ratio, the 16th); nothing left open to read and decide

## ‏Phase UX (‏UX0, ‏UX1), לפי סדר המסכים

127. ‏[UX0] בעמודת ה-watchlist: ה-sparklines בצבע אפור ניטרלי, לא ירוק או אדום.
   **נסגר (בדיקה):** frontend/src/components/SymbolCard.test.tsx::draws the last closes in a neutral colour (V-8) (renders the Watchlist, the AAPL row sparkline has no up/down class)
128. ‏[UX0] בפס האייקונים של ה-sidebar: ‏Calendar מעומעם. ‏Tab מדלג עליו, ולחיצה עליו לא עושה כלום.
   **נסגר (הוסר):** Calendar is a working view since LP1 (ADR 0150), so the placeholder this step checks is gone; frontend/e2e/calendar.spec.ts::the rail opens the month
130. ‏[UX1] טאב Strategy: לבחור אסטרטגיה, ולהעביר את Position size ל-Fixed money. גם ב-Capital וגם ב-Money, הערך 10,000,000 נראה במלואו.
   **נסגר (בדיקה):** frontend/e2e/number-fields.spec.ts::every money field shows 10,000,000 whole at ${width} px (1280 and 1440, Strategy with the MA 20/50 example and Fixed money: Capital and Money read 10,000,000 and fit)
131. ‏[UX1] לצייר Trade plan. בטאב Trade plan, הערך 10,000,000 נראה במלואו ב-Account.
   **נסגר (בדיקה):** frontend/e2e/number-fields.spec.ts::every money field shows 10,000,000 whole at ${width} px (1280 and 1440, a drawn Trade plan, its Account money field reads 10,000,000 and fits)

## ‏Phase M, ‏M8 (ההחלטות של Phase M וריצות ארוכות ברקע)

142. ‏[M8] ‏Planner → Market → Savings vehicles: לסמן **Compare with a study fund and a provident fund**. ה-**Ceiling ₪ a year (2026)** של קופת הגמל הוא 81,711, ואפשר לשנות אותו. ההרצה מציגה את הטבלה Savings vehicles. ההערה אומרת "chosen by the user (2026-12-04), not confirmed officially" על המס של הרווח הנומינלי מעל התקרה של קרן השתלמות.
   **נסגר (בדיקה):** frontend/e2e/planner.spec.ts::the same deposits in a study fund and a provident fund (Savings vehicles table, Chosen by the user (2026-12-04), not confirmed officially); frontend/src/planner/PlannerMarket.test.tsx::puts the deposits in a study fund and a provident fund (provident ceiling 81,711 sent from the form default, ceiling field editable)
147. ‏[M8] ‏Markets → Israel over time: הריבית הריאלית מחושבת לפי Fisher (למשל -2.13% ב-16/09/2026), והדף "Real rate" מסביר את זה.
   **נסגר (בדיקה):** frontend/e2e/markets.spec.ts::the market overview: index tiles, the map and the movers by the day or a period (G5) (img Real rate: -2.13% on 16/09/2026 in Israel over time, E2E CPI); frontend/src/markets/MacroHistoryCard.test.tsx::charts each series with its last value, and asks for another range (link to #real-rate); backend/tests/unit/planner/test_learn_examples.py::test_real_rate_example (the page's Fisher example)

## ‏UX6 ו-UX7: מילים וזרימות; ה-Planner

184. ‏[UX6] ‏Markets: ללחוץ על קישור של סקטור. ‏Sectors → Returns נפתח כשהשורה של הסקטור פתוחה, גלולה אליה ועם פוקוס.
   **נסגר (בדיקה):** frontend/src/research/ResearchPage.test.tsx::opens on a sector from Markets: Returns, the sector's row open and focused (UX6); frontend/e2e/markets.spec.ts::the market overview: index tiles, the map and the movers by the day or a period (G5) (the Financials title opens Sectors)
189. ‏[UX7] ‏Planner → Compare: מתחת לבחירה יש שורה לכל אפשרות, עם מה שהיא מכילה. כשלאפשרות B יש טפסים משלה: "N inputs differ", ובפתיחה טבלה Input, ‏Option A, ‏Option B. בתרחישים השמורים: לבחור תרחיש, ב-"Its option to load as B" לבחור Option A או Option B, וללחוץ **Load as option B**. אפשרות A נשארת כמו שהיא.
   **נסגר (בדיקה):** frontend/src/planner/PlannerCompare.test.tsx::says what each option holds and lists the inputs that differ (UX7) (a line per option, 2 inputs differ opens the Inputs that differ table with A and B values, the column headers are not asserted by name); frontend/src/planner/PlannerScenarios.test.tsx::loads one option of a scenario as option B, option A as it is (UX7) (Its option to load as B, Load as option B, option A unchanged)

## ‏UX8: הטאב Strategy בחלקים

196. ‏[UX8] לשנות כלל בלי לשמור, להשאיר את פאנל התוצאות על Performance, ולרענן (F5). הסרגל נפתח שוב על Strategy, עם האסטרטגיה והשינוי שלא נשמר (התג Unsaved changes), ה-Capital והעלויות. ה-backtest האחרון מחושב שוב, ופאנל התוצאות פתוח על Performance. מופיעה ההודעה **Draft restored** עם **Discard**, ו-Discard מחזיר את הגרסה השמורה.
   **נסגר (בדיקה):** frontend/e2e/strategy.spec.ts::C0: a calendar rule built in the editor, filled at its own open and close (reload: Draft restored, the editor, Unsaved changes, Results panel Performance tab selected, trades recomputed); frontend/src/store/strategyStore.test.ts::says a draft was restored, and Discard goes back to the saved version; frontend/src/store/strategyStore.test.ts::keeps what has the right shape, and the run shares the current strategy (capital and costs kept)

## ‏UX9 ו-UX10: כתובות, Back והמקלדת; טקסט, טבלאות וגרפים

201. ‏[UX9] לעבור בין התצוגות והטאבים: שורת הכתובת משתנה, למשל `#/chart`, ‏`#/sectors/relative-strength`, ‏`#/planner/withdraw`. ב-Agents › Accounts הפרופיל נכנס לכתובת (`#/agents/accounts/swing`), ובחירת פרופיל אחר מחליפה אותה בלי להוסיף צעד ל-Back.
   **נסגר (בדיקה):** frontend/src/routes.test.ts::names the view, the tab and, in Agents, the profile (#/chart, #/sectors/relative-strength, #/agents/accounts/long_term); frontend/src/routes.test.ts::writes the place: a view or a tab pushes, a profile replaces (the real router and store actions: openPage, setProfile gives #/agents/accounts/swing with replace, setPageTab pushes); frontend/src/routes.test.ts::shows the place Back goes to, and makes an unknown address its own (#/planner/withdraw). Unlike 259, this step has no keyboard part

## ‏Phase UX, ‏UX11 (מסכים קטנים וגריד הגרפים)

214. ‏[UX11] להפעיל, לפתוח את AAPL ב-1D, ולהגדיל את החלון למסך מלא (1440 פיקסלים ומעלה):
     ```powershell
     cd $HOME\chartlab
     .\scripts\dev.ps1 -Open
     ```
     בסרגל העליון אין כפתור **More** (⋯), וכל הכפתורים במקומם.
   **נסגר (בדיקה):** frontend/src/components/MoreMenu.test.tsx::is not there when the bar has room for every button (1440); frontend/e2e/multichart.spec.ts::a small chart: one legend line, its indicators folded; More holds what the bar leaves out (More count 0 at 1440); frontend/src/components/TopToolbar.test.tsx::shows the chart's controls on the chart only

## ‏Phase ES, ‏ES0 עד ES6 (הטבות מניות לעובדים): מסלול אחד של עובד אחד, מההתחלה ועד הסוף

223. ‏[ES0, ES1, ES6] הבדיקות של הכללים, של מנוע המס ושל דפי הלימוד:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner/test_equity_rules.py tests/unit/planner/test_income_tax.py tests/unit/test_learn_pages.py -q
   ```
   צפוי: הכול passed. ב-`backend/app/planner/equity_rules.py` יש 15 כללים, כולם `verified=False`. בכללים שהמקורות חלוקים בהם יש `choice` עם ההחלטה שלך והתאריך.
   **נסגר (CI):** CI; test_equity_rules asserts the 15 ids and verified False; the choice texts with dates (2026-12-04/05) are in backend/app/planner/equity_rules.py, a code fact no test checks
224. ‏[ES2] להפעיל את האפליקציה ולפתוח Planner → Equity:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   ב-ESPP stock להקליד `aapl` ו-Enter: מופיע AAPL ו-Clear ESPP stock. ב-RSU stock להקליד `XYZQ` ו-Enter: ההודעה "XYZQ is not a symbol the app has.", ושום דבר לא נשמר.
   **נסגר (בדיקה):** frontend/src/planner/PlannerEquity.test.tsx::sets the employer's stocks from the symbols the app has, and clears them (zzzz in ESPP stock: alert zzzz is not a symbol the app has., store stays null, aapl gives AAPL, Clear ESPP stock clears it, the RSU stock field is the same PlannerEquityStock component, so XYZQ there is inferred); frontend/e2e/planner.spec.ts::planner: the employer's stock is marked in the watchlist, and the salary's tax is shown (ES2) (both fields take AAPL, Clear RSU stock shown)

## מקור הקו ואינדיקטור Price (בקשה מתוך UX11, ‏ADR 0117)

239. ‏[SRC] ‏AAPL ב-1D, נרות. תפריט **Chart type**: מתחת לסוגי הגרף, אחרי קו מפריד, יש ארבעה פריטים, ‏Source: Open, ‏High, ‏Low ו-Close, ואף אחד מהם לא מסומן (נרות מציגים את כל השדות). ללחוץ על **Source: High**: הגרף עובר ל-Line, והקו עובר דרך ה-high של כל נר.
   **נסגר (בדיקה):** frontend/src/components/ChartTypeMenu.test.tsx::lists the line sources; one picked on candles turns the chart into a line (4 Source items in their own Line source group, Source: Close unchecked on candles, Source: High gives line + high); frontend/src/chart/ChartEngine.test.ts::draws the line source on a Line chart and its compares, the close beside candles (the line data is each bar's high); frontend/src/components/ChartArea.test.tsx::asks the backend for Heikin Ashi bars and swaps the series type (store lineSource high reaches the engine)

## חדשות (‏DT8)

526. ‏[DT8] בטאב News של AAPL: ליד כל כותרת, התנועה של יום הכותרת מסגירת אתמול ("-1.23% from yesterday’s close", ובזמן המסחר גם הגיל). כותרת אחרי הסגירה או בסוף שבוע שייכת ליום המסחר הבא; לפני הפתיחה "not open yet". יום של 3% ומעלה מסומן **MOVING**. מתחת לכל כותרת התגיות (‏`earnings`, ‏`people` …), בלי "חיובי" או "שלילי".
   **נסגר (בדיקה):** NewsPanel.test::shows each headline its day’s move, MOVING and only the tags chosen (move text with age, MOVING, tags); newsView.test::the move (not open yet, MOVING at the 3% threshold); test_news_before_trade::test_each_headline_has_its_tags_and_its_trading_day (after Friday's close -> Monday) and ::test_each_days_move_on_a_saturday; test_news_tags::test_no_tag_and_no_sentiment
527. ‏[DT8] ‏**New since you looked:** לסגור את הטאב, לחכות לכותרת חדשה (או סמל שלא נפתח שבוע) ולפתוח שוב: החדשות מסומנות **New**, ו-**Mark all seen (n new)** מנקה. הסימון נשמר אחרי restart (ב-app.db). ב-replay אין New.
   **נסגר (בדיקה):** NewsPanel.test::marks what is new since the tab last opened (New marks, Mark all seen (2 new) clears); NewsPanel.test::a replay marks nothing new; newsView.test::isNew (never looked, within the days back); test_news_before_trade::test_new_since_you_looked_keeps_the_newest_and_survives_a_restart (app.db across a restart)

## הבדיקה לפני עסקה (‏DT5)

554. ‏[DT5] ‏**Pre-trade check**: ‏PASS או BLOCK, כל סיבה עם **Blocks:** או **Warning:** ו-**Fix:**. מחוץ ל-09:45–15:30: ‏BLOCK על החלון; מחיר ישן: ‏BLOCK על גיל המחיר.
   **נסגר (בדיקה):** SizeCheckPanel.test::shows a BLOCK with every reason and its fix (Blocks:, Warning:, Fix:) and ::sizes the drawing (PASS); test_pre_trade::test_the_window_on_a_full_and_an_early_close (BLOCK outside 09:45-15:30); test_pre_trade::test_each_rule_blocks_with_its_fix (price_age BLOCK); test_trade_size::test_a_stale_price_and_a_closed_window_block_with_their_fixes
558. ‏[DT8/DT5] תאריך earnings שנופל בתוך הציור: בטאב Plan **Earnings** "Earnings inside the trade: <תאריך>, after the close", והתאריך בפורמט של Settings › Dates (‏DD/MM/YYYY). בלי תאריך: **Unknown**. ב-Size & check אותה שורה כ-**Warning** עם Fix, וה-PASS נשאר PASS.
   **נסגר (בדיקה):** EarningsWarning.test::warns of a report inside the drawn trade (Plan tab, DD/MM/YYYY, after the close) and ::says unknown with no date (Unknown); VerdictReasons.test::writes a reason’s dates in Settings › Dates’ format (DT16) (Warning: and Fix: rendered); test_trade_size::test_an_earnings_date_inside_the_trade_warns_and_never_blocks (PASS stays PASS)
559. ‏[DT14/DT5] כשה-p של Odds Run (על אותו ציור ואותו נר) נמוך מ-break-even, ‏1/(1+R): אזהרה "The calibrated probability … is under break-even" ב-Size & check, שאף פעם לא חוסמת.
   **נסגר (בדיקה):** DeskPanel.test::records the very decision the Check tab records (Size & check sends odds_p of the Odds Run on this drawing and bar) and ::feeds nothing from a stale Odds Run (odds_p null); test_trade_size::test_the_odds_under_break_even_warn_and_never_block (text 'The calibrated probability ... is under break-even ...', never blocks); VerdictReasons.test::writes a reason’s dates in Settings › Dates’ format (DT16) renders a reason as Warning:
561. ‏[DT16] ‏**Account** = חשבון paper שסגר היום עסקה בהפסד: ב-"Counted" היא מופיעה עם "(closed today: in the day’s risk, not the correlated bet)": נספרת בסיכון היום ובמספר העסקאות, אבל לא מקטינה את הגודל דרך ה-correlated. פוזיציה בסימבול חדש (פחות מ-20 ימי מסחר משותפים): ‏"ρ not measured: counted whole".
   **נסגר (בדיקה):** SizeCheckPanel.test::says a trade closed today is in the day's risk, not the correlated bet and ::says an unmeasured correlation is counted whole; test_trade_size::test_a_trade_closed_today_is_not_in_the_correlated_bet (day risk counts it, no correlated row); test_pre_trade::test_a_trade_closed_today_is_no_duplicate (counts in trades); test_position_size::test_daily_rho (under 20 common returns not measured)

## "למה" ומה היה משנה (‏DT12)

562. ‏[DT12] ב-Odds אחרי Run: **Why this probability**: ‏Intercept, שורה לכל עמודה של מקור Kept (‏Now, ‏Standardised x, ‏Weight β, ‏β · x) ו-**Log-odds, the sum**; השורה "sigmoid(L) = … gives p, against the break-even …" עם אותו p ואותו break-even כמו הכרטיס.
   **נסגר (בדיקה):** OddsWhy.test::shows each term, the sum, the map and the break-even (Intercept, a row per source with now / x / beta / beta*x, Log-odds the sum, 'sigmoid(...) = ... against the break-even ...'); backend/tests/api/test_why.py::test_the_odds_card_adds_up (card p and threshold equal the Odds response's p and break-even); frontend/e2e/drawings.spec.ts::DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why
564. ‏[DT12] ב-Size & check: ‏**How each limit is computed** (אותו מספר יחידות כמו DT4), ה-stop שבו גבול אחר קובע, ‏"Reward to risk falls to your minimum with the stop at X" (גרירה מעבר ל-X חוסמת), ו-**Every rule of the check** עם State, ‏Value, ‏Threshold ו-Room, זהה לפסק הדין של DT5.
   **נסגר (בדיקה):** SizeWhy.test::shows each limit as its arithmetic and the binding one, ::names the stop where the other limit binds and where reward to risk hits the minimum ('with the stop at 96.67: farther, the check blocks') and ::shows every rule, passed ones too, with its value against its threshold; backend/tests/api/test_why.py::test_the_size_card_is_the_rows_arithmetic (same units as DT4); backend/tests/unit/analysis/test_why.py::test_the_rules_agree_with_the_verdict and ::test_the_stop_for_the_minimum_reward_risk; frontend/e2e/drawings.spec.ts::DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why on Check

## התראות (‏DT7)

566. ‏[DT7] בטאב Plan: **Alert my plan**: ‏"Alerts set for <יום>: the stop, the target and flat-by." ובטאב Alerts שלוש התראות "on <יום>" (ב-long הסטופ crossing down, היעד crossing up). תוכנית של יום שעבר מתוארכת להיום או לסשן הבא.
   **נסגר (בדיקה):** AlertMyPlan.test::sends the drawing’s stop, target and flat-by in one call, its side from the drawing (toast 'Alerts set for 20/11/2026: the stop, the target and flat-by.'); test_alerts_clock::test_alert_my_plan_sets_three_dated_alerts (three alerts dated the day, long stop crossing down, target crossing up); ::test_a_plan_of_a_day_gone_is_dated_today_or_the_next_session; frontend/e2e/scan.spec.ts::DT7: a time-of-day alert from the dialog, dated, shows its day in the Alerts tab (a dated alert shows 'on <day>')
567. ‏[DT7] ‏**Create alert** ‏(Alt+A): ‏**Time of day** עם Before the close (מסומן לבד אחרי 15:00), ‏**Opening bell**, ‏**% move from yesterday's close**, ‏**ORB trigger**, ו-**Re-arm when the price is back** למחיר בלבד. שעה שעברה היום: "from the next trading day". אין צלצול בסוף שבוע או חג.
   **נסגר (בדיקה):** AlertDialog.test::offers no indicator alerts on bars under a minute (Time of day, Opening bell, % move from yesterday's close, ORB trigger); AlertForm.test::a time of day: Before the close follows the time (checked after 15:00, Re-arm for price only, 'from the next trading day' toast); test_alerts_clock::test_a_time_rings_on_trading_days_only (no weekend or Thanksgiving ring), ::test_a_time_already_past_is_silent_today, ::test_rearm_is_for_price_alerts

## יומן ההחלטות (‏DT13)

573. ‏[DT16] ‏**Create alert** → ‏% move, כשאין עדיין מחיר (לפני הפתיחה, בלי tick): כשהמחיר הראשון מגיע והתנועה כבר קרתה, ההתראה שקטה עד היום הבא ("Already … today"), ולא מצלצלת על תנועה מלפני שנוצרה.
   **נסגר (בדיקה):** test_alerts_clock::test_a_move_armed_before_any_price_is_still_silent_if_already_made (no price at creation, the first price after a move already made stays silent, rings the next day); ::test_a_move_already_made_is_silent_today (the 'Already ... today: from the next trading day' note on arming)
574. ‏[DT16] בטאב News, ‏Next earnings: תאריך בלתי אפשרי (‏30/02) לא נשמר, ואין שגיאת שרת.
   **נסגר (בדיקה):** DateField.test::says why a date is refused (31/02 refused with a message) and ::is not sent while its date is refused; test_news_before_trade::test_an_impossible_or_far_date_is_refused_or_unknown_not_an_error (422 for 2026-02-30, not a 500)

## מסלול Phase DEF: הדמו המשותף (‏DEF0 עד DEF11, ‏ADR 0119 עד 0141; ‏0140 הוא של DT16), לפי סדר הסעיפים ב-Settings

592. ‏[DEF3] ‏**Messages stay** = 15 seconds: הודעה נשארת 15 שניות. ‏Until closed: הודעה נשארת עם כפתור × עד שסוגרים אותה. הודעה עם Undo או Show נשארת לפחות 5 שניות גם כשנבחר 3.
   **נסגר (בדיקה):** frontend/src/components/Toast.test.tsx::'stays Settings › General’s time; one with Undo at least 5 s (DEF3)' and ::'Until closed: no timer, a × button closes it (DEF3)'
595. ‏[DEF0] לבחור Paper, ואחר כך **Reset section**: חוזר ל-Dark, והודעה עם **Undo** מחזירה את Paper.
   **נסגר (בדיקה):** frontend/src/components/SettingsDialog.test.tsx::'Reset section and Reset all put the app’s defaults back, with Undo…' (Paper, Reset section -> Dark, Undo -> Paper)
605. ‏[DEF4] להוסיף SMA ו-RSI, לעבור ל-1W ול-Line. קליק ימני על הגרף → **Save as default chart**: הודעה עם Undo. ‏Undo: אין default chart. לשמור שוב.
   **נסגר (בדיקה):** frontend/e2e/chart-defaults.spec.ts::'a new chart of the grid opens with the default chart…' (context menu Save as default chart + toast); frontend/src/components/ChartContextMenu.test.tsx::'saves the chart as the default chart, and resets it once saved (DEF4)'; frontend/src/components/ChartSettings.test.tsx::'Save as default chart keeps the active chart, editable here…' (Undo -> null)
606. ‏[DEF4] לחזור ל-1D, ‏Candles, בלי האינדיקטורים. ‏**Chart grid → Four charts**: הגרף הפתוח לא השתנה, ושלושת החדשים על אותו סמל ב-1W, ‏Line, עם SMA ו-RSI. עם **Sync interval** פעיל, החדשים מקבלים את ה-interval של הגרף הפעיל. אינדיקטור שנוסף לגרף הפעיל לא מתנגש עם אלה של החדשים (כל אחד נמחק לבד).
   **נסגר (בדיקה):** frontend/src/store/chartDefaults.test.ts::'opens every new cell of the grid with it, the uids unique across the charts' and ::'a new chart: the symbol from the active one, the rest from the default chart' (Sync interval: the active chart's interval wins); frontend/e2e/chart-defaults.spec.ts::'a new chart of the grid opens with the default chart…' (chart 2 gets 1W + SMA, chart 1 stays)
608. ‏[DEF3, ‏DEF4] ‏**General → Restore the last session** כבוי, **Start-up symbol** (אפשר להקליד `spx`, והשדה מראה SPX) ו-**Start-up interval** = 1W, ולרענן: גרף אחד לפי ה-default chart, על הסמל וה-interval שנבחרו. להחזיר את Restore the last session.

*Numbers*
   **נסגר (בדיקה):** frontend/e2e/interface.spec.ts::'General: the start-up view and the start-up chart; an address still wins' (restore off, 1W); frontend/src/components/SettingsDialog.test.tsx::'the start-up symbol takes a display name in any case and shows it back (DEF3)' (spx -> SPX); frontend/src/components/useSessionStart.test.tsx::'Restore off with a default chart: it opens on the start-up symbol and interval (DEF4)'
609. ‏[DEF1] בראש הסעיף טבלת **Preview**, שורה לכל סוג (Price, ‏Change, ‏P&L, ‏Ratio וכו') ועמודות 2.345, ‏−2.345, ‏1,234,567.891 ו-0. בלי שינוי, הכול נראה כמו לפני Phase DEF (2.35, ‏+2.35%, ‏0.00).
   **נסגר (בדיקה):** frontend/src/components/NumbersSettings.test.tsx::'shows today’s look in the preview by default' (2.35, +2.35%, 0.00)
610. ‏[DEF1] ‏**Rounding** = Half to even: בשורה Number, ‏2.345 הופך ל-2.34. ‏**Digits after the point › Ratio** = 0: השורה Ratio מראה 2 ו-1,234,568. ב-Percent ו-Money יש רק 0 עד 2; ב-Statistic וב-₪/$ rate עד 4.
   **נסגר (בדיקה):** frontend/src/components/NumbersSettings.test.tsx::'changes each setting in the store and the preview at once' (halfEven 2.345 -> 2.34; Ratio 0 -> 2 and 1,234,568) and ::'offers 0 to 2 digits, and up to 4 for statistics and the rate'
614. ‏[DEF1] ‏**Large numbers** = Compact from 1M: בשורה Number, ‏1,234,567.891 הופך ל-1.23M; ה-Volume תמיד מקוצר.
   **נסגר (בדיקה):** frontend/src/components/NumbersSettings.test.tsx::'changes each setting in the store and the preview at once' (compact 1M: 1,234,567.891 -> 1.23M) and ::'shows today’s look in the preview by default' (Volume row 1.23M)
616. ‏[DEF1] ‏**Reset section**: הכול חוזר לברירת המחדל, ו-Undo מחזיר.

*Dates & time*
   **נסגר (בדיקה):** frontend/src/components/NumbersSettings.test.tsx::'Reset section puts the app’s number settings back, with Undo'
617. ‏[DEF2] ‏**Time zone** נמצא כאן (עבר מ-Chart, והערך השמור עבר איתו). בלי שינוי: ‏20/11/2026, שעון 24 שעות, השבוע מתחיל ביום ראשון.
   **נסגר (בדיקה):** frontend/src/components/DatesSettings.test.tsx::'shows today’s look, and each change in the store and the preview at once' (20/11/2026, 24h); frontend/src/components/dateSettings.test.ts::'starts the week on Sunday or Monday'; frontend/src/store/settingsSync.test.ts::'maps Dates & time and Currency both ways, the time zone into dates (DEF2)'; backend/tests/api/test_settings.py::test_a_saved_v1_document_moves_its_time_zone_to_dates
620. ‏[DEF2] ‏**Clock** = 12 hours: השעון בשורה התחתונה (‏4:30:05 PM UTC+2), שעות הציר של גרף תוך-יומי וה-crosshair ב-AM/PM. התוויות הקצרות של הציר (שנה, חודש, יום) נשארות.
   **נסגר (בדיקה):** frontend/e2e/dates.spec.ts::'Dates & time and Currency change the app at once, and app.db keeps them' (clock AM/PM); frontend/src/components/DatesSettings.test.tsx::'shows today’s look, and each change…' (4:30:05 PM UTC+2); frontend/src/components/dateSettings.test.ts::'labels the chart’s crosshair and its time-of-day ticks' (date ticks kept)
621. ‏[DEF2] ‏**Week starts on** = Monday: ה-DatePicker מתחיל ב-Mo. ב-Backtest על BTC-USD, בטאב Performance, הריבועים היומיים מתחילים ביום שני (ובראשון כשההגדרה היא Sunday). במניה (שני עד שישי) אין שורת ראשון.
   **נסגר (בדיקה):** frontend/src/components/dateSettings.test.ts::'starts the week on Sunday or Monday'; frontend/src/components/dayReturns.test.ts::'starts a seven-row week on Sunday when told; a five-row week stays Monday first (DEF2)'
622. ‏[DEF2] ‏**Seconds**: בברירת המחדל, התראה שנורתה ב-14:30:05 מראה את השניות. ‏Clock and every event: כל זמן אירוע עם שניות. ‏Nowhere: השעון בלי שניות, אבל נרות של 1s עד 30s עדיין מראים אותן.
   **נסגר (בדיקה):** frontend/src/components/dateSettings.test.ts::'drops the clock’s seconds when told, but never a second bar’s' and ::'writes an event’s time with seconds only when told, relative up to a week'
624. ‏[DEF2] ‏**Reset section** מחזיר גם את ה-Time zone, ו-Undo מחזיר.

*Currency*
   **נסגר (בדיקה):** frontend/src/components/DatesSettings.test.tsx::'Reset section puts the dates and the time zone back'; Undo is the shared reset() of SettingsDialog (SettingsDialog.test::'Reset section and Reset all put the app’s defaults back, with Undo…')
629. ‏[DEF5, ‏DEF11] רשימת ה-providers לפי הסדר (Yahoo, ‏Alpaca, ‏Tiingo). ליד כל אחד רק "No key needed", ‏"Key set" או "No key:" עם הפקודה (`.\scripts\alpaca-keys.ps1`), מאותה רשימה כמו ב-Keys & privacy (צעד 665). המפתח עצמו לא מופיע בשום מקום. ‏provider בלי מפתח כבוי, ואי אפשר לסמן אותו.
   **נסגר (בדיקה):** frontend/src/components/MarketDataSettings.test.tsx::'shows each provider’s key as set or not, and keeps one without a key off'; frontend/e2e/data-settings.spec.ts::'the providers show their keys as set or not, never the key…' ('No key needed', 'No key: …alpaca-keys.ps1'); backend/tests/api/test_privacy_settings.py market data reads the same keys
632. ‏[DEF5] ‏**Dollar rate source**: מתחת לשדה "USD/ILS 3.xxx on <date> (Bank of Israel)". לבחור **Yahoo**: השורה מתחלפת מיד לשער ולמקור של Yahoo.
   **נסגר (בדיקה):** frontend/src/components/MarketDataSettings.test.tsx::'shows the dollar now with its day and source, and takes the source' (USD/ILS 3.712 on 04/12/2026 (Bank of Israel)) and ::'reads the rate again from the source chosen, before it is saved'
637. ‏[DEF6] ‏Annualisation = "252 trading days" ו-Standard deviation = "Population (n)": ריצה חדשה אומרת "computed with years of 252 trading days, a risk-free rate of 4.00% a year, the population standard deviation (n)". ה-Deflated Sharpe ומספר ה-trials לא משתנים בגלל ההגדרה.
   **נסגר (בדיקה):** frontend/src/components/calcText.test.ts::'names only what differs, each number through format()' (252 days + population sentence); backend/tests/api/test_calc_defaults.py::test_a_run_records_the_calc_it_used and ::test_the_trials_keep_today_s_sharpe; frontend/e2e/calculations-settings.spec.ts::'a calculation setting moves new runs only, and app.db keeps it'
648. ‏[DEF8] טאב **Market**: ‏Inflation mean 3 ואז **Save as my default** בתחתית הטופס, ואחר כך **Reset to app default**: האינפלציה חוזרת ל-2.5 בשתי האפשרויות (A ו-B), גם אחרי "apply as option B" מתוכנית שמורה.
   **נסגר (בדיקה):** frontend/src/store/plannerFollow.test.ts::'the Market group’s default buttons move the inflation of both options'
649. ‏[DEF8] ‏Background from worlds = 5000, ואז Simulate עם 1,000 עולמות: הכפתור כותב "Simulating…", בלי פס התקדמות ובלי Cancel. עם 0 חוזרים פס ההתקדמות ו-Cancel.
   **נסגר (בדיקה):** frontend/src/planner/PlannerCompare.test.tsx::'runs a Simulate below Settings’ threshold in the request, with no progress or Cancel'; frontend/src/planner/PlannerWithdraw.test.tsx::'runs both phases below Settings’ threshold in the request, with no progress or Cancel' (Simulating…, no Cancel); frontend/e2e/planner.spec.ts::'planner: both phases on every world, each vehicle alone…' (progress bar + Cancel at the default)
654. ‏[DEF9] ‏Assumed CPI = 3, ובטאב לבחור Tax year של שלוש שנים קדימה ומשכורת: מתחת לטבלה "move by an assumed 3.00% CPI a year". שנה ידועה (2026, 2027) לא משתנה. תוצאת **Worlds** לא משתנה עם ה-CPI ולא הופכת ל-stale.
   **נסגר (בדיקה):** frontend/e2e/equity-settings.spec.ts::'the year’s tax names the assumed CPI it used'; backend/tests/api/test_equity_settings.py::test_a_known_year_does_not_move_with_the_assumed_cpi and ::test_the_worlds_move_by_their_own_cpi_not_the_assumed_one; frontend/src/planner/PlannerEquityWorlds.test.tsx::'sends the plans whose stock is set, with the settings' (no assumed_cpi_pct: not stale)
657. ‏[DEF9] ‏Capital rate 100 לא נכנס (השדה עוצר ב-99), ובקשה ל-API עם `assumed_cpi_pct: 11` מחזירה 422. תוכנית שמורה מלפני DEF9 מראה אותם מספרים בדיוק, וההתחלה שלה לא זזה כשמשנים את Start, years back (‏Reset inputs מחזיר אותה לעקוב).

*Agents*
   **נסגר (בדיקה):** backend/tests/api/test_equity_settings.py::test_out_of_range_equity_settings_are_refused (capital_rate_pct 100) and ::test_out_of_range_request_values_are_refused (assumed_cpi_pct 11 -> 422) and ::test_with_no_settings_a_run_uses_the_values_before_def9; frontend/src/store/equityFollow.test.ts::'a stored plan’s start is its own: it does not move a year every January (review)'
664. ‏[DEF7] ‏Stop Claude above a monthly budget, ‏Budget a month = 20: ‏"2026-12: $0.00 of $20.00 · 0 calls", ואחרי קריאות טבלאות Task ו-Model. מתחת לכל כפתור של Claude: ‏"This month: $X of $20.00 · N calls". ‏Budget = 1 אחרי קריאה שעברה דולר: ‏"This month’s Claude budget ($1.00) is spent", וכל קריאה נעצרת לפני שהיא נשלחת (402). ‏Longest answer = 4000: תשובה שנחתכה אומרת שהגיעה לגבול ואיפה לשנות אותו. ‏Reset section של Agents ושל Claude מחזיר הכול.

*Keys & privacy* (חדש ב-DEF11)
   **נסגר (בדיקה):** frontend/e2e/agents-settings.spec.ts::'Settings › Claude keeps each task’s model and effort, the length and the budget' ($0.00 of $20.00 · 0 calls); frontend/src/components/AgentsClaudeSettings.test.tsx::'sets a task’s model and effort, the length and the budget, and shows the month' and ::'says the month, and above the budget that no call goes'; backend/tests/api/test_claude_meter.py::test_above_the_budget_no_call_goes (402, $1.00) and ::test_a_cut_off_answer_is_billed_and_counted (limit + Settings > Claude)
665. ‏[DEF11] ‏**Settings → Keys & privacy**, הקבוצה **Keys**: ‏Alpaca market data, ‏Anthropic (Claude) ו-Tiingo. ליד כל אחד Set או Not set, למה הוא משמש, ו-"In .env as ALPACA_API_KEY_ID, ALPACA_API_SECRET_KEY" (שמות המשתנים, לא הערכים) או "To set it:" עם הפקודה (`.\scripts\alpaca-keys.ps1`, או "Add ANTHROPIC_API_KEY to .env"). ‏Alpaca מסומן Set רק כששני החלקים ב-`.env`.
   **נסגר (בדיקה):** frontend/e2e/keys-privacy.spec.ts::'Keys & privacy shows the keys and where what goes…'; frontend/src/components/PrivacySettings.test.tsx::'shows each key as set or not with its command, and where what goes'; backend/tests/api/test_privacy_settings.py::test_each_key_is_set_or_not_with_its_command (Alpaca Set only with both parts); the list now has 4 keys (Telegram added), not 3
668. ‏[DEF11] הקבוצה **Log**: ‏**Log level** = "As .env says (INFO)". לבחור DEBUG: חלון ה-backend (הקונסול של `dev.ps1`) מתחיל להראות שורות DEBUG מיד, בלי restart. ‏ERROR: השורות של INFO נעלמות. ‏**Reset section** מחזיר ל-"As .env says", ו-Undo מחזיר. רענון: הרמה נשארת (ב-`app.db`), וגם אחרי restart של ChartLab.

*Indicators & drawings*
   **נסגר (בדיקה):** frontend/src/components/PrivacySettings.test.tsx::'sets the log level at once, and .env’s comes back' (As .env says (INFO)); backend/tests/api/test_privacy_settings.py::test_the_log_level_applies_at_once_and_reset_puts_env_back and ::test_a_saved_log_level_applies_at_start; frontend/e2e/keys-privacy.spec.ts::'Keys & privacy shows the keys and where what goes…' (DEBUG kept after reload, Reset section)
679. ‏[DEF5] ‏**Limits**: ‏**Memory a request may use** = 0.5: ‏Withdraw → simulate עם הרבה worlds נדחה עם "0.5 GB at most"; להחזיר ל-2. ‏**Bars a strategy run reads** = 100,000: אסטרטגיה שכבר רצה על 1m רצה שוב (לא מה-cache), על 100,000 bars.
   **נסגר (בדיקה):** backend/tests/api/test_data_settings.py::test_the_memory_limit_is_read_at_once ('0.5 GB at most' on withdraw simulate) and ::test_a_run_records_its_history_limit…; frontend/src/api/historyLimit.test.ts::'keys a run by the limit only when it is not the default: another limit runs again'
681. ‏[DEF11] ‏**Versions**: ‏ChartLab, ‏Python, ‏Lightweight Charts ו-**Data folder** (הנתיב המלא של תיקיית הנתונים). מתחת, ה-attribution של TradingView והרישיונות, כמו קודם (‏ADR 0101).
   **נסגר (בדיקה):** frontend/src/components/AboutSettings.test.tsx::'shows the versions and the data folder, and copies the diagnostics (DEF11)' and ::'shows the attribution notice, the link to TradingView and the licence (ADR 0101)'; frontend/e2e/keys-privacy.spec.ts::'About copies the diagnostics…'
682. ‏[DEF11] ‏**Copy diagnostics**: ההודעה "Copied the diagnostics (no key is in them)". להדביק ב-Notepad: ‏JSON עם הגרסאות, מערכת ההפעלה, תיקיית הנתונים, `keys` (רק true/false לכל מפתח), ‏offline, ה-providers, רמת ה-log, ה-revision וה-schema של ההגדרות, ו-`changed`: רק ההגדרות ששינית מברירת המחדל (למשל `"chart.grid": "off"` אם כיבית את הרשת). לחפש בו את תחילת המפתח של Alpaca מ-`.env`: לא נמצא.

*לרוחב כל הסעיפים*
   **נסגר (בדיקה):** frontend/src/components/AboutSettings.test.tsx::'shows the versions and the data folder, and copies the diagnostics (DEF11)' (JSON + toast); backend/tests/api/test_privacy_settings.py::test_the_diagnostics_say_which_settings_changed_and_never_a_key (changed chart.grid off) and ::test_no_key_reaches_any_response…; frontend/e2e/keys-privacy.spec.ts::'About copies the diagnostics: versions, data folder, keys as yes or no, changes'
683. ‏[DEF0] ‏**Reset all**: הכול חוזר לברירת המחדל (כולל ה-default chart), ו-Undo מחזיר.
   **נסגר (בדיקה):** frontend/src/components/SettingsDialog.test.tsx::'Reset section and Reset all put the app’s defaults back, with Undo…'; frontend/src/components/ChartSettings.test.tsx::'Reset section resets the default chart too, with Undo'
684. ‏[DEF0, ‏DEF2, ‏DEF3, ‏DEF10] ‏**Export…**: יורד `chartlab-settings.json`, בלי אף מפתח. לשנות theme ו-Log level, ואז **Import…** עם הקובץ: הם חוזרים, וגם ברירות המחדל של האינדיקטורים והציורים, ומופיעה "Settings imported.". קובץ שאינו JSON: הודעה אדומה "not a settings file", ושום דבר לא משתנה. קובץ עם `rsi` ו-`length: 0`, או עם `fill` ל-Trend line, נדחה עם הסיבה. קובץ שיוצא לפני DEF2 (ה-Time zone שלו עובר ל-Dates & time) או לפני DEF3 (ה-heatmap כן/לא הופך ל-Normal/Off) עדיין נטען.
   **נסגר (בדיקה):** frontend/src/components/SettingsDialog.test.tsx::'exports the document as JSON' (no key) and ::'imports a file, and says why one is refused' ('not a settings file', rsi length 0); frontend/src/store/settingsSync.test.ts::'imports a file saved before DEF2…' and ::'maps General and the DEF3 look both ways; an old file’s on/off heatmap is read (DEF3)'; backend/tests/api/test_my_indicator_defaults.py rsi length 0 and trend_line fill -> 422
685. ‏[DEF0] לפתוח את האפליקציה בשני חלונות. בחלון אחד לשנות theme, ובשני לכבות Volume. אחרי רענון של שניהם נשמרים גם ה-theme וגם ה-Volume.
   **נסגר (בדיקה):** frontend/src/store/settingsSync.test.ts::'saves a change, merged with what another window saved meanwhile' and ::'merges by field: the other window keeps its own change'
689. ‏[DEF0 עד DEF11] הבדיקות של Phase DEF על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_settings.py tests/api/test_data_settings.py tests/api/test_privacy_settings.py tests/api/test_calc_defaults.py tests/api/test_agent_settings.py tests/api/test_claude_meter.py tests/api/test_planner_settings.py tests/api/test_equity_settings.py tests/api/test_my_indicator_defaults.py tests/property/test_default_chart_properties.py tests/property/test_my_defaults_properties.py tests/unit/test_display.py tests/unit/test_settings_live.py tests/unit/test_guide.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/components src/planner src/drawings
   npm run e2e -- --trace off e2e/shell.spec.ts e2e/digits.spec.ts e2e/dates.spec.ts e2e/interface.spec.ts e2e/chart-defaults.spec.ts e2e/data-settings.spec.ts e2e/calculations-settings.spec.ts e2e/agents-settings.spec.ts e2e/planner-settings.spec.ts e2e/equity-settings.spec.ts e2e/my-tools-defaults.spec.ts e2e/keys-privacy.spec.ts e2e/guide-coverage.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## מסלול DT17: הפתוחים של סקירת DT16 (‏ADR 0144)

715. ‏[DT17] ‏Desk על ציור שהכניסה שלו כמה נרות אחורה, אחרי Odds Run: שלב Odds הוא Missing, "The drawing's entry is not the last closed bar: its odds are of then, not now". ‏Size & check ו-Record decision גם לא משתמשים ב-p שלו.
   **נסגר (בדיקה):** deskSteps.test::an Odds Run is stale on a moved drawing and on a new bar (not_last -> Missing, 'not the last closed bar'); journalView.test::freezes DT11 only while the origin is the last closed bar (oddsFor -> none, used by useSizeCheck for odds_p); RecordDecision.test::freezes no DT11 of a drawing whose entry is an older bar; frontend/e2e/drawings.spec.ts::DT13: a decision recorded in Check, with the Odds Run, in the Journal
716. ‏[DT17] ב-History על ‏5m עם ‏Settings › Session clock › Flat by = ‏09:00: ‏Run מסרב "flat-by 09:00 is not after the session's open: set … Flat by later, or to the close" (לפני כן: ‏n = 0 בלי הסבר).
   **נסגר (בדיקה):** backend/tests/api/test_setup_history.py::test_a_flat_by_before_the_open_is_refused (flat-by 09:00 -> 422 'flat-by 09:00 is not after the session's open', on 1h); SetupHistoryPanel.test::closes at my flat-by on intraday bars and keeps the Run for the exit rules (DT2, DT3) (Settings' flat-by sent on 5m)
717. ‏[DT17] ב-History, ציור short ו-Run: השורה "A short’s borrow is not charged: its fee and availability are not known here."
   **נסגר (בדיקה):** SetupHistoryPanel.test::says a short’s borrow is not charged (DT17, A8) on a short Run
718. ‏[DT17] ‏Plan עם Same time of day ב-5m: שורות **Price at flat-by** מראות מחיר ואחוז מהכניסה ("100.20 (+0.20%)"). כשאין מספרים לחלון האחרון, העמודה אומרת למה: "too few paths (n of 20)" או "no path reached the entry".
   **נסגר (בדיקה):** TradePlanPanel.test::reads the same time of day: all history beside the recent window, and flat-by ('100.20 (+0.20%)' in Price at flat-by); backend/tests/api/test_session_clock.py::test_the_recent_window_says_why_it_has_no_numbers ('too few paths (5 of 20)', 'no path reached the entry'); ChancesTable.test::says why the recent window has no numbers (DT17, A6)
719. ‏[DT17] ‏[שעות מסחר, סוף החלון] ‏Scan: בסוף חלון הכניסה שורה ב-Waiting נשארת Waiting עוד נר אחד, עד שהנר האחרון מגיע מהספק, ורק אז Expired (או Matched the rule).
   **נסגר (בדיקה):** backend/tests/unit/test_orb_scan.py::test_expired_waits_for_the_windows_last_bar (Waiting until the window's last bar lands, then Expired); src/api/scan.test.ts::scans once more while a row waits for the window's late last bar
720. ‏[DT17] ב-Size & check: גיל של דקה אחת כתוב "1 minute" (לא "1 minutes").
   **נסגר (בדיקה):** test_pre_trade_age::test_one_of_a_unit_is_singular (_age(60) == '1 minute')
723. ‏[DT17] הבדיקות של DT17 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_odds.py tests/unit/test_setup_history.py tests/unit/test_orb_scan.py tests/unit/test_pre_trade_age.py tests/api/test_odds.py tests/api/test_scan.py tests/api/test_setup_history.py tests/api/test_session_clock.py tests/skills tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/desk src/components/journalView.test.ts src/components/oddsView.test.ts src/components/ChancesTable.test.tsx src/components/ProbabilitySettingsFields.test.tsx src/components/SetupHistoryPanel.test.tsx src/components/TradePlanPanel.test.tsx src/api/scan.test.ts
   npm run e2e -- --trace off e2e/desk.spec.ts e2e/scan.spec.ts e2e/drawings.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## מסלול: הסקירה המשותפת של DT16 ו-DT17 (‏ADR 0146)

735. ‏[DT-CR] ‏Desk על ציור שהכניסה שלו היא הנר האחרון שעוד נסחר (לא נסגר), אחרי Odds Run: שלב Odds הוא Missing, ושלב Why מראה את הסיבה "the drawing's entry is not the last closed bar" (לפני כן הסיבה לא הופיעה).
   **נסגר (בדיקה):** deskSteps.test::an Odds Run is stale on a moved drawing and on a new bar (odds not_last -> Missing, the Why step's reason 'not the last closed bar'); journalView.test::freezes DT11 only while the origin is the last closed bar (a forming origin bar -> NOT_LAST); backend/tests/api/test_odds.py::test_the_origin_says_whether_it_is_the_last_closed_bar
736. ‏[DT-CR] אחרי עסקת נייר שנסגרה היום על AAPL long, ‏Size & check על כרטיס AAPL long חדש: אין BLOCK של "duplicate"; העסקה הסגורה עדיין נספרת ב-Today's risk וב-Trades.
   **נסגר (בדיקה):** test_pre_trade::test_a_trade_closed_today_is_no_duplicate (no duplicate, still counts in trades); test_trade_size::test_a_trade_closed_today_is_not_in_the_correlated_bet (paper account's AAPL closed today counted in day risk)
737. ‏[DT-CR] ב-Risk על AAPL ‏1D, ‏**Volatility by** = Realized (5m bars), a month: הסיגמה בנר האחרון כמו קודם; ‏VaR ו-ES יכולים לזוז מעט (החודש נספר לכל נר מהקצב עד אליו).
   **נסגר (בדיקה):** backend/tests/api/test_realized.py::test_the_realized_month_is_the_root_of_the_mean_of_the_last_month (last-bar sigma) and ::test_the_realized_month_reads_no_later_bar (the month counted at each bar); property test_volatility_properties::test_unit_volatility_reads_no_later_bar; VaR/ES moving is only allowed, not a check
739. ‏[DT-CR] הבדיקות על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_pre_trade.py tests/unit/analysis/test_why.py tests/api/test_realized.py tests/property/test_volatility_properties.py tests/api/test_odds.py tests/skills; cd ..
   cd frontend; npx vitest run src/desk src/components/journalView.test.ts src/components/RecordDecision.test.tsx
   npm run e2e -- --trace off e2e/desk.spec.ts e2e/drawings.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB: הדמו המשותף (‏QB1 עד QB6, ‏QB8 ו-QB9; ‏QB7 נדחה), לפי הסדר של "Quant: where to start": ‏universe, ‏Relations, ‏ETF lab, ‏Ranking** (מחליף את תשעת המסלולים של כל סבב, צעדים 690 עד 856, שעברו כמו שהם לסוף `docs/history/handoff-log.md`)
   **נסגר (CI):** CI

## ה-research universe (‏QB4)

873. ‏[QB4] סגירה ופתיחה באותו יום: ה-Load נשמר ושום חבר לא יורד שוב. כל חבר נקרא שוב פעם אחת בכל הפעלה של האפליקציה (לא פעם ביום: ‏QB-D8 בסקירה).
   **נסגר (בדיקה):** test_research_backfill::test_a_restart_does_not_ask_the_missing_again_until_the_file_changes (after a restart Load is kept, the missing are not asked again); ::test_a_day_later_alpaca_series_are_refreshed_by_alpaca_only (a restart the same day downloads nothing: yahoo and alpaca calls both empty). The 'once per app run' clause was replaced by QB-D8 (step 931: re-read after each close), asserted by ::test_the_members_are_read_again_after_the_next_close

## הקשרים (‏QB5)

880. ‏[QB5+QB9] התראה **Correlation break in a watchlist**: צלצול לכל מניה שנשברה מחדש. מניה שהוצאה מה-watchlist נשכחת: כשהיא חוזרת ונשברת שוב, יש צלצול (‏QB-19).
   **נסגר (בדיקה):** AlertDialog.test::offers no indicator alerts on bars under a minute (its kinds list holds 'Correlation break in a watchlist'); AlertForm.test::a correlation break watches a watchlist, undated (QB5) (Watch 'break' posts rule {kind: 'break', watchlist: 'Default'}); test_relations_api::test_a_break_alert_on_a_watchlist (201, 404 for an unknown list); test_alerts_break::test_a_break_fires_once_per_stock_and_again_after_it_heals (each newly broken stock fires, history never) and ::test_a_stock_taken_off_the_watchlist_is_forgotten (off the list forgotten, back on and broken rings, QB-19)

## ה-residuals (‏QB1)

882. ‏[QB1] ‏Sectors › **Residuals**: שורה לכל מניה אמריקאית עם ETF של סקטור (‏ETF, ‏β market, ‏β sector, ‏R² עם 3 ספרות, ‏Residual vol/yr, ‏Half-life, ‏κ/yr, ‏s-score); |s| > 1.25 מודגש; half-life מחוץ ל-2 עד 30 נותן "—". קליק על JPM: גרף ה-s-score והתשואה המצטברת של ה-residual.
   **נסגר (בדיקה):** ResidualsTab.test::lists each stock with its betas and s-score, marks the candidates and opens a series (row 'XLK1.100.420.61218.00%6.50d26.87-1.60' with R2 at 3 digits, the candidate row marked, a half-life outside the band shows '--', a click opens the s-score and cumulative residual images); test_residuals::test_every_us_stock_against_spy_and_its_sector_etf (one row per US stock with its sector ETF, values against the fit) and ::test_one_stocks_s_score_and_cumulative_residual

## מעבדת ה-ETF (‏QB2b)

891. ‏[QB2b] ‏**Style analysis and implied returns**: משקלי style שסכומם 100% וה-R².
   **נסגר (בדיקה):** EtfLabTab.test::sends the set and the limits... (the style weights table row 'XLF58.00%12.00%11.00%' and R2 'explains 0.912 of its variance' marked as a statistic); test_etf_lab_api::test_the_sets_and_every_method_against_the_etf (style weights sum to 1 within 1e-12, none negative)
894. ‏[QB2b] אם סימול לא זז באחד החלונות (השעיה ארוכה): הערה "A symbol did not move over one of the walk's windows …" במקום שגיאה 500 (‏QB-6). לא קל לשחזר על נתונים אמיתיים; מכוסה בבדיקה.
   **נסגר (בדיקה):** test_portfolio_lab::test_a_symbol_flat_over_a_walk_window_is_a_note_not_a_500 (a singular walk window: the Portfolio API answers points [] with the note 'A window of the walk has a singular covariance: a symbol did not move over it...', and the ETF lab answers 200 with the same note) and ::test_a_singular_window_in_every_setting_is_a_problem_not_a_500 (the grid job fails with a 422 problem)

## הדירוג (‏QB8)

902. ‏[QB8+QB9] ‏**The gate: the composite**: עמודה **Spread, IC's side** (ברוטו: עלות אחידה מתבטלת, ‏QB-15 ו-QB-D1). אם לא עובר באופק של הלוח: "The composite did not pass the test …", והלוח ריק. זו תוצאה כנה.
   **נסגר (בדיקה):** The 'Spread, IC's side' column is gone: replaced by 'Spread, gross' and 'Spread, net' in QB10 (step 928). The rest is asserted: frontend/e2e/agents.spec.ts::QB8: the ranking runs as a job and says why its board is empty ('The composite did not pass the test' visible, Ranking board table count 0); Ranking.test::says when the composite does not pass
903. ‏[QB8+QB9] ‏**Each feature alone**: ‏16 שורות; שורה עם ימים אבל בלי p אומרת **Not tested** (לא Fails), וה-feature line אומרת למה ("too few IC days or no spread") (‏QB-2).
   **נסגר (בדיקה):** frontend/e2e/agents.spec.ts::QB8: the ranking runs as a job and says why its board is empty (Feature tests table 17 rows: 16 and the header); Ranking.test::says not tested, not fails, for a test with days but no p ('Not tested' shown, no 'Fails') and ::says when the composite does not pass (the feature line renders its why); test_ranking_run::test_a_feature_with_no_p_names_why_it_was_not_tested ('alone: not tested, too few IC days or no spread')

## הסגירה (‏QB9)

914. ‏[QB9] ‏`docs/QB_REVIEW.md`: הממצאים QB-1 עד QB-27, ו-27 ההחלטות QB-D1 עד QB-D27 שממתינות להחלטה שלך ב-QB10 (כל אחת משנה מספר על המסך). ‏ADR 0157.
   **נסגר (הוסר):** The 27 decisions QB-D1..D27 'pending the user's decision in QB10' were all answered in QB10 and QB10c (step 939; docs/QB_REVIEW.md 'QB10's outcome'; ADR 0159), so this state no longer exists
915. ‏[QB1 עד QB9] כל הבדיקות של Phase QB על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_beta.py tests/unit/analysis/test_optimal.py tests/unit/test_constrained.py tests/unit/test_family.py tests/unit/test_family_returns.py tests/unit/test_relations.py tests/unit/test_ranking.py tests/unit/test_ranking_run.py tests/unit/test_portfolio_weights_pin.py tests/unit/test_learn_pages.py tests/unit/indicators tests/unit/data/test_research.py tests/unit/data/test_research_backfill.py tests/unit/data/test_alerts_break.py tests/golden tests/property tests/api/test_residuals.py tests/api/test_portfolio_lab.py tests/api/test_etf_lab_api.py tests/api/test_relations_api.py tests/api/test_research_universe.py tests/api/test_ranking_api.py tests/api/test_evaluate.py tests/api/test_odds.py tests/api/test_leaderboard.py tests/api/test_agents.py tests/api/test_agent_limits.py tests/api/test_indicators.py tests/api/test_learn.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/research src/agents src/components src/store
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/agents.spec.ts e2e/strategy.spec.ts e2e/avwap.spec.ts e2e/indicators.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

#### QB10, ההחלטות של הסקירה (‏ADR 0159)
   **נסגר (CI):** CI
930. ‏[QB10] ‏Sectors › **Relations**, מצב **Residuals**: שינוי של Regression window ב-Settings › Quant מסמן את הריצה כ-stale, ו-Recompute משתמש בחלון החדש (‏QB-D6). מניה שחסרים לה כמה נרות בודדים נשארת במטריצה, ומניה שנרשמה בתוך חלון הרגרסיה יוצאת ממנה עם סיבה (‏QB-D7).
   **נסגר (בדיקה):** test_relations_run::test_the_regression_window_is_in_the_key (the window changes the run's key) with test_relations_api::test_a_settings_change_marks_the_run_stale (a Settings > Quant change of the key makes stale true) and RelationsTab.test::shows the run, the map, the clusters, the breaks first and a stock ('Settings › Quant changed since this run'); test_relations_run::test_the_residuals_read_the_regression_window (Recompute uses the new window); test_relations_run::test_isolated_missing_bars_count_once (a few missing bars stay in); test_relations_run::test_a_stock_listed_inside_the_regression_lead_in_is_left_out_of_residuals (left out under its reason key)
936. ‏[QB10] ‏ETF lab: לפני **Run every setting** עמודת Deflated ריקה, ומתחת לטבלה כתוב "Run Every setting with these settings for the deflated Sharpe…". אחרי הריצה מופיעים המספרים (‏QB-D19).
   **נסגר (בדיקה):** test_etf_lab_api::test_the_screens_deflated_sharpe_waits_for_a_matching_grid (before Every setting: every deflated None and a deflated_note; after: no note and deflated values); EtfLabTab.test::sends the set and the limits... (the note rendered under the table when nothing matches)
938. ‏[QB10] ‏Odds tab על AAPL בתוכנית **1h**: מקור ה-residual מחושב מנרות יומיים, ולא כתוב "the 1h bars of SPY or XLK are not here". כל שעה קוראת את היום שנסגר לפני ה-session שלה (‏QB-D13).
   **נסגר (בדיקה):** test_residuals::test_an_intraday_plan_reads_the_s_score_of_the_last_closed_day (AAPL 1h plan: the residual source is computed, why 'Not enough yet (0 of 50 events)', not the 'not here' refusal) and ::test_closed_days_read_the_day_up_to_or_before_each_row (before=True reads the day closed before each row, QB-D13)
940. ‏[QB10] הבדיקות של QB10 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ranking_run.py tests/api/test_ranking_api.py tests/unit/test_relations_run.py tests/api/test_relations_api.py tests/unit/data/test_research_backfill.py tests/skills tests/api/test_residuals.py tests/unit/test_families.py tests/unit/test_leaderboard.py tests/api/test_portfolio_lab.py tests/api/test_etf_lab_api.py tests/golden/test_golden_etf_lab.py tests/golden/test_golden_common_bars.py tests/unit/indicators/test_common_bars.py tests/property/test_common_bars_properties.py tests/api/test_odds.py; cd ..
   cd frontend; npx vitest run src/research src/agents src/components
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/agents.spec.ts e2e/strategy.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI
942. ‏[QB10c] ‏Sectors › **ETF lab**: ברשימת ה-Set אין "TA35 against Tel Aviv 35" (‏QB-D17).
   **נסגר (בדיקה):** test_etf_lab_api::test_no_lab_measures_against_a_price_only_index ('Tel Aviv 35' not among the labs of the real universe.toml) and ::test_the_sets_and_every_method_against_the_etf (the sets are exactly sectors and the sector set); the Set list is that list
945. ‏[QB10c] מעל טבלת הלוח (רק כשיש לוח): "The plan's odds enter at the as-of close; the IC tests and the forward record at the next close" (‏QB-D27). הבדיקות של QB10c על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_portfolio_lab.py tests/api/test_etf_lab_api.py tests/api/test_ranking_api.py tests/unit/test_ranking_run.py; cd ..
   cd frontend; npx vitest run src/agents/Ranking.test.tsx
   ```
   צפוי: הכול passed.
   **נסגר (בדיקה):** Ranking.test::shows the tests, the board with its limits and the forward record (the line 'odds enter at the as-of close; the IC tests and the forward record at the next close' above the board) and ::says when the composite does not pass (the line absent without a board); the Windows test run is CI

## ‏Chart

994. ‏[LP11] התג סופר ימים לפי היום של הבורסה: בין חצות ל-07:00 בשעון ישראל, דוח של מחר בניו יורק עדיין כתוב "in 1 day" ולא "today".
   **נסגר (בדיקה):** frontend/src/components/useChartMarks.test.tsx "counts the chip's days from the exchange's day, not the display's (LP11)" (at 03:00 UTC Saturday today is 2026-11-20, next 2026-11-21) and 'counts the days to an event'; the chip now reads 'tomorrow', not 'in 1 day'
995. ‏[LP7] ‏Symbol search, להקליד `AAPL/SPY` ו-Enter: קו, ובמקרא "· 1D · Pair" עם התג Synthetic. ה-close הוא של AAPL חלקי זה של SPY, בארבע ספרות. ‏`AAPL-SPY` (‏spread מתחת לאפס): ‏**%**, ‏**100** ו-**log** כבויים בסרגל התחתון, וה-tooltip מסביר למה.
   **נסגר (בדיקה):** frontend/e2e/pairs.spec.ts 'AAPL/SPY in the symbol search opens the pair as a line, its close the ratio' (line, ' · 1D · Pair', Synthetic, ratio to 4 digits); frontend/src/components/BottomBar.test.tsx scale lock: %, 100 and log disabled with the reason as title; frontend/src/components/CommandPalette.test.tsx spread at or below zero sets the lock
998. ‏[LP8] ‏AAPL ב-**1h**, ‏**EMA** עם Length 20 ו-**Interval** ‏= **1D**: במקרא **EMA 20 (1D)**, והקו מצויר כמדרגות שמשתנות רק בנר הראשון של כל session. לעבור ל-**1W**: אין קו, ובמקרא **Needs a chart shorter than 1D**. ב-VWAP, ‏Pivots ו-Prev HLC אין שדה Interval.
   **נסגר (בדיקה):** frontend/e2e/higher-interval.spec.ts 'a daily EMA 20 on a 1h chart' (EMA 20 (1D), steps only at a session's first bar, 1W 'Needs a chart shorter than 1D'); backend/tests/api/test_higher_interval.py::test_the_registry_says_which_indicators_take_another_interval (vwap, pivots, prev_hlc blocked); frontend/src/components/Indicators.test.tsx 'LP8: an indicator that takes no other interval has no Interval field'
999. ‏[LP11] אינדיקטור עם סמנים (**Moving Average Cross**) ב-Interval ‏1D על גרף 1h: כל סמן מופיע פעם אחת, גם כשהנר הראשון שנטען הוא באמצע יום.
   **נסגר (בדיקה):** backend/tests/api/test_higher_interval.py::test_markers_are_kept_on_the_first_chart_bar_of_each_higher_bar and ::test_a_window_that_starts_mid_session_does_not_repeat_its_marker
1000. ‏[LP5] ‏**Trend line** על AAPL שממשיך אחרי הנר האחרון, ואז **Add alert** בסרגל הצף: ‏"The line is at … on the last bar", ואז **Create alert**. לגרור את הקו מעבר למחיר: לא מצלצל. למחוק את הקו: השאלה **Delete Trend line and its alert?** עם **Delete both** ו-**Delete Trend line only**, ו-**Undo** מחזיר.
   **נסגר (בדיקה):** frontend/e2e/drawing-alerts.spec.ts 'LP5: an alert on a trend line follows the line…' (The line is at, Create alert, Delete Trend line and its alert? with both buttons); backend/tests/unit/data/test_alerts_drawing.py::test_moving_the_drawing_moves_the_level_and_arms_it_afresh (a move is not a crossing); frontend/src/components/drawingAlerts.test.tsx Delete both + Undo posts it again
1003. ‏[LP6] אחרי EMA 50 אדום ו-RSI: ‏**Indicators** › **Templates** › **Save as template…** בשם `Swing setup`. להסיר את שניהם, ‏`Ctrl+K` › **Apply template: Swing setup (Replace)**: חוזרים באותו צבע, ו-**Undo** מבטל בצעד אחד. ‏**Add** כש-EMA 50 כבר על הגרף: "1 already on the chart, skipped.".
   **נסגר (בדיקה):** frontend/e2e/templates.spec.ts 'save two indicators as a template, remove them, apply it from the palette' (same colour back) and 'Add skips what is on the chart…' ('1 already on the chart, skipped.'); frontend/src/components/templateActions.test.ts 'Replace is one step: Undo…'
1004. ‏[LP10] קליק ימני › **Download CSV: bars**: הקובץ `AAPL_1D_bars_<היום>.csv` נפתח ב-Excel, עם עמודה לכל אינדיקטור גלוי, מחירים מלאים (לא מעוגלים), זמנים ב-ISO UTC ו-`exchange_tz`.
   **נסגר (בדיקה):** frontend/e2e/csv.spec.ts::"the chart's menu downloads every loaded bar and the visible EMA as the fixture has them" (AAPL_1D_bars_<date>.csv, UTF-8 BOM for Excel, EMA column, full-precision prices, exchange_tz); frontend/src/components/csv.test.ts::'keeps a day as it is and writes a moment in ISO 8601 UTC'

## ‏Screener

1009. ‏[LP11] ‏**SMA** עם Length 1000: ‏BTC-USD ו-TEVA.TA ב-Left out עם "too young: SMA 1000 needs 1,000 daily bars, it has …" (מספרים עם פסיק). סימול שהנר האחרון שלו ישן: "stale: its last bar is DD/MM/YYYY, others' DD/MM/YYYY".
   **נסגר (בדיקה):** backend/tests/api/test_screens.py::test_left_out_and_why ('too young: SMA 1000 needs 1,000 daily bars, it has 800' and 'stale: its last bar is 19/11/2026, others' 20/11/2026')
1011. ‏[LP11] ‏**Save screen** בשם Movers. בחלון שני של ChartLab לשמור screen בשם Gappers. בחלון הראשון, ‏**Rename** של Movers ל-Gappers: ‏"A screen named “Gappers” already exists." (ולא "changed meanwhile"). ‏**Delete** ואז Undo מחזיר.
   **נסגר (בדיקה):** frontend/src/screener/ScreenerPage.test.tsx 'says a taken name is taken on Rename, not that it changed meanwhile (LP11)', 'says a name taken in another window is taken, from the server's 409 (LP11)' and 'loads a saved screen…, saves, and deletes with Undo'
1012. ‏[LP10] ‏**Download CSV** של התוצאות (בסדר שעל המסך, כל כותרת עם ה-key שלה) ושל Left out.
   **נסגר (בדיקה):** frontend/src/screener/ScreenerPage.test.tsx 'downloads the results in the order shown and the symbols left out, named by the screen' (headers with their keys)

## ‏Trade plan › Journal

1013. ‏[LP3] ‏**Check** › **Record decision** עם Breakout ו-FOMO: ב-Journal השורה "Tags: Breakout FOMO". ‏**Edit tags**, והרשימה **Tag** מסננת.
   **נסגר (בדיקה):** frontend/src/components/RecordDecision.test.tsx::'records the tags picked with the decision, then clears them (LP3)'; frontend/src/components/JournalPanel.test.tsx::'shows a decision’s tags and filters the list by one (LP3)' (Tags: Breakout FOMO; the Tag filter) and ::'edits a decision’s tags and saves them at once (LP3)'
1014. ‏[LP4] ‏**Lessons**: טבלה לכל קבוצה (Setup, ‏Mistake, ‏Emotion) עם **too few** כשיש מעט החלטות. ‏Settings › Day trading › **Decisions a tag needs** ‏= 1: מספרים, ו-**Family test** אומר worse או better רק כשהתגית שורדת את ה-FDR. להחזיר ל-5.
   **נסגר (בדיקה):** frontend/src/components/JournalPanel.test.tsx::'shows the lessons: too few under the minimum, worse only through the family (LP4)' and ::'sends the lessons’ settings only when they are not the default (LP4)' (min_tag); backend/tests/api/test_journal_lessons.py::test_under_the_minimum_a_tag_is_too_few; backend/tests/unit/test_lessons.py::test_the_flag_is_the_familys_bh_not_each_p_alone; frontend/e2e/lessons.spec.ts::'LP4: the lessons by tag, weekday and hour and day, each filtering the decisions'
1015. ‏[LP4] מפת החום לפי יום ושעה בשעון הבורסה, ‏**Total R by day** עם החצים, ו-**Paper trades by strategy**. ‏[LP10] ‏**Download CSV** של ההחלטות שעל המסך, עם עמודה לכל קבוצת תגיות.
   **נסגר (בדיקה):** frontend/src/components/JournalPanel.test.tsx::'shows the lessons: too few under the minimum, worse only through the family (LP4)' (heatmap, days, Paper trades by strategy), ::'a tag’s row and a day of the lessons filter the decisions (LP4)' (month arrows) and ::'downloads the decisions as listed, with their tags by group'; backend/tests/unit/test_lessons.py::test_a_thursday_1530_in_new_york_is_thursday_15_in_winter_and_summer

## ‏Strategy

1017. ‏[LP10] ‏**Run backtest**, ‏**Download CSV** ב-Overview (‏equity) וב-Trades. ‏Leaderboard › **Download CSV**.
   **נסגר (בדיקה):** frontend/src/components/BacktestPanel.test.tsx::'downloads the trades and the equity at full precision, named by symbol, interval and strategy'; frontend/src/components/Leaderboard.test.tsx::"reads the rows on a sector and fills the symbols with a sector's stocks" (Download CSV: leaderboard)

## ‏Settings

1020. ‏[LP3] ‏Day trading › **Journal tags**: שינוי שם (שם תפוס נדחה), ‏**Add**, ו-× עם Undo שמחזיר את התגית עם ההחלטות שלה.
   **נסגר (בדיקה):** frontend/src/components/JournalTagsFields.test.tsx::'renames on leaving the field, and adds a tag to its group' and ::'deletes a tag and Undo puts it back with its decisions'; backend/tests/unit/test_journal_tags.py::test_a_name_is_taken_in_its_group_ignoring_case and ::test_delete_returns_its_decisions_and_an_undo_puts_them_back

## הבדיקות על Windows

1027. ‏[LP1 עד LP11] כל הבדיקות של Phase LP:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_calendar_events.py tests/api/test_calendar.py tests/unit/test_journal_tags.py tests/unit/test_lessons.py tests/unit/test_paper_lessons.py tests/api/test_journal_lessons.py tests/api/test_journal.py tests/unit/test_drawing_line.py tests/unit/data/test_alerts_drawing.py tests/unit/data/test_alerts_clock.py tests/api/test_alerts_drawing.py tests/api/test_alerts_before_lp5.py tests/api/test_templates.py tests/unit/test_pairs.py tests/api/test_pair_symbols.py tests/api/test_higher_interval.py tests/property/test_higher_interval_properties.py tests/api/test_screens.py tests/unit/analysis/test_screen.py tests/api/test_lp6_unchanged.py tests/api/test_lp7_unchanged.py tests/api/test_lp8_unchanged.py tests/api/test_lp9_unchanged.py tests/api/test_lp10_unchanged.py tests/unit/indicators/test_registry.py tests/unit/test_learn_pages.py tests/unit/test_lp_learn_examples.py tests/unit/test_guide.py tests/unit/test_alpaca_safety.py tests/unit/test_telegram_safety.py; cd ..
   cd frontend; npx vitest run src/api src/calendar src/chart src/components src/screener src/agents src/store
   npm run e2e -- --trace off e2e/calendar.spec.ts e2e/chart-marks.spec.ts e2e/lessons.spec.ts e2e/drawing-alerts.spec.ts e2e/templates.spec.ts e2e/pairs.spec.ts e2e/higher-interval.spec.ts e2e/screener.spec.ts e2e/csv.spec.ts e2e/alerts.spec.ts e2e/agents.spec.ts e2e/guide-coverage.spec.ts
   ```
   **נסגר (CI):** CI

## מסלול Phase NT: הדמו המשותף (‏NT1 עד NT8, ‏ADR 0162 עד 0171), לפי סדר הזרימה: טלגרם, ‏watcher, ביטויים, הלוח, ה-follow-up, המחקר, הסוכן

1118. ‏[NT2] ‏Screener: ‏screen כמו Change % > 3 › ‏**Watch this screen**: נפתח Create watcher עם אותן קבוצות, אותו שם ואותו scope. ‏watcher על AAPL ב-5m מראה את המתג **Extended hours**, וב-1D לא.
   **נסגר (בדיקה):** frontend/src/screener/ScreenerPage.test.tsx::watches the loaded screen: Create watcher on its groups and symbols (NT2) (seed = same title, filters, scope); frontend/src/components/WatcherForm.test.tsx::starts from the screen it was opened on (Watch this screen) (name, scope and groups posted); WatcherForm.test.tsx::offers extended hours on 1m to 30m bars only (no switch on the default 1D, shown on 5m)
1120. ‏[NT2] ‏Sectors › Universe › **Load** (אם עוד לא), ו-Create watcher › ‏Watch = **The research universe (nightly)**: ה-Bars ננעל על 1D, והבדיקה רצה פעם בלילה אחרי סשן של NYSE, מ-06:00. בלי Load: "Load the research universe first".
   **נסגר (בדיקה):** frontend/src/components/WatcherForm.test.tsx::watches the research universe on daily bars only, once a night (Bars set to 1D and disabled); backend/tests/unit/test_watchers_research.py::test_it_runs_once_after_the_close_at_research_at_when_95_percent_are_in (once a night after the session, from research_at 06:00); test_watchers_research.py::test_a_research_watcher_needs_load_and_daily_bars ('Load the research universe first')
1121. ‏[NT2] ‏Pause ואז Resume: מה שקרה בזמן ההשהיה לא יורה. ‏Delete ואז **Undo**: ה-watcher חוזר. מחיקה של watchlist שיש עליו watcher משאירה ל-watcher הערה, ולא חוסמת שום דבר אחר.
   **נסגר (בדיקה):** backend/tests/api/test_watchers.py::test_pausing_and_resuming_takes_the_state_afresh (nothing fires for the paused bars); test_watchers.py::test_an_undone_delete_posts_a_watchlist_watcher_back (Undo's re-post restores it) with frontend/src/components/AlertsPanel.test.tsx::lists the alerts and the log; a click shows the symbol, pause and delete with undo; test_watchers.py::test_a_deleted_watchlist_or_a_lowered_cap_refuses_no_other_alert (a note naming the list, other alerts still saved)
1139. ‏[NT5] ‏**Watch this**: ‏toast "Created watcher: …", ‏watcher של every עם follow-up ב-Horizon. כבוי עם הסיבה בחלון סביב אירוע, ברשימת סימבולים מוקלדת ("save these symbols as a watchlist first") ומתחת למינימום. כשה-watcher צובר עסקאות: ב-Records "Against its study “Mondays”: …", ו-"The edge may have decayed…" כשה-intervals לא נוגעים.
   **נסגר (בדיקה):** frontend/e2e/events.spec.ts::NT5: Mondays on AAPL, saved, watched, and an occurrence opens the chart (toast 'Created watcher', follow-up horizon 10); backend/tests/api/test_event_research.py::test_watch_this_makes_a_watcher_that_trades_as_the_study (trigger every, follow_up horizon 10); test_event_research.py::test_an_around_window_is_studied_but_not_watched (watch_why names the event, watch refused 422); test_event_research.py::test_a_study_of_mondays_on_two_symbols_and_a_missing_one (typed symbols: watch_why names the watchlist); frontend/src/research/EventsTab.test.tsx::turns Watch this off with the server’s reason (button disabled, 'save these symbols as a watchlist first' shown) and ::watches the study at the chosen horizon, and says why it cannot (too few); frontend/src/components/FollowUpsTab.test.tsx::shows the open and closed trades and each record, too few or with its intervals ('Against its study', 'The edge may have decayed') with backend/tests/api/test_follow_ups.py::test_decayed_is_a_full_record_whose_interval_misses_the_studys
1142. ‏[NT7] ‏Holdout = 10 ב-Settings וריצה על אותו set: התאריך לא זז (היום הראשון נשמר). ‏Horizon = 5: ‏set, ‏side ו-horizon חדשים, אז 10%. להחזיר ל-30. ‏Candidates = 10,000 ו-**Cancel**: ‏"Stopped". בלי תבניות הכפתור כבוי; רק **QB8's features**: ‏"with QB8's features".
   **נסגר (בדיקה):** backend/tests/api/test_agent.py::test_the_holdout_keeps_its_first_day_on_a_set_side_and_horizon (Holdout 10 keeps the first day and 30%; horizon 5 a new holdout at 10%); frontend/e2e/agent.spec.ts::NT7: the agent runs on two symbols, shows its run, and a second run stops (10,000 candidates, Cancel, 'Stopped'); frontend/src/research/AgentTab.test.tsx::turns Run off with no template and no QB8; test_agent.py::test_a_run_of_qb8s_features_alone ('QB8's features' in seeded, shown as-is in The run)
1145. ‏[NT8] ‏**Approve** בשתי הקלקות מהירות על אותה הצעה: נוצר watcher אחד בלבד (לפני NT8 נוצרו שניים). אחר כך למחוק את ה-watcher ב-Alerts › Watchers: ההצעה נשארת Approved ב-log (בלי כפתור Approve), ולא מסומנת.
   **נסגר (בדיקה):** backend/tests/api/test_agent.py::test_two_approvals_at_once_make_one_watcher (one watcher, the second refused); test_agent.py::test_an_approved_proposal_outlives_its_deleted_watcher_as_history (stays approved, not flagged, Approve refused again); frontend/src/research/AgentTab.test.tsx::hides decided proposals unless asked, and keeps a flagged one in sight (no Approve on an approved card)
1150. ‏[NT8] המסכים של NT (הלוח, ‏Follow-ups, ‏Events ו-Agent): כל מספר עם לכל היותר 2 ספרות אחרי הנקודה, חוץ מ-p ו-q (3).
   **נסגר (בדיקה):** frontend/e2e/digits.spec.ts::the watch board, Follow-ups, Events and Agent show at most 2 decimals (NT8) (no visible number of 3+ decimals outside data-digits on the four screens; p and q are data-digits statistics, AgentTab.test.tsx asserts q 0.046)
1152. ‏[NT1 עד NT8] כל הבדיקות של Phase NT על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_telegram.py tests/unit/test_telegram_safety.py tests/unit/test_alpaca_safety.py tests/unit/test_notify_service.py tests/api/test_notify.py tests/api/test_nt2_unchanged.py tests/api/test_nt3_unchanged.py tests/api/test_nt4_unchanged.py tests/api/test_nt5_unchanged.py tests/api/test_nt6_unchanged.py tests/api/test_nt7_unchanged.py tests/api/test_watchers.py tests/api/test_expressions.py tests/api/test_strategy_watchers.py tests/api/test_board_api.py tests/api/test_follow_ups.py tests/api/test_event_research.py tests/api/test_agent.py tests/unit/test_follow_up_service.py tests/unit/test_watchers_timing.py tests/unit/test_nt_learn_examples.py tests/unit/test_learn_pages.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components src/board src/research src/screener src/store src/api
   npm run e2e -- --trace off e2e/alerts.spec.ts e2e/board.spec.ts e2e/follow-ups.spec.ts e2e/events.spec.ts e2e/agent.spec.ts e2e/screener.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏הצ'אט עם Claude

1514. ‏[XY8, ‏XY10, ‏XY11] בלי מפתח: לסגור את ChartLab, לשים `#` לפני `ANTHROPIC_API_KEY` ב-`.env`, ולהפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   צפוי: בפאנל "Claude is off", התיבה ו-Send מושבתים, ושום בקשה לא יוצאת. להחזיר את המפתח ולהפעיל שוב.
   **נסגר (בדיקה):** frontend/e2e/chat.spec.ts::without a key the panel says Claude is off (E2E runs with ANTHROPIC_API_KEY empty: 'Claude is off', the box and Send disabled); frontend/src/chat/ChatPanel.test.tsx::without a key says Claude is off and sends nothing (no request made)

## ‏ה-Planner מהתיק

1545. ‏[XY16] ‏Planner › **Withdraw** עם **A capital I enter**, ‏**Start from my portfolio** › **Fill the plan**: ‏**Starting capital ₪** הוא השווי של היום, ו-**Cost share %** הוא העלות של ה-lots (והמזומן) חלקי השווי.
   **נסגר (בדיקה):** frontend/src/planner/PlannerPortfolioStart.test.tsx::a Withdraw plan takes the value as its capital and the lots’ cost share (XY16) (Starting capital = the value, Cost share % = the lots' cost over the value); backend/tests/api/test_ledger_allocation.py::test_a_planner_start_is_the_value_the_mix_and_the_cost_share (value and cost share incl. cash)

## ‏תיקוני הסקירה של XY17

1550. ‏[XY17] ב-Portfolio, חשבון חדש `Late` מסוג Brokerage: ‏Buy של AAPL ב-05/01/2026 ב-USD, ו-Deposit בגובה העלות ב-07/01/2026. ב-Performance הערך הוא ההחזקה בלבד, בלי מזומן כפול מה-7 בחודש, ‏Put in הוא העלות פעם אחת, ואין האזהרה "cash below 0". ב-Allocation › **By** › Currency, מניה דולרית שנקנתה בשקלים (חשבון בשקלים שרושם קנייה של AAPL ב-ILS) נספרת ב-USD.
   **נסגר (בדיקה):** backend/tests/unit/test_ledger_performance.py::test_a_deposit_typed_after_the_buy_it_paid_for_is_not_counted_twice (value stays the holding's, money put in once, no warnings); backend/tests/unit/test_ledger_allocation.py::test_a_dollar_share_bought_in_shekels_is_dollars_in_the_currency_dimension (an ILS account's buy of a USD share counts as USD)
1552. ‏[XY17] ‏**Import CSV**: הסימן העשרוני נקבע לפי המספרים שבעמודות המספר של הקובץ. בקובץ שכותב `3250,5`, ‏`12,345` נקרא 12.345, ובקובץ עם `;` שכותב `1.25`, ‏`2.500` נקרא 2.5. ‏`1.234,56` נקרא 1,234.56, ובכל קובץ `0,125` נקרא 0.125.
   **נסגר (בדיקה):** backend/tests/unit/test_ledger_csv.py::test_the_decimal_mark_is_the_last_one_or_the_files ('12,345' in a comma file = 12.345, '1.234,56' = 1234.56, '0,125' = 0.125); test_ledger_csv.py::test_a_semicolon_files_comma_is_decimal_in_the_rows (a file writing 123,45 reads 12,345 as 12.345); test_ledger_csv.py::test_a_semicolon_file_with_decimal_points_keeps_them (';' file with 1.25: '2.500' = 2.5)

## ‏הבדיקות על Windows

1559. ‏[XY1 עד XY17] כל הבדיקות של Phase XY (כולל תהליך אמיתי של שרת ה-MCP ב-stdio, שטוען את pywin32):
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools tests/unit/test_backtest_report.py tests/api/test_backtest_report.py tests/api/test_xy1_unchanged.py tests/api/test_lp10_unchanged.py tests/api/test_calc_defaults.py tests/unit/test_learn_pages.py tests/api/test_backtest_runs.py tests/api/test_backtest.py tests/unit/test_guide.py tests/api/test_xy4.py tests/api/test_xy4_unchanged.py tests/api/test_screens.py tests/api/test_watchlists.py tests/unit/indicators/test_xy5.py tests/golden/test_golden_xy5.py tests/golden/test_talib_xy5.py tests/property/test_xy5_properties.py tests/api/test_xy5.py tests/api/test_xy5_unchanged.py tests/unit/test_xy5_learn_examples.py tests/unit/test_xy17_learn_examples.py tests/api/test_journal.py tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_conversations.py tests/api/test_agent.py tests/api/test_agents.py tests/unit/test_ledger_book.py tests/unit/test_ledger_csv.py tests/api/test_ledger.py tests/unit/test_ledger_performance.py tests/api/test_ledger_performance.py tests/unit/test_ledger_allocation.py tests/unit/test_ledger_tax.py tests/unit/test_ledger_risk.py tests/api/test_ledger_allocation.py tests/api/test_ledger_chart.py tests/api/test_settings.py tests/unit/test_broker_safety.py tests/unit/test_alpaca_safety.py tests/skills -q; cd ..
   cd frontend; npx vitest run src/components src/chart src/chat src/portfolio src/planner src/screener src/store src/styles src/api; npm run e2e -- --trace off e2e/strategy.spec.ts e2e/saved-runs.spec.ts e2e/watchlist-columns.spec.ts e2e/lessons.spec.ts e2e/classic-indicators.spec.ts e2e/indicators.spec.ts e2e/chat.spec.ts e2e/agent.spec.ts e2e/agents.spec.ts e2e/portfolio.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed (‏TA-Lib נדלג אם Smart App Control חוסם אותו). ב-GitHub › Actions, כל ה-jobs של ה-push האחרון ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏XY18: שתיים מהמגבלות של XY17 (‏ADR 0202)

1588. ‏[XY18] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_backtest_report.py tests/api/test_backtest_report.py tests/tools/test_proposals_xy11.py tests/tools/test_chat.py; cd ..
   ```
   צפוי: הכול passed, ובלי שום שינוי במספרים של ריצה יומית.
   **נסגר (CI):** CI

## מסלול Phase AB המאוחד (‏AB0 עד AB5; נכתב ב-AB5 במקום הצעדים הישנים 1164 עד 1167, ‏1178 עד 1182, ‏1195 עד 1202 ו-1216 עד 1222, שהמספרים שלהם יצאו משימוש)

1248. ‏[AB3] פתיחת ChartLab מקיצור הדרך אחרי העדכון: עולה כרגיל, בלי הודעה. ‏Settings › About: שורה **Commit** (‏12 תווים; ממוסכת בצילום של המדריך) ושורה **app.db schema** עם 2 (הטבלה של הצ'אט מ-XY8). ‏**Copy diagnostics**: ב-JSON יש `commit` ו-`app_db_version: 2`.
   **נסגר (כפול):** dup of 1488 [XY8, XY11b, XY12, XY13, XY14], which opens the updated app and checks About's app.db schema row and app_db_version in Copy diagnostics (now 8, not 2); the Commit row of 12 characters and 'commit' in the diagnostics are asserted in frontend/src/components/AboutSettings.test.tsx::shows the versions and the data folder, and copies the diagnostics (DEF11)
1261. ‏[AB0 עד AB5] הבדיקות של ה-phase על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_backup.py tests/api/test_privacy_settings.py tests/unit/data/test_tase_funds.py tests/api/test_tase_funds.py tests/api/test_watchlists.py tests/unit/data/test_universe.py tests/property/test_xy5_properties.py tests/unit/indicators/test_xy5.py tests/skills/test_skills.py tests/golden/test_backtest_golden.py -q
   ```
   צפוי: הכול passed. זה כולל שני תהליכים שעולים יחד, ‏rollback על repo זמני (גם כש-checkout נכשל וגם כשההחזרה נכשלת), המחיר מול Bizportal (‏KSM ETF TA-125, ‏384.40 ₪ ב-2026-10-07), ו-gap שנשאר gap עד ה-backtest.
   **נסגר (CI):** CI
1262. ‏[AB2, ‏AB5] באותו חלון: ‏shard אחד כמו ב-CI, תקציבי הזמן והחיפוש הלילי על ארבעת המקרים של AB5:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest --shard 2/6 -q; uv run python -m pytest -m perf --perf -q
   $env:HYPOTHESIS_PROFILE='nightly'; uv run python -m pytest tests/property/test_xy5_properties.py tests/skills/test_skills.py tests/golden/test_backtest_golden.py tests/unit/test_odds.py -q; Remove-Item Env:HYPOTHESIS_PROFILE
   ```
   צפוי: הכול passed. ‏`--shard 2/6` מריץ בערך שישית מהבדיקות (השאר deselected).
   **נסגר (CI):** CI (pytest shards on every push; Time budgets and the Hypothesis random search nightly and by hand, ADR 0174)
1263. ‏[AB0, ‏AB4] ה-E2E של ה-phase:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npm run e2e -- --trace off e2e/drawings.spec.ts e2e/smoke.spec.ts e2e/tase-funds.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI
1264. ‏[AB1, ‏AB3, ‏AB5] ב-GitHub › Actions, הריצה של ה-push של AB5 ל-main: כל 18 ה-jobs ירוקים: ‏`Static gates` (‏ubuntu, ‏windows), ‏`Frontend tests + build` (שניהם), ‏`pytest 1/6` עד `pytest 6/6` (שניהם) ו-E2E (שניהם). אין ריצה שנייה של אותו commit על ענף `claude/...`. ‏`Static gates (windows-latest)` נגמר תוך כמה דקות, והצעד שלו **Rollback (Windows PowerShell)** ירוק. בצעד של update מופיע `PASS pinned by rollback stays`. הכול ירוק תוך בערך 22 עד 28 דקות (לפני AB1: ‏67; הזמנים ב-`docs/AB_PLAN.md` וב-ADR 0174).
   **נסגר (CI):** CI: every push to main runs the 18 jobs, Static gates (windows-latest) includes 'Rollback (Windows PowerShell)' and the update script's 'pinned by rollback stays' case; each round checks the pushed commit's runs green (CLAUDE.md 9.5); the 22-28 minute timing is informational

## ‏UT1: ליטוש, הכול נכנס בחלון (‏ADR 0181)

1268. ‏[UT1] ‏Strategy: להריץ backtest על AAPL. הסעיפים של הפאנל בשורה אחת שנגללת הצידה, והסעיף הפעיל נגלל לתצוגה כשעוברים אליו. אין טקסט חתוך בכפתורים (‏Research, ‏Compare, ‏Keep).
   **נסגר (בדיקה):** frontend/e2e/polish.spec.ts::UT1: the Strategy panel and its results cut no text, the equity axis clips no label - backtest on the default AAPL; sections on one row, the current last section scrolled into the row, no cut text in any button of the Strategy tab or the results.
1270. ‏[UT1] ‏Planner › Withdraw עם כמה התחלות: הכרטיס "Lasts in" מראה אחוז בשורה אחת, ומתחתיו שורה קטנה "of the N starts".
   **נסגר (בדיקה):** frontend/e2e/polish.spec.ts::UT1: a Planner card's value on one line, what it counts on its own line - Withdraw Run history, Lasts in card contains 'of the 179 starts', no card value wraps.
1271. ‏[UT1] ‏Journal › Lessons עם שם ארוך: כל שורה בשתי שורות טקסט לכל היותר, עמודת השם נשארת במקום כשגוללים את הטבלה הצידה, והטווח מופיע מתחת לשיעור הפגיעה.
   **נסגר (כפול):** dup of 1483 [UT9], which names Lessons; polish.spec (UT1: the lessons table keeps each row to two lines, its names pinned while it scrolls) asserts two lines and the pinned name, not the range placed under the hit rate.
1272. ‏[UT1] ‏Settings בחלון נמוך: בתחתית רשימת הסעיפים יש צל דק כשיש עוד סעיפים למטה. הוא נעלם כשגוללים עד הסוף.
   **נסגר (בדיקה):** frontend/e2e/polish.spec.ts::UT1: the Settings list shows a shadow at its bottom edge while more sections are below - at 1280x800 the list overflows, data-more (the shadow) set, removed when scrolled to the end.
1273. ‏[UT1] חלון גבוה (1920×1080), טאב Watchlist: כרטיס הסימול צמוד לרשימה, בלי רווח ריק ביניהם.
   **נסגר (בדיקה):** frontend/e2e/polish.spec.ts::UT1: the symbol card follows the watchlist with no gap on a tall window - at 1920x1080 the Symbol details card starts under 40 px below the list's heatmap.
1275. ‏[UT1] ‏Agents › Paper agents בלי סוכנים: ‏EmptyState עם New paper agent, בלי עמודת רשימה ריקה לידו. אחרי יצירת הסוכן הראשון, הפוקוס על הכפתור New paper agent של הרשימה.
   **נסגר (בדיקה):** frontend/src/agents/PaperAgents.test.tsx::with none yet: one action in the empty page, and the new-agent panel from it (EmptyState with New paper agent, no Agent list column); frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio (after creating the first agent the list's New paper agent is focused).
1277. ‏[UT1] הבדיקות של הסבב:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npm run e2e -- --trace off e2e/polish.spec.ts e2e/smoke.spec.ts e2e/agents.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI
1278. ‏[UT1] ‏GitHub › Actions: כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏UT2: ה-rail עם שמות והצמדה, ומעברים (‏ADR 0182)

1279. ‏[UT2] לפתוח את ChartLab אחרי העדכון. ב-rail מימין יש תשעה כפתורים מוצמדים לפי קבוצות: Watchlist, ‏Data window, ‏Alerts, ‏Trade plan, ‏Strategy, ‏News, ‏Claude chat, ‏Learn ו-Calendar. בתחתית, בחלק שלא נגלל: ‏More tabs ו-Show names.
   **נסגר (כפול):** dup of 1477 [UT9], which names the pinned buttons, More tabs and Show names; the step's 'nine buttons' is stale (UT5 pinned Today: RightSidebar.test.tsx groups the pinned buttons ... asserts Pages = Open today, Open calendar).
1280. ‏[UT2] ‏More tabs: תפריט של כל השאר לפי קבוצות, עם קו בין קבוצה לקבוצה. לבחור Risk: הטאב נפתח, ו-More tabs נראה לחוץ כל עוד טאב לא מוצמד פתוח. לבחור Screener מאותו תפריט: הדף נפתח.
   **נסגר (כפול):** dup of 1477 [UT9], which names More tabs; rail.spec (More tabs opens an unpinned tab and says it is open) and RightSidebar.test (keeps the other buttons under More tabs, by group) assert Risk, data-active, Screener and the groups, not the line between groups.
1282. ‏[UT2] קליק ימני על ה-rail: התפריט "Rail buttons" עם וי על כל כפתור מוצמד. להוריד את הווי מ-News ולסמן Risk: התפריט נשאר פתוח, ו-Risk מופיע בקבוצה שלו. ‏Esc סוגר.
   **נסגר (כפול):** dup of 1477 [UT9], which names the right-click; RightSidebar.test (pins and unpins from a right-click on the rail) and rail.spec assert the menu staying open and the pin landing in its group, not the ticks on every pinned item or Esc closing it.
1284. ‏[UT2] לסגור את ChartLab ולפתוח שוב: השמות, ההצמדות והסדר נשמרו (הם ב-`app.db`, לא בדפדפן).
   **נסגר (בדיקה):** frontend/e2e/rail.spec.ts::the names and the pins are kept in app.db across a reload - /api/settings holds general.rail names=true and the ordered pinned list; with localStorage cleared a reload restores the names, Risk pinned and News unpinned.
1288. ‏[UT2] חלון של 1280×800 ושל 960×700: כל ה-rail נכנס, ‏More tabs בתוך החלון, ואין גלילה של הדף.
   **נסגר (בדיקה):** frontend/e2e/rail.spec.ts::the default rail fits 1280×800 and 960×700 with More tabs on screen - More tabs fully in the viewport, rail scroll 0 and page scroll 0 at both sizes.
1289. ‏[UT2] הבדיקות של הסבב:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npm run e2e -- --trace off e2e/rail.spec.ts e2e/interface.spec.ts e2e/polish.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI
1290. ‏[UT2] ‏GitHub › Actions: כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏UT3: ‏side panel רחב ומפוצל (‏ADR 0184)

1302. ‏[UT3] חלון של 1280×800. לפתוח את Strategy מה-rail: הפאנל נפתח בחצי החלון (בערך 640px), ו-Build ו-Backtest עומדים זה לצד זה בשתי עמודות. ה-Leaderboard וה-Ideas מתחתם, ברוחב מלא.
   **נסגר (כפול):** dup of 1478 [UT9], which names Strategy at half the window; sidepanel.spec asserts 640 px and Build beside Backtest, not the Leaderboard and Ideas at full width below.
1303. ‏[UT3] לעבור ל-Watchlist: הפאנל חוזר ל-320px. לחזור ל-Strategy: שוב חצי חלון. לכל טאב יש רוחב משלו.
   **נסגר (בדיקה):** frontend/e2e/sidepanel.spec.ts::Strategy opens wide, the others at the panel width; each keeps its own across a reload - 320 at start, Strategy 640, Watchlist 320 after a wider tab, Strategy 640 again.
1306. ‏[UT3] בכותרת יש **Open below**: תפריט של שאר הטאבים לפי קבוצות. לבחור Watchlist: הוא נפתח מתחת לטאב העליון, עם קו ביניהם, כותרת משלו, ‏`?` ו-**Close Watchlist**. ב-rail שני הכפתורים מסומנים.
   **נסגר (כפול):** dup of 1478 [UT9], which names Open below with the Watchlist below; sidepanel.spec and RightSidebar.test assert the lower tab, its title, Close and both rail buttons marked, not the groups in the menu or the ? button.
1312. ‏[UT3] הבדיקות של הסבב:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npm run e2e -- --trace off e2e/sidepanel.spec.ts e2e/rail.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏SA1: תוספות קטנות (‏ADR 0186)

1339. ‏[SA1] ‏`app.db` בגרסה 3: וב-`data\backups` יש `app-v2-to-v3-<time>.db` מההפעלה הראשונה אחרי העדכון. ‏Settings › About מראה schema version 8, כי XY11b העלה אותו לגרסה 4 (צעד 1342), ‏UT4 לגרסה 5 (צעד 1375), ‏XY12 לגרסה 6 (צעד 1378), ‏XY13 לגרסה 7 (צעד 1404) ו-XY14 לגרסה 8 (צעד 1427).
   **נסגר (כפול):** dup of 1257 [AB3] (Get-ChildItem data\backups lists the upgrade backups) and 1488 [XY8, XY11b, XY12, XY13, XY14] (About shows app.db schema 8); note app-v2-to-v3 is likely pruned already (UPGRADE_KEEP = 3 in backend/app/storage/backup.py), see 1257.
1340. ‏[SA1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/api/test_symbol_notes.py tests/api/test_calendar.py tests/api/test_seasonality.py tests/golden/test_golden_seasonality.py tests/unit/analysis/test_seasonality.py tests/property/test_seasonality_properties.py -q; cd ..
   cd frontend; npx vitest run src/drawings src/chart src/components/SymbolNoteDialog.test.tsx src/components/SeasonalitySection.test.tsx src/store; npm run e2e -- --trace off e2e/drawings.spec.ts e2e/structure.spec.ts e2e/calendar.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏DEF12 ו-DEF13: הגדרות שנוספו אחרי DEF (‏ADR 0188)

1355. ‏[DEF12] להוריד את Conversations kept למספר קטן ממספר השיחות שיש (למשל 20, אם יש יותר): מתחת לשדה מופיעה שורה שאומרת כמה שיחות ימחקו בשיחה החדשה הבאה. לפתוח שיחה חדשה בצ'אט: הישנות ביותר נמחקות, ורק 20 נשארות. להחזיר ל-200.
   **נסגר (בדיקה):** frontend/src/components/AgentsClaudeSettings.test.tsx 'sets the chat's limits and says how many conversations the next one deletes (DEF12)'; backend/tests/tools/test_chat.py::test_settings_move_the_limits (chat_kept 20: after 21 new chats 20 remain)
1357. ‏[DEF12] ב-Settings › Chart › **Volume profile**: ‏Profile rows ‏24, ‏Value area % ‏70, ‏Visible range profile width % ‏25. לשנות ל-50 שורות ו-40%: ה-profile של הטווח הנראה (Structure) עדין יותר ורחב יותר מיד.
   **נסגר (בדיקה):** frontend/src/components/ChartSettings.test.tsx::'sets the volume profile’s rows, value area and width (DEF12)'; frontend/src/components/ChartArea.test.tsx::'gives the engine the volume profiles of the Structure menu, sessions intraday only' (24/0.7/0.25 by default, Settings' values at once)
1359. ‏[DEF12] ב-Settings › Market data יש **Background checks every (minutes)** ‏15 (5 עד 60). בדיקות Relations, ‏Ranking והריצה הלילית של הסוכן מחכות כך בין בדיקה לבדיקה, מהבדיקה הבאה.
   **נסגר (בדיקה):** frontend/src/components/MarketDataSettings.test.tsx::'applies the freshness at once and shows .env’s values beside the empty ones' (background 15; 3 refused, 30 kept); backend/tests/unit/test_background_interval.py::test_each_look_waits_the_settings_minutes (Relations, Ranking, ResearchAgent, read at each look)
1361. ‏[DEF13] ב-Settings › Quant יש קבוצה חדשה **Seasonality**: ‏A cell needs at least ‏30, ‏Turn of the month ‏3, ‏Marked under Holm p ‏0.05. ב-Statistics › Seasonality כתוב באילו ערכים השתמשו. לשים 0.2: יותר תאים מסומנים, והשורה מראה 0.20. לשים 200 ב-A cell needs at least: חודשים בלי מספיק ימים נשארים בלי מבחן. להחזיר.
   **נסגר (בדיקה):** frontend/src/components/SeasonalitySection.test.tsx::'shows the three cuts, marks a cell under Holm 0.05 and dashes what is not there' (sends 30/3/0.05, shows 'from 30 days; marked where Holm') and ::'marks from the level the response echoes (DEF13)'; backend/tests/api/test_seasonality.py::test_settings_and_the_query_set_the_test_and_are_echoed (min_n 200: no test under 200 days); the level shows as 0.200 (stat format), not 0.20
1362. ‏[DEF13] ב-Quant › Relations יש **Range needs at least** ‏126, ‏**Factor regression needs at least** ‏60 ו-**Significant factor from |t|** ‏2. להוריד את Range history ל-300, ואז לשים ב-Range needs at least ‏400: גם Range history עולה ל-400. להוריד את Range history ל-252: גם Range needs at least יורד ל-252. להחזיר ל-756 ו-126 (שינוי של Range needs at least מסמן את הריצה השמורה של Relations כישנה).
   **נסגר (בדיקה):** frontend/src/components/QuantSettings.test.tsx::'takes the calculations’ defaults; a range’s days and its history move together (DEF13)' (300 -> 400 both; 252 both); backend/tests/unit/test_def13_settings.py::test_the_defaults_are_the_modules_constants and ::test_a_run_is_stale_when_its_field_changes (break_min_rows)

## ‏UT4: מרכז ההודעות (‏ADR 0189)

1367. ‏[UT4] בסרגל העליון, ליד Claude chat, יש פעמון **Notifications**. בהתחלה אין עליו מספר. קליק פותח חלון "Notifications" עם "Nothing yet…". ‏Esc או קליק מחוץ לחלון סוגרים אותו.
   **נסגר (כפול):** dup of 1476 [UT9], which names the Notifications bell; inbox.spec asserts no count at first, the dialog, 'Nothing yet' and a click outside closing it; Esc is the shared usePopoverDismiss (InfoPopover.test.tsx::Esc closes it first ...).
1369. ‏[UT4] להגיע ל-Markets ולפתוח את הפעמון: קליק על השורה מחזיר לגרף (שם הופיע ה-toast), הנקודה נעלמת והמספר יורד ל-0.
   **נסגר (בדיקה):** frontend/e2e/inbox.spec.ts::UT4: a toast with Undo is kept; a click marks it read and goes where it happened - from Markets, a click on the row closes the box, shows the chart and the bell is back to 'Notifications' (0 unread).
1374. ‏[UT4] שני חלונות (Ctrl+N או טאב שני): **Mark all read** באחד, ותוך 10 שניות המספר נעלם גם בשני. **Show** › Alert מסנן, **Clear all** שואל לפני ומרוקן.
   **נסגר (בדיקה):** frontend/e2e/inbox.spec.ts::UT4: two windows agree; Mark all read, the kind filter and Clear all - Mark all read in one window clears the other within its 10 s poll, Show alert shows 'No alert notifications.', Clear all asks (alertdialog) then 'Nothing yet'.
1376. ‏[UT4] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_inbox.py tests/api/test_inbox.py tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_follow_up_service.py -q; cd ..
   cd frontend; npx vitest run src/components/InboxButton.test.tsx src/store src/components/InfoPopover.test.tsx; npm run e2e -- --trace off e2e/inbox.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏UT5, ‏Today (‏ADR 0192)

1394. ‏[UT5] בדף יש שמונה בלוקים: **What fired**, ‏**Paper accounts**, ‏**Journal**, ‏**Calendar**, ‏**Proposals**, ‏**Data problems**, ‏**Movers**, ‏**Portfolio**. ליד כל כותרת מופיע מספר, ובצד שלה כפתור **Open …**. בלוק בלי שינוי כותב "Nothing new.". בכותרת הדף מופיע **Since** עם זמן של בערך יום אחורה (עוד לא סימנת).
   **נסגר (כפול):** dup of 1480 [UT9], which names Today from the rail (the page with its blocks); TodayPage.test asserts some blocks, counts and 'Nothing new.', today.spec 'Since', not all eight blocks or the day-back Since.
1395. ‏[UT5] ‏**Movers**: עד 8 סימולים מכל ה-watchlists, מסודרים לפי גודל השינוי מהסגירה הקודמת. לחיצה על שורה פותחת את הסימול בגרף.
   **נסגר (בדיקה):** backend/tests/api/test_today.py::test_the_watchlists_movers_and_the_calendar_on_the_e2e_data (movers from the watchlists, at most 8, sorted by abs change_pct); frontend/src/today/TodayPage.test.tsx::shows each block with its rows and goes where an item lives (a mover's click opens that symbol's chart); frontend/e2e/today.spec.ts::UT5: Today shows the movers and the new ledger rows; Mark all as seen moves the boundary (mover click lands on #/chart).
1402. ‏[UT5] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_today.py tests/api/test_accounts.py -k today; cd ..
   cd frontend; npx vitest run src/today src/store/generalSettings.test.ts src/components/RightSidebar.test.tsx; npm run e2e -- --trace off e2e/today.spec.ts e2e/rail.spec.ts; cd ..
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏UT6, ערכה אחת לגרפי הדפים (‏ADR 0193)

1420. ‏[UT6] ‏**Download PNG** בראש הגרף מוריד קובץ `<title>-<date>.png`: הגרף עם הכותרת והמקרא, בצבעי ה-theme הנוכחי (בדוק פעם ב-dark ופעם ב-light ב-Settings › Appearance). הסמן של העכבר לא נכנס לתמונה.
   **נסגר (בדיקה):** frontend/e2e/page-charts.spec.ts::Download PNG saves the chart with its title and legend, dark / light (file title_date.png, chart width, height > chart + 40 for title and legend, background = the theme's --color-bg in both themes); frontend/src/components/pageChart/kit.test.tsx::builds the PNG's legend from the series, and its SVG without the pointer's marks. File name uses '_' not '-'.
1425. ‏[UT6] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd frontend; npx vitest run src/components/pageChart src/planner src/markets src/research src/agents src/portfolio; npm run e2e -- --trace off e2e/page-charts.spec.ts e2e/markets.spec.ts e2e/planner.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏UT7, תוצאות ה-Planner כסיפור (‏ADR 0195)

1442. ‏[UT7] ‏Planner › **Market** › Run: התוצאה נפתחת במשפט אחד, למשל "Sold on …, the deposits leave ₪X real (₪Y) after fees and tax, from ₪Z put in: N% a year, net." מתחת לו מופיעות אזהרות הריצה הזאת בצבע ענבר (שער ה-USD/ILS, ערך שהוחזק קבוע), ואחריהן ה-lead chart, ורק אז הכרטיסים.
   **נסגר (כפול):** dup of 1482 [UT9], which names the sentence, the warnings and the chart before the cards; plannerSentence.test asserts the Market sentence, the order and amber colour are not asserted.
1450. ‏[UT7] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api -k "planner or withdraw or equity or scenario or simulat or settings"; uv run python -m pytest tests/unit/planner; cd ..
   cd frontend; npx vitest run src/planner src/store src/api; npm run e2e -- --trace off e2e/planner.spec.ts e2e/equity-settings.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏UT8, הנווט מתחת לגרף (‏ADR 0196)

1452. ‏[UT8] מתחת לגרף הראשי, מעל הסרגל התחתון, יש רצועה בגובה 40px עם קו הסגירות של כל הברים שנטענו. המלבן הכחול מסמן את מה שרואים עכשיו. גלגלת או גרירה בגרף: המלבן זז ומשנה רוחב יחד איתם.
   **נסגר (כפול):** dup of 1479 [UT9], which names the navigator under the chart; ChartNavigator.test and navigator.spec assert the box following the chart's zoom and scroll, not the 40 px height.
1453. ‏[UT8] גרירת המלבן מזיזה את הגרף. גרירת הקצה השמאלי או הימני שלו עושה zoom, והקצה השני נשאר במקום (לפחות 10 ברים). לחיצה ליד המלבן מקפיצה את החלון לשם, באותו רוחב.
   **נסגר (בדיקה):** frontend/e2e/navigator.spec.ts::the box is the chart's window: a drag moves the chart, the chart's scroll moves the box; navigator.spec.ts::a click beside the box jumps there, and an edge drag zooms; frontend/src/components/ChartNavigator.test.tsx::moves the chart by a drag of the box, zooms by an edge, jumps by a click beside it (other edge kept, width kept); navigatorMath.test.ts::moves, centres and resizes a window (MIN_BARS = 10).
1456. ‏[UT8] ‏Tab עד המלבן: ‏← ו-→ מזיזים רבע חלון, ‏Home קופץ לבר הראשון ו-End לבר האחרון.
   **נסגר (בדיקה):** frontend/src/components/ChartNavigator.test.tsx::moves by the keys, Home to the first bar and End to the latest (→ a quarter window, Home first bar, End latest); navigator.spec.ts::the box is the chart's window ... (focused box, ← moves back, End to the latest).
1457. ‏[UT8] ‏Replay מתאריך כלשהו: הרצועה נגמרת בסמן ולא מראה מה שבא אחריו, וסרגל ה-Replay מופיע מעל הרצועה. ‏Shift+→ מאריך את הקו בבר אחד.
   **נסגר (בדיקה):** frontend/e2e/navigator.spec.ts::a replay's strip ends at its cursor: no bar after it (box ends at the cursor date, the replay bar above the strip, Shift+→ extends to the next day); ChartNavigator.test.tsx::ends with the bars it is given: a replay's stop at its cursor.
1459. ‏[UT8] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api -k "settings or indicator_defaults or appdb or openapi"; cd ..
   cd frontend; npx vitest run src/components/ChartNavigator.test.tsx src/components/navigatorMath.test.ts src/components/ChartArea.test.tsx src/store; npm run e2e -- --trace off e2e/navigator.spec.ts e2e/replay.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI

## ‏Phase UT כולו, דמו אחד לפי סדר המסכים (‏UT9)

1486. ‏[UT9] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_today.py tests/api/test_inbox.py; cd ..
   cd frontend; npx vitest run src/today src/components; npm run e2e -- --trace off e2e/navigator.spec.ts e2e/inbox.spec.ts e2e/today.spec.ts e2e/rail.spec.ts e2e/page-charts.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
   **נסגר (CI):** CI
1487. ‏[UT9] ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY0, מה נחשב טוב יותר (‏ADR 0199)

1569. ‏[TY0] ‏**Growth over the last years**, ובשדה **Last years** להקליד 2.5: "Enter a whole number." והערך לא נשלח.
   **נסגר (בדיקה):** frontend/src/planner/objective.test.tsx::takes the slope’s years as a whole number only (types 2.5 in Last years: 'Enter a whole number.' visible, the store keeps 5, so nothing is sent)
1572. ‏[TY0] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/golden/test_golden_objective.py tests/property/test_objective_properties.py tests/api/test_planner_objective.py tests/api/test_planner_scenario.py tests/unit/test_learn_pages.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store src/components; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY5, עותק שנדגם מחדש ו-twin (‏ADR 0200)

1584. ‏[TY5] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_synthetic_resample.py tests/unit/data/test_synthetic_fit.py tests/unit/data/test_synthetic_shuffle.py tests/api/test_synthetic.py tests/unit/test_learn_pages.py -q; cd ..
   cd frontend; npx vitest run src/components; npm run e2e -- --trace off e2e/synthetic.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY1, יתרת יעד והזרמות (‏ADR 0201)

1591. ‏[TY1] ‏Least גדול מ-Most (למשל Least ‏5,000, ‏Most ‏1,000) ו-Run: הודעה "A target rule's least a month cannot be above its most".
   **נסגר (בדיקה):** backend/tests/api/test_planner_withdraw_target.py::test_a_target_rule_that_cannot_run (422 with 'least a month cannot be above its most'); frontend/src/planner/PlannerWithdraw.test.tsx::shows why a plan cannot run and drops the earlier results (the backend's detail shown in the alert)
1594. ‏[TY1] שתי אופציות זו לצד זו, אחת Fixed ואחת target: התווית של ה-target היא "Above a target of ₪X" או "Above the first day’s value".
   **נסגר (בדיקה):** frontend/src/planner/withdraw.test.ts::sends a target rule, the first day’s value and no most as nothing (ruleLabel 'Above the first day’s value' / 'Above a target of ₪900,000.00'); frontend/src/planner/PlannerWithdraw.test.tsx::runs the two options side by side when each has settings of its own (the side-by-side rows use ruleLabel)
1596. ‏[TY1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_withdraw_target.py tests/api/test_planner_defaults.py tests/unit/test_learn_pages.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY2 ו-TY3, כללים שזזים עם השוק, צרכים לפי גיל והפותרים (‏ADR 0203)

1611. ‏[TY2+TY3] הבדיקות של הסבבים על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_withdraw_dynamic.py tests/api/test_planner_defaults.py tests/unit/test_learn_pages.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY6, עוד דרכים לצייר את העולמות ומשבר בהתחלה (‏ADR 0204)

1620. ‏[TY6] דירה עם Value path ‏assumed ומשבר: בקיפול Assumptions, בהנחה שמתחילה ב-"Every world starts with history's", כתוב "The apartment's value is assumed: it grows at its median through the crisis". עם Value path ‏historical המשפט לא מופיע.
   **נסגר (בדיקה):** backend/tests/api/test_planner_worlds.py::test_a_crisis_first_lowers_the_worlds_and_says_so (assumptions say 'Every world starts with history's ...' and 'The apartment's value is assumed: it grows at its median through the crisis'; absent with a historical value path)
1625. ‏[TY6] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_worlds.py tests/api/test_ty6_unchanged.py tests/unit/test_learn_pages.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY4, הפקדות שעוקבות אחרי המסלול (‏ADR 0205)

1628. ‏[TY4] ‏Tax timing **Every year, as the law does** ו-Sell above the path מסומן, ‏Run: בטבלה נוספת השורה **Sold above the path**, ומתחתיה טבלה באותו שם עם התאריכים והסכומים. ה-Net gain בסיכום כולל את מה שנמכר.
   **נסגר (בדיקה):** frontend/src/planner/PlannerMarket.test.tsx::buys the deposits by a rule on request and sets it beside plain deposits (TY4) (row and table 'Sold above the path' with date and amount); backend/tests/api/test_planner_deposit_rules.py::test_selling_above_the_path_needs_the_tax_by_year (the sales; the net gain includes what was sold)
1634. ‏[TY4] ‏Compare לא מושפע: גם כשמוגדר כלל ב-Market, האפשרויות של Compare קונות כמו שהוקלד.
   **נסגר (בדיקה):** frontend/src/store/plannerStore.test.ts::sends none as typed, and Compare’s request never has one (Compare's toRequest of a form with a dip rule has no deposit_rule, while the Market request has it)
1636. ‏[TY4] תוכנית או טופס שנשמרו לפני הסבב נטענים עם As typed ובלי glide.
   **נסגר (בדיקה):** frontend/src/store/plannerStore.test.ts::loads a form saved before the deposit rules buying as typed, and mends a bad kind (a form without rule loads with DEFAULT_RULE: as_typed, glide false); a saved scenario's market forms go through the same readForm (frontend/src/planner/scenarioState.ts parseScenarioState)
1638. ‏[TY4] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_deposit_rules.py tests/api/test_planner.py tests/unit/test_learn_pages.py tests/unit/test_guide.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏TY7, עד ארבע אפשרויות על תקציב אחד (‏ADR 0206)

1642. ‏[TY7] ‏Compare עם שלוש אפשרויות (‏C בברירת המחדל: דירה וחשבון): ‏**Compare**. מתחת לכרטיסים יש טבלה **Every option** עם שורה לכל אפשרות (למשל "C: Apartment and account"): ערך בסוף, ערך ריאלי, הציון לפי ה-objective והמקום. מתחתיה כתוב שעל אותו כסף, A ו-B בין יותר אפשרויות הם לא A ו-B לבד. הכרטיסים והכותרת הם של הזוג A ו-B ("Apartment against market: …").
   **נסגר (בדיקה):** frontend/e2e/planner.spec.ts::planner: three options on one budget, every one ranked and a pair to study (TY7) (Every option with a row per option, 'C: Apartment and account', heading 'Apartment against market'); frontend/src/planner/PlannerRanking.test.tsx::ranks the plan as entered by the objective, a tie sharing its place (end value, real, objective, place; the note that A and B among more are not A and B alone)
1646. ‏[TY7] ‏Win map עם שלוש אפשרויות: בכל תא כתובה האות של האפשרות הטובה ביותר באותו תא (‏= כשיש תיקו בראש).
   **נסגר (בדיקה):** frontend/src/planner/PlannerWinMap.test.tsx::names the best option of each cell among three or more, = for a tie at the top (TY7); backend/tests/api/test_planner_scenario_options.py::test_a_study_ranks_every_option (each cell's best option)
1648. ‏[TY7] ‏Saved scenarios: שמירה עם שלוש אפשרויות והזוג A ו-C, אחר כך Remove option C, וטעינה: חוזרות שלוש האפשרויות והזוג A ו-C. תרחיש שנשמר לפני הסבב נטען עם שתי אפשרויות בדיוק.
   **נסגר (בדיקה):** frontend/src/planner/scenarioState.test.ts::keeps a third and a fourth option, the pair and the count through JSON (TY7) (saved, reset, loaded: count and pair back); frontend/src/planner/scenarioState.test.ts::reads a scenario of version 2 as exactly its two options, C and D as option A (TY7)
1651. ‏[TY7] שתי אפשרויות בלבד: כל המספרים של Compare, ‏Run history ו-Simulate כמו לפני הסבב (נבדק מול הקלטה של שבע בקשות).
   **נסגר (בדיקה):** backend/tests/api/test_ty7_unchanged.py::test_two_options_are_unchanged (parametrized over seven recorded requests: runs, history and simulations, equal to before TY7)
1652. ‏[TY7] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_scenario.py tests/api/test_planner_scenario_options.py tests/api/test_ty7_unchanged.py tests/unit/test_learn_pages.py tests/unit/test_guide.py -q; cd ..
   cd frontend; npx vitest run src/planner src/store; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏OP1, תהליך אחד ו-bundle קטן יותר (‏ADR 0207)

1662. ‏[OP1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ui.py tests/unit/test_config.py tests/unit/test_local_only.py tests/unit/test_agent_settings.py -q; cd ..
   cd frontend; npx vitest run src/App.test.tsx src/components/RightSidebar.test.tsx; npm run e2e -- --trace off e2e/smoke.spec.ts e2e/shell.spec.ts e2e/desk.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, וגם השלב החדש "One process serves the page (Windows PowerShell)".
   **נסגר (CI):** CI

## ‏TY8+TY9, ה-fan, ה-scatter, ה-waterfall ומפת נקודות האיזון ב-Compare (‏ADR 0208)

1664. ‏[TY9] ה-readout מעל ה-waterfall מראה בהתחלה "End value: Apartment ₪… · Market ₪…", אותם מספרים כמו הערך הריאלי בסוף בכרטיסים. ריחוף על שורה (למשל **Interest**) מראה את הסכום של כל אפשרות עם סימן (‏−₪… לעלות).
   **נסגר (בדיקה):** frontend/e2e/planner.spec.ts::planner: the fan, the scatter and a clicked start, the waterfall and the breakeven map (readout 'End value: Apartment ₪… · Market ₪'); frontend/src/planner/PlannerWaterfall.test.tsx::ends every option at its end value, detailed and grouped, real and nominal (readout is the steps' sum); frontend/src/planner/PlannerWaterfall.test.tsx::reads a row under the pointer, each option’s amount signed ('Interest: Apartment −₪250,000.00 · Market ₪0.00'); backend/tests/api/test_planner_waterfall.py::test_the_steps_add_up_to_the_end_value (real steps sum to wealth_real, nominal to wealth)
1674. ‏[TY8] אותו עולם אחרי שינוי ב-Settings: מריצים Simulate, משנים את האינפלציה ב-Settings › Planner ולוחצים על World 3. המסלול הוא של העולם כפי שרץ (אותה אינפלציה, אותו seed ואותו מספר עולמות), לא של ההגדרה החדשה. גם המפה, אם מציירים אותה עכשיו, רצה על התוכנית שעל המסך.
   **נסגר (בדיקה):** frontend/src/planner/PlannerCompare.test.tsx::sends the inflation and the worlds the results ran with (World 3 and the map are asked with the run's inflation, seed and worlds, not the forms'); backend/tests/api/test_planner_fan.py::test_a_clicked_world_is_that_world_alone
1678. ‏[TY8, TY9] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/planner tests/api/test_planner_fan.py tests/api/test_planner_map.py tests/api/test_planner_waterfall.py tests/api/test_ty8_unchanged.py tests/property/test_fan_properties.py tests/unit/test_learn_pages.py tests/unit/test_guide.py -q; cd ..
   cd frontend; npx vitest run src/planner src/styles; npm run e2e -- --trace off e2e/planner.spec.ts e2e/planner-settings.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (CI):** CI

## ‏OP2, ‏CI שמדלג על push של מסמכים בלבד (‏ADR 0209)

1683. ‏[OP2] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_check_links.py -q; cd ..
   .\scripts\test.ps1 -Static
   cd frontend; npm run e2e -- --trace off e2e/digits.spec.ts; cd ..
   ```
   צפוי: הכול passed, ו-"All 8 gates passed.".
   **נסגר (CI):** CI

## ‏Phase ER, מראה ורקעים (‏ER0 עד ER7, ‏ADR 0220 עד 0239)

‏ER7 (2026-12-23) סגר את ה-phase. לפי החלטת המשתמש, שלושת צעדי ה-look matrix הישנים אוחדו לצעד אחד של היום (1906), וצעדים שבדיקה כבר מאמתת חצי מהם קוצרו ב-HANDOFF. הנוסח המלא שלהם נשמר כאן.
1761. **[ידני]** ‏[ER0] ה-look matrix על Windows, לפני ואחרי:
   ```powershell
   cd $HOME\chartlab
   .\scripts\look-matrix.ps1 er0
   ```
   בתיקייה `data\look-matrix\er0` צריכות להיות 48 תמונות ב-`chart` (שישה themes כפול שמונה רקעים) ו-20 ב-`views`. לשפוט אם הן נראות כמו מה שאתה רואה באפליקציה, בעיקר Image, ‏Ghost והרקעים המונפשים (תמונה סטטית).
   **נסגר (הוסר):** ‏ER7 איחד אותו עם 1780 ו-1797 לצעד 1906, ה-look matrix של היום: 104, ‏22 ו-28 תמונות במקום 48 ו-20 (החלטת המשתמש, 2026-12-23).
1780. **[ידני]** ‏[ER1] ה-look matrix על Windows, אחרי:
   ```powershell
   cd $HOME\chartlab
   .\scripts\look-matrix.ps1 er1
   ```
   להשוות את `data\look-matrix\er1\chart` מול `er0`: ‏Gradient ו-Candles נראים עכשיו, אבל הנרות של הגרף עדיין נקראים קודם; ‏Ghost רך ולא נראה כמו סדרה שנייה. לשפוט ב-Dark, ב-Light וב-Paper.
   **נסגר (הוסר):** כמו 1761: הוחלף בצעד 1906.
1782. **[ידני]** ‏[ER1] ‏**Motion**: **Reduced**, ‏Ticker tape עדיין דולק: ה-tape עומד ולא זז. להוסיף RSI (‏`/`, ‏rsi, ‏Enter): ה-tape נשאר בתחתית של פאנל המחיר ולא עובר לפאנל של ה-RSI.
   **נסגר (בדיקה):** frontend/e2e/backdrops.spec.ts::a still tape (reduced motion) follows the price pane when an indicator pane opens (אותה תמונה של ה-tape אחרי שנייה וחצי, ואחרי שנפתח RSI ה-tape בתחתית פאנל המחיר); frontend/e2e/backdrops.spec.ts::at 1440 px › one chart: the tape runs in its band, and the band goes back with another background (ב-Full ה-tape זז)
1797. **[ידני]** ‏[ER2] ה-look matrix על Windows, אחרי:
   ```powershell
   cd $HOME\chartlab
   .\scripts\look-matrix.ps1 er2
   ```
   להסתכל על `data\look-matrix\er2\chart`, על **Dots**, ‏**Blueprint**, ‏**Grain** ו-**Hatch** בערכות שאתה עובד בהן. לשפוט אם הם עדינים מספיק כדי שהנרות יקראו קודם, ועדיין נראים על המסך שלך.
   **נסגר (הוסר):** כמו 1761: הוחלף בצעד 1906.
1821. **[ידני]** ‏[ER3] אם בחרת פעם accent כחול ביד: אחרי העדכון הוא **Theme's own** (כחול בכל הערכות חוץ מ-Amber terminal ו-Paper). אם אתה רוצה כחול גם שם, לבחור **Blue** שוב.
   **נסגר (בדיקה):** backend/tests/api/test_settings.py::test_a_saved_v3_blue_accent_becomes_the_themes_own

הצעדים שקוצרו ב-ER7, בנוסח שלהם לפני הקיצור (ב-HANDOFF נשאר רק מה שצריך עין):
1798. **[ידני]** ‏[ER2] באפליקציה, על סימול אמיתי (למשל SPY, ‏1D, ‏**5Y**): ‏Settings › Appearance › **Chart background** › **Regime**. רצועות כחולות (מגמה) וכתומות (חזרה לממוצע) מאחורי הנרות, ושום דבר ב-legend. אחר כך להוסיף את האינדיקטור (‏`/`, ‏regime, ‏Enter): אותן רצועות, באותה עוצמה ולא כפולה. להסתיר אותו בעין שב-legend: הרקע חוזר.
   **נסגר (בדיקה):** החלק שבדיקה מאמתת, ובצעד שב-HANDOFF נשאר רק מה שצריך עין: frontend/e2e/backdrop-gallery.spec.ts::Regime: the trend tinted, off the legend, one tint with the indicator on, back when hidden
1799. **[ידני]** ‏[ER2] הגלריה על Windows: לפתוח את Settings › Appearance, להגיע לאריחים ב-Tab ולעבור ביניהם בחצים. מסגרת הפוקוס נראית, והרקע של הגרף מאחורי הדיאלוג מתחלף עם כל חץ. לשפוט אם האריחים קריאים בגודל הטקסט שלך (‏**Text size**).
   **נסגר (בדיקה):** החלק שבדיקה מאמתת, ובצעד שב-HANDOFF נשאר רק מה שצריך עין: frontend/e2e/backdrop-gallery.spec.ts::the gallery: the arrows move through the tiles, each pattern drawn and kept
1832. **[ידני]** ‏[ER4] ה-chip על Windows: לפתוח כל אחד מחמשת העמודים מה-rail. אחרי Chart … Agents מופיע ה-chip עם השם של העמוד. ‏Tab עד ה-chip, ‏Enter, חצים ו-Enter עוברים לעמוד אחר; ‏Esc סוגר ומחזיר את הפוקוס ל-chip. אחר כך ‏Today אחרי יום של שימוש: לשפוט אם השורה "Nothing new in:" קריאה במקום הכרטיסים הריקים.
   **נסגר (בדיקה):** החלק שבדיקה מאמתת, ובצעד שב-HANDOFF נשאר רק מה שצריך עין: frontend/src/components/PageChip.test.tsx::works from the keyboard: Enter opens it on the open page, the arrows and Enter go, Esc gives the focus back (ER7) (נכשלה לפני התיקון של ER7: אחרי בחירה של עמוד הפוקוס הלך לאיבוד)
1895. **[ידני]** ‏[ER6] ‏**Follow Windows** עם **At night** = Amber terminal ו-**Terminal mode** מסומן: להעביר את Windows בין כהה לבהיר ולבדוק שהמצב נדלק ונכבה עם הערכה, ושצבעי הנרות שבחרת ב-Settings › Chart חוזרים ביום.
   **נסגר (בדיקה):** החלק שבדיקה מאמתת, ובצעד שב-HANDOFF נשאר רק מה שצריך עין: frontend/e2e/demo-er.spec.ts, צעד 1904 (‏Follow Windows עם Amber terminal בלילה ו-Terminal mode, ב-Windows מדומה)

## ‏Phase RM, כסף אמיתי (‏RM0 עד RM10, ‏ADR 0216 עד 0244)
ב-RM11 (2026-12-23) הצעדים האלה הוחלפו ברשימה אחת לפי דחיפות ב-`HANDOFF.md` (צעדים 1977 עד 1988), לפי תשובת המשתמש לפני RM11. ליד כל צעד כתוב הצעד שמחליף אותו.

### ‏RM0, בסיס המס של התיק האמיתי (‏ADR 0216)
צעדי הממשק 1731 ו-1732 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים. ב-1731 הטבלה **Securities and their issuers** ב-Income & tax: סוג ומדינת מנפיק לכל נייר, ‏**Not checked** עד ש-**Confirm all** מאשר, ושינוי המדינה מזיז את המס של השנה. ב-1732 ‏Settings › Tax: ‏**Lenient** נותן פחות מס מהחוק, ‏**Strict** בלי קיזוז בכלל נותן יותר, ו-**By the law** מחזיר את המספר.
1733. **[יום דמו]** ‏[RM0] שנות המס שלך: כל הפסד קוזז או הועבר פעם אחת בדיוק, והמס הוא השיעור מ-Settings › Tax כפול הסכום החייב. הדוח אומר גם אם נשארו ניירות שלא אישרת.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1734. **[ידני]** ‏[RM0] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 RM
   ```
   בדף יש סרטון אחד של RM, עם הצעדים 1731 ו-1732 בתחתית המסך.
   **נסגר (כפול):** צעד 1977 ברשימה הקצרה של Phase RM.
1735. **[ידני]** ‏[RM0] הסיווג שלך: ‏Portfolio › Income & tax, בטבלה **Securities and their issuers**. לחברה הישראלית שנסחרת בארה"ב צריך להיות **Israel**. אם כתוב United States, לשנות. אחר כך **Confirm all**.
   **נסגר (כפול):** צעד 1978 ברשימה הקצרה של Phase RM.
1736. **[ידני]** ‏[RM0] ‏Settings › Tax: לעבור בין **Strict**, ‏**By the law** ו-**Lenient**, ולשפוט אם ההסבר מתחת לכל מצב ברור. ב-**Strict** לכבות את **Set losses against gains**: זו המשמעות השנייה, בלי קיזוז בכלל. בסוף לחזור למצב שאתה רוצה.
   **נסגר (כפול):** צעד 1981 ברשימה הקצרה של Phase RM.

### ‏RM1, סימולטור מכירה והתיק אם יימכר היום (‏ADR 0218)
צעדי הממשק 1745 עד 1749 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: העמודות וה-**Simulate sale** ב-Holdings, ‏**Money I need**, ‏**If all were sold today** ב-Net worth, מס היסף ב-Settings › Tax, והקליק הימני על הגרף.
1750. **[יום דמו]** ‏[RM1] התיק שלך אם יימכר היום: השווי הוא הסכום של Allocation פחות העמלות והמס, והמס של החזקה אחת ב-Holdings הוא בדיוק המס שהסימולטור מראה למכירה של כולה.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1751. **[ידני]** ‏[RM1] ‏Portfolio, ‏**Fees & tax** של כל חשבון: לוודא שהעמלה היא זו שאתה באמת משלם. אחר כך **Simulate sale** על החזקה אחת, ולהשוות את העמלה ואת המס למה שהבנק או הברוקר מראה לפני מכירה (בלי לשלוח פקודה). הבדל במס צפוי כשיש השנה מכירות או הפסד בחשבון אחר, כי הבנק רואה רק את עצמו.
   **נסגר (כפול):** צעד 1978 ברשימה הקצרה של Phase RM.
1752. **[ידני]** ‏[RM1] ‏Settings › Tax, ‏**Yearly income besides the portfolio**: אם ההכנסה השנתית שלך קרובה ל-₪721,560 או מעליה, לרשום אותה ולראות ש-Surtax מופיע ב-Income & tax. אם לא, להשאיר 0.
   **נסגר (כפול):** צעד 1981 ברשימה הקצרה של Phase RM.
1753. **[ידני]** ‏[RM1] ‏Planner, תוכנית Market שממוסה כל שנה עם החברה הישראלית שנסחרת בארה"ב: בהנחות של התוצאה צריך להופיע ‏"By your table in Income & tax" עם הסיווג שאישרת.
   **נסגר (כפול):** צעד 1978 ברשימה הקצרה של Phase RM.

### ‏RM2, רשימת סוף השנה והפסד שנקנה חזרה (‏ADR 0222)
צעדי הממשק 1769 עד 1772 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: הרשימה ב-Income & tax והחיסכון ביחד, ‏**Loss at risk** אחרי קנייה חוזרת בחשבון אחר, שלושת המצבים ב-Settings › Tax, והשורה ב-Today בדצמבר.
1773. **[יום דמו]** ‏[RM2] רשימת סוף השנה שלך: השורה הראשונה חוסכת בדיוק את מה שהסימולטור אומר על מכירה של כל ההחזקה, וההפסד של כולן ביחד מתחלק בדיוק למה שנוצל השנה ולמה שנשאר.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1774. **[ידני]** ‏[RM2] ‏Portfolio, ‏**Income & tax**, הרשימה **Losses that would lower this year's tax**: לוודא שכל החזקה שאתה יודע שהיא בהפסד מופיעה ברשימה או מתחתיה עם סיבה, ושהסיבה ברורה בלי המדריך.
   **נסגר (כפול):** צעד 1979 ברשימה הקצרה של Phase RM.
1775. **[ידני]** ‏[RM2] ‏Settings › Tax, ‏**A loss bought back** ו-**Year-end list**: לשפוט אם 7 ימים וחיסכון של לפחות ₪100 מתאימים לך. לבחור **Not counted** ולראות ב-Income & tax אם המס של שנה קודמת עלה (זה צפוי רק אם קנית חזרה אחרי הפסד), ואז להחזיר.
   **נסגר (כפול):** צעד 1979 ברשימה הקצרה של Phase RM.
1776. **[ידני]** ‏[RM2] לשאול את הבנק או הברוקר: מכירה ב-31 בדצמבר, באיזו שנה היא מדווחת אצלם, לפי יום העסקה או לפי יום הסליקה? האפליקציה סופרת לפי יום העסקה ומסמנת כל מכירה אחרי 30 בדצמבר 2026.
   **נסגר (כפול):** צעד 1979 ברשימה הקצרה של Phase RM.

### ‏RM3, הניירות לדוח: טופס 1325, המקדמה והתאריכים (‏ADR 0225)
צעדים 1785 עד 1788 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: שני הדוחות החצי-שנתיים והשורות לפי העמודות של טופס 1325; ‏**Lenient** ב-Settings › Tax שסופר גם את ההפסד בבנק הישראלי; ‏**Mark as reported** עם הסכום ששולם ומה שנשאר מהמס של השנה; וה-CSV, ההדפסה והתאריך ב-Calendar.
1789. **[יום דמו]** ‏[RM3] הניירות שלך: בכל שורה C הוא A כפול B, הרווח הוא D פחות C, וכל חצי שנה מסתכמת לשורות שלה.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1790. **[ידני]** ‏[RM3] הרווח החייב של כל שנה קודמת לפני ואחרי הכלל החדש של המדד, ובכמה המס יכול לזוז לכל היותר. רק ניירות בשקלים זזים:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python ..\scripts\cpi_rule.py
   ```
   הפלט נשמר ב-`data\cpi-rule.txt`, ולא נכנס ל-git. הוא כולל סכומים, אז לא להדביק אותו לצ'אט בלי לשים לב.
   **נסגר (כפול):** צעד 1981 ברשימה הקצרה של Phase RM.
1791. **[ידני]** ‏[RM3] ‏Portfolio, לבחור כל חשבון ב-**Account** ואז **Fees & tax**: לקבוע ב-**Israel's tax at a sale** אם הברוקר מנכה מס ישראלי. עד שקובעים, האפליקציה מנחשת לפי המטבע, והמסך אומר את זה.
   **נסגר (כפול):** צעד 1978 ברשימה הקצרה של Phase RM.
1792. **[ידני]** ‏[RM3] ‏**Income & tax**, החלק **Papers for sales with no Israeli tax withheld**: להשוות שתיים או שלוש שורות לאישור של הברוקר הזר (תאריכים, יחידות, עלות עם העמלה, תמורה אחרי העמלה), ולהדפיס פעם אחת ל-PDF. לשפוט אם העמוד קריא.
   **נסגר (כפול):** צעד 1980 ברשימה הקצרה של Phase RM.
1793. **[ידני]** ‏[RM3] ‏Settings › Tax, ‏**Remind in Today: days before the report**: לכתוב 45 ולפתוח את Today. אם מכרת בחשבון זר מאז יולי, מופיעה שורה עם 31/01/2027 ובלי סכום. אחר כך להחזיר ל-30.
   **נסגר (כפול):** צעד 1980 ברשימה הקצרה של Phase RM.
1794. **[ידני]** ‏[RM3] לפני הדיווח של ינואר, לשאול רואה חשבון או את פקיד השומה: אילו הפסדים מותר לקזז במקדמה, והאם ההפסד בבנק הישראלי נכלל. ברירת המחדל באפליקציה לא סופרת אותו, והמקור שלה הוא ציטוט של ההנחיה ולא ההנחיה עצמה.
   **נסגר (כפול):** צעד 1980 ברשימה הקצרה של Phase RM.

### ‏RM4, השומר של התיק (‏ADR 0228)
צעדים 1807 עד 1811 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: הכללים עם הסף והמצב של ההודעה, ו-**Check now** שכותב הודעה אחת ובפעם השנייה אף אחת; ההודעה בפעמון וב-Today; הנכסים האמריקאיים והמזומן שמחכה; ‏**Ledger health** והכפתור שמתקן כל שורה; והמתג לכל כלל ב-Settings › Portfolio.
1812. **[יום דמו]** ‏[RM4] הכללים על הפנקס שלך: כל כלל מסומן **Above** בדיוק כשהמספר שלו מעל הסף, והסכום של הנכסים האמריקאיים שווה לסכום השורות שלו.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1813. **[ידני]** ‏[RM4] ‏Portfolio › **Income & tax**: לאשר את המדינה של כל נייר, ובחשבון של ברוקר אמריקאי לסמן **A US broker holds it** ב-**Fees & tax**. אחר כך להשוות את **US assets** בלשונית **Risk** לסכום אצל הברוקר. קרן סל אירית לא אמורה להופיע.
   **נסגר (כפול):** צעד 1978 ברשימה הקצרה של Phase RM.
1814. **[ידני]** ‏[RM4] ‏Portfolio › **Holdings**, ‏**Ledger health**: לעבור על השורות ולתקן דרך הכפתור. לשפוט אם מופיעה שורה שהיא בעצם תקינה.
   **נסגר (כפול):** צעד 1982 ברשימה הקצרה של Phase RM.
1815. **[ידני]** ‏[RM4] לילה אחד אחרי סגירת המסחר בניו יורק (בערך ב-23:30), עם מחשב דלוק וחלון סגור, כשהמשימה של `install-agents.ps1` רצה: בבוקר, אם כלל נחצה, יש הודעה אחת בפעמון וב-Today. למחרת אין הודעה שנייה על אותה חצייה. אם המחשב היה כבוי, ההודעה מגיעה בפתיחה הבאה.
   **נסגר (כפול):** צעד 1984 ברשימה הקצרה של Phase RM.
1816. **[ידני]** ‏[RM4] ‏Settings › Portfolio, ‏**Messages**: להדליק **Telegram too**, להעלות את **One holding above** ל-90 וללחוץ **Check now** בלשונית Risk (הכלל נדרך), ואז להוריד אותו מתחת להחזקה הגדולה שלך ושוב **Check now**. ההודעה בטלגרם אומרת רק שכלל נחצה, בלי סכום, נייר או חשבון. אחר כך להחזיר את הסף.
   **נסגר (כפול):** צעד 1984 ברשימה הקצרה של Phase RM.

### ‏RM5, התיק תחת לחץ (‏ADR 0232)
צעדים 1833 עד 1838 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: מה 2022 היה עושה להחזקות של היום, ומי מהן נשענת על תחליף; תקופה משלך; ירידה של 20% ב-SPY, כשהדולר הולך איתה או עומד; השווי הנקי עם דירה; גידור הדולר; והחלפה של התחליף וחזרה להצעה.
1839. **[יום דמו]** ‏[RM5] הלשונית Stress על הפנקס שלך: כל אירוע וכל זעזוע שווים לסכום של ההחזקות, והגידור הטוב ביותר לא תנודתי יותר מבלי גידור או מגידור מלא. בדוח רק ספירות.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1840. **[ידני]** ‏[RM5] ‏Portfolio › **Stress**, הטבלה **What stands for a young holding**: לעבור על כל קרן ולוודא שהמדד שהיא עוקבת אחריו נכון. קרן סל ישראלית שהוספת בעצמך מקבלת בהתחלה את ת"א 125 לפי הביתא שלה; אם היא עוקבת אחרי מדד בדולרים, לבחור אותו ב-**Change** (‏**As it is, with its currency** כשהקרן לא מגודרת, ‏**With its currency hedged** כשהיא מגודרת).
   **נסגר (כפול):** צעד 1983 ברשימה הקצרה של Phase RM.
1841. **[ידני]** ‏[RM5] ‏**Past episodes** ו-**Each holding** ב-2007-09: לשפוט אם העמודות **Measured** ו-**On stand-ins** ברורות בלי המדריך, ואם ברור שזו לא תחזית.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.
1842. **[ידני]** ‏[RM5] ‏**Hedging the dollar**: אם אתה מתלבט בין קרן מגודרת ללא מגודרת, לשפוט אם הטבלה עונה על השאלה. עלות הגידור לא נספרת.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.

### ‏RM7, האם ההחלטות הוסיפו ערך (‏ADR 0234)
צעדים 1849 עד 1853 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: כל הפקדה שלך ב-SPY במקום, לפני ואחרי מס; מדד אחר ובלי מס על הדיבידנדים; הפער לשנה, הטווח שלו וכמה שנים צריך; מה עשה את הרווח; והתיק שלא נגעו בו, לפי שנים.
1854. **[יום דמו]** ‏[RM7] הלשונית Decisions על הפנקס שלך: השורות של **What made the profit** מסתכמות לרווח של Performance, והגרף מסתיים בפער שבטבלה. בדוח רק ספירות.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1855. **[ידני]** ‏[RM7] ‏Portfolio › **Decisions**, הטבלה **The same money elsewhere**: לשפוט אם ברור מה כל שורה אומרת בלי המדריך, ואם SPY הוא המדד הנכון בשבילך. אפשר להקליד אחר ב-**Compare with**, למשל `VT` או `EIS`.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.
1856. **[ידני]** ‏[RM7] ‏**Skill or luck**: לשפוט אם ברור ש-**Cannot be told from luck** אומר "אי אפשר לדעת", ולא "היית גרוע".
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.
1857. **[ידני]** ‏[RM7] ‏Portfolio › **Check splits** ו-**Ledger health**: אם מופיע פיצול של נייר שכבר מכרת את כולו, לאשר אותו. עד אז הימים שהחזקת בו נספרים ב-Performance בשבריר מהשווי שלהם.
   **נסגר (כפול):** צעד 1982 ברשימה הקצרה של Phase RM.

### ‏RM6, ‏VaR בדוק ולחץ הפוך (‏ADR 0236)
צעדים 1864 עד 1867 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: ‏VaR ליום, לשבוע ולחודש עם מה שקרה בעבר לידו; המבחן מ-2000 וב-1,000 הימים האחרונים; הדרך הסבירה ביותר להפסיד 20% בשנה; ואותו הפסד בשקלים ובחודש.
1868. **[יום דמו]** ‏[RM6] המבחנים של ה-VaR והתרחיש ההפוך על הפנקס שלך: מספר השבירות הצפוי נכון בכל אורך, והתרחיש מפסיד בדיוק את מה שהוקלד. בדוח רק ספירות.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1869. **[ידני]** ‏[RM6] ‏Portfolio › **Risk**, הטבלאות **VaR and ES** ו-**Does the VaR hold?**: לשפוט אם ברור בלי המדריך למה שווה להאמין, ומה פירוש **Too low**, **Holds; ES too low** ו-**Too few to tell**.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.
1870. **[ידני]** ‏[RM6] ‏Portfolio › **Stress**, הסעיף **What would lose this much?**: להקליד את ההפסד שבאמת יכאב לך, ולשפוט אם ברור מה ההבדל בין **The likeliest** לבין **SPY alone** ו-**The dollar alone**.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.

### ‏RM8, אחרי המכירה, והעלויות (‏ADR 0238)
צעדים 1878 עד 1882 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: כל מכירה מול מה שנקנה בכסף שלה ומול SPY; הממוצע והטווח שלו; האם רווחים נמכרים יותר מהפסדים; העלויות לפי שנה; ואישור דמי הניהול של הקרנות.
1883. **[יום דמו]** ‏[RM8] הממוצעים של After each sale שווים לממוצע של הרשימה שמתחתם. בדוח רק ספירות.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1884. **[יום דמו]** ‏[RM8] כל שנה ב-What it costs מסתכמת, והעמלות הן אלה ש-Decisions מוריד מהרווח.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1885. **[ידני]** ‏[RM8] ‏Portfolio › **Income & tax** › **Funds' yearly fees**: לפתוח את הקישור של כל קרן שלך, לתקן מה שצריך וללחוץ **Confirm all fees**. ההצעות נאספו מתקצירים של חיפוש ברשת, והדפים עצמם לא נפתחו.
   **נסגר (כפול):** צעד 1983 ברשימה הקצרה של Phase RM.
1886. **[ידני]** ‏[RM8] אם מופיע "their basket has no management fee": להקליד את דמי הניהול בסל של אותו חשבון, אחרת הם לא נספרים.
   **נסגר (כפול):** צעד 1983 ברשימה הקצרה של Phase RM.
1887. **[ידני]** ‏[RM8] ‏Portfolio › **Decisions** › **After each sale**: לשפוט אם ברור בלי המדריך מה פירוש פלוס, מה זה **apart**, ולמה **Cannot be told from luck** הוא לא "טעית".
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.
1888. **[ידני]** ‏[RM8] שם, **Are gains sold more readily than losses?**: לשפוט אם ברור מה ההשוואה לבחירה עיוורת.
   **נסגר (כפול):** צעד 1988 ברשימה הקצרה של Phase RM.

### ‏RM9, התזה והכללים שלך (‏ADR 0242)
צעדים 1908 עד 1912 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: קנייה של נייר חדש עם התזה שלו; כלל שנדלק והסימון שלו בטופס, עם הסיבה; עסקאות מלפני הכלל בנפרד, ומה עלה להפר אותו; מכירה שמראה את מה שנכתב ושואלת אם זו הסיבה; והתזה שהגיע זמנה ב-Today.
1913. **[יום דמו]** ‏[RM9] הספירות של כל כלל שלך מסתכמות לעסקאות, וכל עסקה שהפרה כלל נמצאת ברשימה. בדוח רק ספירות. בלי כלל דלוק: ‏SKIP.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1914. **[ידני]** ‏[RM9] ‏Portfolio › **Holdings** › **Theses**: לכתוב תזה לכל נייר שאתה מחזיק, ובעיקר **What would make me sell**. לשפוט אם השאלות עוזרות לכתוב משהו שאפשר לבדוק אחר כך.
   **נסגר (כפול):** צעד 1987 ברשימה הקצרה של Phase RM.
1915. **[ידני]** ‏[RM9] ‏Portfolio › **Decisions** › **My rules**: כל השמונה כבויים. לבחור את אלה שהם באמת שלך ולתקן את הגבולות.
   **נסגר (כפול):** צעד 1987 ברשימה הקצרה של Phase RM.
1916. **[ידני]** ‏[RM9] שם, **Before it**: לשפוט על העסקאות שלך אם הסימונים נכונים, ואם ברור למה זו חוכמה בדיעבד.
   **נסגר (כפול):** צעד 1987 ברשימה הקצרה של Phase RM.
1917. **[ידני]** ‏[RM9] העסקה הבאה שלך: להקליד אותה ב-**Add transaction**, ולשפוט אם הסימון והשאלה על הסיבה מועילים או מציקים.
   **נסגר (כפול):** צעד 1987 ברשימה הקצרה של Phase RM.

### ‏RM10, מניות המעסיק ויעדים (‏ADR 0244)
צעדים 1928 עד 1932 נמצאים בסרטון של RM (`frontend/e2e/demo-rm.spec.ts`), ושם הם גם נבדקים: מענק שמוקלד פעם אחת, עם מה שהבשיל, מה שעוד לא והמס אם מוכרים היום; מילוי מלשונית Equity כהצעה לבחירה; כמה מהכול תלוי במעסיק, והמניות שלו ב-Net worth וב-Stress; יעד עם שני סיכויים וההפקדה שנותנת 80%; ואותו יעד עם ההפקדה הזאת, והסיכוי הרצוי ב-Settings.
1933. **[יום דמו]** ‏[RM10] היחידות של כל מענק (נמכר, מוחזק, עוד לא הבשיל) מסתכמות, וגם הסכומים והמס. בדוח רק ספירות. בלי מענק: ‏SKIP.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1934. **[יום דמו]** ‏[RM10] בכל יעד הסיכוי הזהיר לא גבוה מהסיכוי לפי ההיסטוריה, וההפקדה שחסרה מתאימה לסיכוי. בלי יעד: ‏SKIP.
   **נסגר (כפול):** צעד 1977 מריץ את יום הדמו, והשורה הזאת מופיעה בדוח לפי אותו מספר.
1935. **[ידני]** ‏[RM10] ‏Portfolio › **Holdings** › **Employer's shares** › **Fill from the Equity tab**: להשוות כל שורה לדוח של הנאמן, ולתקן ב-**Edit** יחידות, מחיר ומה שכבר נמכר. לשפוט אם ההצעה חסכה הקלדה.
   **נסגר (כפול):** צעד 1985 ברשימה הקצרה של Phase RM.
1936. **[ידני]** ‏[RM10] ‏Portfolio › **Allocation**, הטבלה למטה: לשפוט אם שלוש העמודות (התיק, עם מה שהבשיל, עם הכול) אומרות לך משהו שלא ידעת על התלות במעסיק.
   **נסגר (כפול):** צעד 1985 ברשימה הקצרה של Phase RM.
1937. **[ידני]** ‏[RM10] ‏Portfolio › **Goals**: יעד אמיתי שלך. לשפוט אם ברור למה יש שני סיכויים, ואם 3% מעל המדד לשנה הוא זהיר מספיק בעיניך (‏**Change goal settings**).
   **נסגר (כפול):** צעד 1986 ברשימה הקצרה של Phase RM.

## ‏FL1, זרימה: שם אחד, תפריט אחד והמקלדת (‏ADR 0245)
צעדים 1938 עד 1951 נמצאים בסרטון של FL (`frontend/e2e/demo-fl.spec.ts`), ושם הם גם נבדקים: השם הקצר, שם החברה והקו הקטן ב-Movers; התפריט של סימול מכל רשימה, גרף ליד הגרף והתראה בלי לעזוב את העמוד; דפדוף ב-watchlist ברווח, וביטול אחד לכל הדפדוף; הכותרת של החלון, עמוד בחלון שני והפקודות האחרונות ב-Ctrl+K; שורת הכלל וכותרת ה-Screener; הסימון של מה ששינית ב-Settings ו-**Changed only**; הקבוצות ב-Sectors וההגדרה של מונח כשעוברים עליו.
1952. **[ידני]** ‏[FL1] הסמל בשולחן העבודה. לעדכן, ואז לפתוח בלחיצה כפולה:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-shortcut.ps1
   ```
   ‏ChartLab צריך להיפתח בחלון משלו, בלי לשוניות, בדפדפן שפותח אצלך קישורים, עם סמל משלו בשורת המשימות. אם נפתחה לשונית רגילה, לומר לי באיזה דפדפן. אחרי זה לחזור על צעד 594 כשהחלון ממוזער.
   **נסגר (משתמש):** המשתמש אישר את הסבב אחרי הודעת הדמו (2026-12-24)
1953. **[ידני]** ‏[FL1] מסך שני: Ctrl+K, להקליד `new window`, לבחור עמוד ולגרור את החלון למסך השני. לשנות משהו בגרף בחלון הראשון, לסגור את שניהם ולפתוח שוב: ה-layout צריך להיות כמו שהשארת בחלון של הגרף.
   **נסגר (משתמש):** המשתמש אישר את הסבב אחרי הודעת הדמו (2026-12-24)
1954. **[ידני]** ‏[FL1] לעבור על ה-watchlist האמיתי שלך ברווח וב-Alt+↓. לשפוט אם הקצב נוח (הגרף עובר כשהמקשים נחים), ואם במקום כלשהו הרווח עשה משהו שלא ציפית לו.
   **נסגר (משתמש):** המשתמש אישר את הסבב אחרי הודעת הדמו (2026-12-24)

## ‏Phase LK, להסתכל אחרת (‏LK1 עד LK16, ‏ADR 0213 עד 0246)

‏LK16 (2026-12-23) סגר את ה-phase. לפי החלטת המשתמש נשארו לעין שמונה צעדים, אחד למסך (1958 עד 1965), ו-41 הצעדים הידניים של הסבבים עברו לכאן כמו שהם, כל אחד עם מה שסגר אותו. המשתמש אישר את ה-phase ב-2026-12-24, ואיתו נסגרו שמונת הצעדים לעין ותשעת הצעדים של יום הדמו (בסוף הפרק, תחת LK16).

### ‏LK1, ‏Money flow: ‏A/D, ‏CMF, ‏Chaikin Oscillator, ‏Elder Force Index ו-Klinger
צעדי הממשק 1704 ו-1705 נמצאים בסרטון של LK (`frontend/e2e/demo-lk.spec.ts`, ‏"money flow: A/D, CMF, Chaikin Oscillator, Force Index and Klinger (LK1)"), ושם הם גם נבדקים: ‏CMF ‏20 בין −1 ל-+1 (1704), וארבעת האחרים, כל אחד ב-pane משלו וביחידות של נפח (1705).
1706. **[ידני]** ‏[LK1] הסרטון: `.\scripts\demo-videos.ps1 LK`. בדף יש סרטון אחד, "money flow: A/D, CMF, Chaikin Oscillator, Force Index and Klinger (LK1)", עם הצעדים 1704 ו-1705 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1707. **[ידני]** ‏[LK1] מול TradingView: ‏AAPL ב-1D, עם **Chaikin Money Flow** ‏(20), ‏**Chaikin Oscillator** ‏(3, 10), ‏**Elder Force Index** ‏(13) ו-**Klinger Oscillator**, ובאותו גרף ב-TradingView אותם ארבעה. בשלושה תאריכים מהשנה האחרונה הערכים צריכים להיות זהים עד הדיוק שמוצג (‏CMF בשתי ספרות, השאר עד K/M). ‏A/D לא משווים, כי הרמה שלו תלויה בנקודת ההתחלה של ההיסטוריה. בהתחלה של ההיסטוריה Klinger יכול להיות שונה, כי TradingView סופר את הנר הראשון כ-−V (‏Learn › Klinger › Limits).
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1959, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK2, ‏Squeeze ואיכות המגמה: ‏Squeeze Momentum, ‏Choppiness Index, ‏Vortex ו-Efficiency Ratio
צעדי הממשק 1708 ו-1709 נמצאים בסרטון השני של LK (‏"squeeze and trend quality: Squeeze, Choppiness, Vortex and Efficiency Ratio (LK2)"), ושם הם גם נבדקים. ב-1708 ה-Squeeze מציג היסטוגרמה ומצב שהוא 1, ‏0 או −1. ב-1709 ‏CHOP הוא לפחות 0, ‏VI+ ו-VI− הם לפחות 0, ו-ER בין 0 ל-1.
1710. **[ידני]** ‏[LK2] הסרטון: `.\scripts\demo-videos.ps1 LK`. בדף יש עכשיו שני סרטונים, והשני הוא של LK2, עם הצעדים 1708 ו-1709 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1711. **[ידני]** ‏[LK2] מול TradingView: ‏AAPL ב-1D. ב-ChartLab מוסיפים **Squeeze Momentum** ומשנים את ה-BB multiplier ל-**1.5**, ומוסיפים **Choppiness Index** ‏(14) ו-**Vortex Indicator** ‏(14). ב-TradingView מוסיפים את "Squeeze Momentum Indicator [LazyBear]" ואת שני המובנים. בשלושה תאריכים מהשנה האחרונה הערכים צריכים להיות זהים עד הדיוק שמוצג, וגם צבע הנקודה: אדום ב-ChartLab כשב-LazyBear הנקודה שחורה (on), כחול כשהיא כחולה (mixed), וירוק כשהיא אפורה (off). ‏ER אין ב-TradingView, ולכן לא משווים אותו.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1959, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK3, מומנטום קלאסי: ‏Stochastic RSI, ‏TRIX, ‏KST, ‏Coppock, ‏Chande MO, ‏Ultimate Oscillator ו-Chandelier Exit
צעדי הממשק 1712 ו-1713 נמצאים בסרטון השלישי של LK (‏"classic momentum: … (LK3)"), ושם הם גם נבדקים. ב-1712 שישה מתנדים, כל אחד ב-pane משלו: ‏Stoch RSI ו-UO בין 0 ל-100, ו-Chande MO בין −100 ל-100. ב-1713 ה-Chandelier Exit על המחיר, עם כיוון 1 או −1 והקו של הצד הזה.
1714. **[ידני]** ‏[LK3] הסרטון: `.\scripts\demo-videos.ps1 LK`. בדף יש עכשיו שלושה סרטונים, והשלישי הוא של LK3, עם הצעדים 1712 ו-1713 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1715. **[ידני]** ‏[LK3] מול TradingView: ‏AAPL ב-1D, עם ששת המובנים (‏Stochastic RSI, ‏TRIX, ‏Know Sure Thing, ‏Coppock Curve, ‏Chande Momentum Oscillator ו-Ultimate Oscillator) ועם "Chandelier Exit" של everget. בשלושה תאריכים מהשנה האחרונה הערכים צריכים להיות זהים עד הדיוק שמוצג, וגם הצד של ה-Chandelier ומקומות ה-Buy/Sell. בהתחלה של ההיסטוריה Chandelier יכול להיות שונה, כי הכיוון תלוי בנקודה שבה ההיסטוריה מתחילה (‏Learn › Chandelier Exit › Limits).
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1959, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK4, סטטיסטיקה מתגלגלת: ‏Skewness, ‏Kurtosis, ‏Autocorrelation, ‏Volatility of Volatility, ‏Rolling Sharpe ו-Drawdown (‏ADR 0213)
צעדי הממשק 1716 ו-1717 נמצאים בסרטון הרביעי של LK (‏"rolling statistics: … (LK4)"), ושם הם גם נבדקים. ב-1716: ‏Skew 63, ‏Kurt 63 (לכל היותר 63) ו-VoV 21 63 (מעל 0). ב-1717: ‏AC1 63 בין −1 ל-1 עם פס הרעש ±0.25, ‏Sharpe 63, ו-DD 252 בין −100 ל-0.
1718. **[ידני]** ‏[LK4] הסרטון: `.\scripts\demo-videos.ps1 LK`. בדף יש עכשיו ארבעה סרטונים, והרביעי הוא של LK4, עם הצעדים 1716 ו-1717 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1719. **[ידני]** ‏[LK4] על מניה שאתה מכיר, ב-1D: ‏**Drawdown from the Peak**, ‏**Rolling Kurtosis** ו-**Rolling Skewness**. ה-Drawdown של היום צריך להתאים למרחק מהסגירה הגבוהה של השנה. לשפוט אם ה-Kurtosis קופץ ביום של תנועה חריגה (דוחות) ויורד כש-63 נרות עברו, ואם ה-Skew זז לצד של התנועה. ב-TradingView אין אינדיקטורים מובנים כאלה, ולכן לא משווים.
   **נסגר (בדיקה):** backend/tests/golden/test_golden_lk4.py::test_drawdown_matches_golden_model; backend/tests/unit/indicators/test_lk4.py::test_drawdown_by_hand_and_as_the_nearness_to_the_high; backend/tests/unit/indicators/test_lk4.py::test_one_bar_that_moved_alone_reaches_the_window_bounds (יום חריג אחד מקפיץ את ה-Kurtosis וה-Skewness עד הגבול של החלון)

### ‏LK5, ‏Relative rotation: המפה של watchlist והאינדיקטור Rotation (‏ADR 0214)
צעדי הממשק 1720 ו-1721 נמצאים בסרטון החמישי של LK (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים. ב-1720 המפה ב-Sectors › Rotation מציגה watchlist, עם שובל לכל סימול ועם מרחקים בתנועות של הסימול עצמו. ב-1721 האינדיקטור Rotation על הגרף, עם שני קווים סביב 100 ומספר הרביע ב-legend.
1722. **[ידני]** ‏[LK5] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש עכשיו חמישה סרטונים, והחמישי הוא של LK5, עם הצעדים 1720 ו-1721 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1723. **[ידני]** ‏[LK5] ה-watchlist שלך על המפה: ‏Sectors › Rotation, ובשדה **Set** לבחור רשימה שיש בה גם מניה מתל אביב. כל הסימולים מופיעים, וההערה אומרת אילו הומרו לדולר. לשפוט אם המובילות (למעלה מימין) הן אלה שבאמת היו חזקות מ-SPY בחודשים האחרונים. אחר כך לסמן **In each symbol's own moves**: אף סימול לא מחליף רביע, אבל מניות תנודתיות מתקרבות למרכז.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1960, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1725. **[ידני]** ‏[LK5] התראה על כניסה לרביע המוביל: התראה על Rotation, ‏**Quadrant** crosses below **2** (‏1 הוא Leading). לשפוט אם מספר הרביע מספיק ברור, או שעדיף שם.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1960, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK6, זמן ורצף בשפת הביטויים: ‏then … within, ‏within, ‏count, ‏bars_since, ‏if, ‏percentile_rank, ‏sign ו-clip (‏ADR 0215)
צעדי הממשק 1726 ו-1727 נמצאים בסרטון השישי של LK (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים. ב-1726 האינדיקטור Expression מצייר רצף (‏RSI מתחת ל-45, ואחריו חציית SMA 20 תוך 10 נרות), והשגיאה כשחסר `within` מוצגת עם העמודה שלה. ב-1727 ה-Screener מריץ שורה עם `within` ו-`count`.
1728. **[ידני]** ‏[LK6] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש עכשיו שישה סרטונים, והשישי הוא של LK6, עם הצעדים 1726 ו-1727 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1729. **[ידני]** ‏[LK6] רצף על מניה שאתה מכיר, ב-1D: ‏**Expression** עם `rsi(14) < 30 then cross_above(close, sma(20)) within 10`, ולידו RSI 14 ו-SMA 20. הקו קופץ ל-1 בנר של החצייה, ולא בנר של ה-RSI. לשפוט אם הקפיצות נמצאות איפה שהיית רוצה התראה, ואם 10 נרות הוא מרחק הגיוני בין שני השלבים.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1961, צעד אחד למסך (החלטת המשתמש, 2026-12-23). המיקום של הקפיצה (בנר של החצייה) נבדק ב-frontend/e2e/demo-lk.spec.ts, הסרטון של LK6.
1730. **[ידני]** ‏[LK6] מול TradingView: ב-Pine, ‏`ta.percentrank(ta.atr(14), 100)` על AAPL ב-1D, ובגרף שלנו **Expression** עם `percentile_rank(atr(14), 100)`. בשלושה תאריכים מהשנה האחרונה הערכים צריכים להיות זהים עד הדיוק שמוצג.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1959, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK7, שערים וזיכרון: ‏at_least, ‏score, ‏schmitt, ‏held, ‏until ו-Held for (‏ADR 0217)
צעדי הממשק 1737 עד 1739 נמצאים בסרטון השביעי של LK (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים. ב-1737 ‏`score` עם משקלים 2, ‏1 ו-0.5 מצויר כמספר מתחת לגרף. ב-1738 ה-Screener מריץ "לפחות 2 מתוך 3", ואחת השורות היא RSI מתחת ל-60 ‏**until** 75. ב-1739 ‏watcher עם **Held for (bars)** ‏5, והלוח סופר כמה נרות עוד חסרים.
1741. **[ידני]** ‏[LK7] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש עכשיו שבעה סרטונים, והשביעי הוא של LK7, עם הצעדים 1737 עד 1739 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1742. **[ידני]** ‏[LK7] ה-watchers שכבר יש לך: ‏Alerts › Watchers. כולם צריכים להיות שם עם אותו כלל, אותו מצב (פעיל או Paused) ואותה היסטוריה כמו לפני העדכון. אם יש כלל שהשתנה, זה באג.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1962, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1743. **[ידני]** ‏[LK7] רצועה על מניה שאתה מכיר, ב-1D: שני אינדיקטורים **Expression**, אחד עם `rsi(14) < 30` ואחד עם `schmitt(rsi(14), 30, 35)`, ולידם RSI 14. הראשון מהבהב כש-RSI זז סביב 30, והשני נשאר 1 עד ש-RSI עובר את 35. לשפוט אם 35 הוא הקצה שהיית רוצה.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1961, צעד אחד למסך (החלטת המשתמש, 2026-12-23). הרצועה עצמה נבדקת ב-backend/tests/unit/test_expr_gates.py::test_a_schmitt_trigger_keeps_its_state_inside_the_band.
1744. **[ידני]** ‏[LK7] הטופס: ‏Create watcher, קבוצה של שלוש שורות, ובתפריט הקבוצה **a score of these reaches**. לשפוט אם ברור מה המשקל של כל שורה ומה הסכום הכי גבוה ("of ..."), ואם **Held for (bars)** ברור בלי המדריך.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK8, מה חסר כדי לירות: המרחק ב-σ, התנאי שחוסם והשערים פתוחים (‏ADR 0219)
צעדי הממשק 1754 ו-1755 נמצאים בסרטון השמיני של LK (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים. ב-1754 הלוח מציג לכל שורה את התנאי שחוסם ואת המרחק שלו ביחידות שלו, ב-σ וב-ATR. ב-1755 שורה עם שערים נפתחת, והתנאים שלה מופיעים מתחת לשער שלהם.
1757. **[ידני]** ‏[LK8] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש עכשיו שמונה סרטונים, והשמיני הוא של LK8, עם הצעדים 1754 ו-1755 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1758. **[ידני]** ‏[LK8] ה-watchers שלך על הלוח: ‏**Watch board** בפס הימני. לשפוט אם התנאי ב-**Blocking** הוא באמת זה שהיית אומר שחסר, ואם הסדר (**Closest to firing**) הגיוני: קודם כמה תנאים עוד חסרים, ואז כמה σ.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1962, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1759. **[ידני]** ‏[LK8] לפתוח שורה של watcher עם כמה תנאים או עם ביטוי (לחיצה על **Not met**). לשפוט אם ברור בלי המדריך איזה תנאי שייך לאיזה שער, ומה אומר מספר כמו `6.00 · 1.50σ`.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1962, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK9, ה-Logic analyzer: הכלל כנתיבים של 0 ו-1 מתחת לגרף (‏ADR 0221)
צעדי הממשק 1763 ו-1764 נמצאים בסרטון התשיעי של LK (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים. ב-1763 ה-watcher נפתח מהלוח, הביטוי נפתח לחלקים שלו, והעכבר מגיע לנר שבו הכלל נהיה נכון ולא ירה, עם הסיבה. ב-1764 אותו כלל מחושב על MSFT, ובנרות שבועיים מופיעה הודעה עם כפתור חזרה.
1766. **[ידני]** ‏[LK9] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש עכשיו שישה-עשר סרטונים (האחרונים הם של LK10, צעד 1804, של LK11, צעד 1826, של LK12, צעד 1847, של LK13, צעד 1875, של LK14, צעד 1900, ושל LK15, צעד 1924). התשיעי הוא של LK9, עם הצעדים 1763 ו-1764 בתחתית המסך, והעשירי של LK9b, עם הצעדים 1783 ו-1784: נתיב מקבל שם וצבע, ושני תנאים נקראים כ-bus אחד.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1767. **[ידני]** ‏[LK9] ‏watcher שלך שכבר ירה: ‏Alerts › **Watchers**, כפתור הנתיבים ליד השם. לעבור עם העכבר על הנרות ולשפוט אם ברור בלי המדריך למה הוא ירה בכל ▲, ולמה לא ירה בכל ×. כדאי לבדוק גם watcher בנרות תוך-יומיים.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1963, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1768. **[ידני]** ‏[LK9] ‏**Expression** על גרף שלך, למשל `rsi(14) < 40 and close > sma(200)`, וכפתור הנתיבים בשורה שלו. לשפוט אם הגובה של החלונית וגודל האותיות נוחים, גם כשיש עוד אינדיקטורים מתחת לגרף, ואם הקו, הצבעים וה-bus נראים כמו ב-waveform viewer שאתה רגיל אליו.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1963, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK10, ה-Phase plane: שני מספרים של כלל זה מול זה (‏ADR 0227)
צעדי הממשק 1800 עד 1802 נמצאים בסרטון של LK10 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1800 ה-watcher נפתח מהלוח עם האזור הצבוע והשובל; ב-1801 תנאי שלא על הצירים מוחזק כמו בנר האחרון, וכשהוא עובר לציר הוא נהיה קו; ב-1802 ‏RSI מול ADX עם תנאי שמקלידים.
1804. **[ידני]** ‏[LK10] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון האחד-עשר, עם הצעדים 1800 עד 1802 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1805. **[ידני]** ‏[LK10] ‏watcher שלך: ‏Alerts › **Watchers**, כפתור הפיזור ליד השם. לשפוט אם ברור בלי המדריך מה צבוע, לאן השובל הולך, ומה התנאים שברשימה **Held as on the last bar** אומרים. להרחיב את הפאנל (‏**Widen**) ולבדוק אם הגודל הרגיל מספיק.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1963, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1806. **[ידני]** ‏[LK10] ‏**More tabs** › **Phase plane** על סימול אמיתי, ‏**Start from** עם כל אחד מארבעת הזוגות: לשפוט אם הזוגות והתנאים שלהם שימושיים לך, או שעדיף להתחיל מזוג אחר.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1963, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK11, זיכרון ואירועים בשפת הביטויים (‏ADR 0230)
צעדים 1822 עד 1824 נמצאים בסרטון של LK11 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1822 ‏`latch` עם הפעלה וכיבוי שונים, ומילה לא נכונה מקבלת הודעה; ב-1823 קו על המחיר, 5% מתחת לשיא מאז החצייה של SMA 50; ב-1824 צעד שמגיע 10 עד 20 נרות אחרי הראשון, וה-Watch board אומר בעוד כמה נרות הוא יכול לבוא.
1826. **[ידני]** ‏[LK11] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון השנים-עשר, עם הצעדים 1822 עד 1824 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1827. **[ידני]** ‏[LK11] כלל אחד שלך עם זיכרון, על סימול אמיתי: להוסיף **Expression (on price)** עם `0.95 * highest_since(rose(close > sma(50)), high)`, או ‏**Expression** עם `latch(...)` של ההפעלה והכיבוי שלך. לשפוט אם ברור איפה הקו מתחיל, ולמה אין קו כשהאירוע היה לפני יותר מ-100 נרות (אפשר עד 250, במספר השלישי).
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1961, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK12, הכלל כשרטוט של שערים (‏ADR 0233)
צעדים 1843 עד 1845 נמצאים בסרטון של LK12 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1843 ‏watcher מה-Watch board נפתח כשערים (‏OR, ‏at least 2 of 3 וה-AND של הכלל); ב-1844 הערכים הולכים אחרי הסמן, ולחיצה על בלוק מסמנת את החלק שלו בטקסט; ב-1845 העורך המלא מצייר `latch` עם S, ‏R ו-Q בזמן ההקלדה.
1847. **[ידני]** ‏[LK12] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון השלושה-עשר, עם הצעדים 1843 עד 1845 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1848. **[ידני]** ‏[LK12] כלל אחד שלך: ‏Alerts › **Watchers**, כפתור המעגל ליד השם. לשפוט אם השרטוט קריא בלי המדריך: אם הסדר משמאל לימין ברור, אם הטקסט בגודל נוח, ואם כשהסמן על נר שבו הכלל לא ירה רואים מיד איזה שער חסם. בכלל גדול: אם הקיפול ההתחלתי עוזר.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1964, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK13, הכלל משתנה כשרטוט (‏ADR 0237)
צעדים 1871 עד 1874 נמצאים בסרטון של LK13 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1871 כלל נבנה מאפס מתוך השרטוט, כשכל כניסה ריקה פותחת רשימה של מה שמתאים לה; ב-1872 בלוק שהוסר משאיר כניסה ריקה וחלק רופף, חוט נגרר בחזרה, ו-Ctrl+Z ו-Ctrl+Y עוברים על הכול; ב-1873 ‏**Edit rule** בלשונית Schematic מחליף `<` ב-`<=`, והגרף משתנה רק ב-**Use expression**; ב-1874 ‏**Edit a copy** שומר watcher חדש ומשהה את המקורי.
1875. **[ידני]** ‏[LK13] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון הארבעה-עשר, עם הצעדים 1871 עד 1874 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1876. **[ידני]** ‏[LK13] ביטוי שלך: להוסיף **Expression** לגרף, לפתוח את העורך המלא, למחוק את הטקסט ולבנות כלל רק מהשרטוט, בלי לקרוא במדריך. לשפוט אם ברור איפה לוחצים, אם הרשימה מוצאת את מה שחיפשת במילים שלך, ואם ברור למה הטקסט לא משתנה כל עוד יש כניסה ריקה.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1964, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1877. **[ידני]** ‏[LK13] ‏watcher אחד שלך: ‏Alerts › **Watchers**, הכפתור **Edit a copy** ליד השם. לבדוק שהטופס מגיע עם כל הכלל וההגדרות (גם הסימולים, האינטרוול ו-Telegram), לשנות דבר אחד ולשמור. לשפוט אם ברור שהמקורי מושהה ושהיומן שלו נשאר אצלו.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1964, צעד אחד למסך (החלטת המשתמש, 2026-12-23). שהטופס מגיע עם כל הכלל ושהמקורי מושהה נבדק ב-frontend/src/components/WatcherForm.test.tsx::edits a copy of a watcher: its whole rule, and the original paused (LK13).

### ‏LK14, ‏watcher שהוא מכונת מצבים (‏ADR 0240)
צעדים 1896 עד 1898 נמצאים בסרטון של LK14 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1896 הטופס של מכונה מתוך תבנית, עם Idle ושלושה מצבים; ב-1897 תנאי קורא מחיר שמצב זכר (`@top`), מתוך ההצעות של העורך; ב-1898 ה-Watch board מראה באיזה מצב הסימול, כמה נרות נשארו בו ומה הוא זוכר.
1900. **[ידני]** ‏[LK14] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון החמישה-עשר, עם הצעדים 1896 עד 1898 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1901. **[ידני]** ‏[LK14] מכונה שלך: ‏Alerts › **Watchers** › **Create watcher** › ‏Rule: **A state machine**. לכתוב סיפור שאתה באמת מחפש, בלי תבנית ובלי המדריך, על watchlist שלך. לשפוט אם ברור מה הסדר (ביטול, שורות, מגבלת זמן), ואם ההודעות על מה שחסר או שגוי מובילות למקום הנכון.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1902. **[ידני]** ‏[LK14] אחרי כמה ימי מסחר, ההודעה הראשונה שלה (ביומן או ב-Telegram): לשפוט אם המצב, הדרך אליו והמחירים הזכורים מספיקים כדי להבין מה קרה בלי לפתוח את הגרף.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK15, מכונות המצבים בתצוגה: הציור, הנתיב, הכיסוי והעריכה בציור (‏ADR 0243)
צעדים 1918 עד 1922 נמצאים בסרטון של LK15 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1918 לשונית Schematic מציירת את המכונה, וליד כל שורה כתוב כמה פעמים היא קרתה ב-25 שנה; ב-1919 המצב בנר שמתחת לסמן, והשורה שהעבירה אליו; ב-1920 מה קרה אחרי כל מצב, כמו ב-Event study; ב-1921 המצבים כנתיב מתחת לגרף; ב-1922 עותק שמשנים בציור: חץ נגרר למצב אחר, והספירות מתעדכנות.
1924. **[ידני]** ‏[LK15] הסרטון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   הסרטון השישה-עשר, עם הצעדים 1918 עד 1922 בתחתית המסך.
   **נסגר (כפול):** ‏LK16 איחד את חמישה-עשר צעדי הסרטון לצעד 1958 (החלטת המשתמש, 2026-12-23).
1925. **[ידני]** ‏[LK15] מכונה שלך (צעד 1901) בציור: ב-Watch board ללחוץ על **Schematic** ועל **Logic analyzer** שלה, ולהזיז את הסמן על הגרף. לשפוט אם ברור איפה היא עמדה בכל נר ומה העביר אותה, גם בפאנל הצר וגם ברחב, ואם הספירות מגלות מצב שכמעט אף פעם לא מגיעים אליו.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23).
1926. **[ידני]** ‏[LK15] לשנות אותה בציור: **Edit a copy**, לגרור חץ למצב אחר בעכבר או ב-touchpad, להוסיף מצב ושורה, ולבטל בלי לשמור. לשפוט אם ברור מה לוחצים ומה גוררים, ואם הספירות מגיעות מהר מספיק על סימול עם היסטוריה ארוכה.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23). חץ שנגרר למצב אחר נבדק ב-frontend/e2e/machine-diagram.spec.ts::LK15: a copy of it is edited in its drawing: an arrow pulled to another state.
1927. **[ידני]** ‏[LK15] **Measure what followed** על כל הסימולים של ה-watcher (‏**Symbols** › ‏**All of ...**): לשפוט אם זמן ההמתנה סביר במחשב שלך, ואם **Too few**, ‏q ומספר הניסיונות מספיקים כדי לא להאמין למספר מקרי. כל מדידה נרשמת כניסיון.
   **נסגר (כפול):** ‏LK16 איחד אותו לצעד 1965, צעד אחד למסך (החלטת המשתמש, 2026-12-23).

### ‏LK16, הסגירה: הדמו של כל ה-phase (‏ADR 0246)
צעדים 1955 עד 1957 נמצאים בסרטון של LK16 (`frontend/e2e/demo-lk.spec.ts`), ושם הם גם נבדקים: ב-1955 דף ה-Learn שמתחילים ממנו, **Rules and logic**; ב-1956 שדה אחרי שדה של בלוק בציור של ביטוי, בלי שהציור יסגור אותם באמצע; ב-1957 ‏watcher שנמחק וחוזר ב-**Undo** עם השמות של הנתיבים שלו. הצעדים של כל סבב, 1704 עד 1927, עברו ל-`docs/history/demo-archive.md`: מה שבסרטונים נבדק ב-CI, ומה שנשאר לעין אוחד כאן, צעד אחד למסך. מפה של "מה חדש ואיפה" יש במדריך, ‏Getting started › **Phase LK: what's new and where**.
1724. **[יום דמו]** ‏[LK5] האינדיקטור מול המפה: ‏Rotation על XLK מול SPY, עם ADJ, שווה לנקודה של XLK במפה (ב-Total return) ביום שהוא חמישה ימי מסחר אחורה. בכל ה-watchlists שלך **In each symbol's own moves** לא מחליף אף רביע. בדוח רק ספירות, בלי שמות של רשימות או סימולים שלך. בגרף ברירת המחדל של ה-benchmark היא Auto (ה-ETF של הסקטור), ולכן כדי להשוות בעין מניה למפה של רשימה צריך לבחור **SPY**.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1740. **[יום דמו]** ‏[LK7] ‏`schmitt(rsi(14), 45, 55)` על הנרות היומיים האמיתיים של AAPL, מול לולאה פשוטה על אותו RSI.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1756. **[יום דמו]** ‏[LK8] ה-Watch board שלך: לכל שורה שלא יורה יש תנאי שחוסם או סיבה שאין, וה-verdict של כל קבוצה מתאים לתנאים שמתחתיה. בדוח רק ספירות, בלי שמות של watchers או סימולים.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1765. **[יום דמו]** ‏[LK9] עד עשר שורות של ה-Watch board שלך: נתיב הכלל בנר הסגור האחרון הוא ה-verdict של הלוח, והמשולשים המלאים הם בדיוק היריות שביומן. בדוח רק ספירות, בלי שמות של watchers או סימולים.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1803. **[יום דמו]** ‏[LK10] עד עשר שורות של ה-Watch board שלך: הנקודה של הנר האחרון נמצאת באזור הצבוע בדיוק כשהלוח אומר שהכלל מתקיים. בדוח רק ספירות.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1825. **[יום דמו]** ‏[LK11] ‏`latch` ו-`highest_since` על AAPL האמיתי שלך זהים ללולאה פשוטה על כל הנרות היומיים.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1846. **[יום דמו]** ‏[LK12] עד עשר שורות של ה-Watch board שלך: הבלוק של הכלל כולו זהה לנתיב שלו ב-Logic analyzer בכל נר של השרטוט, ול-verdict של הלוח בנר האחרון. בדוח רק ספירות.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1899. **[יום דמו]** ‏[LK14] מכונות המצבים ב-Watch board שלך: המצב של כל סימול קיים ב-watcher שלו, והנרות במצב והנרות שנשארו מסתכמים למגבלת הזמן. בדוח רק ספירות. בלי watcher כזה: ‏SKIP.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1923. **[יום דמו]** ‏[LK15] מכונות המצבים שלך לאורך ההיסטוריה: המצב בנר האחרון זהה ל-Watch board, לכל כניסה למצב יש יציאה אחת (חוץ מהמצב הנוכחי), והנתיב מתחת לגרף זהה לציור. בדוח רק ספירות. בלי watcher כזה: ‏SKIP.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24). הבדיקה נשארת ב-`scripts/demo_day.py` ורצה בכל הרצה של יום הדמו.
1958. **[ידני]** ‏[LK16] הסרטונים של כל ה-phase:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 LK
   ```
   בדף יש שבעה-עשר סרטונים, ‏LK1 עד LK16 ו-LK9b, כל אחד עם הצעדים שלו בתחתית המסך.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1959. **[ידני]** ‏[LK16] מול TradingView, ‏AAPL ב-1D, בשלושה תאריכים מהשנה האחרונה. הערכים צריכים להיות זהים עד הדיוק שמוצג:
   - ‏**Chaikin Money Flow** ‏(20), ‏**Chaikin Oscillator** ‏(3, 10), ‏**Elder Force Index** ‏(13) ו-**Klinger Oscillator**.
   - ‏**Squeeze Momentum** עם BB multiplier ‏**1.5** מול "Squeeze Momentum Indicator [LazyBear]" (הנקודה: אדום אצלנו = שחור שם, כחול = כחול, ירוק = אפור), ‏**Choppiness Index** ‏(14) ו-**Vortex Indicator** ‏(14).
   - ‏**Stochastic RSI**, ‏**TRIX**, ‏**Know Sure Thing**, ‏**Coppock Curve**, ‏**Chande Momentum Oscillator**, ‏**Ultimate Oscillator**, ו-"Chandelier Exit" של everget (גם הצד ומקומות ה-Buy וה-Sell).
   - ‏**Expression** עם `percentile_rank(atr(14), 100)` מול `ta.percentrank(ta.atr(14), 100)` ב-Pine.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1960. **[ידני]** ‏[LK16] ‏Sectors › **Rotation**, ובשדה **Set** רשימה שלך שיש בה גם מניה מתל אביב: לשפוט אם המובילות (למעלה מימין) הן אלה שבאמת היו חזקות מ-SPY בחודשים האחרונים, גם עם **In each symbol's own moves**. בגרף, באינדיקטור **Rotation**, לשפוט אם **Quadrant** כמספר (‏1 הוא Leading) ברור מספיק בשביל התראה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1961. **[ידני]** ‏[LK16] ‏**Expression** על מניה שאתה מכיר, ב-1D: רצף (`rsi(14) < 30 then cross_above(close, sma(20)) within 10`), רצועה (`schmitt(rsi(14), 30, 35)`) וקו שזוכר (`0.95 * highest_since(rose(close > sma(50)), high)`, ב-**Expression (on price)**). לשפוט אם הם נדלקים ונעצרים איפה שהיית רוצה התראה, ואם ברור למה לפעמים אין קו.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1962. **[ידני]** ‏[LK16] ה-**Watch board** שלך: כל ה-watchers שלך שם, עם אותו כלל, מצב והיסטוריה כמו לפני ה-phase. לשפוט אם התנאי ב-**Blocking** הוא זה שהיית אומר שחסר, אם הסדר (**Closest to firing**) הגיוני, ואם שורה פתוחה עם מספר כמו `6.00 · 1.50σ` ברורה בלי המדריך.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1963. **[ידני]** ‏[LK16] ‏watcher שלך שכבר ירה, ב-**Logic analyzer** וב-**Phase plane** (הכפתורים שליד השם): לשפוט אם ברור למה הוא ירה בכל ▲ ולא ירה בכל ×, אם הנתיבים, הצבעים וה-bus נראים כמו ב-waveform viewer שאתה רגיל אליו, וב-Phase plane אם ברור מה צבוע ולאן השובל הולך.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1964. **[ידני]** ‏[LK16] ה-**Schematic**: כלל שלך מהכפתור שליד השם, ואז לבנות אחד רק מהציור בעורך המלא של **Expression**. לשפוט אם רואים מיד איזה שער חסם, אם ברור איפה לוחצים ומה גוררים, ואם **Edit a copy** אומר בבירור שהמקורי מושהה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
1965. **[ידני]** ‏[LK16] מכונת מצבים שלך: ‏Alerts › **Watchers** › **Create watcher** › ‏Rule: **A state machine**, סיפור שאתה באמת מחפש, ואחריו הציור שלה וה-**Measure what followed**. לשפוט אם סדר השורות וההודעות על מה שחסר ברורים, אם הספירות מגלות מצב שכמעט לא מגיעים אליו, ואם **Too few**, ‏q ומספר הניסיונות מספיקים כדי לא להאמין למספר מקרי. אחרי כמה ימי מסחר: אם ההודעה הראשונה שלה מספיקה כדי להבין מה קרה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

## ‏Phase QW, צבעי רווח והפסד, התראות על הגרף והפנים של התיק (‏QW1 עד QW7, ‏ADR 0248 עד 0257)

המשתמש אישר את ה-phase ב-2026-12-24, ואיתו נסגרו 15 הצעדים הידניים. הבדיקות של יום הדמו (2028, ‏2037, ‏2069) נשארות ב-`scripts/demo_day.py` ורצות בכל הרצה שלו.

### ‏QW1 ו-QW2, צבעים משלך לרווח ולהפסד, ומסגרת שלא נשברת (‏ADR 0248 ו-0249)
צעדים 1991 עד 2001 נמצאים בשני סרטונים (`frontend/e2e/demo-qw.spec.ts`), ושם הם גם נבדקים. ‏QW1 (1991 עד 1994): בחירת שני הצבעים ב-Settings, המספרים ב-Markets, ב-Watchlist וב-Portfolio, והנרות שנשארים ירוק ואדום. ‏QW2 (1995 עד 2001): שרת שנעצר וחוזר, טופס ההתראה, לוח ההתראות הריק, ה-Desk, ה-Screener והסרגל העליון.
2002. **[ידני]** ‏[QW1, QW2] הסרטונים:
   ```powershell
   cd $HOME\chartlab
   .\scripts\demo-videos.ps1 QW
   ```
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2003. **[ידני]** ‏[QW1] ‏Settings › Appearance › ‏**Gain and loss colors** › ‏**My colors**: לבחור שני צבעים שלך, ולעבור בין Dark, ‏Light ו-Paper. לשפוט אם הם נוחים לקריאה בכל אחת, ואם ההתאמה של הגוון לרקע לא מרחיקה אותם ממה שבחרת. **Reset colors** מחזיר לירוק ואדום.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2004. **[ידני]** ‏[QW1] ה-Portfolio האמיתי שלך: ‏Performance, ‏Decisions ומכירות עבר. לשפוט אם יש מספר שהיה צריך להיות צבוע ונשאר רגיל, או להפך (תחזיות, משקלים, מסים ועמלות נשארים בכוונה בלי צבע).
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2005. **[ידני]** ‏[QW2] לסגור את החלון של ChartLab כשהדף פתוח בדפדפן: תוך כמה שניות מופיעה הודעה אחת שהשרת לא עונה, ומה שעל המסך נשאר. לפתוח שוב מהאייקון: ההודעה נעלמת לבד, בלי לרענן.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

### ‏QW3, התראות על הגרף (‏ADR 0251)
צעדים 2016 עד 2020 נמצאים בסרטון של QW (‏`demo-videos.ps1 QW`, צעד 2002), ושם הם גם נבדקים: יצירה מלחיצה ימנית, גרירה עם Undo, ‏Esc, ‏Edit ו-Pause מהקו, ו-Bar Replay בלי קווים.
2021. **[ידני]** ‏[QW3] בשעות המסחר, על מניה שאתה עוקב אחריה: לחיצה ימנית קרוב למחיר, **Create alert at**, ואז לגרור את הקו לרמה אחרת. לראות שההתראה יורה ברמה החדשה ולא מהגרירה עצמה, ושהקו נעלם אחרי הירי (Only once).
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2022. **[ידני]** ‏[QW3] אותו גרף ב-Light, עם אינדיקטור או שניים וקו מגמה: לשפוט אם הקו והפעמון בולטים מספיק בלי להפריע, ואם קל לתפוס את הקו בלי לתפוס שרטוט. אם זה עמוס: Settings › Chart › **Alert lines** מכבה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

### ‏QW4, הפנים של התיק (‏ADR 0253)
צעדים 2023 עד 2027 נמצאים בסרטון של QW (‏`demo-videos.ps1 QW`, צעד 2002), ושם הם גם נבדקים: ארבעת המספרים מעל הלשוניות, הטבלה הממוינת, תפריט העמודות, הכתובת של כל לשונית והתאריכים. צעד 2028 הוא בדיקה של יום הדמו (‏`scripts/demo-day`): הכותרת מול Performance ומול סכום השורות, על הפנקס האמיתי שלך.
2029. **[ידני]** ‏[QW4] ה-Portfolio האמיתי שלך מול אתר הבנק או הברוקר, אחרי סגירת המסחר: **Value**, ‏**Day’s change** ו-**Gain on what is held**. הפרשים צפויים: הבנק לפעמים לא סופר את תנועת הדולר בשינוי היומי, ומשתמש בשער אחר. להעמיד את הסמן על Day’s change: כמה עשו המחירים וכמה הדולר.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2030. **[ידני]** ‏[QW4] אותו דף בשבת או ביום ראשון בבוקר: השינוי היומי הוא של המסחר האחרון, והתאריך שלו כתוב לידו.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2031. **[ידני]** ‏[QW4] ‏Holdings: לבחור בתפריט העמודות את מה שאתה באמת מסתכל עליו, למיין, ולפתוח מחדש. לשפוט אם שמונה העמודות הראשונות הן הנכונות בשבילך, ואם ארבעת המספרים למעלה הם מה שרצית לראות ראשון.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

### ‏QW5, התיק במבט, ובפרטיות (‏ADR 0254)
צעדים 2032 עד 2036 נמצאים בסרטון של QW (‏`demo-videos.ps1 QW`, צעד 2002), ושם הם גם נבדקים: ‏Hide amounts מהכפתור ומהמקש, שדה שנחשף רק בעריכה, המפה עם החצים, הפסים ב-Allocation והשורה ב-Today. צעד 2037 הוא בדיקה של יום הדמו (‏`scripts/demo-day`): הריבועים של המפה מסתכמים בכל התיק, על הפנקס האמיתי שלך.
2038. **[ידני]** ‏[QW5] ‏`Alt+Shift+M`, ואז מעבר על הדפים שאתה באמת משתמש בהם, עם הנתונים שלך: ‏Portfolio, ‏Today, ‏Planner, ‏Agents והצ'אט. לחפש סכום או כמות שנשארו. מספר בטקסט חופשי בלי מטבע או יחידה לידו נשאר, וזה ידוע.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2039. **[ידני]** ‏[QW5] לשתף מסך (או לצלם) כשההסתרה דולקת: לשפוט אם ארבע הנקודות קריאות, ואם ברור מהסרגל העליון שההסתרה דולקת.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2040. **[ידני]** ‏[QW5] ‏Holdings › ‏**Map** על התיק האמיתי, אחרי יום מסחר: לשפוט אם 3% ליום ו-50% לרווח הם הצבע המלא הנכון, ואם הריבוע של המזומן לא גדול מדי.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

### ‏QW6, סימול במבט, רצועת שוק והאינטרוול מהמקלדת (‏ADR 0257)
צעדים 2064 עד 2068 נמצאים בסרטון של QW (‏`demo-videos.ps1 QW`, צעד 2002), ושם הם גם נבדקים: הכרטיס אחרי עצירה על שורה, ‏Alt+Q ו-Esc, פסיק ואז `60`, הרצועה ב-Markets, וסימול משלך ברצועה. צעד 2069 (מחיר ושינוי לכל סימול ברצועה שלך) רץ ביום הדמו.
2070. **[ידני]** ‏[QW6] לעבור עם העכבר על רשימת המעקב, על Holdings ועל Movers כמו בעבודה רגילה: לשפוט אם 0.4 שניות זה הזמן הנכון, או שהכרטיס נפתח כשלא רצית. אם הוא מפריע: ‏Settings › ‏General › ‏**Quick look after a rest on a symbol’s row**.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2071. **[ידני]** ‏[QW6] ב-Windows, כשהמקלדת בעברית: ‏`Alt+Q` על שורה, ופסיק (המקש ת) על הגרף. לבדוק ששום תוכנה אחרת אצלך לא תופסת את `Alt+Q`.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).
2072. **[ידני]** ‏[QW6] הרצועה בשעות המסחר, ברוחב החלון שאתה עובד בו: לשפוט אם שלושת הסימולים הם הנכונים לך, ואם היא לא מסיחה את הדעת.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-24).

## ‏Phase BT, בוטים שעומדים במבחן (‏BT0 עד BT6)

בסגירה של ה-phase (‏BT6, 2026-12-25) המשתמש ביקש דמו אחד של עד חמישה צעדים. 12 הצעדים הידניים של הסבבים מוזגו לצעדים 2176 עד 2180, או שבדיקה אוטומטית כבר מכסה אותם. המשתמש אישר את ה-phase ב-2026-12-26, ואיתו נסגרו החמישה. הבדיקות של יום הדמו (2092, ‏2111, ‏2132, ‏2162) נשארות ב-`scripts/demo_day.py` ורצות בכל הרצה שלו.

### ‏BT0 ו-BT1, מדידה הוגנת (‏ADR 0259)
2093. **[ידני]** ‏[BT0, ‏BT2, ‏BT3] להריץ את תיק המגמה עם בדיקת העמידות שלו, ואחריו את ארבעת הפרופילים, על הנתונים שלך, ליד הלוח ובלי לגעת בו. הדוח נשמר אחרי כל ריצה, ואפשר לעצור ב-Ctrl+C. ‏Day ו-Swing צריכים את ה-backfill, ואם אין ברים כתוב למה דולגו. להדביק את `data\bt-real-run.txt` ב-session (אין בו סכומים, אחזקות או מספרים של ה-holdout).
     ```powershell
     cd $HOME\chartlab
     cd backend
     uv run python ..\scripts\bt_real_run.py
     ```
   **נסגר (כפול):** הסקירה של BT6 הריצה את Portfolio, ‏Position ו-Long-term (‏`docs/BT_REVIEW.md`). ‏Day ו-Swing נשארו כהרצה לא חובה מתחת למסלול.
2094. **[ידני]** ‏[BT1] ‏Strategy › Leaderboard, ‏Long-term: לבחור **Diversified ETFs** ו-**Cuts risk**, ולהריץ. לשפוט אם **Passes** וטבלת החשבון אומרים לך מה המודל שווה, ואם חצי מהנפילה הוא הסף הנכון (‏Settings › Calculations). הריצה הזו מחליפה את הריצה האחרונה של Long-term על הלוח.
   **נסגר (כפול):** הלוח נמדד ב-BT6 (‏`docs/BT_REVIEW.md`), הבחירה והטבלה נבדקות בסרטון (2085 עד 2088), והסף עבר לצעד 2180.
2095. **[ידני]** ‏[BT1] ‏Settings › Calculations: לבדוק ש-2% לשנה הוא מה שהמזומן שלך באמת מקבל. שינוי משפיע על ריצות וחשבונות נייר חדשים בלבד.
   **נסגר (כפול):** 2180.

### ‏BT2 ו-BT3, תיק המגמה ובדיקת העמידות (‏ADR 0261 ו-0262)
2112. **[ידני]** ‏[BT2] ‏Strategy › Leaderboard › **Portfolio**: להריץ על הנתונים שלך עם ברירות המחדל. לשפוט אם שלוש הדרכים ברורות זו ליד זו, ואם הטווח של החיפוש הוא מה שהתכוונת אליו. הריצה מסתכלת על ה-holdout של השורה הראשונה, אז כדאי לקבוע את הטווח לפניה ולא אחריה.
   **נסגר (כפול):** 2176.
2113. **[ידני]** ‏[BT3] על אותה שורה, ועל מודל שאתה באמת חושב לסחור לפיו: **Check robustness**. לשפוט אם שש השורות אומרות לך משהו שהטבלה לא אמרה, ואם חצי מה-Sharpe הוא הסף הנכון (‏Settings › Calculations).
   **נסגר (כפול):** 2176, והסף ב-2180.
2114. **[ידני]** ‏[BT3] ‏Agents › Accounts › **Start an account** על מודל ישן, שלא נבדק: לשפוט אם האזהרה והסימון **I have seen this** במקום, או שהם מפריעים. אפשר לצאת ב-**Cancel** בלי לפתוח חשבון.
   **נסגר (כפול):** 2177.

### ‏BT4, מחזור החיים (‏ADR 0264 עד 0266)
2133. **[ידני]** ‏[BT4] אחרי הריצה של צעד 2112: ‏**Open a paper account** על שורה אחת או יותר (למשל Fixed ו-Average, להשוואה). לשפוט אם ברור מה החשבון יקנה, מתי, ומה חסר לשורה. החשבון רץ לבד מהסשן הבא.
   **נסגר (כפול):** 2177.
2134. **[ידני]** ‏[BT4] אחרי הסשן הראשון של החשבון, ושוב אחרי סוף החודש: ‏Agents › Accounts › **Portfolio** › ‏**Assets**. לבדוק שהקניות והמכירות של הפתיחה הבאה מופיעות בערב שלפניה, ושהודעה על כך הופיעה באפליקציה (הודעות של חשבונות נייר לא נשלחות ל-Telegram).
   **נסגר (כפול):** 2179.
2135. **[ידני]** ‏[BT4] ‏Agents › **Home**, הטבלה של השלבים ויומן הכישלונות שמתחתיה: לשפוט אם העמודה **Next** אומרת לך מה לעשות, ואם יומן הכישלונות מובן בלי הסבר. אם יש לך חשבון ישן, **Add the stop rule** מוסיף לו את כלל העצירה מהיום.
   **נסגר (כפול):** 2178.
2136. **[ידני]** ‏[BT4] ‏Agents › **Research agent**, על הצעה אמיתית: ‏**Test as a strategy**, ואז **Run** בלוח Position. לשפוט אם ההערה שהסוכן כבר ראה את הימים האלה ברורה מספיק.
   **נסגר (בדיקה):** frontend/e2e/demo-bt.spec.ts, צעד 2131 (‏Test as a strategy)

### ‏BT5, מסך בית לסוכנים (‏ADR 0269)
2163. **[ידני]** ‏[BT5] לפתוח את Agents: הוא נפתח ב-**Home**. לשפוט אם **Waiting for you** אומר לך מה לעשות עכשיו, אם חסר שם משהו או שיש שם רעש, ואם שורת החשבון מספיקה בלי להיכנס אליו.
   **נסגר (כפול):** 2178.
2164. **[ידני]** ‏[BT5] ‏Agents › **Recommendations** על מודל שלך: לשפוט אם ארבעת המספרים בראש הכרטיס אומרים לך כמה לסמוך על ההמלצה, ואם גרף ההון נקרא טוב יותר עם מספרים עגולים בציר הירידות.
   **נסגר (בדיקה):** frontend/e2e/demo-bt.spec.ts, צעד 2160 (ארבעת המספרים בראש הכרטיס).

### ‏BT6, הדמו האחד של ה-phase (‏ADR 0271)
צעד 2175 (ערך שהטופס מסרב לו עוצר את Run ומראה איזה שדה זה) נמצא בסרטון של BT (‏`demo-videos.ps1 BT`), ושם הוא גם נבדק.
2176. **[ידני]** ‏[BT2, ‏BT3] ‏Strategy › Leaderboard › **Portfolio**: ‏**Run** עם ברירות המחדל, ואז **Check robustness** על Fixed. לשפוט אם ברור במה שלוש הדרכים שונות, ואם שש הבדיקות אומרות לך משהו שהטבלה לא אמרה. הריצה מסתכלת על ה-holdout של השורה הראשונה, אז כדאי לקבוע את הזמנים לפניה ולא אחריה. המספרים שיצאו כאן, על נתוני Yahoo: ‏`docs/BT_REVIEW.md`.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-26).
2177. **[ידני]** ‏[BT3, ‏BT4] ‏**Open a paper account** על Fixed, ואם תרצה להשוות, גם על Average שלא נבדק: שם מופיעה האזהרה עם **I have seen this**. לשפוט אם ברור מה החשבון יקנה, מתי, ומה חסר לשורה, ואם האזהרה במקום או מפריעה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-26).
2178. **[ידני]** ‏[BT4, ‏BT5] ‏Agents נפתח ב-**Home**. לשפוט אם **Waiting for you** והעמודה **Next** אומרים לך מה לעשות, ואם יומן הכישלונות מובן בלי הסבר. בחשבון ישן, ‏**Add the stop rule** מוסיף לו את כלל העצירה מהיום.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-26).
2179. **[ידני]** ‏[BT4] אחרי הסשן הראשון של החשבון, ושוב אחרי סוף החודש: ‏Agents › Accounts › **Portfolio** › ‏**Assets**. לבדוק שהקניות והמכירות של הפתיחה הבאה מופיעות בערב שלפניה, ושהודעה על כך הופיעה באפליקציה (היא לא נשלחת ל-Telegram).
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-26). האישור לא דיווח על הצעד עצמו: הוא תלוי בחשבון שכבר עבר סשן וסוף חודש, ולכן זה דבר לשים לב אליו בשימוש.
2180. **[ידני]** ‏[BT1, ‏BT3] ‏Settings › Calculations: לאשר שלושה ספים. 2% לשנה הוא מה שהמזומן שלך באמת מקבל; מודל שמוריד סיכון נופל לכל היותר חצי מההחזקה; ובדיקת עמידות עוברת כשנשאר חצי מה-Sharpe. שינוי משפיע רק על ריצות, בדיקות וחשבונות חדשים.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-26). הספים נשארו בברירות המחדל.

לא חובה, ורק אצלך אפשר: Day ו-Swing קוראים נרות תוך-יומיים שיש רק במחשב שלך (אחרי ה-backfill). הדוח נשמר ב-`data\bt-real-run.txt`, ואין בו סכומים, אחזקות או מספרים של ה-holdout.
     ```powershell
     cd $HOME\chartlab
     cd backend
     uv run python ..\scripts\bt_real_run.py swing day
     ```

## ‏Phase WV, למצוא, לראות הכול ולדעת מאיפה המספר (‏WV1 עד WV9)

בסגירה של ה-phase (‏WV9, 2026-12-26) המשתמש ביקש דמו אחד של כשמונה צעדים, מסך לכל צעד. 27 הצעדים הידניים של הסבבים מוזגו לצעדים 2203 עד 2210, או שבדיקה אוטומטית כבר מכסה אותם. הסרטון (2081) ובדיקות יום הדמו (2080, ‏2122, ‏2143, ‏2153, ‏2172, ‏2188 ו-2197) ממשיכים לרוץ.

### ‏WV1, לחפש תנאי על הגרף ו-replay שרץ עד תנאי (‏ADR 0258)
2082. **[ידני]** ‏[WV1] ב-Windows, כשהמקלדת בעברית: ‏`Ctrl+F` על הגרף פותח את Find, ועל Markets את החיפוש של הדפדפן.
   **נסגר (כפול):** 2203.
2083. **[ידני]** ‏[WV1] לחפש תנאי שאתה באמת משתמש בו, על סימול שלך, גם ב-1D וגם בדקות. לשפוט אם הצבע של הנרות שנמצאו מספיק ברור על הרקע שלך, ולא מפריע לקרוא את הנרות.
   **נסגר (כפול):** 2204.
2084. **[ידני]** ‏[WV1] ‏Replay, הדגל, ו-Play עם אותו תנאי. לשפוט אם העצירה באה במקום הנכון בשבילך: על הנר שבו התנאי נהיה נכון, אחרי שהוא נסגר.
   **נסגר (כפול):** 2204.

### ‏WV2, שני סמנים A ו-B ותקופה קודמת מעל הגרף (‏ADR 0260)
2102. **[ידני]** ‏[WV2] ב-Windows, עם העכבר: ‏Data window, ‏**Place cursors A and B**, ולגרור כל אחד מהם. לשפוט אם קל לתפוס את הקו, ואם הוא לא מפריע כשגוררים את הגרף או ציור לידו.
   **נסגר (כפול):** 2205.
2103. **[ידני]** ‏[WV2] סימול שלך ב-1D: ‏`+` ואז ‏**An earlier period of …**, ולבחור שנה שאתה זוכר, למשל 2022. לשפוט אם הצבע של הקו ברור על הרקע שלך, ואם החלק המקווקו אחרי הנר האחרון ברור כ"מה שקרה אז" ולא כתחזית.
   **נסגר (כפול):** 2205.
2104. **[ידני]** ‏[WV2] אותו סימול ב-5m, עם **Exact dates** של שבוע אחד מלפני חצי שנה, מעל השבוע האחרון. הנרות הישנים נטענים לבד, ועד אז כתוב במקרא **its bars are not loaded yet**. לשפוט אם הטעינה מהירה מספיק.
   **נסגר (כפול):** 2205.
2105. **[ידני]** ‏[WV2] הסרגל העליון ברוחב המסך שלך בזמן ש-backfill רץ: שום כפתור לא עולה על אחר, ושם ה-layout נקרא.
   **נסגר (כפול):** 2203.

### ‏WV3, ‏Ctrl+K שמוצא הכול ומחשב, ופעולה אחת על כמה סימולים (‏ADR 0263)
2123. **[ידני]** ‏[WV3] ב-Windows, ב-watchlist שלך, גם כשהמקלדת בעברית: ‏`Ctrl`+לחיצה מוסיפה שורה, ‏`Shift`+לחיצה בוחרת טווח, ו-`Ctrl`+רווח בוחר את השורה שהמקלדת עליה. לשפוט אם התיבה שמופיעה בריחוף ברורה ולא מפריעה.
   **נסגר (כפול):** 2203.
2124. **[ידני]** ‏[WV3] ‏Ctrl+K ומילה שמופיעה אצלך בהרבה מקומות, למשל שם של סימול שיש עליו פתק ו-watcher. לשפוט אם הסדר נכון בשבילך: סימולים ופעולות, אחר כך לשוניות והגדרות, ובסוף מה ששמרת.
   **נסגר (כפול):** 2206.
2125. **[ידני]** ‏[WV3] ‏Ctrl+K וחישוב אמיתי שלך, למשל `100 * AAPL in ₪`, ליד מה שהברוקר מראה. לבדוק שהמחיר, השער והתאריכים שכתובים מתחת לתוצאה הם אלה שציפית להם.
   **נסגר (כפול):** 2206.
2126. **[ידני]** ‏[WV3] בשעות המסחר: לבחור שניים או שלושה סימולים, ‏**Alerts…**, תזוזה של אחוז קטן. לבדוק שכל סימול מצלצל פעם אחת, ושה-Undo מוחק את כולן.
   **נסגר (כפול):** 2206.

### ‏WV4, קיר הגרפים (‏ADR 0267)
2144. **[ידני]** ‏[WV4] הרשימה הארוכה ביותר שלך על הקיר, ב-Small, על המסך שלך: לגלול עד הסוף וחזרה. לשפוט אם הגלילה חלקה, ואם שלושת הגדלים נותנים את מה שציפית (בערך 30, ‏20 ו-12 כרטיסים על מסך של 1920).
   **נסגר (כפול):** 2207.
2145. **[ידני]** ‏[WV4] ‏**All holdings** בטווח 1Y: לבדוק שקו ה-Cost עומד במחיר הקנייה הממוצע שלך, גם במניה של תל אביב, ושהחץ ‏**Cost ↑** או ‏**Cost ↓** ברור כשהקנייה מחוץ לטווח של הכרטיס.
   **נסגר (כפול):** 2207. שהקו עומד במחיר הקנייה נבדק גם ב-`frontend/src/wall/WallPage.test.tsx` ובסרטון, צעד 2141.
2146. **[ידני]** ‏[WV4] ‏**Same scale** על רשימה עם מניה סוערת אחת: לשפוט אם ההשוואה עוזרת לך, או שהשאר נהיים שטוחים מדי.
   **נסגר (כפול):** 2207.
2147. **[ידני]** ‏[WV4] בשעות המסחר, במיון **Change today**: המחירים זזים, והכרטיסים מחליפים מקום רק כשהרשימה נקראת שוב. לשפוט אם זה נוח.
   **נסגר (כפול):** 2207.

### ‏WV5, הימים של התיק והדרך לשווי שלו (‏ADR 0268)
2154. **[ידני]** ‏[WV5] ‏Portfolio, ‏Performance, ‏**Day by day** על התיק שלך: לבחור יום שאתה זוכר (ירידה חדה, או יום שהפקדת בו) ולבדוק שהצבע והסכום בריחוף הם מה שציפית. ההפקדה עצמה לא אמורה לצבוע.
   **נסגר (כפול):** 2208.
2155. **[ידני]** ‏[WV5] אותו לוח על קרן עם יתרות שהקלדת: לשפוט אם המסגרת מסבירה מספיק למה היום הזה גדול.
   **נסגר (כפול):** 2208.
2156. **[ידני]** ‏[WV5] ‏Decisions, ‏**Where the value comes from**: לעבור על המדרגות מול מה שאתה יודע (כמה הפקדת, כמה עמלות, כמה מס נוכה). לשפוט אם ברור לך שהציור עובר דרך השווי וממשיך למה שיישאר אחרי מס.
   **נסגר (כפול):** 2208.
2157. **[ידני]** ‏[WV5] שני הציורים על המסך שלך, גם ב-Light וגם עם ‏Hide amounts: האחוזים והצורות נשארים, הסכומים נעלמים.
   **נסגר (כפול):** 2208. שהסכום נעלם והאחוז נשאר נבדק ב-`frontend/src/portfolio/PerformanceTab.test.tsx`.

### ‏WV6, דף ליום אחד (‏ADR 0270)
2173. **[ידני]** ‏[WV6] לפתוח מ-Day by day יום שאתה זוכר היטב: לשפוט אם **What moved it** ו-**The market** מספרים את היום כמו שאתה זוכר אותו. אחר כך, בשעות המסחר, את הדף של היום: כתוב **so far**, והמספרים מתעדכנים כל דקה.
   **נסגר (כפול):** 2209.
2174. **[ידני]** ‏[WV6] לפתוח יום שבו רשמת החלטה שכבר נסגרה: ליד ההחלטה לא אמור להופיע איך היא נגמרה, רק ב-**Known later** בסוף, עם התאריך.
   **נסגר (בדיקה):** ‏`backend/tests/api/test_day.py`, ‏`test_a_decision_stands_as_recorded_and_what_came_later_is_apart`.

### ‏WV7, דף לסימול (‏ADR 0272)
2189. **[ידני]** ‏[WV7] לפתוח מהרשימה דף של נייר שאתה מחזיק ומכיר: לשפוט אם הסדר (קודם מה ששלך, ואז מה שעוקב אחריו) עוזר לך להחליט, ואם חסר בו משהו שאתה עדיין מחפש במסך אחר.
   **נסגר (כפול):** 2209.
2190. **[ידני]** ‏[WV7] לפתוח דף של נייר שמכרת כולו: השורה "What it made" והעסקאות אמורות להתאים למה שאתה זוכר.
   **נסגר (כפול):** 2209. מה שנייר שנמכר כולו הרוויח נבדק גם בסרטון, בצעדים 2181 עד 2187.

### ‏WV8, מאיפה בא כל מספר (‏ADR 0273)
2198. **[ידני]** ‏[WV8] ב-Windows: להחזיק `Alt`, ללחוץ על מספר ב-Portfolio ולשחרר. החלון נשאר פתוח, ותפריט הדפדפן לא נפתח. ‏`Esc` סוגר.
   **נסגר (כפול):** 2203.
2199. **[ידני]** ‏[WV8] לרדת מהשווי של התיק עד עסקה שאתה זוכר. לשפוט אם השלבים ברורים, ואם מה שכתוב בכתום (סגירה ישנה, מחיר שהקלדת, נייר שנספר לפי העלות) נכון.
   **נסגר (כפול):** 2210.
2200. **[ידני]** ‏[WV8] ‏Portfolio, ‏Net worth, ‏`Alt`+לחיצה על **Portfolio’s tax if sold today**: להשוות את הרווחים, ההפסדים והשיעור למה שאתה יודע על התיק.
   **נסגר (כפול):** 2210.
2201. **[ידני]** ‏[WV8] ‏`Alt+W`, ואז `Tab` או הקשה על מסך מגע: לשפוט אם ברור לך אילו מספרים נפתחים, בלי שום סימן עליהם.
   **נסגר (כפול):** 2210.

## ‏Phase CR, הדירה מול השוק (‏CR1 עד CR4)

המשתמש אישר את ה-phase ב-2026-12-27, אחרי בדיקה חיצונית על נתוני הבדיקה: הסרטון עבר, וכך גם שלוש הבדיקות של יום הדמו. עם האישור נסגרו שבעת הצעדים לעין; הוא לא דיווח על כל צעד בנפרד. הסרטון (‏`demo-videos.ps1 CR`, צעדים 2232 עד 2237, ‏2239 ו-2243 עד 2246) ובדיקות יום הדמו (2238, ‏2247 ו-2248) ממשיכים לרוץ.

### ‏CR1 ו-CR2, תשואות קבועות (‏ADR 0277)
2240. **[ידני]** ‏[CR2] ‏Planner, ‏Compare, עם הדירה והתיק האמיתיים שלך: ללחוץ **Compare** ולרדת ל-**At constant rates**. לשפוט אם הממוצעים שמהם הוא מתחיל (התשואה, הריבית, האינפלציה) הגיוניים בעיניך, ואם ההבדל בין המספר שלו למספר של התוכנית מובן.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).
2241. **[ידני]** ‏[CR2] ‏**Difference against** עם שלושה קלטים שמעניינים אותך, ו-**Case**: לשפוט אם המשפט שמתחת לגרף אומר לך מי מוביל ומתי, ואם חסר מקרה שהיית רוצה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).
2242. **[ידני]** ‏[CR2] ‏Taxes, ‏**Surtax in the year of the sale**, עם ההכנסה שלך: להשוות למה שרואה החשבון שלך אומר על מס יסף במכירת דירה. התנאי של כ-5.38 מיליון ש"ח נלקח מסיכומים של רואי חשבון, ולא נקרא בחוק עצמו.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27). הבדיקה מול רואה החשבון עוד לא נעשתה: היא פתוחה ב-`HANDOFF.md`, ב"החלטות ובדיקות פתוחות אצל המשתמש".

### ‏CR3 ו-CR4, השאלות ההפוכות והתקרות של החוק (‏ADR 0278)
2249. **[ידני]** ‏[CR3] ‏Planner, ‏Market, עם התוכנית האמיתית שלך: ללחוץ **Run**, לכתוב ב-**Goal: net value, real** סכום שמעניין אותך, וללחוץ **Find what reaches it**. לשפוט אם ארבע התשובות ברורות, ואם חסרה שאלה חמישית.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).
2250. **[ידני]** ‏[CR3] ‏Compare, עם הדירה והתיק שלך, ‏**Breakeven values**: לשפוט אם **Apartment price** ו-**Equity** הגיוניים, ואם אחוז המימון שכתוב מתחתיהם הוא כזה שבנק ייתן. החישוב לא עוצר בתקרה של בנק.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).
2251. **[ידני]** ‏[CR4] ‏Withdraw, כשב-Market ‏**Taxed on** הוא **By the law**: להריץ פעם בלי **Capital bought on** ופעם עם יום הקנייה הממוצע של התיק שלך. לשפוט אם השינוי במס מובן מההערות שמתחת לתוצאות.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).
2252. **[ידני]** ‏[CR3] אותו מסך, ‏**Return needed**: להשוות לתשואה שאתה מצפה לה, ולשפוט אם המספר עוזר לך להחליט על סכום המשיכה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-27).

## ‏Phase MX, כמה הייתי מרוויח בדיעבד (‏MX1 עד MX10)

המשתמש בחר ב-2026-12-28, לפני MX10, לאחד את 23 הצעדים הידניים שהצטברו לסיור אחד של שמונה, ‏2317 עד 2324, שבסוף הסעיף הזה. כל צעד אחר כאן אומר מי מחליף אותו. הסרטון (‏`demo-videos.ps1 MX`) והבדיקות של יום הדמו (‏2258, ‏2267, ‏2277, ‏2286, ‏2294, ‏2302 ו-2311) ממשיכים לרוץ.

### הלשונית Hindsight (‏ADR 0281)
2259. **[ידני]** ‏[MX3a] ‏Planner, ‏**Hindsight**: להזין את הסכומים והמניות שלך וללחוץ **Run**. לשפוט אם הטופס ברור בלי הסבר, ואם שלושת החלקים הפתוחים מספיקים.
   **נסגר (כפול):** 2317.
2260. **[ידני]** ‏[MX3a] לעקוב בטבלה **What was done, by date** אחרי קנייה ומכירה אחת על הנתונים שלך: המחיר והשער מול מה שאתה מכיר, העמלה והמס. לשפוט אם אפשר להבין מאיפה בא הסכום הסופי.
   **נסגר (כפול):** 2317.
2261. **[ידני]** ‏[MX3a] ‏**Add a whole list** עם אחת הרשימות או ההחזקות שלך, ו-**Every half year** במקום **Once a year**. לשפוט אם ברור מהמסך שזו תקרה ולא תחזית.
   **נסגר (כפול):** 2317.

### התמונות של Hindsight (‏ADR 0282)
2268. **[ידני]** ‏[MX3b] ‏Planner, ‏**Hindsight**, ‏**My money over time** על המניות שלך: לשפוט אם הצבעים נבדלים בערכת הנושא שלך, ואם ברור מתי הוחלפה מניה ומתי הכסף היה במזומן. ללחוץ על שם מתחת לגרף ולתת לו צבע משלך.
   **נסגר (כפול):** 2318.
2269. **[ידני]** ‏[MX3b] תקופה ארוכה (10 שנים ומעלה), ‏**Scale** על **Auto**, ‏**Linear** ו-**Log**: לשפוט אם Auto בוחר את מה שהיית בוחר, ואם הפס שמתחת לסולם הלוגריתמי מובן.
   **נסגר (כפול):** 2318.
2270. **[ידני]** ‏[MX3b] ‏**Net profit between deposits** עם ההפקדות האמיתיות שלך: לעקוב אחרי שורה אחת, ולשפוט אם ברור כמה הכסף הרוויח בין הפקדה להפקדה.
   **נסגר (כפול):** 2318.

### המגבלות ומשקלי התיק (‏ADR 0283)
2278. **[ידני]** ‏[MX4] ‏Planner, ‏**Hindsight**, ‏**Limits**, ‏**My own weights**: להזין את המשקלים של התיק שלך, ולהריץ פעם עם **With new money only** ופעם עם **On every switch day**. לשפוט אם ההבדל והסיבה לו ברורים.
   **נסגר (כפול):** 2319.
2279. **[ידני]** ‏[MX4] ‏**Each stock within a range**, למשל עד 25% למניה, על רשימה אמיתית: להשוות לעמודה **No limit**, ולשפוט אם שורת הביטחון (מדויק, או בין שני סכומים) מובנת.
   **נסגר (כפול):** 2319.
2280. **[ידני]** ‏[MX4] לסמן **Limit the switches** ולקרוא את ההסברים שמתחת לשדות שנחסמו: לשפוט אם ברור למה הם חסומים ומה לשנות.
   **נסגר (כפול):** 2319.

### הסולם והקלטים (‏ADR 0284)
2287. **[ידני]** ‏[MX5] ‏Planner, ‏**Hindsight**: להריץ את התוכנית שלך וללחוץ **Show the ladder**. לשפוט אם ברור כמה מהסכום בא מבחירת המניה וכמה מההחלפות, ולמה התוכנית שלך עומדת ליד הסולם ולא בתוכו.
   **נסגר (כפול):** 2320.
2288. **[ידני]** ‏[MX5] ללחוץ **Compare the rhythms** על רשימה אמיתית: לראות כמה זמן זה לוקח אצלך, ולשפוט אם הפער בין החודש הטוב לגרוע נקרא כמזל ולא כהמלצה.
   **נסגר (כפול):** 2320.
2289. **[ידני]** ‏[MX5] ללחוץ **Show what each input costs** ו-**Compare the ways to deposit**: לשפוט אם ההסברים שמתחת לטבלאות ברורים (ההפרשים לא מסתכמים; התשואה השנתית ליד הרווח).
   **נסגר (כפול):** 2320.

### תקופות אחרות ומתי להפקיד (‏ADR 0285)
2295. **[ידני]** ‏[MX6] ‏Planner, ‏**Hindsight**: להריץ את התוכנית שלך וללחוץ **Draw the map**. לראות כמה זמן זה לוקח אצלך, ולשפוט אם ברור מהמפה אם התוצאה באה מהתקופה או מהבחירה, בשני הצבעים של **Paint by**.
   **נסגר (כפול):** 2321.
2296. **[ידני]** ‏[MX6] ללחוץ על כמה תאים ואז **Use these dates** ו-**Run**: לשפוט אם התצוגה הקצרה מספיקה, ואם "Each on its best day until the next" מובן.
   **נסגר (כפול):** 2321.
2297. **[ידני]** ‏[MX6] ללחוץ **Run every start**: לשפוט אם ברור למה עשרות התחלות הן רק כמה תקופות נפרדות.
   **נסגר (כפול):** 2321.

### האם אפשר היה לדעת (‏ADR 0286)
2303. **[ידני]** ‏[MX7] ‏Planner, ‏**Hindsight**, ‏**Pick from an index or ETFs**: לבחור כמה מניות מ-S&P 500 ומ-Nasdaq-100 שעוד לא היו אצלך, ולהריץ. לשפוט אם המחירים שלהן נטענים בזמן סביר.
   **נסגר (כפול):** 2322.
2304. **[ידני]** ‏[MX7] על התוכנית שלך ללחוץ **Run the ways that know nothing**: לשפוט אם ברור מהטבלה ומהגרף אם הכלל הוסיף משהו מעבר למזל.
   **נסגר (כפול):** 2322.
2305. **[ידני]** ‏[MX7] לנסות **Look back, months** של 3, ‏6 ו-12: לשפוט אם **Does a winner go on winning** מובן, ואם ברור למה הוא רק רמז.
   **נסגר (כפול):** 2322.

### מדד שלם בבחירה אחת (‏ADR 0287)
2307. **[ידני]** ‏[MX] ‏Planner, ‏**Hindsight**, ‏**Add a whole list**: לבחור **S&P 500 (503)**, ואז **Nasdaq-100**, וללחוץ **Run**. הריצה הראשונה ביום קוראת את המחירים של 518 מניות, בערך 6 דקות. לשפוט אם הזמן סביר, ולראות אילו מניות הושמטו.
   **נסגר (כפול):** 2323.
2308. **[ידני]** ‏[MX] מיד אחרי זה ללחוץ **Show the ladder**: לוודא שהמחירים לא נקראים שוב, ושההשוואה מסתיימת תוך דקות בודדות.
   **נסגר (כפול):** 2323.

### מס יסף וקרן השתלמות (‏ADR 0288)
2312. **[ידני]** ‏[MX9] ‏Planner, ‏**Hindsight**, ‏**Tax, dollar and CPI**: לסמן **Count the surtax**, לכתוב הכנסה שנתית אחרת ולהריץ. לשפוט אם ברור כמה מס היסף לקח, ולמה התשובה היא טווח.
   **נסגר (כפול):** 2324.
2313. **[ידני]** ‏[MX9] ללחוץ **Compare with a study fund** על התוכנית שלך: לשפוט אם ההפרש בין הקרן לחשבון מובן, ואם האזהרות (שש שנים, 10%, משכורת) ברורות.
   **נסגר (כפול):** 2324.
2314. **[ידני]** ‏[MX9] לשאול את מי שמנהל קרן בניהול אישי אם יש מגבלה של 10% למניות של חברה אחת: לא נמצא לזה מקור רשמי.
   **נסגר (עבר):** השאלה פתוחה ב-`HANDOFF.md`, ב"החלטות ובדיקות פתוחות אצל המשתמש": היא לא צעד באפליקציה.

### הסיור (‏MX10, ‏ADR 0289)
המשתמש אישר את ה-phase ב-2026-12-28, על `67a7e25`, אחרי בדיקה חיצונית: הסרטון עבר, 8 מתוך 8, ויום הדמו על נתוני הבדיקה עבר בלי כישלון, עם כל שבע הבדיקות של MX. עם האישור נסגרו שמונת הצעדים לעין; הוא לא דיווח על כל צעד בנפרד.
2317. **[ידני]** ‏[MX, הטופס] ‏Planner, ‏**Hindsight**: להזין את הסכומים והמניות שלך, או **Add a whole list** עם רשימה שלך, וללחוץ **Run**. לעקוב ב-**What was done, by date** אחרי קנייה ומכירה אחת: המחיר, השער, העמלה והמס. לשפוט אם ברור מאיפה בא הסכום הסופי ושהוא תקרה ולא תחזית. בסוף לפתוח את **Hindsight** ("Explained, with the formulas") ולשפוט אם הדוגמה הפתורה עוזרת.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2318. **[ידני]** ‏[MX, הגרף] ‏**My money over time** על תקופה ארוכה (10 שנים ומעלה): לשפוט אם הצבעים נבדלים בערכת הנושא שלך, אם ברור מתי הוחלפה מניה, ואם **Auto** בוחר נכון בין **Linear** ל-**Log**. ב-**Net profit between deposits**: לשפוט אם ברור כמה הכסף הרוויח בין הפקדה להפקדה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2319. **[ידני]** ‏[MX, המגבלות] ‏**Limits**: המשקלים של התיק שלך ב-**My own weights**, ואז **Each stock within a range** עד 25% למניה. לשפוט אם ההבדל מ-**No limit** ושורת הביטחון (מדויק, או בין שני סכומים) מובנים. לסמן **Limit the switches** ולקרוא למה השדות האחרים נחסמו.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2320. **[ידני]** ‏[MX, ההשוואות] ‏**Show the ladder**, ‏**Compare the rhythms**, ‏**Show what each input costs** ו-**Compare the ways to deposit**: לשפוט אם ברור כמה בא מבחירת המניה וכמה מההחלפות, ואם הפער בין החודש הטוב לגרוע נקרא כמזל ולא כהמלצה.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2321. **[ידני]** ‏[MX, תקופות אחרות] ‏**Draw the map** בשני הצבעים של **Paint by**, לחיצה על תא ו-**Use these dates**, ו-**Run every start**: לשפוט אם ברור אם התוצאה באה מהתקופה או מהבחירה, ולמה עשרות התחלות הן רק כמה תקופות נפרדות.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2322. **[ידני]** ‏[MX, האם אפשר היה לדעת] ‏**Run the ways that know nothing**, עם **Look back, months** של 3 ושל 12: לשפוט אם ברור אם הכלל הוסיף משהו מעבר למזל.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).
2323. **[ידני]** ‏[MX, מדד שלם] ‏**Add a whole list**, ‏**S&P 500 (503)** ו-**Nasdaq-100**, ‏**Run**, ואז **Show the ladder**. הריצה הראשונה ביום קוראת 518 מניות, בערך 6 דקות. לשפוט אם הזמן סביר, לראות אילו מניות הושמטו, ולוודא שהסולם לא קורא את המחירים שוב.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28). הזמן של הרצה ראשונה על 518 מניות אמיתיות עוד לא דווח: הוא פתוח ב-`HANDOFF.md`, ב"החלטות ובדיקות פתוחות אצל המשתמש".
2324. **[ידני]** ‏[MX, מס יסף וקרן השתלמות] ‏**Tax, dollar and CPI**, ‏**Count the surtax** עם ההכנסה שלך, ואז **Compare with a study fund**: לשפוט אם ברור כמה מס היסף לקח, ואם ההפרש מהקרן והאזהרות (שש שנים, 10%, משכורת) מובנים.
   **נסגר (משתמש):** המשתמש אישר את ה-phase (2026-12-28).

## המיון השני של צעדי הממשק (2026-12-28)

ב-OP3 נשארו פתוחים 535 צעדי **[ממשק]** שאף בדיקה לא כיסתה. ב-2026-12-28, לבקשת המשתמש, כל אחד מהם הושווה שוב לבדיקות ולסרטונים שנוספו מאז. כאן 118 הצעדים שנסגרו: 112 לפי בדיקה, ו-6 שהמציאות עקפה, ובהם הצעדים 1257 עד 1260. מה שחסר בצעדים שנשארו פתוחים כתוב ב-`docs/history/demo-triage-2026-12-28.md`.

### מסלול Phase UX: להתחיל כאן (‏UX0 עד UX11, ‏UX13 ו-ADR 0117; תשובת המשתמש לפני UX13)
258. **[ממשק]** ‏[UX4, ‏UX5] ‏Markets: כותרת דף, כל אחוז עם 2 ספרות ועם "−" אמיתי, ותאריכים בפורמט DD/MM/YYYY.
   **נסגר (בדיקה):** frontend/e2e/polish.spec.ts::UT1: at 960 no view is wider than the window, the header wraps its actions; frontend/e2e/markets.spec.ts::the market overview: index tiles, the map and the movers by the day or a period (G5); frontend/e2e/digits.spec.ts::Markets, Sectors, a day, a symbol and the wall show at most 2 decimals; frontend/src/components/formatNumber.test.ts::writes each kind with its digits, sign and unit
259. **[ממשק]** ‏[UX5, ‏UX9] ‏Sectors: החצים עוברים בין הטאבים, וגם Home/End. הכתובת `#/sectors/map`. הכתובת `#/research` מובילה ל-Sectors. ‏Back חוזר לטאב הקודם.
   **נסגר (בדיקה):** frontend/src/components/Tabs.test.tsx::is one Tab stop; the arrows, Home and End select and focus; frontend/src/routes.test.ts::reads an address back, Research as an alias of Sectors; frontend/src/routes.test.ts::shows the place Back goes to, and makes an unknown address its own; frontend/src/routes.test.ts::names the view, the tab and, in Agents, the profile
260. **[ממשק]** ‏[UX7] ‏Planner › Market: השדות מסודרים בכרטיסים. שגיאה בהרצה מראה "Go to the field". אחרי ‏Reset inputs מופיע toast עם Undo.
   **נסגר (בדיקה):** frontend/src/planner/PlannerMarket.test.tsx::shows a date error under its field, and the fix moves the dates without running; frontend/src/planner/PlannerMarket.test.tsx::resets the inputs with an Undo that puts them back (UX7); frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control

### ‏Planner › Apartment
27. **[ממשק]** ‏[M2–M3] עם התרחיש של צעד 17: ב-Mortgage, השדה "Bank of Israel rate" מציג "From the scenario" ונעול, והשדות של הריבית המונחת נעולים.
   **הערת OP3:** ה-select מראה עכשיו **From the rate path** (‏UX6).
   **נסגר (בדיקה):** frontend/src/planner/PlannerRateScenario.test.tsx::locks the apartment’s Bank of Israel rate to the scenario; frontend/e2e/planner.spec.ts::planner: a rate and inflation scenario in every tab, and Compare with and without it

### ‏Planner › Withdraw
34. **[ממשק]** ‏[M6] ‏Simulate (‏Worlds: ‏500 כברירת מחדל): בגרף יש קו מקווקו עם "Drawn from here: assumptions only", והעקומה בהירה יותר איפה שיותר עולמות מוגרלים. ריצה מעל 10 שניות אומרת כמה זמן לקחה ומה הכפיל אותה.
   **נסגר (בדיקה):** frontend/src/planner/PlannerWithdraw.test.tsx::runs both phases on every world, each vehicle alone, and says what is drawn

### ‏Agents › Recommendations
41. **[ממשק]** ‏[AG1b] לבחור פרופיל ומודל. עד חמישה כרטיסים, וכל כרטיס עם הפקודה במשפט, ‏Exits, ‏Size, ‏Forecast, ‏EV אחרי עלויות, ‏Context ו-Evidence (‏DSR ו-MinTRL; מודל שנשמר לפני AG1b צריך להישמר שוב).
   **נסגר (בדיקה):** frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio; frontend/e2e/demo-bt.spec.ts::2160 | A recommendation: beside the expected value, how far its model is proven (Deflated Sharpe, record, holdout); frontend/src/agents/TicketView.test.tsx::puts how far its model is proven beside its expected value (BT5); frontend/src/agents/ticketText.test.ts::says a limit buy in one sentence, its exits, risk and validity under it; backend/tests/api/test_agent_settings.py::test_n_sizes_each_ticket_and_the_portfolio
48. **[ממשק]** ‏[AG6] פרופיל עם מודל שמור: מתחת ללוח (אחרי Portfolio ושורת הכיול) כרטיס "Meta-label filter". בפעם הראשונה של מודל הוא אומר "Its trades are walked once in the background" (דקה-שתיים), ואחר כך הכרטיס מתמלא לבד.
   **נסגר (בדיקה):** frontend/src/agents/FilterCard.test.tsx::waits for its walk, says why there is none, and draws nothing without a model; frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio
49. **[ממשק]** ‏[AG6] שורת ה-verdict: ‏"An edge" או "No edge found" מול 1,000 מסננים אקראיים (עם p), או "Not enough yet (x of 20 trades taken by a fitted filter)". מתחת: טבלה Without מול With the filter (‏Sharpe, ‏Deflated Sharpe over N trials, ‏Hit rate, ממוצע רווח והפסד, עסקאות שנלקחו ושוויתרו עליהן). כל מספר מתחת לסף שלו כתוב "Not enough yet", לא מספר.
   **נסגר (בדיקה):** frontend/src/agents/FilterCard.test.tsx::shows its edge against the null, both sides, the refits and the curves; frontend/src/agents/FilterCard.test.tsx::says "Not enough yet" under every threshold, never a number; frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio
55. **[ממשק]** ‏[AG6] מודל שנמחק ונשמר מודל אחר באותו שם (למשל "Position — v3" שנמחק ונשמר שוב): הכרטיס מחושב מחדש, ולא מראה את המסנן של המודל הקודם.
   **נסגר (בדיקה):** backend/tests/unit/test_model_record.py::test_a_name_saved_again_is_another_model_and_a_record_before_the_stamp_is_kept; backend/app/agent/meta_filter.py

### ‏Agents › Accounts
79. **[ממשק]** ‏[AG5] הטאב השישי Evaluation: הרצועה, ‏Deflated Sharpe קדימה (גם מול buy-and-hold), ה-Sharpe של המודלים מחוץ למדגם ו-MinTRL עם החודשים שנשארו, ‏Sharpe מתגלגל של 63 יום, עסקאות סגורות, כיול (קדימה, וההיסטוריה לידו), והכרטיס "You and the model" מהתרגול. מתחת לכל סף כתוב "Not enough yet (x of y …)" ולא מספר.
   **נסגר (בדיקה):** frontend/src/agents/EvaluationTab.test.tsx::says where the record is in its band and what each statistic still needs; frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio

### ‏Learn pages (סמל הספר, או Ctrl+K)
103. **[ממשק]** ‏[AG8] ב-Glossary יש את המונחים של Phase 5 (למשל MinTRL, ‏Kill switch, ‏Incubation, ‏Pre-registration).
   **נסגר (בדיקה):** backend/tests/unit/test_learn_pages.py::test_learn_links_resolve; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve

### ‏Learn pages › Guide
107. **[ממשק]** ‏[UG6–UG7] שלושה פרקים חדשים, "The paper agent", ‏"Troubleshooting and FAQ" ו-"Reference", וארבע תמונות בפרק הסוכן.
   **נסגר (בדיקה):** backend/tests/unit/test_guide.py::test_every_chapter_has_its_page; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve
111. **[ממשק]** ‏[AG7] ‏The paper agent: הסעיפים Why ו-Reviews, והטאב הרביעי בתמונות.
   **נסגר (בדיקה):** backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control

### בכל המסכים
117. **[ממשק]** ‏[M6] ההערות הקצרות (בקשת המשתמש): ב-Planner, ‏Research, ‏Agents, ‏Markets, ‏Strategy ו-Data ההערות קצרות יותר, ושום עובדה לא חסרה.
   **נסגר (הוסר):** הצעד השווה את הניסוח לגרסה שכבר לא קיימת.

### ‏Phase UX (‏UX0, ‏UX1), לפי סדר המסכים
126. **[ממשק]** ‏[UX1] לצייר Trend line ולגרור נקודה. ב-double-click נפתחות ההגדרות, וה-Price של כל נקודה מעוגל ל-tick של הסימול (למשל 187.42 ולא 187.4213…). כשמקלידים מחיר, נשמר מה שהוקלד.
   **נסגר (בדיקה):** frontend/e2e/my-tools-defaults.spec.ts::a drawing: Save as my default, the next one of that tool takes its look; frontend/src/components/DrawingSettingsPanel.test.tsx::shows a dragged price rounded to the symbol's tick, keeping the stored one (F-3); frontend/src/components/DrawingSettingsPanel.test.tsx::edits the anchor price, and follows a drag made on the chart; frontend/e2e/drawings.spec.ts::draw a trend line, reload, move it, delete it with Del

### ‏Phase M, ‏M8 (ההחלטות של Phase M וריצות ארוכות ברקע)
143. **[ממשק]** ‏[M8] ‏Planner → Withdraw, באזור הפרישה בשני שלבים: יש שדה **Retirement age** (67) ובחירה **Provident fund taken as** (‏Lump sum או Annuity). עם Annuity, השורה של קופת הגמל מגיל 60 בלי מס, וההערה מתחלפת.
   **נסגר (בדיקה):** frontend/src/planner/PlannerWithdraw.test.tsx::runs both phases on every world, each vehicle alone, and says what is drawn; backend/tests/unit/planner/test_retire.py::test_a_provident_fund_as_an_annuity_is_untaxed_from_60; backend/tests/api/test_planner_withdraw_retire.py::test_each_vehicle_alone_beside_the_account; frontend/src/planner/withdraw.test.ts::sends how the provident fund is taken and the retirement age; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control
144. **[ממשק]** ‏[M8] להוריד את Retirement age כך שהפרישה תהיה 3 שנים אחרי ההפקדה הראשונה לקרן ההשתלמות: היא נזילה שם, ולא רק אחרי 6 שנים.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_retire.py::test_a_study_fund_of_a_retired_member_unlocks_after_3_years; frontend/src/planner/withdraw.test.ts::sends how the provident fund is taken and the retirement age
145. **[ממשק]** ‏[M8] ‏Withdraw → **Simulate** (שני השלבים): מתחת לכפתורים מופיע פס עם האחוזים, "about N s left" וכפתור **Cancel**. האחוזים עולים בקצב קבוע בערך. ‏Cancel עוצר את הריצה, והתוצאות שכבר היו על המסך נשארות.
   **נסגר (בדיקה):** frontend/e2e/planner.spec.ts::planner: both phases on every world, each vehicle alone, and the months drawn past the data; frontend/src/planner/PlannerProgress.test.tsx::shows the share done, the time left once known, and stops the run; backend/tests/api/test_planner_jobs.py::test_progress_only_grows_and_a_new_job_stops_the_last

### ‏UX2 ו-UX3: יחידות, ולידציה ורכיבים משותפים
154. **[ממשק]** ‏[UX3] בלי מפתח Claude: בטאב Strategy ובכל פאנל אחר יש הודעה אחת, "Claude is off, so it cannot …", עם הקישור "How to turn it on" לסעיף המפתחות במדריך. אין יותר הודעה נפרדת לכל אזור.
   **נסגר (בדיקה):** frontend/e2e/strategy.spec.ts::Strategy tab: a profile, an example and a Python file, their signals, save and reload; frontend/src/components/primitives.test.tsx::says Claude is off in one line, with the guide’s link; frontend/e2e/agents.spec.ts::AG1b-AG4: a board of order tickets, a paper agent, a live account and a portfolio; backend/tests/unit/test_guide.py::test_every_section_a_question_mark_opens_is_a_heading
155. **[ממשק]** ‏[UX3] ‏Research → Sectors: ‏Returns, ‏Range של Breadth ו-Range של Relative strength הם רצועות segmented. החיצים מחליפים את הבחירה.
   **נסגר (בדיקה):** frontend/e2e/sectors.spec.ts::the Sectors view shows returns by sector and a relative strength line; frontend/e2e/sectors.spec.ts::correlation, rotation and breadth of the sectors; frontend/src/research/ResearchPage.test.tsx::opens the relative strength of the row whose trend is clicked; frontend/src/components/primitives.test.tsx::moves with the arrows, round the ends, and with Home and End
156. **[ממשק]** ‏[UX3] ‏Markets → Movers: ‏Up, ‏Down ו-Volume, ‏US ו-Tel Aviv וה-Period הם רצועות segmented.
   **נסגר (בדיקה):** frontend/e2e/markets.spec.ts::the market overview: index tiles, the map and the movers by the day or a period (G5)
158. **[ממשק]** ‏[UX2] ‏Planner → Market, טבלת ההפקדות: את Time רושמים כ-HH:MM, ב-24 שעות (1730 הופך ל-17:30). ‏25:00 נדחה עם הסבר. בתרחיש הריבית, Period נרשם כ-MM/YYYY, וה-"/" מתווסף רק אחרי חודש תקין (01 עד 12).
   **נסגר (בדיקה):** frontend/src/components/PatternField.test.tsx::takes a 24-hour time on blur, and an empty one when optional; frontend/src/components/PatternField.test.tsx::keeps a refused text with its error until it reads; frontend/src/planner/PlannerRateScenario.test.tsx::starts its first step from today’s rate and inflation, then takes more steps; frontend/src/components/dateText.test.ts::shows a month as MM/YYYY and adds the separators while typing
162. **[ממשק]** ‏[UX3] ‏Settings → Theme: לעבור בין Light ל-Dark. הכפתורים, הרצועות, התגים וההודעות קריאים בשתי הערכות.
   **נסגר (בדיקה):** frontend/src/components/primitives.test.tsx::pass axe in the %s theme; frontend/src/styles/tokens.test.ts::%s keeps 4.5:1 on every surface; frontend/src/App.test.tsx::switches between the dark and light theme and repaints the chart

### ‏UX4 ו-UX5: מספרים, תאריכים וצבע; דפים ומעטפת
164. **[ממשק]** ‏[UX4] על הגרף, ברשימת המעקב, ב-Markets, ב-Sectors, ב-Planner וב-Agents: אף מספר לא מוצג עם יותר מ-2 ספרות אחרי הנקודה. אחוז תמיד עם 2 ספרות ובלי רווח לפני ה-% (למשל ‎+0.77%‎), שינוי תמיד עם סימן, ומינוס כ-"−" (‏U+2212). חריגים: מחיר לפי ה-tick של הסימול (גם על הציר), ‏p, ‏Brier, ‏R² ו-QLIKE ושער ה-₪/$ עם 3 ספרות, וכמות קריפטו עד 4 ספרות משמעותיות.
   **נסגר (בדיקה):** frontend/e2e/digits.spec.ts::the chart, its legends and its side panels show at most 2 decimals; frontend/e2e/digits.spec.ts::the Planner and the Agents show at most 2 decimals; frontend/src/components/formatNumber.test.ts::writes each kind with its digits, sign and unit

### ‏UX6 ו-UX7: מילים וזרימות; ה-Planner
180. **[ממשק]** ‏[UX6] ‏Strategy → Leaderboard: להריץ על פרופיל אחד, ובזמן הריצה לעבור ל-Planner. בסרגל העליון מופיע chip בשם Leaderboard, עם אחוזים (ב-tooltip: הזמן שנותר). לחיצה עליו מחזירה למסך של הריצה. כשהריצה נגמרת בזמן שאתה במסך אחר, מופיעה הודעה "… done" עם **Show**.
   **נסגר (בדיקה):** frontend/src/components/RunStatus.test.tsx::sees a later run on the current profile after one on another profile (UX6); frontend/src/components/RunStatus.test.tsx::shows a run with its share done; a click goes to its screen; frontend/src/components/RunStatus.test.tsx::shows the portfolio's run and a robustness check; a click goes to their board (BT3); frontend/src/components/RunStatus.test.tsx::says "done" with Show only when its screen is not the one looked at; frontend/e2e/strategy.spec.ts::B7a: a leaderboard run in the background, ranked, its top saved and opened

### ‏UX8: הטאב Strategy בחלקים
195. **[ממשק]** ‏[UX8] ‏Backtest → Run backtest: בטאב מופיעה רק השורה "Done: its numbers are in the results under the chart", עם Open the results ו-Show trades. המספרים מופיעים פעם אחת, בפאנל התוצאות שמתחת לגרף. ההערות (hindsight, החלטות, עלויות, מכרזים, עצירות) נמצאות בטאב Performance שלו.
   **נסגר (בדיקה):** frontend/e2e/strategy.spec.ts::C2: research in depth on a backtest, explained, saved and reopened; frontend/e2e/strategy.spec.ts::B2: the results under the chart, the trades on it, by side and by month; frontend/e2e/strategy.spec.ts::Strategy tab: a profile, an example and a Python file, their signals, save and reload; frontend/src/components/StrategyBacktest.test.tsx::runs the strategy against buy-and-hold, with its costs; frontend/src/components/StrategyBacktest.test.tsx::asks for the auction fills and says which fills missed their auction

### ‏UX9 ו-UX10: כתובות, Back והמקלדת; טקסט, טבלאות וגרפים
205. **[ממשק]** ‏[UX9] לשוניות: ‏Tab מגיע ללשונית הנבחרת בלבד, ‏←/→ עוברים ביניהן (מהסוף חוזרים להתחלה), ‏Home/End לראשונה ולאחרונה. ככה בכל מקום: ‏Sectors, ‏Planner, ‏Agents, ‏Settings, פרטי חשבון וסוכן, דף הלימוד ופאנל התוצאות.
   **נסגר (בדיקה):** frontend/src/components/Tabs.test.tsx::is one Tab stop; the arrows, Home and End select and focus; frontend/src/components/SettingsDialog.test.tsx::lists the sections down the side, ↓ moves between them
208. **[ממשק]** ‏[UX10] ‏Settings → Appearance → Text size: כל הטקסט באפליקציה גדל וקטן ביחד, כולל כותרות הדפים (20px), המספרים הגדולים בכרטיסים (24px) ותוויות הצירים (11px). כבר אין טקסט מודגש מאוד (700).
   **נסגר (בדיקה):** frontend/src/styles/typeRoles.test.ts::every font size is a role, or relative to one; frontend/src/styles/typeRoles.test.ts::every weight is 400, 500 or 600; frontend/src/styles/typeRoles.test.ts::the roles run 11 to 24 px; frontend/e2e/smoke.spec.ts::appearance: theme, accent, text size, chart backgrounds with an image, heatmap; kept on reload; frontend/e2e/interface.spec.ts::at 375 px, Comfortable and 140% text, Settings still fits: nothing sticks out sideways

### ‏Phase UX, ‏UX11 (מסכים קטנים וגריד הגרפים)
217. **[ממשק]** ‏[UX11] ברוחב של 1024 עד 1099 פיקסלים: ה-watchlist מעוגן לצד הגרף ולא צף מעליו, ברוחב 280 לכל היותר. לגרור את הקצה שלו: הוא זז מיד, בלי קפיצה. מתחת ל-1024 הוא צף מעל הגרף, כמו קודם.
   **נסגר (בדיקה):** frontend/e2e/multichart.spec.ts::at 1024 to 1099 px the side panel is docked, 280 px wide, beside the chart; frontend/e2e/sidepanel.spec.ts::at 1920 px wide is half the window; under 1100 px no Widen, no split; frontend/src/components/ResizeHandle.test.tsx::drags from the width on screen when the layout caps the stored one; frontend/e2e/demo-ut.spec.ts::1485 | At 960: no Show names, the panel floats over the chart, no sideways scroll; frontend/e2e/shell.spec.ts::a learn page narrows the chart on a wide window and lies over it on a narrow one

### ‏Phase ES, ‏ES0 עד ES6 (הטבות מניות לעובדים): מסלול אחד של עובד אחד, מההתחלה ועד הסוף
235. **[ממשק]** ‏[ES5] ‏Planner → Market: ‏Ticker 1 ‏aapl, לסמן "Add the Equity tab’s sales as deposits" ולהריץ. מופיעה הטבלה **Deposits from the Equity tab** (כמו הצילום במדריך), וברשימת האזהרות יש "Not verified: the Equity tab's deposits are taxed by section 102 rules…". ה-Deposited וה-Net value גדלים. ב-Withdraw מתוכנית ה-Market ההון בהתחלה גדול יותר מאשר בלי הסימון, ואותה אזהרה מופיעה גם שם וגם ב-Two phases.
   **נסגר (בדיקה):** frontend/src/planner/PlannerMarket.test.tsx::adds the Equity tab’s sales as deposits on request, and lists them (ES5); backend/tests/api/test_planner_market_equity.py::test_the_proceeds_are_deposits_on_their_days; backend/tests/api/test_planner_market_equity.py::test_withdraw_starts_from_the_plan_with_the_proceeds; backend/tests/api/test_planner_market_equity.py::test_the_equity_tab_s_notes_reach_both_phases; frontend/e2e/demo-es.spec.ts::2213 | Planner › Equity: every tax rule was read in an official document, so nothing says “Not verified”

### יציאות ושעון הסשן (‏DT3, ‏DT2)
532. **[ממשק]** ‏[DT3] על AAPL ‏1D, ‏Trade plan, טאב Plan, החלק **Exit rules**: ‏Stop rule = Manual ("The stop and target as drawn"), והמספרים של Chances כמו לפני DT. ‏**% from the entry** ‏1% ו-2R: הסטופ והיעד על ה-tick, ובדיקת ה-spread ("… a stop at … or beyond passes" או "Spread floor not checked: …"). ‏**Apply to the drawing** מזיז פעם אחת בלבד.
   **נסגר (בדיקה):** frontend/src/components/TradePlanPanel.test.tsx::asks nothing new without the session clock or a rule (DT2/DT3 regression); backend/tests/api/test_session_clock.py::test_the_clock_off_is_the_plan_as_before; backend/tests/unit/analysis/test_session_clock.py::test_percent_and_price_on_the_tick; frontend/src/components/TradePlanPanel.test.tsx::applies a % stop and its R target to the drawing once; backend/tests/api/test_session_clock.py::test_the_spread_floor_is_not_checked_without_a_table; frontend/e2e/desk.spec.ts::DT14: one trade on the Desk, from the scan to the journal

### ההיסטוריה של ה-setup (‏DT1)
545. **[ממשק]** ‏[DT16] ב-History, ‏"N firings could not enter" כבר לא סופר את הנר של הציור עצמו (בדרך כלל 0).
   **נסגר (בדיקה):** backend/tests/api/test_setup_history.py::test_the_firing_on_the_drawings_own_bar_is_not_skipped

### הסיכוי המכויל (‏DT11)
546. **[ממשק]** ‏[DT11] טאב **Odds**, ‏Run: אחוז אחד "P(target before stop), calibrated", ‏Badge "Beats the constant" או "Does not beat the constant" (ואז הכיתוב אומר שזה ה-base rate, לא edge), ‏Brier מול constant ב-3 ספרות, ‏Break-even, before costs.
   **נסגר (בדיקה):** frontend/e2e/drawings.spec.ts::DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why; frontend/src/components/OddsPanel.test.tsx::shows a model that does not beat the constant as such, with every Brier; frontend/src/components/oddsView.test.ts::reads a model that beats the constant, and one that does not; backend/tests/api/test_odds.py::test_daily_odds_on_a_random_walk

### "למה" ומה היה משנה (‏DT12)
563. **[ממשק]** ‏[DT12] **What would change the decision**: ה-log-odds שבהם p פוגש את ה-break-even, טבלת **Input, the rest held**, וחיפוש על הנר האחרון: ‏Close בטווח ±4σ√h עד tick ו-Wicks times k מ-0 עד 4 ("between X and Y" או "None in the range"), "Each is searched alone".
   **נסגר (בדיקה):** frontend/src/components/whyView.test.ts::states the log-odds that meets the break-even, and the map; frontend/src/components/OddsWhy.test.tsx::shows what would change it, and none with no number; backend/tests/api/test_why.py::test_the_search_flips_on_the_moved_bar; frontend/e2e/drawings.spec.ts::DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why

### יומן ההחלטות (‏DT13)
570. **[ממשק]** ‏[DT13] ב-Size & check, **Record decision** על ציור שהכניסה שלו בנר הסגור האחרון: ‏"DT11’s probability: …, frozen with the decision" (ציור על נר מוקדם יותר: ‏"none (the drawing’s entry is not the last closed bar)", ‏DT16); הכפתורים כבויים עד אחוז שלם 1–99. ‏65 ו-**Record as entered**: "Recorded as entered, AAPL at your 65.00%: see the Journal tab". הזזת ה-target: ‏DT11 "none (the drawing changed since the Odds Run)". ב-Replay או בגרף שניות: כבוי עם הסבר.
   **נסגר (בדיקה):** frontend/src/components/RecordDecision.test.tsx::records with DT11’s last Run on the same drawing and bar; frontend/e2e/drawings.spec.ts::DT13: a decision recorded in Check, with the Odds Run, in the Journal; frontend/src/components/RecordDecision.test.tsx::asks for the user’s probability before it records; frontend/src/components/journalView.test.ts::freezes DT11 only on the very drawing and bar it ran on; frontend/src/components/RecordDecision.test.tsx::records nothing on a seconds chart

### מסלול Phase DEF: הדמו המשותף (‏DEF0 עד DEF11, ‏ADR 0119 עד 0141; ‏0140 הוא של DT16), לפי סדר הסעיפים ב-Settings
589. **[ממשק]** ‏[DEF3] בלי שינוי, הכול מתנהג כמו לפני Phase DEF: הגרף בפתיחה, הסשן האחרון חוזר, הודעות נשארות 5 שניות, אין צלילים.
   **נסגר (בדיקה):** backend/tests/api/test_settings.py::test_the_interface_defaults_are_todays; frontend/src/store/generalSettings.test.ts::opens on the start view and tabs, or the last visit’s; frontend/src/store/notify.test.ts::a sound only when its switch is on; frontend/src/components/Toast.test.tsx::stays Settings › General’s time; one with Undo at least 5 s (DEF3)
590. **[ממשק]** ‏[DEF3] ‏**Start-up view** = Markets: לסגור את הדפדפן ולפתוח את `http://localhost:5173/` (בלי `#`): נפתח Markets. כתובת עם `#/chart` עדיין פותחת את הגרף (כתובת תמיד מנצחת). שינוי ההגדרה עצמו לא מזיז את המסך שמאחורי הדיאלוג. ‏**Planner opens on** = Last tab: ה-Planner נפתח על הטאב האחרון שהיה פתוח. להחזיר את Start-up view ל-Chart.
   **נסגר (בדיקה):** frontend/e2e/interface.spec.ts::General: the start-up view and the start-up chart; an address still wins; frontend/src/store/startPlace.test.ts::the user’s own edits in Settings never move the app; frontend/src/store/generalSettings.test.ts::opens on the start view and tabs, or the last visit’s; frontend/src/components/SettingsDialog.test.tsx::General sets where the app opens, the start-up chart, messages, sounds and notifications
599. **[ממשק]** ‏[DEF4] מתחת ל-Candles, ‏Last price line ו-Volume: ‏**Grid lines**, ‏**Crosshair**, ‏**Legend values**, ‏**Bars at opening** (150), ‏**Right margin (bars)** (5), ‏**Session breaks** ו-**Countdown** (שניהם כבויים); אחריהם **Grid of charts**, ‏**New chart** ו-**Default chart** ("No default chart"). בלי שינוי, הגרף נראה כמו לפני Phase DEF.
   **נסגר (בדיקה):** frontend/src/components/ChartSettings.test.tsx::shows today’s look, and each change applies at once; frontend/src/components/ChartSettings.test.tsx::refuses a value out of its limits; frontend/src/components/ChartSettings.test.tsx::Save as default chart keeps the active chart, editable here; Undo takes it back; backend/tests/api/test_settings.py::test_a_v3_document_without_the_chart_defaults_reads_today
635. **[ממשק]** ‏[DEF6] בטאב Strategy לבחור את "Example: MA 20/50 cross with the weekly trend" על AAPL ‏1D, ובאזור Backtest ללחוץ **Reset to app default** ("Back to the app’s default."). ‏**Run backtest**: להעתיק את ה-Sharpe מטאב Performance. מתחת לתוצאות אין שורה "computed with".
   **נסגר (הוסר):** מאז BT1 מזומן פנוי מרוויח 2%, וריצת ברירת המחדל מראה על זה שורה. frontend/e2e/calculations-settings.spec.ts::a calculation setting moves new runs only, and app.db keeps it; frontend/src/components/calcText.test.ts::names the interest on idle cash instead of the rate it measures by (BT1); frontend/e2e/demo-bt.spec.ts::2091 | A backtest earns it while it is out of the market, and its Sharpe reads the return above it; frontend/e2e/calculations-settings.spec.ts::the Strategy form follows Settings › Backtests until a cost is typed; Reset follows again
646. **[ממשק]** ‏[DEF8] טאב **Planner → Compare**: ‏Worlds, ‏Seed ו-Block של Simulate מראים את מה שב-Settings. לשנות ב-Settings את Seed ל-7: השדה הופך ל-7 בלי רענון. להקליד ב-Compare ‏Seed 3: שינוי נוסף ב-Settings כבר לא נוגע בו. ‏**Simulate**: הכותרת "Simulation: 1,000 worlds, block bootstrap, seed 3".
   **נסגר (בדיקה):** frontend/e2e/planner-settings.spec.ts::Compare follows Settings › Planner until a value is typed; the buttons write it; frontend/src/store/plannerFollow.test.ts::moves every form’s fields that follow it; frontend/src/planner/PlannerSimulation.test.tsx::names the seed the worlds were drawn with; frontend/e2e/planner.spec.ts::planner: a simulation of the comparison, its distribution and the handles a and b
652. **[ממשק]** ‏[DEF9] טאב **Planner → Equity**: השדות מראים את מה שב-Settings. ‏Credit points = 3 ב-Settings: השדה בטאב הופך ל-3 בלי רענון. להקליד בטאב 4: שינוי נוסף ב-Settings כבר לא נוגע בו. ‏**Reset inputs**: כל השדות חוזרים לערכי Settings, המניות, המשכורת והחיסכון נשארים, ו-toast "Inputs reset" עם **Undo**.
   **הערת OP3:** הבדיקות מאמתות ש-**Reset inputs** מאפס את ה-salary ל-0, ולא משאיר אותו: אחד מהשניים שגוי.
   **נסגר (בדיקה):** frontend/e2e/equity-settings.spec.ts::the Equity tab follows Settings › Equity until a value is typed; the buttons write it; frontend/src/planner/PlannerEquity.test.tsx::Reset inputs puts Settings’ values back, with Undo; frontend/src/store/equityFollow.test.ts::Reset inputs puts every field on Settings, keeps the stocks; Undo puts them back
655. **[ממשק]** ‏[DEF9] ‏Display: ‏Worlds values first = Nominal: תוצאת Worlds חדשה נפתחת על Nominal. לבטל את Show the concentration line: הקו של 10% נעלם. ‏Equity opens on = RSU: הטאב נפתח על RSU; ‏The last one shown זוכר את האחרון. ‏A new Market plan adds the Equity sales = on, ואז Reset inputs ב-Market: ‏"Add the Equity tab’s sales as deposits" מסומן.
   **נסגר (בדיקה):** frontend/src/planner/PlannerEquityWorlds.test.tsx::shows Settings’ values first and its concentration line, or none; frontend/src/planner/PlannerEquity.test.tsx::opens on Settings’ view, or on the last one shown; frontend/src/store/equityFollow.test.ts::a new plan adds the Equity sales when Settings says so; frontend/src/planner/PlannerMarket.test.tsx::adds the Equity tab’s sales as deposits on request, and lists them (ES5)
669. **[ממשק]** ‏[DEF10] ‏Drawing tools (‏Magnet, ‏Stay in drawing mode), ‏Favourite indicators, ‏My indicators ו-My drawing tools. בלי שום דבר שמור, כל רשימה כותבת איפה מתחילים. המועדפים וה-Magnet שהיו בדפדפן לפני DEF10 מופיעים כאן (עברו פעם אחת ל-`app.db`).
   **נסגר (בדיקה):** frontend/src/components/SettingsDialog.test.tsx::Indicators & drawings: tool options, my indicators and drawing tools, edit and delete (DEF10); frontend/src/store/settingsSync.test.ts::moves the favourites and tool options this browser kept before DEF10 in once; frontend/e2e/my-tools-defaults.spec.ts::an indicator: Save as my default, a new one opens with it; a saved layout keeps its own
672. **[ממשק]** ‏[DEF10] ‏Trend line, לחיצה כפולה, ‏Line width 3 ו-Line style ‏Dashed, ואז **Save as my default** מתחת ל-Style: ה-Trend line הבא עבה ומקווקו, והראשון לא זז. ‏Rectangle בלי מילוי ו-Text בגודל 24 עובדים אותו דבר. ‏**Reset to app default** בפאנל: הציור חוזר למראה של האפליקציה, ו-Undo מחזיר גם אותו וגם את ברירת המחדל שלי.
   **נסגר (בדיקה):** frontend/e2e/my-tools-defaults.spec.ts::a drawing: Save as my default, the next one of that tool takes its look; frontend/src/components/myIndicatorDefaults.test.ts::a new drawing takes its tool’s my default, else the app’s; frontend/src/components/DrawingSettingsPanel.test.tsx::saves its look as the tool’s my default; Reset puts the app’s back, with Undo (DEF10)
673. **[ממשק]** ‏[DEF10] ‏Magnet ו-Stay in drawing mode משתנים יחד ב-Settings ובסרגל הציור. ‏**Reset section** מחזיר אותם לכבוי, ומשאיר את המועדפים ואת ברירות המחדל שלי.
   **נסגר (בדיקה):** frontend/src/components/SettingsDialog.test.tsx::Indicators & drawings: tool options, my indicators and drawing tools, edit and delete (DEF10); frontend/src/App.test.tsx::toggles magnet mode
674. **[ממשק]** ‏[DEF0] סרגל הצד → **Risk**: ‏Side = Short ו-Confidence = 95%, ‏**Save as my default**: ‏"Saved as my default; also in Settings › My defaults.". רענון: ‏Risk נפתח על Short ו-95%. ב-**My defaults** מופיע "Risk tab" עם Position, ‏Side ו-Confidence; ‏Position = 20,000 שם, ו-Risk נפתח על 20,000.
   **נסגר (בדיקה):** frontend/src/components/MyDefaultButtons.test.tsx::opens on the app’s defaults, saves the form, and opens on mine next time; frontend/e2e/shell.spec.ts::Save as my default on Risk is kept in app.db and listed in Settings (DEF0); frontend/src/components/SettingsDialog.test.tsx::My defaults lists what was saved, edits it and deletes it with Undo; frontend/src/components/MyDefaultButtons.test.tsx::follows my default when it arrives after the tab opened (from the server, from Settings)

### מסלול DT17: הפתוחים של סקירת DT16 (‏ADR 0144)
712. **[ממשק]** ‏[DT17] על AAPL ‏1D, ‏Trade plan › Odds, ‏Run: בכרטיס שורה חדשה **Skill, lower bound**. ‏Badge אחד משלושה: ‏**Beats the constant** (רק כשהגבול התחתון מעל 0), ‏**Cannot tell yet** (טוב יותר על הנרות שנבדקו, אבל לא בטוח; הכיתוב אומר "not surely") או **Does not beat the constant**.
   **נסגר (בדיקה):** frontend/src/components/oddsView.test.ts::cannot tell when the model is better on the scored bars but not surely (DT17, D12); frontend/src/components/oddsView.test.ts::reads a model that beats the constant, and one that does not; frontend/e2e/drawings.spec.ts::DT11, DT12: the Odds tab shows a model that does not beat the constant, its ranges and why; backend/tests/unit/test_odds.py::test_a_strong_model_beats_the_constant_and_noise_does_not

### הדירוג (‏QB8)
900. **[ממשק]** ‏[QB8] ‏Agents › **Ranking**: ‏**Shown only**, ‏**Recompute** (עם Cancel), ו-"Computed X ago on the bars to <date>". אין בשום מקום buy.
   **נסגר (בדיקה):** frontend/e2e/agents.spec.ts::QB8: the ranking runs as a job and says why its board is empty; frontend/src/agents/Ranking.test.tsx::shows the tests, the board with its limits and the forward record

### האינדיקטורים (‏QB6)
909. **[ממשק]** ‏[QB6] ‏**RVOL** בגרף 5m: בר של פתיחה מול הפתיחות של 20 הימים הקודמים. ‏**Anchored VWAP**: הכלי בסרגל הציור, לחיצה על נר, ‏Esc מבטל; ‏**Pick on chart** בהגדרות מזיז את אותו AVWAP.
   **נסגר (בדיקה):** backend/tests/golden/test_golden_qb6.py::test_rvol_on_hourly_bars_matches_golden_model; frontend/e2e/avwap.spec.ts::the Anchored VWAP tool anchors at a bar, Pick on chart moves it, Esc cancels

### הסגירה (‏QB9)
912. **[ממשק]** ‏[QB9] הספרות: בכל הטאבים של QB, כל מספר עם 2 ספרות לכל היותר, חוץ מ-p, ‏q ו-R² (שלוש).
   **נסגר (בדיקה):** frontend/e2e/digits.spec.ts::Markets, Sectors, a day, a symbol and the wall show at most 2 decimals; frontend/e2e/digits.spec.ts::the Planner and the Agents show at most 2 decimals; frontend/src/research/EtfLabTab.test.tsx::sends the set and the limits, and says in words who beats 1/N and the ETF
933. **[ממשק]** ‏[QB10] ‏Sectors › **Residuals**: ביום שבו ל-SPY אין נר, הקו המצטבר של המניה מדלג על היום וממשיך משם, בלי לקפוץ לאפס (‏QB-D12).
   **נסגר (בדיקה):** backend/tests/api/test_residuals.py::test_a_day_without_a_residual_is_a_gap_the_sum_carries_on_after; backend/tests/api/test_residuals.py::test_one_stocks_s_score_and_cumulative_residual
937. **[ממשק]** ‏[QB10] גרף יומי של **BTC-USD** עם **Rolling Beta** ו-Benchmark = SPY: יש קו (קודם לא היה). בסופי שבוע אין ערך. אותו דבר ב-**TA35.TA** מול SPY, ובגרף שבועי, גם בשבוע שמתחיל בחג ביום שני (‏QB-D11).
   **נסגר (בדיקה):** backend/tests/api/test_residuals.py::test_a_crypto_reads_spy_on_its_trading_days_from_any_start; backend/tests/golden/test_golden_common_bars.py::test_beta_correlation_and_rs_on_common_bars_match_golden_model; backend/tests/unit/indicators/test_common_bars.py::test_a_week_is_its_iso_week_whatever_its_first_trading_day; frontend/e2e/classic-indicators.spec.ts::Beta says why it has no line: no automatic benchmark, or one that did not load

### ‏Chart
997. **[ממשק]** ‏[LP7] ‏AAPL, ‏**100** בסרגל התחתון: הנר הגלוי הראשון הוא 100. ‏Compare עם SPY: הסולם נשאר 100, ושני הקווים מתחילים ב-100. ‏Chart type › **Baseline**: ירוק מעל ה-close של הנר הגלוי הראשון ואדום מתחתיו. לשמור layout ולרענן: שניהם חוזרים.
   **נסגר (בדיקה):** frontend/src/chart/ChartEngine.test.ts::maps scale modes and auto-fit to the right price scale; frontend/e2e/pairs.spec.ts::Indexed to 100 stays on when a symbol is compared; frontend/src/chart/ChartEngine.test.ts::draws Baseline around the first visible bar's line value, moved as the view scrolls; frontend/src/store/layoutSync.test.ts::round trips Baseline and the indexed scale, and an unknown value reads as the default; frontend/e2e/pairs.spec.ts::Baseline draws the close around the first visible bar

### ‏Screener
1008. **[ממשק]** ‏[LP9] ‏**any of these (OR)** ו-**an odd number of these (XOR)**; ‏**Add group**. שורה של **EMA** 20 ב-**1W (closed bars)**: עמודה **EMA 20 (1W)**.
   **נסגר (בדיקה):** backend/tests/unit/analysis/test_screen.py::test_and_or_xor; frontend/src/screener/ScreenerPage.test.tsx::builds groups of rows and runs them, then sorts, opens a chart and adds to the watchlist; frontend/src/screener/ScreenerPage.test.tsx::numbers each indicator once and reads its filters back; backend/tests/api/test_screens.py::test_a_longer_interval_is_the_calculators_last_value

### ‏Settings
1021. **[ממשק]** ‏[LP2] ‏Chart › **Markers on the bars**: ביטול סוג מוריד את הסימונים שלו מכל הגרפים, ונשמר.
   **נסגר (בדיקה):** frontend/e2e/chart-marks.spec.ts::the next event past the last bar is a chip by the legend; Settings › Chart chooses them; frontend/src/components/useChartMarks.test.tsx::draws the paper accounts' only with their toggle, and nothing of a hidden group; backend/tests/api/test_settings.py::test_a_v3_document_without_the_chart_defaults_reads_today; frontend/e2e/chart-defaults.spec.ts::the look: a change reaches app.db at once and survives a cleared browser

### דפי Learn והמדריך
1024. **[ממשק]** ‏[LP11] דפי ה-Learn ‏**The events calendar**, ‏**An indicator from a longer interval**, ‏**The free screener** ו-**Synthetic symbols** ‏(‏"A pair: two symbols as one"): בכל אחד What it answers, ‏Formula, ‏Defaults, ‏Worked example, ‏How to read it, ‏Limits ו-Where it comes from. ב-**The decision journal** › **The lessons** דוגמה של 12 החלטות (Moved the stop: ‏p = 0.0350, ‏q = 0.0699, ‏worse).
   **הערת OP3:** בדף `docs/indicators/synthetic-symbols.md` אין סעיף Defaults.
   **נסגר (בדיקה):** backend/tests/unit/test_learn_pages.py::test_qb_and_lp_pages_have_their_sections_and_a_symbol_table_for_every_formula; backend/tests/unit/test_learn_pages.py::test_lp_pages_are_registered; backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula; backend/tests/unit/test_lp_learn_examples.py::test_the_lessons_worked_example

### מסלול Phase NT: הדמו המשותף (‏NT1 עד NT8, ‏ADR 0162 עד 0171), לפי סדר הזרימה: טלגרם, ‏watcher, ביטויים, הלוח, ה-follow-up, המחקר, הסוכן
1122. **[ממשק]** ‏[NT3] בגרף של AAPL ‏(1D) › ‏Indicators › ‏**Expression**: ‏pane חדש עם `close`. לכתוב `rsi(14) - 50` ולצאת מהשדה: הקו מתחלף. ‏`close > hour` נותן שגיאה עם מספר עמודה ("hour" רק לנרות תוך-יומיים), והגרף לא משתנה. ‏**Expression (on price)** עם `(high + low) / 2` מצויר על המחיר.
   **נסגר (בדיקה):** frontend/e2e/demo-lk.spec.ts::1726 | RSI under 45, and then the close crosses its SMA 20 within 10 bars: 1 on the bars it is true; frontend/src/components/ExpressionField.test.tsx::says where the backend found the mistake; backend/tests/api/test_expressions.py::test_the_check_gives_the_kind_and_the_look_back_or_where_it_is_wrong; frontend/src/components/ExpressionParam.test.tsx::does not set a text the check refuses, even without a saved name; frontend/e2e/demo-lk.spec.ts::1823 | On the price: 5% under the highest high since the close last went over its SMA 50; backend/tests/golden/test_golden_expr_indicator.py::test_the_line_against_its_scalar_loop
1128. **[ממשק]** ‏[NT6] הקלקה על ה-State פותחת את **Conditions** (השורה המכריעה מודגשת; ‏Sector ו-Regime בשם). הקלקה על ה-Symbol פותחת את הגרף ב-interval של ה-watcher. ‏**Pause** בשורה: ‏Paused, ו-**Resume** חוזר בלי לירות על מה שפספס.
   **נסגר (בדיקה):** frontend/e2e/demo-lk.spec.ts::1755 | Its row opened: the expression, how many of its parts hold, each distance, and which blocks; backend/tests/unit/test_board.py::test_a_sector_or_a_regime_row_reads_as_names; frontend/src/board/WatchBoard.test.tsx::pauses and mutes one row, and opens its symbol with the watcher’s indicators; frontend/e2e/board.spec.ts::NT6: the Watch board shows a watcher’s row live; it pauses, mutes and opens the chart; backend/tests/api/test_board_api.py::test_a_paused_row_is_not_checked_and_resumes_without_firing
1141. **[ממשק]** ‏[NT7] ‏Set = The trading universe, ‏Long, ‏Candidates = 300, ‏**Run the agent**: פס התקדמות עם Cancel, ושאר המסכים עובדים. ‏**The last run**: ‏Space, ‏Symbols, ‏Holdout ("…the last 30% of the bars; 1 run looked at it", ביחיד), ‏Candidates, וטבלת **The other finalists** עם Why not. ריצה חוזרת: ‏"2 runs looked at it", אותו תאריך, ו-"ever tried" גדל.
   **נסגר (בדיקה):** frontend/e2e/agent.spec.ts::NT7: the agent runs on two symbols, shows its run, and a second run stops; backend/tests/api/test_agent.py::test_the_screen_does_not_wait_for_the_worker_and_stop_ends_the_run; frontend/src/research/AgentTab.test.tsx::runs the agent on symbols with the templates asked and shows the run; backend/tests/api/test_agent.py::test_a_run_counts_every_candidate_and_each_look_at_the_holdout; backend/tests/api/test_agent.py::test_the_holdout_keeps_its_first_day_on_a_set_side_and_horizon
1144. **[ממשק]** ‏[NT7] הצעה (אם יש; רוב הריצות לא מציעות כלום, וזו התשובה הכנה): כרטיס עם **Discovery and holdout**, ‏**Holdout tests**, ‏**Double costs**, ‏**Stability**, ‏**The follow-up**, ‏**Chosen from** ו-**Why this may be luck** (‏"1 run has looked at this holdout" ביחיד). ‏**Approve**: ‏toast "Created watcher: Agent: …", ו-**Dismiss** בכרטיס אחר: ‏"Dismissed (still counted)" תחת Show = All. הצעה על שני סימבולים מוקלדים: ‏Approve נדחה.
   **נסגר (בדיקה):** frontend/src/research/AgentTab.test.tsx::shows a proposal with its discovery and holdout side by side, and approves it; backend/tests/api/test_agent.py::test_the_luck_lines_count_one_run_in_the_singular; frontend/src/research/AgentTab.test.tsx::hides decided proposals unless asked, and keeps a flagged one in sight; backend/tests/api/test_agent.py::test_approve_makes_a_watcher_linked_to_the_holdout_and_dismiss_keeps_the_proposal

### ‏הגרף והאינדיקטורים
1492. **[ממשק]** ‏[XY5] כללים, התראות ו-Replay: ב-Strategy (או ב-screener), בבחירת צד של כלל, ל-Ichimoku יש Conversion line, ‏Base line, ‏Leading span A ו-B, ‏Cloud A ו-Cloud B (under the bar), ואין Lagging span. ב-Expression, ‏`close > ichimoku().chikou` מסורב עם "is drawn left of its bar: a rule cannot read it", ו-`close > max(ichimoku().cloud_a, ichimoku().cloud_b)` מתקבל. ב-**Create alert** › ‏Watch מופיעים רק Conversion line, ‏Base line, ‏Cloud A ו-Cloud B. ‏Replay על AAPL עם Ichimoku: ה-Lagging span נגמר 25 נרות לפני הסמן, והענן קדימה מתחיל בסמן וזז איתו צעד אחרי צעד, בלי מחיר שה-replay עוד לא הגיע אליו.
   **נסגר (בדיקה):** frontend/src/components/OperandPicker.test.tsx::does not offer an output that rules cannot read (the lagging span); backend/tests/api/test_xy5.py::test_the_listing_marks_the_lagging_span_unreadable; backend/tests/unit/indicators/test_xy5.py::test_the_lagging_span_is_not_readable_by_a_rule; frontend/src/components/AlertDialog.test.tsx::offers Ichimoku at its own bar: not the spans drawn off it, not the lagging span; frontend/src/components/Indicators.test.tsx::XY5: a replay cuts each output at the cursor before moving it back or ahead

### ‏ה-watchlist והיומן
1494. **[ממשק]** ‏[XY4] לחיצה על הכותרת **ATR%** ממיינת מהקטן לגדול בתוך כל סקציה (▲), לחיצה שנייה מהגדול לקטן (▼), סימול בלי ערך תמיד בסוף, ולחיצה שלישית מחזירה את הסדר הידני. בזמן מיון גרירה לא מזיזה שורה, ואחרי ביטול המיון גוררים כרגיל. ‏F5: העמודות והמיון נשמרו. ל-watchlist אחר (‏Sectors) יש עמודות משלו, והבחירה של הראשון נשארת. ‏**Reset columns** מחזיר את ה-4 הרגילות.
   **נסגר (בדיקה):** frontend/src/components/ColumnsMenu.test.tsx::sorts within each section, an empty value last either way, then back to the list; frontend/e2e/watchlist-columns.spec.ts::XY4: columns picked from the header, one request for the list, sorted and kept; frontend/src/components/Watchlist.test.tsx::edits the list: drag to reorder, right-click to remove, + to add; each change is saved; backend/tests/api/test_xy4.py::test_the_view_is_kept_per_list_and_by_a_save_of_the_sections; frontend/src/components/ColumnsMenu.test.tsx::picks columns from the header, the menu staying open, and saves them with the list

### ‏Backtest: ריצות שמורות, השוואה, דוח, סיכון לאורך זמן
1497. **[ממשק]** ‏[XY1] ‏Strategy › Example: MA 20/50 cross with the weekly trend על AAPL ב-1D, ‏Capital ‏40000, ‏**Run backtest**. ב-**Overview**, ברצועת ה-drawdown, חמש התקופות העמוקות מוצללות באדום חלש (ריחוף: "−12.34% from 03/01/2022 to 15/08/2023", או "to now"). בטאב **Risk over time**: טבלאות Strategy ו-Buy & hold, עד 5 שורות, הכי עמוקה ראשונה, עם Start, ‏Trough, ‏Recovery (‏"not yet"), ‏Depth באדום, ‏Down, ‏To recover ו-Total בימי מסחר (ריחוף: "N calendar days"). ה-Depth של השורה הראשונה שווה ל-Max drawdown בטאב Performance.
   **נסגר (בדיקה):** frontend/src/components/BacktestPanel.test.tsx::lists the deepest periods under water and marks them on the strip; frontend/e2e/strategy.spec.ts::Strategy tab: a profile, an example and a Python file, their signals, save and reload; backend/tests/api/test_backtest_report.py::test_the_deepest_period_is_the_runs_max_drawdown
1498. **[ממשק]** ‏[XY2] שוב AAPL ‏1D עם Capital ‏80000 ו-**Run backtest**. ברשימה **Saved runs** שתי הריצות בראש, החדשה למעלה, כל אחת עם שם האסטרטגיה, ‏AAPL 1D, התאריכים, ‏Return מול Buy & hold ותאריך הריצה. ‏F5: הן עדיין שם, ואותה ריצה בדיוק לא נשמרת פעמיים. ‏**Keep** על ריצת ה-40000: שדה עם שם האסטרטגיה, לכתוב "Forty", ‏Enter: היא בראש עם "· kept". ‏**Open**: בכותרת הפאנל "Saved run · AAPL · 1D · ...", בלי ריצה חדשה ברשימה ובלי trial שנספר. ‏Replay על AAPL ב-1D בזמן שהיא פתוחה: הפאנל נשאר על הריצה השמורה.
   **נסגר (בדיקה):** frontend/e2e/saved-runs.spec.ts::XY2 and XY3: every run saved, kept, reopened, two compared, one printed on A4; frontend/src/components/SavedRuns.test.tsx::lists the kept runs first, with their returns against buy-and-hold; backend/tests/api/test_backtest_runs.py::test_the_same_run_again_is_one_row_and_a_replay_is_none; frontend/src/components/BacktestPanel.test.tsx::opens a saved run as it was, without running it again; frontend/src/components/BacktestPanel.test.tsx::is not cut by a replay of its bars: that would run it again on today’s bars
1500. **[ממשק]** ‏[XY1] בטאב Risk over time, מתחת לטבלאות, ‏**Rolling window** עם 63 (ברירת מחדל), ‏126 ו-252, ושלושה גרפים: Sharpe (האסטרטגיה בכחול, ‏buy-and-hold מקווקו, קו 0), ‏volatility (שניהם) ו-beta (רק האסטרטגיה, קו 1), עם הערך האחרון בכותרת; ‏252 מחליק את הקווים. ‏Settings › Calculations › Risk-free rate ‏4, ‏Esc, ‏Run backtest שוב: ה-Sharpe המתגלגל יורד מעט וה-beta לא זז. להחזיר ל-0.
   **נסגר (בדיקה):** frontend/e2e/strategy.spec.ts::Strategy tab: a profile, an example and a Python file, their signals, save and reload; frontend/src/components/BacktestPanel.test.tsx::draws the rolling Sharpe, volatility and beta of the window chosen; backend/tests/api/test_backtest_report.py::test_the_rolling_statistics_follow_settings_calculations; backend/tests/unit/test_backtest_report.py::test_the_learn_pages_worked_example; frontend/e2e/calculations-settings.spec.ts::a calculation setting moves new runs only, and app.db keeps it
1501. **[ממשק]** ‏[XY1] פרופיל Swing (‏1h): הגרפים מתגלגלים על ימים (צריך לפחות 63 ימי מסחר). ‏Long-term עם 1W: הטבלאות מופיעות, ובמקום הגרפים "Weekly and monthly bars have no sessions to roll over.". ‏**Download CSV** בטאב Risk over time: ‏`AAPL_1D_drawdowns_..._YYYY-MM-DD.csv` עם עמודה `series` (‏strategy / buy_and_hold), כל העמודות וימי הלוח, וה-depth בדיוק מלא. ב-Agents, ה-Rolling Sharpe של חשבון נייר נראה בדיוק כמו קודם.
   **נסגר (בדיקה):** backend/tests/api/test_backtest_report.py::test_an_hourly_run_rolls_over_sessions; frontend/src/components/BacktestPanel.test.tsx::says weekly and monthly bars have no sessions to roll over; backend/tests/api/test_backtest_report.py::test_a_weekly_run_has_periods_but_no_rolling; frontend/src/components/BacktestPanel.test.tsx::lists the deepest periods under water and marks them on the strip; backend/tests/api/test_xy1_unchanged.py::test_agents_rolling_sharpe_is_as_before

### ‏חיפוש נייר תל אביבי
1522. **[ממשק]** ‏[XY11b] להוסיף שוב. ב-Symbol search, ‏`ESLT` בקבוצה **Added**, ובתחתית **Remove ESLT.TA**: כשהוא פתוח בגרף "ESLT.TA is open on the chart: open another symbol first"; על AAPL ‏"ESLT.TA is used by the watchlist “…”: remove it from them first". ב-Settings › Data › Backfill השורה של ESLT.TA נטענת, וה-Screener על כל ה-universe, ‏Relations והאפשרויות של benchmark לא מכילים אותו. אחר כך קליק ימני › Remove ESLT.TA from the watchlist ו-**Remove ESLT.TA**: ‏"Removed ESLT.TA from the universe", עם Undo שמוסיף אותו שוב (קורא שוב מ-Yahoo).
   **נסגר (בדיקה):** frontend/e2e/tase.spec.ts::an added share is removed from the symbol search, refused while the chart or a watchlist holds it; backend/tests/api/test_added_symbols.py::test_the_backfill_downloads_an_added_symbol; backend/tests/api/test_added_symbols.py::test_no_existing_result_moves_with_a_symbol_added; frontend/src/components/TaseSearchDialog.test.tsx::is offered for an added symbol only, and undone by adding it again

### ‏התיק האמיתי (Portfolio)
1523. **[ממשק]** ‏[XY12] ‏More tabs › **Portfolio** (או Alt+Shift+9, או **Open portfolio** בפלטה): הכותרת עם התג **Real**, ובלי חשבון "add an account, then type its transactions" ו-**Import CSV** כבוי. ‏**Add account**: ‏`Brokerage`, סוג Brokerage, מטבע ILS; הוא נבחר מיד במסנן **Account**, וחשבון שני באותו שם נדחה ("An account named Brokerage exists").
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::the page by its keys, one name an account, a closed day, and a buy a sell rests on; frontend/e2e/portfolio.spec.ts::an account and its trades make holdings at their first-in-first-out cost; frontend/src/portfolio/PortfolioPage.test.tsx::asks for an account first when there is none; frontend/e2e/guideWalk.ts::every control is in the user guide, and every guide entry is a control; backend/tests/api/test_ledger.py::test_accounts_are_added_listed_refused_twice_and_deleted
1524. **[ממשק]** ‏[XY12] ‏**Add transaction**, הכול ב-USD על AAPL: ‏Buy ב-05/01/2026, ‏Units 10, ‏Price per unit 100, ‏Commission 5; ‏Buy ב-06/01/2026, ‏Units 5, ‏Total amount 600; ‏Sell ב-07/01/2026, ‏Units 12, ‏Price per unit 130, ‏Commission 3. ב-**Holdings**: ‏3.00 יחידות, ממוצע $120.00, עלות $360.00 (‏FIFO: כל ה-lot הראשון ו-2 מהשני), ועמודת השקלים לפי השער היציג של 06/01/2026. ב-**Cash and balances**: ‏Cash in USD ‏−$48.00. מכירה של 4 נדחית בטופס ("more than the 3 held"), ומחיקת הקנייה השנייה נדחית ב-409 עם מספר המכירה. קנייה בשבת 03/01/2026 נשמרת עם התג **Closed** (ריחוף: "AAPL's exchange was closed on 2026-01-03"); למחוק אותה (toast עם **Undo** שמחזיר; למחוק שוב).
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::the page by its keys, one name an account, a closed day, and a buy a sell rests on; frontend/e2e/portfolio.spec.ts::an account and its trades make holdings at their first-in-first-out cost; backend/tests/api/test_ledger.py::test_an_oversell_is_a_422_and_deleting_the_buy_it_rests_on_a_409; backend/tests/api/test_ledger.py::test_a_trade_on_a_closed_day_is_kept_with_a_warning; frontend/src/portfolio/PortfolioPage.test.tsx::deletes a transaction with an Undo that adds it again
1525. **[ממשק]** ‏[XY12] סוגים אחרים: ‏Dividend עם Gross dividend ו-Tax withheld (מס גבוה מהברוטו נדחה); ‏Tax paid שלילי הוא החזר; ‏Conversion עם Amount received in ILS; ‏Opening lot של TEVA.TA בשקלים נכנס כ-lot עם העלות שהוקלדה. סמל מחוץ ל-universe מסומן **No bars**.
   **נסגר (בדיקה):** frontend/src/portfolio/PortfolioPage.test.tsx::adds a transaction from the form with the fields its kind uses; backend/tests/unit/test_ledger_book.py::test_normalize_refuses_what_a_kind_needs_and_completes_a_trade; backend/tests/unit/test_ledger_book.py::test_cash_moves_by_kind_and_currency; frontend/src/portfolio/ledgerView.test.ts::sends only the fields a transaction's kind uses; backend/tests/api/test_ledger_performance.py::test_the_users_own_prices_value_a_symbol_with_no_bars; frontend/src/portfolio/PortfolioPage.test.tsx::is marked Real and shows the holdings and their cost through format
1527. **[ממשק]** ‏[XY12] ‏**Save mapping** בשם עם "/" (למשל `Leumi 2024/25`), ובקובץ הבא הוא נבחר מהרשימה. ‏**Import N rows** שומר רק את השורות התקינות, עם toast "Imported N rows, skipped M" ו-**Undo**. ‏**Imports** › **Undo import** מוחק את כל שורות היבוא בבת אחת, והטבלאות חוזרות בדיוק; אם מכירה מאוחרת נשענת על היבוא, הוא נדחה עם המספר שלה.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::a saved mapping reads the next file, and Undo import is refused once a sell rests on it; backend/tests/api/test_ledger.py::test_a_mapping_named_with_a_slash_is_saved_and_deleted; frontend/src/portfolio/PortfolioPage.test.tsx::imports a CSV: mapping, preview, save the mapping, import, and Undo the import; backend/tests/api/test_ledger.py::test_an_import_saves_its_valid_rows_and_its_undo_puts_back_exactly_the_state_before; backend/tests/api/test_ledger.py::test_undoing_an_import_a_later_sell_rests_on_is_a_409; frontend/e2e/portfolio.spec.ts::a CSV import is previewed, saved as one import and undone as one
1529. **[ממשק]** ‏[XY13] ‏**Portfolio views** › **Performance** (אחרי Holdings), עם Brokerage: הגרף **Value (ILS)** והקו **Put in**; בלי הפקדה, הקנייה הראשונה נספרת ככסף שהוכנס, עם האזהרה "cash below 0 (no deposit typed)". ‏**Currency** › **USD** מעביר לדולרים; ב-**ILS** נוספות **From the prices** ו-**From the dollar**, וסכומן שווה ל-**Profit** של השורה.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Performance: money put in with no deposit, the dollar’s part, a basket off and a check; backend/tests/unit/test_ledger_performance.py::test_buys_with_no_deposit_count_their_cost_as_money_put_in; frontend/src/portfolio/PerformanceTab.test.tsx::asks again in dollars, without the split, and for the benchmark typed; backend/tests/api/test_ledger_performance.py::test_a_brokerage_account_by_its_bars_against_a_benchmark; frontend/src/portfolio/PerformanceTab.test.tsx::shows the returns, the split in shekels, the balances and the warnings through format
1531. **[ממשק]** ‏[XY12, ‏XY13] ‏**Add account**: ‏`Hishtalmut`, סוג **Study fund**, ‏ILS. ‏Deposit של 10,000 ב-01/01/2026 ו-**Balance** של 11,000 ב-31/03/2026 (יתרה ידנית, לא מזומן). ב-Performance, הטבלה **Balances against the value** מראה את היתרה, ‏**Value before it**, ‏**Gap** ו-**Used as** "The new value"; ה-TWR ‏10.00%, והקפיצה כולה ביום היתרה. ‏**Set basket** › **Basket of Hishtalmut**: ‏**Security 1** `SPY` עם **Weight of security 1 (%)** 60, ‏**Cash (%)** 40, ‏**Management fee a year (%)** 0.55 (ברירת המחדל), ‏**Fee of each deposit (%)** 0, ‏**Foreign currency hedged (%)** 0. ‏**Save basket** פעיל רק בסכום 100; סמל כפול, סמל מחוץ ל-universe או זוג (`AAPL/MSFT`) נדחים. אחרי השמירה הערך זז כל יום עם SPY והדולר, והיתרה מ-31/03 מעגנת אותו (ה-Gap נספר כתשואה של אותו יום). ‏**Remove basket** מחזיר את הערך הקבוע בין היתרות.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Performance: money put in with no deposit, the dollar’s part, a basket off and a check; frontend/e2e/portfolio.spec.ts::a fund’s balances, its basket and a holding’s own price make its value and returns; frontend/src/portfolio/PerformanceTab.test.tsx::saves a basket that adds up to 100 with the fund’s fee to start from; backend/tests/api/test_ledger_performance.py::test_a_basket_is_refused_off_a_fund_off_100_percent_or_without_bars; backend/tests/api/test_ledger_performance.py::test_a_fund_follows_its_basket_between_balances
1532. **[ממשק]** ‏[XY13] ‏**Add account** מסוג **Model portfolio** עם סל (למשל QQQ 50, ‏TLT 30, מזומן 20) והפקדה אחת: יש לו ערך ותשואה משלו כשהוא נבחר במסנן, והוא לא נכנס ל-**All accounts**. ב-Holdings, ליד החזקה עם **No bars**: ‏**Prices** › **Prices of <symbol>**, ‏**Date**, ‏**Price (ILS)** ו-**Add price**; מחיר שני באותו יום מחליף, ופח מוחק. ב-Performance ההחזקה נספרת לפי המחיר האחרון, עם אזהרה אחרי 7 ימים בלי מחיר. החזקה שנקנתה לפני הנר הראשון שלה נספרת לפי העלות עד אליו, עם אזהרה; בחשבון עם ניירות ויתרה, הניירות קובעים והיתרה ב-**Used as** "A check".
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::a price typed twice for one day is the second; frontend/e2e/portfolio-steps.spec.ts::Performance: money put in with no deposit, the dollar’s part, a basket off and a check; backend/tests/api/test_ledger_performance.py::test_a_model_portfolio_is_out_of_the_real_total; frontend/src/portfolio/PerformanceTab.test.tsx::adds and removes a typed price; backend/tests/unit/test_ledger_performance.py::test_a_symbol_with_no_price_counts_at_cost_and_a_stale_close_is_carried; backend/tests/unit/test_ledger_performance.py::test_a_holding_before_its_first_bar_counts_at_its_cost; backend/tests/unit/test_ledger_performance.py::test_a_balance_in_an_account_with_securities_is_a_check; frontend/e2e/guideWalk.ts::every control is in the user guide, and every guide entry is a control
1533. **[ממשק]** ‏[XY14] במסנן **Account** לבחור Brokerage, ‏**Fees & tax**: הדיאלוג "Fees & tax: Brokerage" עם **Smallest fee (₪)**, ‏**Fee (% of the trade)** ו-**Capital-gains tax** (‏By its kind (taxable), ‏Exempt, ‏Taxable). ‏10 ו-0.1, ‏**Save fees & tax**, ובפתיחה חוזרת הם שם.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::the page by its keys, one name an account, a closed day, and a buy a sell rests on; frontend/e2e/guideWalk.ts::every control is in the user guide, and every guide entry is a control; frontend/src/portfolio/AllocationTab.test.tsx::the fees and exemption of an account are saved, the kind by default; backend/tests/api/test_ledger_allocation.py::test_an_accounts_fee_and_exemption
1534. **[ממשק]** ‏[XY14] ‏**Portfolio views** › **Allocation**: ‏**By** (‏Holding, ‏Asset type, ‏Sector, ‏Currency, ‏Account) והטבלה "Allocation by holding" עם Value, ‏Weight, ‏Target, ‏Drift ו-Off by; הסכום שווה לערך האחרון ב-Performance (ב-ILS). ב-Currency מזומן בתוך המטבע שלו, וב-Sector נייר בלי סקטור הוא Unclassified. ‏**Edit targets**: ‏"Targets by holding" עם **Target for** לכל קבוצה, ‏**Add a symbol** ו-**Add** (‏`cash` נכנס כ-Cash); ‏**Save targets** פעיל רק ב-100%. לשמור 60 על הנייר ו-40 על Cash: העמודה Target מתמלאת. ‏**Delete targets** ו-Undo מחזיר (להשאיר אותם שמורים).
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds; frontend/src/portfolio/AllocationTab.test.tsx::the allocation shows each group against its target, by the active dimension; backend/tests/api/test_ledger_allocation.py::test_the_allocation_adds_up_to_performances_last_value; frontend/src/portfolio/AllocationTab.test.tsx::a Cash target can be added in any case where no cash is held; frontend/e2e/portfolio.spec.ts::targets, a rebalancing plan, the risk warnings and the tax by year; frontend/src/portfolio/AllocationTab.test.tsx::the targets deleted come back as they were, active or not, and a refusal is told (RM11)
1535. **[ממשק]** ‏[XY14] ‏**Rebalancing plan**: ‏**Plan** › **New money only**, ‏**New money (₪)** 5000, ‏**Into** Brokerage, ‏**Make plan**. ‏**Planned trades**: רק קניות, ביחידות שלמות, עם העמלה של החשבון; ‏**Plan cost**: עמלות, מס ועלות כוללת; ‏**Weights after the plan** קרוב יותר ליעדים. טבלת העסקאות לא משתנה: שום דבר לא נשלח.
   **נסגר (בדיקה):** backend/tests/unit/test_ledger_allocation.py::test_new_money_only_never_sells_and_pays_no_tax; backend/tests/unit/test_ledger_allocation.py::test_a_plan_keeps_its_invariants; backend/tests/api/test_ledger_allocation.py::test_the_plan_is_a_list_and_writes_nothing; frontend/e2e/portfolio.spec.ts::targets, a rebalancing plan, the risk warnings and the tax by year
1536. **[ממשק]** ‏[XY14] ‏**Plan** › **With sales** ו-**Make plan**: קבוצה מעל היעד מוכרת, עם המס של כל מכירה מה-lots לפי FIFO. חשבון פטור (Study fund, או Exempt ב-Fees & tax) מוכר ראשון ובלי מס, ועסקה קטנה מ-Smallest trade מופיעה ב-**Trades left out** עם הסיבה. (מגבלה מתועדת: המס בתוכנית לא רואה מכירות קודמות מאותה שנה ולא את ההפסד שהועבר.) ‏**By** › **Currency**, ‏**Edit targets** עם USD 50 ו-ILS 50, ‏**Make plan**: כשחסר מטבע לקנייה יש שורת המרה בשער בנק ישראל. ב-**Account** התוכנית לא מוכרת (כסף לא עובר בין חשבונות), והכסף החדש ממלא רק את החשבון שנבחר.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::a plan by currency converts at the Bank of Israel’s rate; by account it sells nothing; backend/tests/unit/test_ledger_allocation.py::test_a_sales_tax_is_capital_gains_on_its_first_in_first_out_lots; backend/tests/unit/test_ledger_allocation.py::test_an_exempt_account_sells_first_and_pays_no_tax; frontend/src/portfolio/AllocationTab.test.tsx::a plan is asked for and listed with its fees, tax and what was left out; backend/tests/unit/test_ledger_allocation.py::test_the_currency_dimension_moves_dollars_into_shekels; backend/tests/unit/test_ledger_allocation.py::test_the_account_dimension_sells_nothing; backend/tests/unit/test_ledger_allocation.py::test_new_money_never_buys_another_accounts_holding_in_the_account_dimension
1537. **[ממשק]** ‏[XY15] ‏**Portfolio views** › **Risk**: ‏**Warning rules** עם חמש שורות (Largest holding, ‏Largest currency, ‏Largest sector, ‏Largest share of the VaR (Normal), ‏The five largest together), בכל אחת המספר, הסף ו-Above או Within. ‏**VaR and ES**: ‏Normal ו-Historical באחוזים ובשקלים ליום אחד; ‏**Each holding's part**; ו-**Left out of the VaR** עם נייר בלי bars והסיבה.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds; frontend/src/portfolio/AllocationTab.test.tsx::the risk tab shows each rule with its number and message, and the VaR in shekels; backend/tests/unit/test_ledger_risk.py::test_the_currency_sector_and_top_five_warnings
1538. **[ממשק]** ‏[XY15] ‏**Portfolio views** › **Income & tax**: ‏**Dividends received** לפי שנה (ברוטו, מס שנוכה, נטו) ולפי חודש בפרטים; ‏**Dividends expected** מהיומן כפול היחידות של היום, רק לסימולים אמריקאים (השאר, כולל ת"א, ב-"Not covered"); ‏**Tax by year** עם התג Estimated, הקיזוזים (בתוך השנה, מול דיבידנדים עד 25%, וקדימה בלבד) ומה שלא מחושב. בטופס **Loss carried from before the ledger**: ‏**Loss carried from before the ledger (₪)** 1000, ‏**Enters the year** 2025, ‏**Save carried loss**: ב-2025 ההפסד נכנס והחייב במס יורד; ‏**Remove** מוחק.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Income & tax: dividends by month, and the carried loss taken out again; frontend/src/portfolio/AllocationTab.test.tsx::the income tab sums the dividends by year and saves the carried loss; backend/tests/unit/test_ledger_tax.py::test_an_expected_dividend_is_its_amount_a_share_times_the_units_held; frontend/e2e/portfolio.spec.ts::targets, a rebalancing plan, the risk warnings and the tax by year; backend/tests/api/test_ledger_allocation.py::test_income_and_the_tax_years

### ‏התיק בשאר האפליקציה
1539. **[ממשק]** ‏[XY16] הגרף של AAPL (נקנה ב-Brokerage): חץ ירוק למעלה בכל קנייה ואדום למטה בכל מכירה, במחיר ששילמת (על ADJ מותאם לדיבידנדים של אותו יום), וקו מנוקד "Brokerage cost" בעלות הממוצעת של מה שמוחזק היום (הקו לא מותאם לדיבידנדים: מגבלה מתועדת). ‏Chart type › Line: הקו נשאר. ‏Settings › Chart › **Markers on the bars** › **My real trades and average cost**: כיבוי מסיר את החצים ואת הקו; דולק, יש תיבה לכל חשבון אמיתי (בלי Model portfolio), וכיבוי של אחת מסיר רק את שלו. ‏Object tree › Markers › **My real trades and cost** › Hide עושה אותו דבר עד הטעינה הבאה.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::an account’s holdings as a watchlist, and its trades in the Object tree; frontend/src/chart/ChartEngine.test.ts::keeps each real account's cost line across a change of chart type, and [] removes them (XY16); frontend/src/components/useChartMarks.test.tsx::draws each real account's buys and sells and its cost line, but not a hidden account's (XY16); backend/tests/api/test_ledger_chart.py::test_on_dividend_adjusted_bars_a_trade_sits_by_the_days_factor; frontend/src/chart/ChartEngine.test.ts::keeps each real account's cost line across a change of chart type, and [] removes them (XY16); frontend/src/components/ChartSettings.test.tsx::has a switch per real account under My real trades, a Model portfolio not among them; frontend/src/components/useChartMarks.test.tsx::draws no real trade with the switch off or the group hidden (XY16)
1540. **[ממשק]** ‏[XY16] ב-watchlist, תפריט הרשימות: **Holdings: Brokerage** עם מה שמוחזק היום. ‏Rename, ‏Add a section, ‏Delete ו-`+` חסומים, עם "An account's holdings, kept in step with the ledger"; המחירים והעמודות מתמלאים, וה-Scan עובר עליה. ‏**Copy to a new list…** בשם `My holdings`: רשימה רגילה שאפשר לערוך. מכירה של כל ה-AAPL ב-Portfolio מוציאה אותו מ-Holdings: Brokerage ולא מ-My holdings (למחוק את המכירה אחרי הבדיקה). חשבון עם שם מעל 40 תווים שמחזיק נייר: הרשימה שלו מופיעה, וכותרת הסקציה מקוצרת ל-40.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::an account’s holdings as a watchlist, and its trades in the Object tree; backend/tests/api/test_watchlists.py::test_each_account_has_a_read_only_holdings_list_of_its_own; frontend/src/components/useWatchlistEditor.test.tsx::lists each account's holdings read-only: no edit is sent, a copy is a list of your own (XY16); backend/tests/api/test_watchlists.py::test_a_long_account_name_still_makes_its_holdings_list

### ‏ה-Planner מהתיק
1544. **[ממשק]** ‏[XY16] ‏Planner › **Market** › **Start from my portfolio**: הדיאלוג מראה את החשבונות האמיתיים, ‏Brokerage מסומן וקרן ההשתלמות לא. ‏**Fill the plan**: הנכסים הם ההחזקות לפי משקל, והפקדה אחת בשווי של היום ביום הראשון. ההודעה מראה את הסכום ונייר בלי נרות שנשאר בחוץ, ו-**Undo** מחזיר את הטופס. ‏Run עובד.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::the Planner starts from the portfolio and runs; Net worth beside the Apartment tab’s home; frontend/src/planner/PlannerPortfolioStart.test.tsx::a Market plan starts from the accounts that trade: the mix and one deposit (XY16); backend/tests/api/test_ledger_allocation.py::test_a_planner_start_leaves_a_symbol_without_bars_out_and_warns_on_a_fund
1546. **[ממשק]** ‏[XY16] ‏Portfolio › **Portfolio views** › **Net worth**: בלי תרחיש שמור, ‏**Apartment** הוא None והשווי הנקי הוא התיק. לשמור תרחיש עם דירה ב-Planner (‏Scenarios › Save) ולחזור: התרחיש נבחר, ‏**Net worth today** מראה Portfolio, ‏Apartment, ‏Mortgage balance ו-Net worth, והגרף מראה את השווי הנקי מול התיק לבד. ‏**The Planner's Home tab** לוקח את הדירה מהטאב כמו שהיא.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::the Planner starts from the portfolio and runs; Net worth beside the Apartment tab’s home; frontend/src/portfolio/NetWorthTab.test.tsx::net worth is the portfolio alone without a saved scenario (XY16); frontend/src/portfolio/NetWorthTab.test.tsx::the newest saved scenario adds its apartment less the mortgage from its purchase (XY16); frontend/src/portfolio/ledgerView.test.ts::net worth adds the apartment less its mortgage from its purchase, held after its end (XY16)

### ‏Settings של התיק
1548. **[ממשק]** ‏[XY14] ‏Settings › **Portfolio** (אחרי Equity): ב-**Rebalancing plan** השדות **Smallest trade** (‏₪1,000), ‏**Largest fee** (‏1%) ו-**Capital gain** (‏By the law (the CPI or the dollar) או Nominal); ב-**Risk** ‏**VaR level** (‏95) והספים **One holding above** 20, ‏**One currency above** 70, ‏**One sector above** 40, ‏**One holding's share of the VaR above** 30 ו-**The five largest together above** 60.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json; frontend/e2e/demo-rm.spec.ts::1808 | A crossed rule writes one message, which opens the Risk tab; a second check writes none; backend/tests/api/test_ledger_allocation.py::test_the_risk_lists_its_rules; frontend/src/components/TaxSettings.test.tsx::the rates and the capital gain keep their place in the document
1549. **[ממשק]** ‏[XY15] ‏**VaR level** 99: ה-VaR בטאב Risk גדל מיד. ‏**One holding above** 90: ‏Largest holding עובר ל-Within. ‏**Capital gain** › **Nominal**: ב-Income & tax הסכום החייב הוא הרווח הנומינלי (בלי מדד ובלי שער היום). ‏**Reset section** מחזיר את כולם.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds; backend/tests/api/test_ledger_allocation.py::test_the_nominal_base_from_settings_taxes_the_nominal_gain; frontend/src/components/SettingsDialog.test.tsx::Tax resets its own choices only; Planner and Portfolio leave them (RM0)

### ‏תיקוני הסקירה של XY17
1551. **[ממשק]** ‏[XY17] חשבון Pension ריק (בלי תנועות) לא מופיע ב-**Into** של Rebalancing plan. יעדים לפי **By** › Account, ואחר כך מחיקה של חשבון שיש לו שורה בהם: היעדים לפי Account נמחקים (בלי השורה הם כבר לא 100%, ותוכנית עליהם הייתה מוכרת את השאר), ומחיקה של חשבון שאין לו שורה משאירה אותם; חלון האישור של המחיקה אומר את זה. קופת גמל להשקעה עם הפקדה מופיעה ב-**Into**, ופנסיה שיש בה רק הפקדות לא.
   **נסגר (בדיקה):** frontend/e2e/portfolio-steps.spec.ts::Allocation and Risk: no sector, the plan’s accounts, each part of the VaR, the thresholds; backend/tests/api/test_ledger_allocation.py::test_an_empty_fund_is_not_an_account_new_money_goes_to; backend/tests/api/test_ledger_allocation.py::test_deleting_an_account_drops_the_account_targets_that_name_it
1553. **[ממשק]** ‏[XY17] ‏Strategy: שתי ריצות שההבדל היחיד ביניהן הוא Per unit ‏0.005 מול 0.008, ו-**Compare**: ב-**Settings that differ** השורה `settings.per_unit` עם 0.005 ו-0.008, כמו שהוקלדו (קודם השורה נעלמה, כי שניהם עוגלו ל-0.01). ‏**Open** על ריצה שמורה של האסטרטגיה שעל המסך ושל הסימול שבגרף: תיבות העסקאות על הגרף והתוצאה בטאב Strategy מופיעות מיד, לא רק אחרי F5.
   **נסגר (בדיקה):** frontend/src/components/runDiff.test.ts::keeps a difference the screen’s rounding would hide, written as typed; frontend/e2e/saved-runs.spec.ts::XY2 and XY3: every run saved, kept, reopened, two compared, one printed on A4; frontend/src/store/strategyStore.test.ts::a saved run of the strategy on screen shares its object, as after a reload (XY2); frontend/src/components/ChartArea.test.tsx::draws the last backtest’s trades on their bars, only on its symbol and bars; frontend/src/components/SavedRuns.test.tsx::opens a run as it was saved, without running it again

### ‏דפי learn והמדריך
1555. **[ממשק]** ‏[XY1, ‏XY5, ‏XY6] ‏Learn › **Drawdowns and rolling statistics**: ‏What it answers, ‏Formula, ‏Defaults, ‏Worked example, ‏How to read it, ‏Limits ו-Where it comes from; ב-Worked example ‏−20.00% עם 2 ימי מסחר להתאוששות ו-4 ימי לוח (סוף שבוע באמצע), ו-Sharpe ‏10.51 בחלון של 3. סמל הספר ב-legend של כל אחד משבעת האינדיקטורים פותח את הדף שלו עם דוגמה מחושבת: ichimoku, ‏parabolic-sar, ‏aroon, ‏cci, ‏mfi, ‏williams-r ו-roc.
   **נסגר (בדיקה):** backend/tests/unit/test_backtest_report.py::test_the_learn_pages_worked_example; backend/tests/unit/test_learn_pages.py::test_qb_and_lp_pages_have_their_sections_and_a_symbol_table_for_every_formula; backend/tests/unit/test_learn_pages.py::test_xy_pages_are_registered; backend/tests/unit/test_xy5_learn_examples.py::test_ichimoku_md; frontend/e2e/indicators.spec.ts::learn drawer: KaTeX page and the measured filter view of SMA 9
1556. **[ממשק]** ‏[XY17] שני דפי learn חדשים: **The real portfolio's returns** (הערך היומי, הסל של קרן, ‏TWR, ‏MWR והפיצול למחירים ולדולר) ו-**The real portfolio's risk and tax** (‏VaR ו-ES עם החלק של כל החזקה, והמס של כל חתיכה שנמכרה עם הקיזוזים), נפתחים מ-Learn (או מה-Help), כל אחד עם אותם שבעה סעיפים ו-Worked example שנבדק בבדיקה. במדריך, הפרק **The real portfolio** מקשר אליהם: הסעיף **Value and returns** לדף התשואות, והסעיפים **Risk** ו-**Income and tax by year** לדף הסיכון והמס; לחיצה על הקישור פותחת את הדף במגירה.
   **נסגר (בדיקה):** backend/tests/unit/test_learn_pages.py::test_xy_pages_are_registered; backend/tests/unit/test_learn_pages.py::test_qb_and_lp_pages_have_their_sections_and_a_symbol_table_for_every_formula; backend/tests/unit/test_xy17_learn_examples.py::test_portfolio_risk_tax_component_var; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/portfolio.md; frontend/src/components/LearnDrawer.test.tsx::opens a linked page at its heading and shows glossary definitions on hover
1557. **[ממשק]** ‏[XY7 עד XY16] המדריך מול המסך: ‏Claude skills › **Claude Desktop (MCP)** (טבלת הכלים), ‏**The chat panel**, ‏**Proposals** ו-**Watchers and paper agents** (הצילום `chat-agent-variant.png`); ‏The chart › The right end of the toolbar עם **Claude chat**, ‏The drawing toolbar עם **Remove N Claude drawings…**, ‏**A Tel Aviv security from Yahoo**, ושורת **Find a Tel Aviv security…** ב-Symbol and compare; ‏Chart › The watchlist עם רשימות Holdings. הפרק **The real portfolio**: ‏Accounts, ‏Transactions, ‏Importing a CSV, ‏Holdings and cost, ‏Splits, ‏**Value and returns**, ‏**A basket for a fund**, ‏**Your own prices**, ‏**Fees and tax**, ‏**Allocation**, ‏**Targets**, ‏**The rebalancing plan**, ‏**Risk**, ‏**Income and tax by year**, ‏**Net worth** ו-**The ledger elsewhere**, עם `portfolio-performance.png`, ‏`portfolio-allocation.png`, ‏`portfolio-risk.png`, ‏`portfolio-income.png` ו-`portfolio-net-worth.png`. ‏Planner › **Start from my portfolio**, ‏Settings › **Portfolio** (‏`settings-portfolio.png`), ‏Keys & privacy ו-Chart, ו-Reference עם `Ctrl+/` ו-Alt+Shift+9.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/portfolio.md; docs/guide/skills.md; docs/guide/planner.md

### ‏TY1, יתרת יעד והזרמות (‏ADR 0201)
1587. **[ממשק]** ‏[TY1] הון 1,000,000, ‏Cost share ‏50%, ‏The account grows by: תשואה מונחת 0%, עמלות 0, ‏Target balance ‏900,000, ‏Least ‏−2,000, ‏Injection cap ‏1,500, בלי Rises with the CPI, ‏3 שנים, ‏Run: בשנה הראשונה ₪8,333.33 בחודש; בשנה השנייה **Injected** כ-₪14,285.71 בסך הכול, ו-**Net cash flow, real** קטן ממה שנלקח באותו סכום. בגרף פאנל שלישי **Injected a month**, ובטבלת השנים עמודת **Injected**.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_target.py::test_the_learn_pages_worked_example; backend/tests/api/test_planner_withdraw_target.py::test_injections_their_totals_and_the_net_flow; frontend/src/planner/PlannerWithdraw.test.tsx::runs a target balance and shows what was put in from outside

### מסלול Phase AB המאוחד (‏AB0 עד AB5; נכתב ב-AB5 במקום הצעדים הישנים 1164 עד 1167, ‏1178 עד 1182, ‏1195 עד 1202 ו-1216 עד 1222, שהמספרים שלהם יצאו משימוש)
1255. **[ממשק]** ‏[AB3, ‏AB4, ‏AB5] המדריך:
   - Data › **Upgrades and rollback** (עם `rollback.ps1` גם בטבלת הסקריפטים), ו-Troubleshooting › "The backend stops at start: app.db is at schema version ...".
   - Settings › About: השורות Commit ו-app.db schema, והצילום.
   - Data › המקורות (קרנות תל אביב מאגורות), "A day with no price is a day with no bar", ו-Cached series (הספירה בשורת Daily).
   - Chart › תפריט ה-Watchlist: שתי הרשימות שנוצרות פעם אחת, Sectors ו-Tel Aviv funds.
   - Reference › Universe: ‏135 סימבולים.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/data.md; docs/guide/troubleshooting.md; docs/guide/reference.md
1257. **[ידני]** ‏[AB3] הקובץ שלך סומן גרסה 1 בלי גיבוי. ‏XY8 העלה אותו לגרסה 2, ‏SA1 לגרסה 3, ‏XY11b לגרסה 4, ‏UT4 לגרסה 5, ‏XY12 לגרסה 6, ‏XY13 לגרסה 7 ו-XY14 לגרסה 8, כל פעם עם גיבוי לפני השדרוג. ‏rollback מציע לחזור צעד אחד, ותשובה של לא לא משנה דבר (ChartLab סגור, ואין שינויים מקומיים בקוד):
   ```powershell
   cd $HOME\chartlab
   Get-ChildItem data\backups -Filter 'app-v*'
   .\scripts\rollback.ps1
   ```
   צפוי: ה-`Get-ChildItem` מחזיר שבעה קבצים, `app-v1-to-v2-<time>.db`, ‏`app-v2-to-v3-<time>.db`, ‏`app-v3-to-v4-<time>.db`, ‏`app-v4-to-v5-<time>.db`, ‏`app-v5-to-v6-<time>.db`, ‏`app-v6-to-v7-<time>.db` ו-`app-v7-to-v8-<time>.db`. ‏rollback שואל "Put back app.db as it was before the upgrade from version 7 to 8 ... and move the code to <commit>?". ללחוץ Enter (לא): הוא מדפיס "Nothing changed.", והקובץ נשאר בגרסה 8.
   **הערת OP3:** מאז AB3 נשמרים רק שלושת גיבויי השדרוג האחרונים (‏`UPGRADE_KEEP = 3`), לא שבעה.
   **נסגר (הוסר):** ההוראות נכתבו כש-`app.db` היה בגרסה 8, והיום הוא בגרסה 20. השדרוג, השחזור, שחזור שני והסירוב לקובץ חדש מהקוד נבדקים ב-backend/tests/unit/test_schema.py::test_an_older_file_is_backed_up_then_migrated; backend/tests/unit/test_schema.py::test_rollback_puts_the_file_back_keeps_the_replaced_one_and_pins_the_code; backend/tests/unit/test_schema.py::test_a_second_rollback_changes_nothing; backend/tests/unit/test_schema.py::test_a_newer_file_is_refused_naming_its_commit. הדילוג של `update.ps1` כשהקוד נעוץ לא נבדק אוטומטית.
1258. **[ידני]** ‏[AB3, ‏AB5] שדרוג על תיקייה זמנית (לא נוגע ב-`data` שלך), עם migration שקיים רק כאן, ואחריו rollback. ‏ChartLab סגור, ואין שינויים מקומיים בקוד:
   ```powershell
   cd $HOME\chartlab
   $env:CHARTLAB_DATA_DIR = "$env:TEMP\ab3-demo"; New-Item -ItemType Directory -Force $env:CHARTLAB_DATA_DIR | Out-Null
   cd backend; uv run python -c "import os, sqlite3; from pathlib import Path; from app.storage.schema import ensure; p = Path(os.environ['CHARTLAB_DATA_DIR']) / 'app.db'; c = sqlite3.connect(p); c.execute('CREATE TABLE strategies (name TEXT, document TEXT)'); c.commit(); c.close(); ensure(p, migrations=()); ensure(p, migrations=(lambda conn: conn.execute('CREATE TABLE notes (id INTEGER)'),), commit='next')"; cd ..
   Get-ChildItem "$env:CHARTLAB_DATA_DIR\backups"
   .\scripts\rollback.ps1
   ```
   צפוי: גיבוי אחד בשם `app-v1-to-v2-<time>.db`. ‏rollback שואל "Put back app.db as it was before the upgrade from version 1 to 2 ... and move the code to <commit>?". אחרי `y` הוא מדפיס Restored, את הנתיב של `app-replaced-<time>.db`, ו-"The code is pinned at <commit>". כאן זה ה-commit הנוכחי, אז הקוד לא זז, רק ה-HEAD מנותק. מ-AB5 הקוד זז קודם והקובץ אחריו, ואם אחד מהם נכשל לא משתנה כלום.
   **נסגר (הוסר):** ההוראות נכתבו כש-`app.db` היה בגרסה 8, והיום הוא בגרסה 20. השדרוג, השחזור, שחזור שני והסירוב לקובץ חדש מהקוד נבדקים ב-backend/tests/unit/test_schema.py::test_an_older_file_is_backed_up_then_migrated; backend/tests/unit/test_schema.py::test_rollback_puts_the_file_back_keeps_the_replaced_one_and_pins_the_code; backend/tests/unit/test_schema.py::test_a_second_rollback_changes_nothing; backend/tests/unit/test_schema.py::test_a_newer_file_is_refused_naming_its_commit. הדילוג של `update.ps1` כשהקוד נעוץ לא נבדק אוטומטית.
1259. **[ידני]** ‏[AB3] באותו חלון: rollback שני לא דורס כלום, ו-update מדלג כשהקוד נעוץ:
   ```powershell
   cd $HOME\chartlab
   .\scripts\rollback.ps1
   .\scripts\update.ps1
   ```
   צפוי: rollback מדפיס "app.db is at version 1, not 2 ... rolled back already, or changed since. Nothing changed.", ו-update מדפיס "The code is pinned at ... (rollback): not updating" עם הפקודה `git switch main`.
   **נסגר (הוסר):** ההוראות נכתבו כש-`app.db` היה בגרסה 8, והיום הוא בגרסה 20. השדרוג, השחזור, שחזור שני והסירוב לקובץ חדש מהקוד נבדקים ב-backend/tests/unit/test_schema.py::test_an_older_file_is_backed_up_then_migrated; backend/tests/unit/test_schema.py::test_rollback_puts_the_file_back_keeps_the_replaced_one_and_pins_the_code; backend/tests/unit/test_schema.py::test_a_second_rollback_changes_nothing; backend/tests/unit/test_schema.py::test_a_newer_file_is_refused_naming_its_commit. הדילוג של `update.ps1` כשהקוד נעוץ לא נבדק אוטומטית.
1260. **[ידני]** ‏[AB3] באותו חלון: חזרה ל-main, וקובץ חדש מהקוד נדחה:
   ```powershell
   cd $HOME\chartlab
   git switch main
   cd backend; uv run python -c "import os, sqlite3; from pathlib import Path; from app.storage.schema import ensure; p = Path(os.environ['CHARTLAB_DATA_DIR']) / 'app.db'; c = sqlite3.connect(p); c.execute('PRAGMA user_version = 9'); c.commit(); c.close(); ensure(p)"; cd ..
   Remove-Item -Recurse -Force $env:CHARTLAB_DATA_DIR; Remove-Item Env:CHARTLAB_DATA_DIR
   ```
   צפוי: ‏`SchemaError: app.db is at schema version 9, written by an unknown commit; this code (commit ...) reads up to version 8, so it does not open the file. ...`. אחר כך התיקייה הזמנית נמחקת.
   **נסגר (הוסר):** ההוראות נכתבו כש-`app.db` היה בגרסה 8, והיום הוא בגרסה 20. השדרוג, השחזור, שחזור שני והסירוב לקובץ חדש מהקוד נבדקים ב-backend/tests/unit/test_schema.py::test_an_older_file_is_backed_up_then_migrated; backend/tests/unit/test_schema.py::test_rollback_puts_the_file_back_keeps_the_replaced_one_and_pins_the_code; backend/tests/unit/test_schema.py::test_a_second_rollback_changes_nothing; backend/tests/unit/test_schema.py::test_a_newer_file_is_refused_naming_its_commit. הדילוג של `update.ps1` כשהקוד נעוץ לא נבדק אוטומטית.

### ‏UT3: ‏side panel רחב ומפוצל (‏ADR 0184)
1309. **[ממשק]** ‏[UT3] ‏`Shift`+קליק על Alerts ב-rail: ‏Alerts נפתח למטה. ‏`Shift`+קליק על News מחליף אותו (שניים לכל היותר). קליק רגיל על News ב-rail סוגר את התחתון.
   **נסגר (בדיקה):** frontend/e2e/sidepanel.spec.ts::a second tab below: Open below, the line, Esc, Shift+click, and a reload; frontend/src/store/uiStore.test.ts::Shift puts a tab under the open one, and takes it away again; frontend/src/store/uiStore.test.ts::a plain click on the lower tab's button takes it away, on another tab changes the top; frontend/src/components/RightSidebar.test.tsx::Shift+click on a rail button opens it below; a plain click on it closes it
1310. **[ממשק]** ‏[UT3] ‏Chart grid › Four charts, עם Strategy רחב ו-Watchlist למטה: ארבעת הגרפים נשארים קריאים, ואין גלילה של הדף לצדדים.
   **נסגר (בדיקה):** frontend/e2e/sidepanel.spec.ts::four charts beside a wide panel: every chart keeps its room, nothing overflows
1313. **[ממשק]** ‏[UT3] המדריך: ‏The chart › The sidebar עם Widen the panel, ‏Open below, הקו, ‏`Shift`+קליק ו-`Esc`, והצילום החדש `sidebar-split.png`. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md

### ‏SA1: תוספות קטנות (‏ADR 0186)
1329. **[ממשק]** ‏[SA1] בהגדרות של הקו (דאבל-קליק) › Style: ‏**Save as my default** בצבע כחול, ואז לשנות צבע לירוק: הקו הבא ירוק (האחרון גובר). ‏**Use my default**: הקו הנוכחי חוזר לכחול, והבא כחול. ‏Undo בהודעה מחזיר את הירוק. ‏**Reset to app default** שוכח את שניהם.
   **נסגר (בדיקה):** frontend/src/components/DrawingSettingsPanel.test.tsx::remembers the look set by hand for the next drawing of its tool; Use my default forgets it (SA1); frontend/src/components/DrawingSettingsPanel.test.tsx::saves its look as the tool’s my default; Reset puts the app’s back, with Undo (DEF10); frontend/e2e/my-tools-defaults.spec.ts::a drawing: Save as my default, the next one of that tool takes its look
1341. **[ממשק]** ‏[SA1] המדריך: ‏The chart › Symbol and compare (Recent), ‏Indicators and market structure (שני ה-volume profiles), ‏The drawing toolbar (הכלי ו-Use my default), ‏The chart area (ההערה), ‏The watchlist, ‏The calendar (Export .ics), ו-Indicators and analysis › Statistics (Seasonality). ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md; docs/guide/indicators-and-analysis.md

### ‏DEF12 ו-DEF13: הגדרות שנוספו אחרי DEF (‏ADR 0188)
1366. **[ממשק]** ‏[DEF12, DEF13] המדריך: ‏Settings › Claude, ‏Indicators & drawings, ‏Chart, ‏Market data, ‏Dates & time ו-Quant מתארים כל שדה חדש, והחיפוש ב-Settings מוצא אותם (למשל "Holm", ‏"Background checks", ‏"Recent symbols"). ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; frontend/src/components/settingsIndex.test.ts::has every setting of the document once, or names it as no setting; frontend/src/components/settingsIndex.ts; frontend/src/components/SettingsDialog.test.tsx::search finds a setting and opens its section

### ‏UT4: מרכז ההודעות (‏ADR 0189)
1377. **[ממשק]** ‏[UT4] המדריך: ‏The chart › The right end of the toolbar (Notifications) ו-**The notification centre** עם הצילום, ו-Settings › Notifications (Notification centre). ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md; docs/guide/settings.md

### ‏UT5, ‏Today (‏ADR 0192)
1403. **[ממשק]** ‏[UT5] המדריך: ‏The chart › **Today** עם הצילום `today.png`, ה-rail (Open today) ו-Settings › General (Start-up view). ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md; docs/guide/settings.md

### ‏UT6, ערכה אחת לגרפי הדפים (‏ADR 0193)
1417. **[ממשק]** ‏[UT6] ‏Markets › **Israel** › **Over time**: מעל כל גרף מאקרו יש שורה קבועה. כשהעכבר זז על הגרף מופיעים קו אנכי, נקודה על הקו, והשורה מראה את התאריך ואת הערך (למשל "19/12/2016: 0.10%"). כשהעכבר יוצא, השורה חוזרת לערך האחרון.
   **נסגר (בדיקה):** frontend/e2e/page-charts.spec.ts::a drag zooms the time axis, Ctrl and the wheel too, and Reset shows it whole; frontend/src/components/pageChart/kit.test.tsx::reads the day under the pointer on its line, and the last day without one; frontend/src/components/pageChart/pageCharts.test.tsx::on fixed data
1426. **[ממשק]** ‏[UT6] המדריך: ‏The chart › **Charts on the pages**, והצילומים של Markets, ‏Planner ו-Portfolio צולמו מחדש. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md

### ‏UT7, תוצאות ה-Planner כסיפור (‏ADR 0195)
1448. **[ממשק]** ‏[UT7] כל המספרים במשפט עם שתי ספרות אחרי הנקודה לכל היותר, וה-"−" הוא מינוס אמיתי.
   **נסגר (בדיקה):** frontend/src/planner/plannerFormat.test.ts::signs a change in shekels, and leaves a change of nothing unsigned; frontend/src/planner/plannerFormat.test.ts::shows fractions as percentages and a dash for no value; frontend/src/planner/plannerSentence.test.ts::Market: the net value real and nominal, what went in and the yearly return
1451. **[ממשק]** ‏[UT7] המדריך: ‏Planner › "The Planner's tabs" מתאר את המשפט ואת ה-fold, והצילומים של ה-Planner צולמו מחדש. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/planner.md

### ‏UT8, הנווט מתחת לגרף (‏ADR 0196)
1460. **[ממשק]** ‏[UT8] המדריך: ‏Chart › "The chart area" מתאר את הנווט, ו-Settings › Chart את **Navigator under the chart**. הצילומים צולמו מחדש. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; backend/tests/unit/test_guide.py::test_every_section_controls_json_names_is_a_heading; backend/tests/unit/test_guide.py::test_a_chapters_pictures_and_links_resolve; docs/guide/chart.md; docs/guide/settings.md

### ‏Phase UT כולו, דמו אחד לפי סדר המסכים (‏UT9)
1480. **[ממשק]** ‏[UT9] ‏**Today** מה-rail (‏UT5, צעדים 1393 עד 1401). בזמן שהדף נטען מופיע Skeleton ולא דף ריק. התראה שירתה אחרי הגבול מופיעה ב-What fired גם אחרי הרבה הודעות חדשות יותר בפעמון.
   **נסגר (בדיקה):** frontend/e2e/demo-ut.spec.ts::1393 | Today: first of the Pages, before Calendar; #/today; Ctrl+K › Open today; frontend/src/today/TodayPage.test.tsx::a slow read shows the skeleton, not a blank page; backend/tests/api/test_today.py::test_a_firing_stays_behind_many_newer_messages; frontend/src/today/TodayPage.test.tsx::shows each block with its rows and goes where an item lives

### ‏TY0, מה נחשב טוב יותר (‏ADR 0199)
1563. **[ממשק]** ‏[TY0] לבחור **End value less a drawdown penalty** עם **Drawdown penalty λ** ‏0: הערך שווה ל-End value הריאלי. ב-λ ‏1 הוא קטן או שווה. אופציה של שוק בלי נפילה לא נענשת על המס ביציאה.
   **נסגר (בדיקה):** backend/tests/api/test_planner_objective.py::test_a_drawdown_objective_is_the_end_value_less_its_penalty; backend/tests/unit/planner/test_objective.py::test_the_exit_is_not_a_fall; frontend/src/planner/objective.test.tsx::greys the income objectives in Compare and shows each objective’s own fields
1566. **[ממשק]** ‏[TY0] ‏Planner › **Withdraw**: כרטיס **What counts as better** אחרי הגדרות ההרצה (Worlds, ‏Seed...), עם אותו יעד כמו ב-Compare. כאן גם האפשרויות של המשיכות פתוחות.
   **נסגר (בדיקה):** frontend/src/planner/objective.test.tsx::greys the income objectives in Compare and shows each objective’s own fields; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json

### ‏TY5, עותק שנדגם מחדש ו-twin (‏ADR 0200)
1576. **[ממשק]** ‏[TY5] ‏Method **Bootstrap: one unit at a time**: שדה ה-Block נעלם; ה-Total return של העותק שונה מהמקור, ומשתנה עם ה-Seed.
   **נסגר (בדיקה):** frontend/src/components/SyntheticSymbolDialog.test.tsx::draws a copy by another method and unit, rescaled, and says what the floor caught; backend/tests/unit/data/test_synthetic_resample.py::test_a_bootstrap_changes_the_total_return; backend/tests/api/test_synthetic.py::test_the_preview_draws_by_the_method_and_counts_units; backend/tests/unit/data/test_synthetic_resample.py::test_iid_draws_whole_units_and_cuts_only_the_last
1579. **[ממשק]** ‏[TY5] ‏Rescaled σ ‏100 על טווח קצר: הודעה "The rescale took N days past a fall of 99%…" אם יש ימים כאלה.
   **נסגר (בדיקה):** frontend/src/components/SyntheticSymbolDialog.test.tsx::draws a copy by another method and unit, rescaled, and says what the floor caught; backend/tests/unit/data/test_synthetic_resample.py::test_the_floor_catches_a_rescale_too_wide_and_is_counted
1583. **[ממשק]** ‏[TY5] דף הלמידה **Synthetic symbols**: הסעיפים Other draws, ‏The rescale ו-A synthetic twin, והדוגמאות (100, 98.60, 99.88, 100.88, 100.07; ‏19.39% ו-13.93%).
   **נסגר (בדיקה):** backend/tests/unit/data/test_synthetic_resample.py::test_the_learn_pages_rescaled_example; backend/tests/unit/data/test_synthetic_fit.py::test_the_learn_pages_twin_example; backend/tests/unit/planner/test_learn_examples_ty.py::test_synthetic_symbols_bootstraps; docs/indicators/synthetic-symbols.md; backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula; frontend/src/components/learnPages.test.tsx

### ‏TY1, יתרת יעד והזרמות (‏ADR 0201)
1589. **[ממשק]** ‏[TY1] ‏**Floor ₪** גבוה מהיתרה (למשל 2,000,000): הכלל נכשל כבר בחודש הראשון.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_target.py::test_a_balance_below_the_floor_fails_the_month; backend/tests/unit/planner/test_learn_examples_ty.py::test_withdrawals_targets_that_last
1590. **[ממשק]** ‏[TY1] ‏**Decide every month**: כל העודף מעל היעד נלקח בחודש הראשון (לא ב-12 תשלומים).
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_target.py::test_a_monthly_decision_takes_the_whole_excess_at_once; frontend/src/planner/withdraw.test.ts::sends a target rule, the first day’s value and no most as nothing; frontend/e2e/demo-ty.spec.ts::the Planner: a target balance, a crisis first, four options, the waterfall
1595. **[ממשק]** ‏[TY1] דף הלמידה **Withdrawals** (הקישור מהטופס): הסעיף What is above a target balance עם הנוסחאות, הכשלון, חיפוש היעדים, והדוגמה (8,333.33, ‏885,714.29, ‏−1,190.48, כשלון ב-2031-02-15).
   **נסגר (בדיקה):** frontend/src/planner/PlannerWithdraw.test.tsx::links each section to the learn page that explains it; backend/tests/unit/planner/test_withdraw_target.py::test_the_learn_pages_worked_example; backend/tests/unit/planner/test_learn_examples_ty.py::test_withdrawals_targets_that_last; backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula; frontend/src/components/learnPages.test.tsx

### ‏TY2 ו-TY3, כללים שזזים עם השוק, צרכים לפי גיל והפותרים (‏ADR 0203)
1599. **[ממשק]** ‏[TY2] ‏Rails ± % גדול מאוד (1000) ובלי התיבה של השנה שהפסידה: המשיכה זהה ל-Fixed של אותו סכום התחלתי עם Rises with the CPI.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_dynamic.py::test_guardrails_that_never_move_are_the_fixed_rule
1600. **[ממשק]** ‏[TY2] ‏VPW: ‏**Real return % a year** ‏(3) ו-**Bequest ₪** ‏(0). עם The account grows by תשואה מונחת 3% ועמלות 0, היתרה מגיעה בסוף התוכנית לירושה (0, או הירושה שהוקלדה, בשקלים של היום הראשון).
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_dynamic.py::test_vpw_on_a_world_at_its_return_ends_at_the_bequest; backend/tests/api/test_planner_withdraw_dynamic.py::test_vpw_leaves_the_bequest_on_a_world_at_its_return; frontend/src/planner/withdraw.test.ts::sends the rules of TY2 in the API’s units, and labels them; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json
1601. **[ממשק]** ‏[TY2] ‏A percent with a floor and a ceiling: ‏**Sold % a year** ‏(4), ‏**Ceiling: rises at most % a year** ו-**Floor: falls at most % a year** ‏(5 ו-5). בגרף הסכום הריאלי לא זז יותר מ-5% בשנה, גם בשנה של נפילה חדה (2008 ב-Run history). התווית: "4.00% a year, ±5.00% at most".
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_dynamic.py::test_a_floor_holds_the_real_amount_after_a_fall; backend/tests/unit/planner/test_withdraw_dynamic.py::test_a_ceiling_holds_the_real_amount_after_a_rise; frontend/src/planner/withdraw.test.ts::sends the rules of TY2 in the API’s units, and labels them; frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json
1602. **[ממשק]** ‏[TY3] כרטיס חדש **Needs and income**, מתחת לטופס של Run history ו-Simulate: ‏**Born on** (עבר מהחלק של שני השלבים, ומשמש גם אותם), ‏**Pension ₪ a month, net**, ‏**Pension from age** ‏(67) ו-**Personal inflation % a year**.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json; frontend/src/planner/PlannerWithdraw.test.tsx::runs guardrails with a pension and a dated need, and shows the needs paid; frontend/src/planner/withdraw.test.ts::sends the needs with the tab’s one date of birth, or none
1603. **[ממשק]** ‏[TY3] ‏Fixed ‏₪8,000, ‏Born on ‏1963-01-01, ‏Pension ‏₪3,000 מגיל 67, התחלה 2030-01-15: מ-2030 ‏Sold יורד בערך ב-₪3,000 (צמוד למדד), ו-Withdrawn a month נשאר ‏₪8,000. בלי Born on ההודעה היא "A pension needs the date of birth".
   **נסגר (בדיקה):** backend/tests/api/test_planner_withdraw_dynamic.py::test_needs_events_and_a_pension_on_the_plans_months; backend/tests/unit/planner/test_withdraw_needs.py::test_a_pension_that_pays_the_amount_sells_nothing; backend/tests/unit/planner/test_withdraw_needs.py::test_dated_money_rises_with_the_cpi; backend/tests/api/test_planner_withdraw_dynamic.py::test_a_pension_needs_a_birth_date; frontend/src/planner/PlannerWithdraw.test.tsx::shows why a plan cannot run and drops the earlier results
1604. **[ממשק]** ‏[TY3] אותה פנסיה תחת Percent: ‏Sold לא משתנה, וה-Withdrawn a month גדל בפנסיה.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_withdraw_needs.py::test_a_pension_adds_to_a_shares_income
1605. **[ממשק]** ‏[TY3] ‏**Add a need or money in**: שורה עם **Kind** ‏(A need / Money in), ‏**Amount**, ‏**On**, ‏**Every** ‏(0 = פעם אחת) ו-**What**. צורך של ‏₪120,000 כל 7 שנים ("a car"): בתאריכים שלו ‏Sold קופץ, הכרטיס **Needs paid** מופיע, ובטבלת השנים עמודה **Needs paid**. ‏Money in של ‏₪500,000: היתרה קופצת באותו חודש.
   **נסגר (בדיקה):** frontend/e2e/guide-coverage.spec.ts::every control is in the user guide, and every guide entry is a control; docs/guide/controls.json; frontend/src/planner/PlannerWithdraw.test.tsx::runs guardrails with a pension and a dated need, and shows the needs paid; backend/tests/unit/planner/test_learn_examples_ty.py::test_withdrawals_money_in_repeats_and_personal_inflation; backend/tests/api/test_planner_withdraw_dynamic.py::test_needs_events_and_a_pension_on_the_plans_months
1606. **[ממשק]** ‏[TY3] ‏Personal inflation ‏2%: הסכום של Fixed והצרכים עולים מעבר למדד (אחרי 10 שנים בערך פי 1.22 מהסכום הצמוד).
   **נסגר (בדיקה):** backend/tests/unit/planner/test_learn_examples_ty.py::test_withdrawals_money_in_repeats_and_personal_inflation; backend/tests/unit/planner/test_withdraw_needs.py::test_a_personal_inflation_raises_the_amount_and_the_needs
1610. **[ממשק]** ‏[TY2+TY3] דפי הלמידה: ‏**Sustainable withdrawals** (הסעיפים Rules that move with the market ו-The horizon and the capital needed) ו-**Withdrawals** (הסעיף Needs, a pension and money in), עם דוגמה מחושבת בכל אחד.
   **נסגר (בדיקה):** frontend/src/planner/PlannerWithdraw.test.tsx::links each section to the learn page that explains it; backend/tests/unit/planner/test_learn_examples.py::test_sustainable_withdrawals_moving_rules_example; backend/tests/unit/planner/test_learn_examples_ty.py::test_sustainable_withdrawals_capital_needed; backend/tests/unit/planner/test_learn_examples.py::test_withdrawals_needs_example; backend/tests/unit/planner/test_learn_examples_ty.py::test_withdrawals_money_in_repeats_and_personal_inflation; backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula

### ‏TY6, עוד דרכים לצייר את העולמות ומשבר בהתחלה (‏ADR 0204)
1623. **[ממשק]** ‏[TY6] ‏Withdraw עם **The account grows by** תשואה מונחת: ‏Two regimes נדחה עם "Two regimes type their own means: an assumed return would not be used …". ‏K2’s family ו-A modelled market רצים עם התשואה המונחת כממוצע.
   **נסגר (בדיקה):** backend/tests/api/test_planner_worlds.py::test_withdraws_crisis_list_and_an_assumed_return; frontend/src/planner/worlds.test.tsx::gives an assumed return K2’s family as one market with its volatility typed; backend/tests/api/test_planner_withdraw_study.py::test_a_modelled_market_without_volatility_is_the_assumed_plan; frontend/src/planner/PlannerWithdraw.test.tsx::shows why a plan cannot run and drops the earlier results
1624. **[ממשק]** ‏[TY6] דף הלמידה **Simulated worlds**: הסעיף **More ways to draw a world (TY6)**, עם הנוסחאות וטבלאות הסימנים.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_learn_examples_ty.py::test_simulated_worlds_two_regimes; backend/tests/unit/planner/test_learn_examples_ty.py::test_simulated_worlds_crisis_first; docs/indicators/simulated-worlds.md; backend/tests/unit/test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula; frontend/src/components/learnPages.test.tsx

### ‏TY4, הפקדות שעוקבות אחרי המסלול (‏ADR 0205)
1637. **[ממשק]** ‏[TY4] ה-glide בצעדים שנתיים, בתוכנית קצרה משנה: המשקלים מגיעים ליעד רק ביום המכירה, ולפני כן כל ההפקדות קונות לפי משקלי היום.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_deposit_rules.py::test_the_glide_weights_by_hand

### ‏TY7, עד ארבע אפשרויות על תקציב אחד (‏ADR 0206)
1640. **[ממשק]** ‏[TY7] ביטול הסימון של **Option C is the same as option A**: מתחת ל-**Option being edited** מופיע הרדיו **Option C**, והטפסים שלו מתחילים כהעתק של A. שינוי מחיר הדירה כש-C מוצגת ומעבר חזרה ל-A: ‏A לא השתנתה. אותו דבר ב-**Market** (הפקדות ותמהיל משלה).
   **נסגר (בדיקה):** frontend/src/planner/PlannerSlot.test.tsx::adds options up to D, each the same as A until unticked, and removes the last (TY7); frontend/src/store/plannerStore.test.ts::switches between them in any order without moving a form; frontend/src/store/plannerStore.test.ts::copies option A into any option, and each one is the same as A on its own; frontend/src/store/plannerHomeStore.test.ts::holds four apartments that switch in any order, and copies A into any (TY7); frontend/src/planner/PlannerSlot.test.tsx::gives option B forms of its own, starting as a copy of option A
1644. **[ממשק]** ‏[TY7] ‏A ו-B בין שלוש לא שווים ל-A ו-B לבד: מורידים את C ומריצים Compare. אם יש יום שבו C הוציאה יותר משתיהן, הערכים של A ו-B משתנים, כי כל אחת השלימה עד הכי הרבה של כל האפשרויות. דף הלמידה (**The same money**, הסעיף "Three or four options") מראה דוגמה עם השלמות 100,000 ו-500,000 מול 0 ו-400,000.
   **נסגר (בדיקה):** backend/tests/unit/planner/test_scenario_options.py::test_the_learn_page_example_a_and_b_among_three_are_not_a_and_b_alone; backend/tests/unit/planner/test_scenario_options.py::test_a_third_option_that_spends_more_tops_the_others_up
1649. **[ממשק]** ‏[TY7] טפסים שנשמרו לפני הסבב (רענון של הדפדפן אחרי העדכון): ה-Planner נפתח עם שתי אפשרויות, ו-A ו-B כמו קודם. ההגדרות ב-Settings › Planner ממשיכות לחול גם על C ו-D כשהן לא "same as A".
   **נסגר (בדיקה):** frontend/src/store/plannerStore.test.ts::loads a version-3 entry as exactly its two options, C and D as option A; frontend/src/store/plannerFollow.test.ts::moves the options aside, C and D, too (TY7)

### ‏OP1, תהליך אחד ו-bundle קטן יותר (‏ADR 0207)
1659. **[ממשק]** ‏[OP1] בפתיחה ראשונה של טאב ב-side panel (חוץ מ-Watchlist) מופיע לרגע "Loading…" ואחריו התוכן. גם Settings נפתח בפעם הראשונה אחרי רגע קצר, וה-"?" בחלון ה-synthetic symbol מציג את דף הלימוד עם הנוסחאות (KaTeX).
   **נסגר (בדיקה):** frontend/src/components/RightSidebar.test.tsx::loads the Strategy tab with its first opening, not with the chart (V0-3); frontend/src/components/PanelBody.tsx; frontend/e2e/planner-settings.spec.ts::Compare follows Settings › Planner until a value is typed; the buttons write it; frontend/e2e/synthetic.spec.ts::a dwelling-price symbol: created, charted without volume, causal, explained; frontend/src/components/learnPages.test.tsx

### ‏TY8+TY9, ה-fan, ה-scatter, ה-waterfall ומפת נקודות האיזון ב-Compare (‏ADR 0208)
1665. **[ממשק]** ‏[TY9] ‏**Steps** › **Grouped**: השורות מתקבצות ל-Own money, ‏Top-ups, ‏Interest and indexation, ‏Rent, ‏Costs and fees, ‏Taxes, ‏Growth ו-Inflation, ו-End value לא זז. ‏**Values** › **Nominal**: שורת **Inflation** נעלמת, ו-End value הוא הערך הנומינלי מהכרטיסים.
   **נסגר (בדיקה):** frontend/src/planner/PlannerWaterfall.test.tsx::ends every option at its end value, detailed and grouped, real and nominal; frontend/src/planner/PlannerWaterfall.test.tsx::adds a group’s steps up, in order, and leaves out a step that moves nothing; backend/tests/api/test_planner_waterfall.py::test_the_steps_are_the_engines_quantities; frontend/e2e/planner.spec.ts::planner: the fan, the scatter and a clicked start, the waterfall and the breakeven map; backend/tests/api/test_planner_waterfall.py::test_the_steps_add_up_to_the_end_value

### ‏UX6 ו-UX7: מילים וזרימות; ה-Planner
190. **[ממשק]** ‏[UX7] ההערות ב-Planner (Compare, ‏Apartment, ‏Rate path, ‏Withdraw, ‏Simulation) קצרות, משפט או שניים, והפרטים נמצאים במדריך ובדפי הלימוד.
   **נסגר (משתמש):** ההערות קצרות במדגם שהוא בדק, והוא אישר לוותר על הצעד (2026-12-28).

## ‏Phase RM, הרשימה הקצרה
1979. **[ידני, לפני 31/12]** ‏[RM] **Losses that would lower this year's tax**: כל החזקה שאתה יודע שהיא בהפסד מופיעה ברשימה או מתחתיה עם סיבה. על אחת מהן **Simulate sale**, ולהשוות את העמלה ואת המס למה שהבנק מראה לפני מכירה, בלי לשלוח פקודה. לשאול את הבנק לפי איזה יום הוא מדווח על מכירה ב-31 בדצמבר, יום העסקה או יום הסליקה.
   **נסגר (משתמש):** המשתמש בדק מול הבנק והכול בסדר (2026-12-30).

## ‏Phase DH, הגיבוי המוצפן
2334. **[ידני]** ‏[DH1] לוודא שב-Settings › Storage יש **Second backup folder**, להריץ את `backup-password.ps1`, לשמור את הסיסמה במנהל סיסמאות, להפעיל מחדש את ChartLab, ואז Settings › Storage › **Encrypt the old copies**:
   ```powershell
   cd $HOME\chartlab
   .\scripts\backup-password.ps1
   ```
   **נסגר (משתמש):** המשתמש יצר את הסיסמה והפעיל את ההצפנה (2026-12-30).
2336. **[ידני]** ‏[DH1] לשחזר פעם אחת עותק מוצפן מהתיקייה השנייה, כש-ChartLab סגור (הקובץ הנוכחי נשמר בצד): לכתוב במקום `<folder>` את התיקייה, ולראות אחר כך שהתיק וה-watchlists במקומם:
   ```powershell
   cd $HOME\chartlab
   .\scripts\restore.ps1 -Folder "<folder>"
   ```
   **נסגר (משתמש):** המשתמש שחזר עותק מוצפן מהתיקייה השנייה (2026-12-30).

## ‏Phase MG, לפרוע את המשכנתה מוקדם או להשקיע (‏MG1 עד MG5)

בסגירה של ה-phase (‏MG5, 2026-12-31) ששת הצעדים הידניים של הסבבים מוזגו לצעדים 2410 עד 2413. הסרטון (‏`demo-videos MG`) ובדיקות יום הדמו (2387, ‏2399, ‏2409) ממשיכים לרוץ.

### ‏MG2, הלשונית Mortgage (‏ADR 0301)
2388. **[ידני]** ‏[MG2] ‏Planner › **Mortgage** › **Run** על ההלוואה לדוגמה: לשפוט אם המשפט הראשון והטבלה **The three ways** ברורים בלי לקרוא את המדריך, ואם ברור מה זה **The return that decides**.
   **נסגר (כפול):** 2410.
2389. **[ידני]** ‏[MG2] אותה לשונית, ‏**It comes from** › **A sale of one of my holdings**, עם אחזקה אמיתית שלך שעלתה: לשפוט אם ברור ש-**Invest** הוא להשאיר את היחידות, ולמה התשואה הנדרשת ירדה.
   **נסגר (כפול):** 2411.

### ‏MG3, כל התחלה בהיסטוריה (‏ADR 0302)
2397. **[ידני]** ‏[MG3] ‏Planner › **Mortgage** › **Run**, ואז **Run every start** על התמהיל שלך מ-Market: לשפוט אם ברור מההיסטוגרמה כמה פעמים ההשקעה השאירה יותר, ומה עושה לזה ריבית בנק ישראל ביום ההתחלה.
   **נסגר (כפול):** 2412.
2398. **[ידני]** ‏[MG3] אותו מקום, ‏**The money goes into** › **Today’s portfolio**: לשפוט אם המשקלים והניירות המחליפים בטבלה הם התיק שלך, ואם האזהרה שהאחזקות נבחרו בדיעבד ברורה.
   **נסגר (כפול):** 2412.

### ‏MG4, מיחזור (‏ADR 0303)
2406. **[ידני]** ‏[MG4] ‏Planner › **Mortgage** › **Refinance** › **Run**: לשפוט אם ברור מהמשפט הראשון ומהטבלה **Track by track** איזה מסלול כדאי למחזר ומאיזו ריבית.
   **נסגר (כפול):** 2413.
2407. **[ידני]** ‏[MG4] אותו מקום, הטבלאות **Where the gain comes from** ו-**Now, or later**: לשפוט אם ברור למה ירידת ריביות לבדה כמעט לא נותנת רווח, ומה שווה לחכות להפחתה הבאה בעמלה.
   **נסגר (כפול):** 2413.
