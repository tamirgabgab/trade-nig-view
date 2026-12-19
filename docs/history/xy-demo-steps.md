# HANDOFF — צעדי הדמו הישנים של Phase XY

> הועברו כמו שהם מ-`HANDOFF.md` ב-2026-12-19 (‏XY17, ‏ADR 0198): הצעדים 1153 עד 1474 עם התג XY, לפי הסבבים. במקומם ב-`HANDOFF.md` יש דמו משותף אחד לפי סדר המסכים (צעדים 1488 עד 1559). המספרים כאן יצאו משימוש.

**מסלול Phase XY (סבב אחרי סבב; ‏XY1 נכנס ראשון)**

1153. ‏[XY1] להפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
1154. ‏[XY1] ‏Strategy › Example: MA 20/50 cross with the weekly trend על AAPL ב-1D, ‏**Run backtest**. בטאב **Overview**, ברצועת ה-drawdown מתחת לגרף, חמש התקופות העמוקות מוצללות באדום חלש. ריחוף מעל הצללה מראה למשל "−12.34% from 03/01/2022 to 15/08/2023" (או "to now" כשלא חזר).
1155. ‏[XY1] הטאב החדש **Risk over time**: שתי טבלאות, Strategy ו-Buy & hold, עד 5 שורות כל אחת, הכי עמוקה ראשונה. העמודות: Start, ‏Trough, ‏Recovery (‏"not yet" כשלא חזר), ‏Depth באדום, ‏Down, ‏To recover ו-Total בימי מסחר. ריחוף מעל מספר ימים מראה את ימי הלוח ("N calendar days"). ה-Depth של השורה הראשונה שווה ל-Max drawdown בטאב Performance.
1156. ‏[XY1] מתחת לטבלאות: ‏**Rolling window** עם 63, ‏126 ו-252 (ברירת מחדל 63) ושלושה גרפים: Sharpe (האסטרטגיה בכחול, ‏buy-and-hold מקווקו, קו 0), ‏volatility (שניהם), ו-beta (רק האסטרטגיה, קו 1). הכותרת של כל גרף אומרת את הערך האחרון. מעבר ל-252 מחליק את הקווים.
1157. ‏[XY1] ‏Settings › Calculations: ‏Risk-free rate 4, ‏Esc, ואז Run backtest שוב: ה-Sharpe המתגלגל יורד מעט, ה-beta לא זז. להחזיר ל-0 אחרי הבדיקה.
1158. ‏[XY1] פרופיל Swing (‏1h): הגרפים מתגלגלים על ימים ולא על שעות (התאריכים בקצוות הם ימים, והריצה צריכה לפחות 63 ימי מסחר).
1159. ‏[XY1] פרופיל Long-term עם 1W: הטבלאות מופיעות, ובמקום הגרפים כתוב "Weekly and monthly bars have no sessions to roll over."
1160. ‏[XY1] בטאב Risk over time, ‏**Download CSV**: קובץ `AAPL_1D_drawdowns_..._YYYY-MM-DD.csv` עם עמודה `series` (‏strategy / buy_and_hold), כל העמודות של הטבלאות וימי הלוח, וה-depth בדיוק מלא.
1161. ‏[XY1] ‏Learn › **Drawdowns and rolling statistics**: ‏What it answers, ‏Formula, ‏Defaults, ‏Worked example, ‏How to read it, ‏Limits ו-Where it comes from. ב-Worked example: ‏−20.00% עם 2 ימי מסחר להתאוששות ו-4 ימי לוח (סוף שבוע באמצע), ו-Sharpe ‏10.51 בחלון של 3.
1162. ‏[XY1] ‏Agents: ה-Rolling Sharpe של חשבון נייר נראה בדיוק כמו קודם (הפונקציה עברה ל-`app.backtest.rolling`, ה-snapshot מוכיח שהמספרים לא זזו).
1163. ‏[XY1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_backtest_report.py tests/api/test_backtest_report.py tests/api/test_xy1_unchanged.py tests/api/test_lp10_unchanged.py tests/api/test_calc_defaults.py tests/unit/test_learn_pages.py; cd ..
   cd frontend; npx vitest run src/components/BacktestPanel.test.tsx src/components/csvTables.test.ts
   npm run e2e -- --trace off e2e/strategy.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
1168. ‏[XY2] ‏Strategy › Example: MA 20/50 cross with the weekly trend על AAPL ב-1D. ‏Capital ‏40000, ‏**Run backtest**. אחר כך ‏Capital ‏80000, ‏**Run backtest** שוב. בקטע Backtest מופיעה רשימת **Saved runs** עם שתי שורות, החדשה למעלה. בכל שורה: שם האסטרטגיה (כאן שם הדוגמה), ‏AAPL 1D, התאריכים, ‏Return מול Buy & hold ותאריך הריצה.
1169. ‏[XY2] ‏F5 (טעינה מחדש): עדיין שתי שורות. אותה ריצה בדיוק לא נשמרת פעמיים.
1170. ‏[XY2] בשורה התחתונה **Keep**: נפתח שדה עם שם האסטרטגיה. לכתוב "Forty", ‏Enter. השורה עוברת לראש הרשימה עם "· kept". ‏**Unkeep** מחזיר אותה לאחרונות, בלי השם.
1171. ‏[XY2] ‏**Open** על ריצה: בכותרת של פאנל התוצאות כתוב "Saved run · AAPL · 1D · ...". שום ריצה חדשה לא נוספת לרשימה, ושום trial לא נספר.
1172. ‏[XY2] לסמן את שתי השורות ב-Pick, ‏**Compare**: טאב **Compare** נפתח. בגרף שני קווים כתשואה מצטברת ב-% (‏A מלא, ‏B מקווקו). בטבלה Compared metrics יש עמודת B − A. בטבלה **Settings that differ** מופיע `settings.capital` עם 40,000.00 מול 80,000.00. סימון של שורה שלישית מוריד את הראשונה.
1173. ‏[XY2] ‏**Delete** על ריצה: היא נעלמת ומופיעה הודעה עם **Undo**. לחיצה על Undo מחזירה אותה.
1174. ‏[XY3] על ריצה פתוחה (שמורה או לא), ‏**Print report** בכותרת הפאנל: נפתח חלון ההדפסה של הדפדפן. בתצוגה המקדימה: ‏A4 לאורך, כתב כהה על רקע לבן גם כשהאפליקציה בערכת נושא כהה. בעמוד 1: הכותרת (שם, סימול, תאריכים, ‏capital ועלויות), המספרים המרכזיים, גרף ההון עם רצועת ה-drawdown, ‏Performance ו-Trades by side, חמש תקופות ה-drawdown, ‏Sharpe ו-volatility מתגלגלים. בעמוד 2: החודשים ו-10 העסקאות הראשונות.
1175. ‏[XY3] ‏Destination › **Save as PDF**: הגרפים חדים גם בהגדלה (וקטורים). אחרי סגירת החלון האפליקציה חוזרת כמו שהייתה, ו-Ctrl+P רגיל מדפיס את המסך כרגיל.
1176. ‏[XY2] ‏Replay על AAPL ב-1D בזמן שריצה שמורה פתוחה: הפאנל נשאר על הריצה השמורה ולא מריץ אותה מחדש על נרות היום.
1177. ‏[XY2, XY3] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_backtest_runs.py tests/api/test_backtest.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components/BacktestPanel.test.tsx src/components/SavedRuns.test.tsx src/components/runDiff.test.ts
   npm run e2e -- --trace off e2e/saved-runs.spec.ts e2e/strategy.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
1183. ‏[XY4] ב-watchlist, הכפתור החדש **Watchlist columns** (אייקון של עמודות) ליד `+`. בהתחלה הטבלה נראית כמו קודם: Symbol, הקו הקטן, ‏Last, ‏Chg, ‏Chg%.
1184. ‏[XY4] ‏Watchlist columns › לסמן **ATR %**, **Regime** ו-**Volume ÷ 20-day mean**: התפריט נשאר פתוח בין הסימונים. ‏Esc. נוספות שלוש עמודות (ATR%, ‏RVol, ‏Regime). בהתחלה מופיע "…" בתאים, ואחרי כמה שניות הערכים. ריחוף מעל ערך מראה "Last closed bar DD/MM/YYYY".
1185. ‏[XY4] להוריד את הסימון של **Last 20 days (sparkline)**: הקו הקטן נעלם. כשהעמודות רחבות מהפאנל, הוא נגלל הצידה.
1186. ‏[XY4] לחיצה על הכותרת **ATR%**: השורות ממוינות מהקטן לגדול בתוך כל סקציה, עם ▲. לחיצה שנייה ממיינת מהגדול לקטן, עם ▼. סימול בלי ערך תמיד בסוף. לחיצה שלישית מחזירה את הסדר הידני.
1187. ‏[XY4] בזמן מיון, ניסיון לגרור שורה לא מזיז אותה. אחרי ביטול המיון אפשר לגרור כרגיל.
1188. ‏[XY4] ‏F5: העמודות והמיון נשמרו. מעבר ל-watchlist אחר (‏Sectors): יש לו עמודות משלו (בהתחלה ה-4 הרגילות). חזרה: הבחירה של הרשימה הראשונה עדיין שם. ‏**Reset columns** מחזיר את ה-4 הרגילות.
1189. ‏[XY4] ‏Trade plan › Journal › Lessons › Total R by day: לחיצה על יום **בלי** תוצאה פותחת מתחת ללוח שדה "Note of DD/MM/YYYY", וההחלטות לא מסוננות. לכתוב שתי שורות, ‏**Save note**: מופיע "Saved", ובפינה של התא נקודה קטנה. ריחוף מעל התא מראה "Note: " והשורה הראשונה.
1190. ‏[XY4] לחיצה על יום **עם** תוצאה מסננת את ההחלטות כמו קודם (‏Clear the day), ופותחת את ההערה של אותו יום. לחיצה נוספת על אותו יום סוגרת.
1191. ‏[XY4] בכותרת Decisions, ‏**Day note**: נפתחת ההערה של היום שנבחר בלוח, ואם לא נבחר יום, של היום (לפי השעון שלך, גם אחרי חצות). הסמן בתוך השדה. לחיצה אחרי זה על יום בלוח לא מעבירה את הסמן לשדה.
1192. ‏[XY4] ‏**Download CSV: day notes**: קובץ `journal_notes_YYYY-MM-DD.csv` עם day, ‏note (השורות בתוך מרכאות) ו-updated_at. ריקון ההערה ו-Save note מוחק אותה ("Deleted"), והנקודה נעלמת.
1193. ‏[XY4] גיבוי (‏`.\scripts\backup.ps1`) כולל את ההערות ואת העמודות, כי שתיהן ב-`app.db`.
1194. ‏[XY4] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_xy4.py tests/api/test_xy4_unchanged.py tests/api/test_screens.py tests/api/test_watchlists.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components/WatchlistColumnsMenu.test.tsx src/components/watchlistColumns.test.ts src/components/JournalPanel.test.tsx src/components/DayNote.test.tsx src/components/Watchlist.test.tsx src/screener src/styles
   npm run e2e -- --trace off e2e/watchlist-columns.spec.ts e2e/lessons.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

‏1203. ‏[XY5] על AAPL ב-1D, ‏`/` ו-**Ichimoku Cloud**: קו Conversion כחול, ‏Base אדום, ‏Lagging span ירוק, וענן ירוק (span A מעל B) או אדום (מתחת). גלילה ימינה אחרי הנר האחרון: הענן ושני ה-spans ממשיכים 25 נרות קדימה, ובמקום שבו הם נחתכים הצבע מתחלף.
‏1204. ‏ב-legend של Ichimoku, הערך של Lagging span בנר האחרון הוא "—". ריחוף מעל נר שנמצא 30 נרות אחורה: הערך שלו הוא ה-close של הנר שאחריו ב-25.
‏1205. ‏בהגדרות של Ichimoku, ‏**Displacement** ‏1: הענן נגמר בנר האחרון, וה-Lagging span יושב על ה-close. ‏Displacement ‏26 מחזיר את המצב.
‏1206. ‏[XY5] ‏`/` ו-**Parabolic SAR**: נקודות כחולות קטנות, מתחת לנרות במגמה עולה ומעליהם במגמה יורדת, וקפיצה לצד השני כשהמחיר חוצה.
‏1207. ‏[XY5] ‏`/` ו-**Aroon**: ‏pane עם Aroon Up (כתום) ו-Aroon Down (כחול), בין 0 ל-100, בלי רמות.
‏1208. ‏[XY5] ב-Strategy (או ב-screener), בבחירת צד של כלל: ל-Ichimoku יש Conversion line, ‏Base line, ‏Leading span A ו-B, ‏Cloud A ו-Cloud B (under the bar), ואין Lagging span. ב-Expression, הביטוי `close > ichimoku().chikou` מסורב עם "is drawn left of its bar: a rule cannot read it", והביטוי `close > max(ichimoku().cloud_a, ichimoku().cloud_b)` מתקבל.
‏1209. ‏[XY5] כשיש Ichimoku על הגרף, ב-**Create alert** › ‏Watch מופיעים Conversion line, ‏Base line, ‏Cloud A ו-Cloud B, ולא ה-spans המוזזים ולא ה-Lagging span.
‏1210. ‏[XY5] ‏Replay על AAPL עם Ichimoku: ה-Lagging span נגמר 25 נרות לפני הסמן, והענן קדימה מתחיל בסמן וזז איתו צעד אחרי צעד. לא מופיע מחיר שה-replay עוד לא הגיע אליו.
‏1211. ‏[XY6] ‏`/` ו-**Commodity Channel Index**: ‏pane עם CCI כחול וקו CCI-based MA צהוב (‏SMA 5), ורמות +100, ‏0 ו-−100 עם הצללה ביניהן. בהגדרות, ‏Smoothing › **None** מעלים את הקו הצהוב.
‏1212. ‏[XY6] ‏**Williams %R**: ערכים בין −100 ל-0 עם רמות −20, ‏−50 ו-−80. ‏**Rate of Change**: קו סביב 0 (אחוזים). ‏**Money Flow Index**: בין 0 ל-100 עם רמות 80, ‏50 ו-20.
‏1213. ‏[XY6] מעבר ל-SPX ו-**Money Flow Index**: ה-pane ריק, וה-legend כותב "No volume on SPX: MFI reads volume". גם OBV על SPX מציג את אותה הערה (הקו שלו נשאר ב-0, כמו קודם).
‏1214. ‏[XY5, ‏XY6] סמל הספר ב-legend של כל אחד מהשבעה פותח את דף ה-learn שלו, עם דוגמה מחושבת. ‏Learn pages: הדפים ichimoku, ‏parabolic-sar, ‏aroon, ‏cci, ‏mfi, ‏williams-r ו-roc.
‏1215. ‏[XY5, ‏XY6] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/indicators/test_xy5.py tests/golden/test_golden_xy5.py tests/golden/test_talib_xy5.py tests/property/test_xy5_properties.py tests/api/test_xy5.py tests/api/test_xy5_unchanged.py tests/unit/test_xy5_learn_examples.py tests/unit/test_learn_pages.py; cd ..
   cd frontend; npx vitest run src/chart src/components/offsetValues.test.ts src/components/OperandPicker.test.tsx src/components/AlertDialog.test.tsx src/components/Indicators.test.tsx src/api/indicators.test.ts
   npm run e2e -- --trace off e2e/classic-indicators.spec.ts e2e/indicators.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed (‏TA-Lib נדלג אם Smart App Control חוסם אותו).

**‏XY7: ‏Claude Desktop קורא את ChartLab דרך MCP (‏ADR 0179)**

1223. ‏[XY7] רישום השרת ב-Claude Desktop:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-mcp.ps1
   ```
   צפוי: `ChartLab's MCP server was written to C:\Users\<you>\AppData\Roaming\Claude\claude_desktop_config.json (the old file is claude_desktop_config.json.<stamp>.bak). Quit Claude Desktop fully ...`. הרצה שנייה מדפיסה `... is already in ...` ולא יוצרת גיבוי נוסף. ב-Claude Desktop, ‏Settings › Developer › Edit Config צריך לפתוח את אותו קובץ: לרשומה `chartlab` יש `command` שמצביע על `uv.exe` ו-`args` עם `run --directory ...\chartlab\backend python -m app.tools.mcp_server`, וכל רשומה אחרת שהייתה שם נשארה. אם Edit Config פותח קובץ אחר (התקנה מה-Store), להריץ `.\scripts\install-mcp.ps1 -Config "<הקובץ הזה>"`.
1224. ‏[XY7] לפתוח את ChartLab מקיצור הדרך. לצאת לגמרי מ-Claude Desktop (גם מהאייקון ב-tray) ולהפעיל אותו מחדש. בתפריט **Add files, connectors and more** (ה-`+` ליד תיבת ההודעה) מופיע `chartlab` עם 14 כלים. אם הוא לא מופיע, לבדוק את `%APPDATA%\Claude\logs\mcp-server-chartlab.log`. אם יש שם "An Application Control policy has blocked this file" (‏Smart App Control על ה-DLL של pywin32), לעצור ולספר לי.
1225. ‏[XY7] לשאול ב-Claude Desktop: "What is AAPL's last price and today's change in ChartLab?". צפוי: קריאה לכלי `quotes`, והמספרים זהים לשורה של AAPL ב-Watchlist (‏Last, ‏Chg, ‏Chg%), כתובים באותה צורה (‏display).
1226. ‏[XY7] לשאול: "Show me MSFT's RSI over the last 5 daily bars". צפוי: הכלי `indicator` עם `id: rsi` ו-`limit: 5`. הערכים זהים לערכי ה-legend של RSI על MSFT ב-1D, באותם תאריכים.
1227. ‏[XY7] לשאול: "Summarize my most recent saved backtest run". צפוי: ‏`backtest_runs` ואחריו `backtest_run`, עם התשואה מול buy-and-hold כמו ב-Strategy › Saved runs. ב-Saved runs לא נוספה ריצה, כי הכלי קורא ריצה שמורה ולא מריץ backtest ולא סופר trial.
1228. ‏[XY7] לשאול: "What is in my decision journal, and how is my calibration?". צפוי: הכלי `journal`. אחר כך לפתוח את טאב Journal: שום דבר לא השתנה. הכלי קורא עם `settle=false`, ולכן outcome שנסגר מאז הפעם האחרונה מוצג אבל נשמר רק כשהמסך נטען.
1229. ‏[XY7] לשאול: "Using the ChartLab guide, how do I add an alert on a drawing?". צפוי: ‏`learn_pages` ואחריו `learn_page` על פרק של המדריך, ותשובה לפי הטקסט שלו.
1230. ‏[XY7] לסגור את ChartLab (וגם את המשימה ברקע, אם `install-agents` מפעיל אותה עכשיו) ולשאול שוב שאלה מצעד 1225. צפוי: שורה אחת, `ChartLab is not running at http://127.0.0.1:8000: start it (desktop shortcut, or .\scripts\dev.ps1) and ask again.`. שום דבר לא נפתח.
1231. ‏[XY7] הסרה והחזרה:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-mcp.ps1 -Remove
   .\scripts\install-mcp.ps1
   ```
   צפוי: ‏`... was removed from ...`, ואחריו `... was written to ...`, עם גיבוי לפני כל שינוי. שאר הרשומות בקובץ לא השתנו.
1232. ‏[XY7] הבדיקות של הסבב על Windows (כוללות תהליך אמיתי של השרת ב-stdio, שטוען את pywin32):
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools tests/api/test_journal.py -q
   ```
   צפוי: הכול passed.
1233. ‏[XY7] המדריך: ‏Claude skills › הסעיף החדש **Claude Desktop (MCP)** (החיבור, טבלת 14 הכלים, ומה Claude רואה). בסבב הזה לא נוסף פקד לממשק, ולכן `controls.json` והצילומים לא השתנו. ב-GitHub › Actions, כל ה-jobs של ה-push ירוקים, כולל Windows.
1234. ‏[XY8] להפעיל עם מפתח Anthropic ב-`.env` (בלעדיו הצעדים 1235 עד 1244 לא יעבדו, רק 1245):
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   צפוי: הגרף נפתח כרגיל. בסרגל העליון, משמאל ל-Settings, יש כפתור חדש **Claude chat** (בועת דיבור; בגרף רק בחלון ברוחב 1440px ומעלה), וב-rail הימני יש קבוצה חדשה **Claude** עם אותה בועה.
1235. ‏[XY8] לפתוח את הצ'אט: ללחוץ `Ctrl+/` (גם במקלדת בעברית). צפוי: ה-side panel נפתח על הטאב **Claude chat**, עם **New chat**, ‏**Conversations**, המתג **This screen** (מסומן), תיבת **Ask Claude** ו-**Send**, ומתחתיה ההוצאה של החודש. ‏`Ctrl+/` שוב סוגר אותו.
1236. ‏[XY8] שאלה על הממשק: לכתוב "Where do I change the chart's time zone?" ולשלוח עם Enter. צפוי: התשובה זורמת מילה אחרי מילה. מעליה שורה מקופלת כמו "read: guide-chart guide page", ובתוך התשובה קישור לסעיף במדריך. ללחוץ על הקישור: מגירת ה-learn נפתחת על הסעיף הנכון. מתחת לתשובה שורת עלות כמו "about $0.0X · 2 rounds · … in · … out · … from cache".
1237. ‏[XY8] שאלה שהמדריך לא עונה עליה (למשל "Can ChartLab send orders to my broker?"): צפוי שהתשובה תגיד שהמדריך לא אומר את זה, או "I do not know", ולא תמציא מסך.
1238. ‏[XY9] שאלה על הנתונים: על גרף של AAPL ב-1D לכתוב "What is AAPL's RSI?". צפוי: שורת כלי כמו "read: AAPL rsi indicator". לפתוח אותה (חץ): ‏Input עם ה-symbol וה-id, ו-Answer עם ה-JSON. המספר בתשובה תואם לערך ה-RSI ב-legend של הגרף (אם הוספתם RSI 14).
1239. ‏[XY9] **This screen**: לבטל את הסימון ולשאול "Which symbol am I looking at?". צפוי: Claude לא יודע (אין לו את המסך) או שואל. לסמן שוב ולשאול שוב: הוא עונה AAPL ו-1D. מעל השאלה הראשונה כתוב "· with this screen" רק כשהמתג היה מסומן.
1240. ‏[XY8] ‏Stop באמצע: לשאול שאלה ארוכה ("Explain every tab of the Trade plan in detail") וללחוץ **Stop** אחרי שתי שורות. צפוי: הזרימה נעצרת מיד, הטקסט שהגיע נשאר ומתחתיו "Stopped.", ושורת העלות מופיעה פעם אחת. ב-Settings › Claude, ההוצאה של החודש עלתה בשורה אחת של chat, לא בשתיים.
1241. ‏[XY8] שיחות: ‏**Conversations** מציג את השיחות, החדשה למעלה. ‏Rename (עיפרון) ← שם חדש ← Enter: השם מתחלף. ‏Rename שוב ← Esc: השם נשאר. ‏Delete (פח) ← toast עם Undo ← Undo: השיחה חוזרת. בזמן שתשובה זורמת, השמות ברשימה מושבתים.
1242. ‏[XY8] בכל תצוגה: לעבור ל-Planner וללחוץ `Ctrl+/` (או על **Claude chat** בסרגל העליון). צפוי: מגירה נפתחת מעל הדף בצד ימין, עם אותה שיחה. לשאול "What does this tab do?": השאלה נשלחת עם ה-view ‏`planner` והטאב. קישור למדריך בתשובה פותח את דף ה-learn מעל המגירה, וסגירתו מחזירה אליה. ‏Esc או **Close the chat** סוגרים את המגירה, והשיחה נשמרת.
1243. ‏[XY8] ‏Settings › Claude: בטבלת המשימות יש שורה חדשה **Chat** עם Opus 5.5 ו-medium. ‏Settings › Keys & privacy: בשורה של Anthropic כתוב מה צ'אט שולח (השאלה, המסך כשהמתג דלוק, ותשובות הכלים: הערות היומן וחשבונות הנייר).
1244. ‏[XY8] תקציב: ב-Settings › Claude לקבוע תקציב חודשי קטן מההוצאה של החודש (למשל 0.01$), ולשאול שאלה. צפוי: הודעה אדומה שהתקציב נגמר, ושום דבר לא נשלח. ההוצאה לא עולה. להחזיר את התקציב.
1245. ‏[XY8] בלי מפתח: לסגור את ChartLab, להוציא את `ANTHROPIC_API_KEY` מ-`.env` (או לשים `#` לפניו), ולהפעיל שוב:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   צפוי: בפאנל כתוב "Claude is off", התיבה ו-Send מושבתים, ושום בקשה לא יוצאת. להחזיר את המפתח.
1246. ‏[XY8] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_conversations.py -q
   ```
   צפוי: הכול passed. ‏`app.db` עולה לגרסה 2 בהפעלה הראשונה, עם גיבוי לפני השדרוג (Settings › Storage). מ-SA1 הוא עולה הלאה לגרסה 3, ומ-XY11b לגרסה 4 (צעד 1257).
1247. ‏[XY8] המדריך: ‏Claude skills › הסעיף החדש **The chat panel** עם צילום, ‏The chart › The right end of the toolbar עם **Claude chat**, ו-Reference עם `Ctrl+/`. ב-GitHub › Actions, כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY10: ‏Claude מציע על הגרף (‏ADR 0183)**

1291. ‏[XY10] עם מפתח ב-`.env`: לפתוח את הצ'אט על AAPL ‏1D ולבקש "Mark AAPL's 52-week high as a level". ‏Claude קורא קודם עם `quotes` או `bars`, ומחזיר כרטיס "Draw a horizontal line at … on AAPL" עם הסיבה בשורה אחת, והמספר עם הכלי שלו ("· from quotes"). מספר שלא בא מכלי מסומן "not from a tool".
1292. ‏[XY10] ללחוץ **Apply**: על הגרף מופיע קו מקווקו עם התווית **Claude**, וההודעה למטה היא "Applied: Draw a horizontal line…" עם **Undo**. ‏Undo מוריד את הקו, והכרטיס חוזר ל-Apply. ‏`Ctrl+Y` (או `Ctrl+Shift+Z`) מחזיר את הקו, והכרטיס שוב "Applied.".
1293. ‏[XY10] הצעת אינדיקטור: "Add a 21-day RSI". הכרטיס "Add Relative Strength Index (length 21) to the chart". אחרי Apply נפתח pane של RSI 21, גם אם יש לך ברירת מחדל אישית אחרת ל-RSI. ‏`Ctrl+Z` מוריד אותו.
1294. ‏[XY10] הצעת התראה: "Alert me when AAPL crosses above 250". הכרטיס "Add the alert “…” on AAPL". אחרי Apply ההתראה מופיעה ב-Alerts, עם הערוץ של Settings › Notifications (בלי טלגרם בכרטיס). ‏Undo מוחק אותה.
1295. ‏[XY10] הצעה פסולה: "Add an RSI with length 0". מופיע כרטיס אפור "Refused: …" בלי Apply, ו-Claude מתקן פעם אחת (כרטיס חדש ותקין), או מסביר במילים.
1296. ‏[XY10] סימול אחר: על MSFT לבקש "Mark AAPL's last close as a line". בכרטיס יש **Open AAPL**. הלחיצה עוברת ל-AAPL, ואז מופיע **Apply**.
1297. ‏[XY10] שורות screener ואסטרטגיה: "Screen for stocks up more than 2% today" (‏Apply פותח את Screener עם השורה, ו-Undo מחזיר את השורות הקודמות). "Propose an SMA 20 cross strategy" (‏Apply פותח את הטאב Strategy עם "From Claude", ו-Undo מחזיר את האסטרטגיה שהייתה). הצעת דף ("Open the guide on the chat") פותחת עם **Open**, בלי צעד Undo.
1298. ‏[XY10] הסרת כל הציורים של Claude: אחרי שני ציורים של Claude וציור שלך, בסרגל הציור › **Remove objects** › **Remove 2 Claude drawings…**. נשאר רק הציור שלך. ‏Undo בהודעה מחזיר אותם.
1299. ‏[XY10] בלי מפתח (להוריד את `ANTHROPIC_API_KEY` מ-`.env` ולהפעיל מחדש): הצ'אט אומר שClaude כבוי, ולא נשלח כלום.
1300. ‏[XY10] הבדיקות של הסבב:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools; cd ..
   cd frontend; npx vitest run src/chat src/screener; npm run e2e -- --trace off e2e/chat.spec.ts
   ```
   צפוי: הכול passed.
1301. ‏[XY10] המדריך: ‏Claude skills › הסעיף החדש **Proposals** עם צילום של כרטיס, ו-The chart › The drawing toolbar עם **Remove N Claude drawings…**. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
**‏XY11: ‏watchers וסוכני נייר מהצ'אט (‏ADR 0185)**

1314. ‏[XY11] עם מפתח ב-`.env`: לפתוח את הצ'אט ולבקש "Find me a condition for AAPL and MSFT going up over 10 days". בשיחה מופיע כרטיס **Find a condition on AAPL, MSFT** עם "Running: …% done" ו-**Stop**. ‏Claude לא מתאר תוצאה לפני שהריצה נגמרת.
1315. ‏[XY11] כשהריצה נגמרת, הכרטיס אומר "Done: N candidates on 2 symbols, K survivors". אם אין שורדים, כתוב "No condition survived the holdout and the family test: that is the honest answer", וזו התשובה הכנה ברוב הריצות. ב-Sectors › Agent הריצה מופיעה ב-log כמו כל ריצה.
1316. ‏[XY11] אם יש שורד: הכרטיס **Watch “…”** עם ה-mean net של ה-holdout והטווח שלו, ‏q, ‏Deflated Sharpe ו-"Chosen from N candidates". ‏**Apply**: ההודעה היא "Applied: watch “…”", וב-Alerts נוצר watcher בשם "Agent: …" עם follow-up. ‏**Undo**: ה-watcher נמחק, וב-Sectors › Agent ההצעה חוזרת ל-Proposed. ‏`Ctrl+Y` מאשר שוב.
1317. ‏[XY11] לשאול שאלה נוספת באותה שיחה ("What did it find?"): ‏Claude עונה מתוך סיכום הריצה (המצב והשורדים), ולא ממציא.
1318. ‏[XY11] ‏**Stop** באמצע ריצה ארוכה (למשל "Find me a condition on the trading universe"): הכרטיס אומר "Ended without a result: Stopped". באותה תשובה אפשר רק ריצה אחת, ובכל יום עד 10 מהצ'אט. בזמן שריצה כבר רצה (גם מ-Sectors › Agent), הכרטיס נדחה עם הסיבה.
1319. ‏[XY11] ‏watcher שלא עבר מחקר: "Just watch AAPL for a day up more than 2%, no research". הכרטיס אומר **Untested: no research run tested this condition**, והכותרת שלו מתחילה ב-"Untested:". ‏Apply יוצר אותו ב-Alerts, ו-Undo מוחק.
1320. ‏[XY11] ווריאנט של סוכן נייר: אחרי שיש חשבון חי או סוכן forward, ושני מודלים שמורים של אותו profile, לבקש "Would the account do better on the other model?". הכרטיס **Create “… · variant”, a variant of …** מראה טבלה של Now מול Variant (‏Out of sample ו-Holdout: ‏return, ‏Sharpe, ‏Max drawdown, ‏Days), גרף אחד עם שני הקווים וקו מקווקו של Holdout, ו-"Variant N proposed for this agent · Deflated Sharpe …". בחשבון חי כתוב "The live account is not changed".
1321. ‏[XY11] ‏**Apply**: ב-Agents › Paper agents מופיע סוכן חדש "… · variant", ובשורה הראשונה של היומן שלו (`start`) יש `origin` עם הסוכן והכרטיס. החשבון החי עצמו לא השתנה. ‏**Undo**: הסוכן החדש נמחק עם היומן שלו. ‏Redo יוצר אותו שוב.
1322. ‏[XY11] מודל בלי רשומה עדיין: הכרטיס נדחה עם "Computing the record of …: ask again in a few minutes". אחרי כמה דקות אותה בקשה מחזירה כרטיס. בקשה לשנות את הגבולות או את ההון מקבלת תשובה במילים, בלי כרטיס.
1323. ‏[XY11] הצעה פסולה: "Make the account 70% one model and 70% the other". מופיע כרטיס אפור עם "more than 100%", ו-Claude מתקן פעם אחת או מסביר במילים.
1324. ‏[XY11] בלי מפתח (להוריד את `ANTHROPIC_API_KEY` מ-`.env` ולהפעיל מחדש): הצ'אט אומר ש-Claude כבוי, ולא נשלח כלום.
1325. ‏[XY11] הבדיקות של הסבב:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools tests/api/test_agent.py tests/api/test_agents.py; cd ..
   cd frontend; npx vitest run src/chat; npm run e2e -- --trace off e2e/chat.spec.ts e2e/agent.spec.ts e2e/agents.spec.ts
   ```
   צפוי: הכול passed. המדריך: ‏Claude skills › הסעיף החדש **Watchers and paper agents** עם הצילום `chat-agent-variant.png`. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY11b: נייר תל אביבי מהחיפוש של Yahoo (‏ADR 0187)**

1342. ‏[XY11b] לעדכן ולהפעיל את ChartLab (קיצור הדרך בשולחן העבודה). בהפעלה הראשונה `app.db` עולה לגרסה 4, עם גיבוי לפני השדרוג: ב-`data\backups` יש `app-v3-to-v4-<time>.db`, ו-Settings › About מראה schema version 4.
1343. ‏[XY11b] ללחוץ על הסימול בסרגל העליון (Symbol search). בתחתית הדיאלוג יש **Find a Tel Aviv security…**, ולחיצה עליו פותחת את הדיאלוג **Find a Tel Aviv security**.
1344. ‏[XY11b] להקליד `Elbit` (בלי ללחוץ על כלום עדיין: שום בקשה לא יוצאת ל-Yahoo), ואז **Search Yahoo**. ברשימה ‏ESLT.TA ‏(Elbit Systems Ltd.) ו-ELRL.TA, שתיהן Share, בלי ESLT של נאסד"ק ובלי פרנקפורט.
1345. ‏[XY11b] להקליד `1146356` (מספר הנייר של KSM ETF TA-125) ו-**Search Yahoo**: כתוב "No Tel Aviv share or ETF found". גם בעברית לא נמצא כלום. בחיפוש `TA-125` הקרן KSM-F74.TA מסומנת **In the universe**, ולחיצה עליה מציעה **Open KSM-F74.TA** ולא Add.
1346. ‏[XY11b] לחפש `Elbit` ולבחור ESLT.TA. הכרטיס מראה: השם, ‏Daily bars (מספר הנרות מ-2002 עד היום), ‏Unit "Agorot on Yahoo, shown in shekels with 2 decimals", ‏Days with no price "N of M open days" (בעיקר ימי ראשון לפני 2026, כמו במניות ת"א), ו-Bars dropped 0.
1347. ‏[XY11b] לחפש `Harel Sal` ולבחור קרן אג"ח (למשל HRL-FK42.TA): ‏"shown in shekels with 4 decimals", ו-Bars dropped גדול מ-0 עם "(an open outside the day’s range: a fund’s base price)".
1348. ‏[XY11b] חזרה ל-ESLT.TA: ב-**Also add it to the watchlist** נבחרת הרשימה שמוצגת, ואז **Add ESLT.TA**. הגרף עובר ל-ESLT.TA במחיר בשקלים (סביב 1,000 ומעלה, לא פי 100), ה-legend מראה "Elbit Systems Ltd. · 1D · TASE", והשורה נוספת ל-watchlist. ההודעה: "Added ESLT.TA to the universe and “<הרשימה>”".
1349. ‏[XY11b] ללחוץ **Undo** בהודעה: הגרף חוזר לסימול שהיה לפני, ESLT.TA יוצא מה-watchlist, וחיפוש `ESLT` ב-Symbol search לא מוצא כלום.
1350. ‏[XY11b] להוסיף שוב את ESLT.TA. ב-Symbol search להקליד `ESLT`: הסימול בקבוצה **Added**, ובתחתית יש **Remove ESLT.TA**. לחיצה כשהוא פתוח בגרף: "ESLT.TA is open on the chart: open another symbol first". לפתוח AAPL ולנסות שוב: "ESLT.TA is used by the watchlist “…”: remove it from them first".
1351. ‏[XY11b] להסיר את ESLT.TA מה-watchlist (קליק ימני › Remove ESLT.TA from the watchlist) ואז **Remove ESLT.TA**: ‏"Removed ESLT.TA from the universe", עם Undo שמוסיף אותו שוב (קורא שוב מ-Yahoo).
1352. ‏[XY11b] עם ESLT.TA שנוסף: ב-Settings › Data › Backfill השורה של ESLT.TA מופיעה ונטענת. ‏Screener על כל ה-universe, ‏Relations והאפשרויות של benchmark לא מכילים אותו (שום תוצאה קיימת לא זזה).
1353. ‏[XY11b] המדריך: ‏The chart › **A Tel Aviv security from Yahoo** עם התמונה, ושורת **Find a Tel Aviv security…** ב-Symbol and compare. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY12: הפנקס של התיק האמיתי (‏ADR 0190)**

1378. ‏[XY12] אחרי העדכון, הפעלה ראשונה מעלה את `app.db` לגרסה 6: ‏Settings › About מראה schema version 8 (‏XY14 העלה אותו, צעד 1427), וב-`data\backups` יש `app-v5-to-v6-<time>.db`. שום מספר קיים לא זז: ה-Planner, חשבונות הנייר והיומן מראים את מה שהראו קודם.
1379. ‏[XY12] ‏More tabs › **Portfolio** (או ‏Alt+Shift+9, או בפלטה **Open portfolio**). הכותרת Portfolio עם התג **Real**, ובלי חשבון הדף מבקש "add an account, then type its transactions", ו-**Import CSV** כבוי.
1380. ‏[XY12] ‏**Add account**: שם `Brokerage`, סוג Brokerage, מטבע ILS. החשבון נבחר מיד במסנן **Account**. חשבון שני באותו שם נדחה ("An account named Brokerage exists").
1381. ‏[XY12] ‏**Add transaction** שלוש פעמים, הכול ב-USD על AAPL: ‏Buy ב-05/01/2026, ‏Units 10, ‏Price per unit 100, ‏Commission 5; ‏Buy ב-06/01/2026, ‏Units 5, ‏Total amount 600; ‏Sell ב-07/01/2026, ‏Units 12, ‏Price per unit 130, ‏Commission 3. החישוב ביד: המכירה לוקחת את כל ה-lot הראשון (10 ב-1,005) ו-2 מתוך 5 של השני, ונשארים 3 ב-360. בטבלה **Holdings**: ‏3.00 יחידות, ממוצע $120.00, עלות $360.00, ועמודת השקלים לפי השער היציג של 06/01/2026. ב-**Cash and balances**: ‏Cash in USD ‏−$48.00 (‏−1,005 − 600 + 1,557).
1382. ‏[XY12] מכירה של 4 AAPL אחרי זה נדחית בתוך הטופס: "more than the 3 held". מחיקה של הקנייה השנייה (הפח בשורה) נדחית ב-409, עם מספר המכירה שנשענת עליה.
1383. ‏[XY12] קנייה ביום שהבורסה הייתה סגורה (למשל שבת 03/01/2026) נשמרת, וליד התאריך שלה מופיע התג **Closed** (ריחוף: "AAPL's exchange was closed on 2026-01-03"). מחיקה של שורה מראה toast עם **Undo** שמחזיר אותה.
1384. ‏[XY12] סוגים אחרים בטופס: ‏Dividend עם Gross dividend ו-Tax withheld (מס גבוה מהברוטו נדחה); ‏Tax paid עם סכום שלילי הוא החזר; ‏Conversion עם Amount received in ILS; ‏Balance לקרן השתלמות (סוג חשבון Study fund) מופיעה כיתרה ידנית, לא כמזומן. ‏Opening lot של TEVA.TA בשקלים נכנס כ-lot עם העלות שהוקלדה. סמל מחוץ ל-universe מסומן **No bars**.
1385. ‏[XY12] ‏**Import CSV** עם קובץ אמיתי של הברוקר או הבנק שלך (שמור מ-Excel כ-CSV, ‏UTF-8 או Windows-1255): הכותרות בעברית מזוהות, ‏ChartLab מנחש את המיפוי של Date, ‏Kind ושאר העמודות, ולכל ערך של עמודת הסוג יש בורר (**Kind "קנייה"** › Buy, או Skip these rows, או **Tax refund** להחזר מס). שתי עמודות באותו שם מופיעות כ-"סכום" ו-"סכום (2)", ועמודה בלי כותרת כ-"Column 5". אם שורת הכותרת זוהתה לא נכון (בדיאלוג אין עדיין שדה לשורת הכותרת, רק ב-API כ-`header_line`), לרשום את זה כאן כדי שנוסיף את השדה.
1386. ‏[XY12] בתצוגה המקדימה (**Import preview**) כל שורה עם הסיבה שהיא מדולגת: סוג שלא מופה, תאריך שאינו תאריך, מכירה מעבר למוחזק, או שורה שמשאירה עסקה שמורה בלתי אפשרית (עם המספר שלה). מספרים כמו `1,234.50`, ‏`(12.5)` ו-`100 NIS` נקראים נכון. ‏**Day first** ו-**Shekel prices in agorot** משנים את הקריאה מיד.
1387. ‏[XY12] ‏**Save mapping** בשם (גם עם "/", למשל `Leumi 2024/25`), ובקובץ הבא המיפוי נבחר מהרשימה. ‏**Import N rows** שומר רק את השורות התקינות, וה-toast "Imported N rows, skipped M" עם **Undo**.
1388. ‏[XY12] ‏**Imports** › **Undo import** מוחק את כל שורות היבוא בבת אחת, והטבלאות חוזרות בדיוק למה שהיו. אם מכירה מאוחרת נשענת על היבוא, ה-Undo נדחה עם המספר שלה.
1389. ‏[XY12] ‏**Check splits** (קורא את Yahoo פעם אחת לכל סמל מוחזק): פיצול שקרה אחרי ה-lot הראשון מופיע ב-**Splits to confirm**, ו-**Add split** פותח את הטופס עם היחס, היום והמטבע של ההחזקה. בלי Yahoo מופיעה אזהרה, ושום דבר לא נכתב.
1390. ‏[XY12] פרטיות: בצ'אט של Claude, על עמוד Portfolio, ‏**This screen** שולח רק את שם התצוגה, ושאלה על התיק לא מגיעה לנתונים (אין כלי שקורא אותם עד XY16). ב-`app.db` אין מפתח ואין credential של ברוקר.
1391. ‏[XY12] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ledger_book.py tests/unit/test_ledger_csv.py tests/api/test_ledger.py tests/unit/test_broker_safety.py tests/unit/test_alpaca_safety.py tests/unit/test_schema.py tests/unit/test_appdb_fixture.py -q; cd ..
   cd frontend; npx vitest run src/portfolio src/chat/screenContext.test.ts; npm run e2e -- --trace off e2e/portfolio.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
1392. ‏[XY12] המדריך: הפרק **The real portfolio** (‏Accounts, ‏Transactions, ‏Importing a CSV, ‏Holdings and cost, ‏Splits) עם שני הצילומים, ו-Reference מזכיר את Alt+Shift+9. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY13: ערך ותשואה של התיק האמיתי (‏ADR 0191)**
1404. ‏[XY13] אחרי העדכון, הפעלה ראשונה מעלה את `app.db` לגרסה 7: ‏Settings › About מראה schema version 8 (‏XY14 העלה אותו, צעד 1427), וב-`data\backups` יש `app-v6-to-v7-<time>.db`. החשבונות, העסקאות וההחזקות מ-XY12 נשארו כמו שהיו.
1405. ‏[XY13] ‏Portfolio › **Portfolio views** › **Performance** (הטאב השני, אחרי Holdings). עם החשבון Brokerage מצעד 1380: גרף **Value (ILS)** של הערך היומי, ולידו הקו **Put in** של הכסף שהוכנס. בלי הפקדה, קנייה ראשונה נספרת ככסף שהוכנס, ומעל הגרף מופיעה האזהרה "cash below 0 (no deposit typed)".
1406. ‏[XY13] ‏**Currency** › **USD**: הגרף והטבלה עוברים לדולרים. ב-**ILS** הטבלה מוסיפה את העמודות **From the prices** ו-**From the dollar**, והסכום שלהן שווה ל-**Profit** של אותה שורה.
1407. ‏[XY13] הטבלה **Returns by period**: השורות Since start, ‏Year to date ו-1 year, עם **Time-weighted**, ‏**A year** (רק בתקופה של יותר משנה), ‏**Money-weighted (a year)**, מדד הייחוס ו-**Profit**. כל מספר עם שתי ספרות אחרי הנקודה.
1408. ‏[XY13] ‏**Chart** › **Growth**: הקו **Portfolio (time-weighted)** מול ^SP500TR, שניהם מתחילים ב-100. ‏**Benchmark** › `QQQ` ו-Enter מחליף את מדד הייחוס, ושדה ריק נותן "No benchmark". מדד שנרשם אחרי תחילת התיק שטוח על 100 עד הנר הראשון שלו, והתווית שלו "(from <date>)". ‏`^TA125.TA` מקבל הערה שזה מדד מחיר, בלי דיבידנדים.
1409. ‏[XY13] ‏**Add account**: שם `Hishtalmut`, סוג **Study fund**, מטבע ILS. בטבלת העסקאות: ‏Deposit של 10,000 ב-01/01/2026, ו-**Balance** של 11,000 ב-31/03/2026. ב-Performance, הטבלה **Balances against the value** מראה את היתרה, ‏**Value before it**, ה-**Gap** ו-**Used as** "The new value". ה-TWR הוא 10.00%, והקפיצה כולה ביום של היתרה.
1410. ‏[XY13] באותו חשבון, במסנן **Account**: הכפתור **Set basket** פותח את **Basket of Hishtalmut**: ‏**Security 1** `SPY` עם **Weight of security 1 (%)** 60, ‏**Cash (%)** 40, ‏**Management fee a year (%)** 0.55 (ברירת המחדל של קרן השתלמות), ‏**Fee of each deposit (%)** 0 ו-**Foreign currency hedged (%)** 0. ‏**Save basket** פעיל רק כשהסכום הוא 100. סמל כפול, סמל מחוץ ל-universe או זוג (`AAPL/MSFT`) נדחים.
1411. ‏[XY13] אחרי השמירה הערך זז כל יום עם SPY והדולר, והיתרה מ-31/03 מעגנת אותו מחדש: ה-**Gap** הוא הפער בין הסל ליתרה, והוא נספר כתשואה של אותו יום. ‏**Remove basket** מחזיר את הערך הקבוע בין היתרות.
1412. ‏[XY13] ‏**Add account** מסוג **Model portfolio** עם סל (למשל QQQ 50, ‏TLT 30 ומזומן 20) והפקדה אחת: יש לו ערך ותשואה משלו ב-Performance כשהוא נבחר במסנן, אבל הוא לא נכנס לסכום של **All accounts**.
1413. ‏[XY13] ב-Holdings, ליד החזקה עם התג **No bars** (למשל נייר תל אביבי שאין לו נרות): הכפתור **Prices** פותח את **Prices of <symbol>**. ‏**Date** ו-**Price (ILS)**, ואחר כך **Add price**. מחיר שני באותו יום מחליף את הראשון, וכל שורה נמחקת בפח שלה. ב-Performance ההחזקה נספרת לפי המחיר האחרון שהוקלד, ואחרי 7 ימים בלי מחיר מופיעה אזהרה.
1414. ‏[XY13] החזקה שנקנתה לפני הנר הראשון שלה נספרת לפי העלות עד הנר הזה, עם אזהרה. בחשבון שיש בו גם ניירות וגם יתרה, הניירות קובעים את הערך, והיתרה מופיעה ב-**Used as** "A check".
1415. ‏[XY13] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ledger_performance.py tests/api/test_ledger_performance.py tests/unit/test_ledger_book.py tests/api/test_ledger.py tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_broker_safety.py -q; cd ..
   cd frontend; npx vitest run src/portfolio; npm run e2e -- --trace off e2e/portfolio.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
1416. ‏[XY13] המדריך: הפרק **The real portfolio** עם הסעיפים **Value and returns**, ‏**A basket for a fund** ו-**Your own prices**, והצילום `portfolio-performance.png`. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY14 ו-XY15: הקצאה, תוכנית איזון, סיכון, הכנסה ומס של התיק האמיתי (‏ADR 0194)**
1427. ‏[XY14] אחרי העדכון, הפעלה ראשונה מעלה את `app.db` לגרסה 8: ‏Settings › About מראה schema version 8, וב-`data\backups` יש `app-v7-to-v8-<time>.db`. ‏Holdings ו-Performance מראים את מה שהראו קודם.
1428. ‏[XY14] ‏Settings › **Portfolio** (אחרי Equity): בחלק **Rebalancing plan** השדות **Smallest trade** (‏₪1,000), ‏**Largest fee** (‏1%) ו-**Capital gain** (‏By the law (the CPI or the dollar) או Nominal); בחלק **Risk** השדות **VaR level** (‏95) וחמשת הספים: ‏**One holding above** 20, ‏**One currency above** 70, ‏**One sector above** 40, ‏**One holding's share of the VaR above** 30 ו-**The five largest together above** 60. ‏**Reset section** מחזיר את כולם.
1429. ‏[XY14] ‏Portfolio, במסנן **Account** לבחור את Brokerage (מצעד 1380), ואז הכפתור **Fees & tax**: הדיאלוג "Fees & tax: Brokerage" עם **Smallest fee (₪)**, ‏**Fee (% of the trade)** ו-**Capital-gains tax** (‏By its kind (taxable), ‏Exempt או Taxable). להקליד 10 ו-0.1 ו-**Save fees & tax**. בפתיחה חוזרת הערכים נשמרו.
1430. ‏[XY14] ‏**Portfolio views** › **Allocation**: הבורר **By** (‏Holding, ‏Asset type, ‏Sector, ‏Currency, ‏Account) והטבלה "Allocation by holding" עם Value, ‏Weight, ‏Target, ‏Drift ו-Off by. סכום הערכים שווה לערך האחרון ב-Performance (ב-ILS). ב-Currency, מזומן נמצא בתוך המטבע שלו; ב-Sector, נייר בלי סקטור מופיע כ-Unclassified.
1431. ‏[XY14] ‏**Edit targets**: הדיאלוג "Targets by holding" עם שדה **Target for** לכל קבוצה, ‏**Add a symbol** ו-**Add** (גם `cash` נכנס כ-Cash). ‏**Save targets** פעיל רק כשהסכום 100%. לשמור, למשל, 60 על הנייר ו-40 על Cash: העמודה Target מתמלאת. ‏**Delete targets** מוחק, ו-Undo בהודעה מחזיר.
1432. ‏[XY14] ‏**Rebalancing plan**: ‏**Plan** › **New money only**, ‏**New money (₪)** 5000, ‏**Into** Brokerage, ‏**Make plan**. הטבלה **Planned trades** מראה רק קניות, ביחידות שלמות, עם העמלה של החשבון; השורה **Plan cost** מראה עמלות, מס ועלות כוללת; הטבלה **Weights after the plan** קרובה יותר ליעדים. שום דבר לא נשלח: טבלת העסקאות לא משתנה.
1433. ‏[XY14] ‏**Plan** › **With sales** ו-**Make plan** שוב: קבוצה מעל היעד מוכרת, ולכל מכירה המס שלה מה-lots לפי FIFO. חשבון פטור (סוג Study fund, או Fees & tax עם Exempt) מוכר ראשון ובלי מס. עסקה קטנה מ-Smallest trade מופיעה ב-**Trades left out** עם הסיבה.
1434. ‏[XY14] ‏**By** › **Currency**, ‏**Edit targets** עם USD 50 ו-ILS 50, ‏**Make plan**: כשחסר מטבע לקנייה מופיעה שורת המרה בשער בנק ישראל. ב-**Account** התוכנית לא מוכרת (הודעה: כסף לא עובר בין חשבונות), והכסף החדש ממלא רק את החשבון שנבחר.
1435. ‏[XY15] ‏**Portfolio views** › **Risk**: הטבלה **Warning rules** עם חמש שורות (Largest holding, ‏Largest currency, ‏Largest sector, ‏Largest share of the VaR (Normal), ‏The five largest together), בכל אחת השם, המספר, הסף ו-Above או Within. הטבלה **VaR and ES**: ‏Normal ו-Historical באחוזים ובשקלים ליום אחד; ‏**Each holding's part**; ו-**Left out of the VaR** עם נייר בלי bars (למשל ה-TEVA.TA מצעד 1384 אם אין לו bars) והסיבה.
1436. ‏[XY15] ‏Settings › Portfolio › **VaR level** 99: ה-VaR בטאב Risk גדל מיד. ‏**One holding above** 90: השורה Largest holding עוברת ל-Within. להחזיר ב-Reset section.
1437. ‏[XY15] ‏**Portfolio views** › **Income & tax**: ‏**Dividends received** לפי שנה (ברוטו, מס שנוכה ונטו), ובפרטים לפי חודש; ‏**Dividends expected** מהיומן כפול היחידות של היום (רק סימולים אמריקאים: ליד מופיעה הרשימה "Not covered", כולל ניירות תל אביביים); ‏**Tax by year** עם התג Estimated, הקיזוזים (בתוך השנה, מול דיבידנדים עד 25%, וקדימה בלבד) והרשימה של מה שלא מחושב.
1438. ‏[XY15] בטופס **Loss carried from before the ledger**: ‏**Loss carried from before the ledger (₪)** 1000, ‏**Enters the year** 2025, ‏**Save carried loss**: בשנה 2025 מופיע ההפסד שנכנס, והחייב במס יורד. ‏**Remove** מוחק אותו.
1439. ‏[XY15] ‏Settings › Portfolio › **Capital gain** › **Nominal**: בטאב Income & tax הסכום החייב משתנה לרווח הנומינלי (בלי מדד ובלי שער היום). להחזיר ל-By the law.
1440. ‏[XY14, ‏XY15] הבדיקות של הסבבים על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ledger_allocation.py tests/unit/test_ledger_tax.py tests/unit/test_ledger_risk.py tests/api/test_ledger_allocation.py tests/api/test_ledger_performance.py tests/unit/test_schema.py tests/unit/test_appdb_fixture.py tests/unit/test_broker_safety.py -q; cd ..
   cd frontend; npx vitest run src/portfolio src/store; npm run e2e -- --trace off e2e/portfolio.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
1441. ‏[XY14, ‏XY15] המדריך: הפרק **The real portfolio** עם הסעיפים **Fees and tax**, ‏**Allocation**, ‏**Targets**, ‏**The rebalancing plan**, ‏**Risk** ו-**Income and tax by year**, ‏Settings › **Portfolio**, והצילומים `portfolio-allocation.png`, ‏`portfolio-risk.png`, ‏`portfolio-income.png` ו-`settings-portfolio.png`. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.

**‏XY16, התיק האמיתי בשאר האפליקציה, ו-Claude מאחורי המתג (‏ADR 0197)**
1461. ‏[XY16] ‏Settings › **Keys & privacy** › **Claude and the real portfolio**: התיבה **Let Claude read my real portfolio** כבויה. בצ'אט, "What do I hold?" לא קורא לשום כלי `portfolio_*` (שורת הכלים ריקה מהם), ו-Claude אומר שאין לו גישה.
1462. ‏[XY16] להדליק את התיבה ולשאול שוב: שורת כלי `portfolio_holdings` עם ההחזקות של Brokerage (מצעד 1380), בלי ה-lots. "List my transactions": ‏`portfolio_transactions` בלי ההערות שכתבת. "Make a rebalancing plan by holding": ‏`portfolio_plan`, וטבלת העסקאות ב-Portfolio לא משתנה.
1463. ‏[XY16] לכבות את התיבה ולשאול באותה שיחה "And now?": התשובה הקודמת של הכלי נשלחת כ-"Withheld…" (מה ש-Claude כבר כתב נשאר בשיחה; שיחה חדשה בלעדיו). אין שום כלי `portfolio_*`.
1464. ‏[XY16] ‏Claude Desktop עם שרת ה-MCP (‏`.\scripts\install-mcp.ps1`): כשהתיבה כבויה, אין כלי `portfolio_*` ברשימה. להדליק, ולהפעיל מחדש את Claude Desktop כש-ChartLab רץ: שמונת הכלים מופיעים.
1465. ‏[XY16] הגרף של סימול שקנית ב-Brokerage (למשל AAPL): חץ ירוק למעלה בכל קנייה וחץ אדום למטה בכל מכירה, במחיר ששילמת (על ADJ, המחיר מותאם לדיבידנדים של אותו יום), וקו מנוקד "Brokerage cost" בעלות הממוצעת של היחידות שמוחזקות היום. ‏Chart type › Line: הקו נשאר.
1466. ‏[XY16] ‏Settings › Chart › **Markers on the bars** › **My real trades and average cost**: כיבוי מסיר את החצים ואת הקו. דולק: מתחתיו תיבה לכל חשבון אמיתי (בלי Model portfolio), וכיבוי של חשבון מסיר רק את שלו. ‏Object tree › Markers › **My real trades and cost** › Hide עושה אותו דבר עד הטעינה הבאה.
1467. ‏[XY16] פאנל ה-watchlist › תפריט הרשימות: **Holdings: Brokerage**, עם הסימולים שמוחזקים היום. ‏Rename, ‏Add a section, ‏Delete ו-`+` חסומים, ושורת ההסבר "An account's holdings, kept in step with the ledger" מופיעה. המחירים והעמודות של הרשימה מתמלאים, וה-Scan עובר על הסימולים שלה.
1468. ‏[XY16] **Copy to a new list…** בשם `My holdings`: רשימה רגילה עם אותם סימולים, שאפשר לערוך. מכירה של כל היחידות של סימול ב-Portfolio מוציאה אותו מ-Holdings: Brokerage, אבל לא מ-My holdings.
1469. ‏[XY16] ‏Planner › **Market** › **Start from my portfolio**: הדיאלוג מראה את החשבונות האמיתיים, ו-Brokerage מסומן (חשבון של ניירות); קרן השתלמות לא מסומנת. ‏**Fill the plan**: הנכסים הם ההחזקות לפי משקל, והפקדה אחת בשווי של היום ביום הראשון של התוכנית. ההודעה מראה את הסכום, נייר בלי נרות שנשאר בחוץ, ו-**Undo** מחזיר את הטופס. ‏Run עובד.
1470. ‏[XY16] ‏Planner › **Withdraw**, עם **A capital I enter**: ‏**Start from my portfolio** › **Fill the plan**: ‏**Starting capital ₪** הוא השווי של היום, ו-**Cost share %** הוא העלות של ה-lots (והמזומן) חלקי השווי.
1471. ‏[XY16] ‏Portfolio › **Portfolio views** › **Net worth**: בלי תרחיש שמור, **Apartment** הוא None והשווי הנקי הוא התיק. לשמור תרחיש ב-Planner (‏Scenarios › Save) עם דירה, ולחזור: התרחיש נבחר, והטבלה **Net worth today** מראה Portfolio, ‏Apartment, ‏Mortgage balance ו-Net worth. הגרף מראה את השווי הנקי מול התיק לבד. ‏**The Planner's Home tab** לוקח את הדירה מהטאב כמו שהיא.
1472. ‏[XY16] חשבון עם שם ארוך (מעל 40 תווים) שמחזיק נייר: רשימת Holdings שלו מופיעה, והכותרת של הסקציה שלה מקוצרת ל-40 תווים.
1473. ‏[XY16] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/tools tests/unit/test_broker_safety.py tests/api/test_ledger_chart.py tests/api/test_ledger_allocation.py tests/api/test_watchlists.py tests/api/test_settings.py -q; cd ..
   cd frontend; npx vitest run src/portfolio src/planner src/components src/api src/chart; npm run e2e -- --trace off e2e/portfolio.spec.ts e2e/guide-coverage.spec.ts; cd ..
   ```
   צפוי: הכול passed.
1474. ‏[XY16] המדריך: ‏The real portfolio › **Net worth** ו-**The ledger elsewhere**, ‏Planner › **Start from my portfolio**, ‏Settings › Keys & privacy ו-Settings › Chart, ‏Chart › The watchlist, והצילום `portfolio-net-worth.png`. ב-GitHub › Actions כל ה-jobs של ה-push ירוקים, כולל Windows.
