# HANDOFF — היומן הישן

> הועבר כמו שהוא מ-`HANDOFF.md` ב-2026-11-30 (Review 3, ‏V4, החלטת המשתמש לקצר את HANDOFF). כאן: פירוט הסבבים
> R0 עד P3, יומן ההחלטות הישן, השאלות הישנות, רשימת ה-tech debt כפי שהייתה, וה-sessions מ-Stage A עד תיקוני V1a-1
> עד V1a-5. ‏`HANDOFF.md` שומר את המצב, ההחלטות הפתוחות, הכללים הקבועים ושלושת ה-sessions האחרונים.

## מה נעשה ב-session האחרון (2026-11-22, R0)
- **Backend** (`backend/`):
  - FastAPI עם `create_app()`, `config.py` (pydantic-settings, `.env`) ו-`GET /api/health`.
  - כל השגיאות בפורמט RFC 9457 problem+json, כולל `correlation_id` ל-500.
  - fixture שחוסם DNS ו-sockets שאינם loopback בכל ה-tests. גם ל-fixture הזה יש tests.
  - 11 tests, coverage של 100%, ו-ruff, ruff format ו-pyright strict נקיים (`pyright` החליף את `mypy`, ראה למטה).
- **Frontend** (`frontend/`):
  - Vite 8, React 19 ו-TS 6.0 strict.
  - ESLint (typescript-eslint strictTypeChecked) עם חוק שאוסר import של `lightweight-charts` מחוץ ל-`src/chart/`.
  - Prettier ו-Vitest: 19 tests.
  - Shell כהה עם 5 אזורים:
    - top toolbar
    - left drawing toolbar: בחירת כלי, magnet, lock ו-hide כ-UI state
    - chart placeholder
    - watchlist סטטי עם Indices, ETFs, Stocks, Futures ו-Forex
    - bottom bar: range buttons, `%`/`log`/`auto`/`ADJ`, שעון UTC ו-health badge שעושה polling כל 10 שניות
  - כל כפתור הוא `IconButton` עם `aria-label` ו-tooltip שמופיע גם ב-hover וגם ב-focus מהמקלדת. כפתורים של פיצ'רים עתידיים נשארים focusable, ומסומנים "coming in Rn".
- **Scripts**: `setup`, `dev`, `test` ו-`lint`, בגרסת `.ps1` ובגרסת `.sh`.
- **CI**: `.github/workflows/ci.yml` רץ על ubuntu ועל windows. ב-Windows הוא מריץ את `setup.ps1` ו-`test.ps1` עצמם תחת Windows PowerShell 5.1.
- צילום מסך: `docs/img/chartlab.png` (הוחלף בסקירה 2, ‏2026-11-26).

## הצעדים הבאים (R1) — צעדים ראשונים מדויקים
1. להוסיף ל-`backend/pyproject.toml`: `numpy`, `pandas`, `yfinance` (בגרסה pinned) ו-`httpx2`. ל-dev: `pandas-stubs`.
2. לכתוב `backend/config/universe.yaml` עם Indices, ETFs, Stocks, Futures ו-Forex. הרשימה כבר מופיעה ב-`frontend/src/components/watchlist.ts`.
3. לכתוב domain models (`Interval`, `Bar`, `BarFrame`) ואת ה-protocol `DataProvider`.
4. לכתוב `RateLimiter` ו-backoff, עם tests קודם.
5. לכתוב `BarCache` (SQLite) ואת ה-planner של missing ranges, עם tests קודם.
6. לכתוב `YahooProvider`, `TiingoProvider` ו-`FixtureProvider`. אחר כך `scripts/make_fixtures.py` ו-commit של ה-fixtures.
7. `/api/symbols` ו-`/api/bars`, ואחריהם generation של TS types מ-OpenAPI (`openapi-typescript`) ל-`frontend/src/api/schema.ts`.

## R1a — מה נבנה (2026-11-22)
- `backend/app/models/`: `BarFrame` (עמודות numpy) ו-`SymbolInfo`. `backend/config/universe.toml`: 25 סימבולים ב-5 קבוצות.
- `backend/app/data/`: `validate`, `adjust`, `resample` (W/M בלי lookahead), `ratelimit` (token bucket, backoff, circuit breaker), `cache/bar_cache.py` (SQLite) ו-`bar_service.py`.
- Providers: `yahoo` (ברירת מחדל), `tiingo` (fallback למניות ול-ETFs, עם התאמה ל-splits מ-`splitFactor`), ו-`fixtures` (offline).
- API: `/api/symbols`, `/api/bars`, `/api/quotes`. ה-health מציג את שרשרת ה-providers הפעילה.
- Frontend: `Watchlist.tsx` טוען סימבולים ומחירים מהשרת. ירוק ואדום לפי כיוון השינוי; `n/a` עם tooltip לסימבול שנכשל.
- `scripts/make_fixtures.py`: מוריד snapshot קבוע (2015-01-01 עד 2026-10-30) ל-`backend/fixtures/daily/`.
- בדיקות: 102 ב-backend (coverage 97%) ו-28 ב-frontend. כוללות תשובה מוקלטת אמיתית של Tiingo (AAPL, 17–20.11.2026) ו-hypothesis properties ל-resampling.

## R2a — מה נבנה (2026-11-22)
- `frontend/src/chart/ChartEngine.ts`: המודול היחיד שמייבא את `lightweight-charts`. נרות, ו-volume בתחתית ה-pane (20% התחתונים, scale נפרד), בצבע לפי כיוון הנר (`close >= open` = ירוק). ה-crosshair מדווח את האינדקס של הנר לכל היותר פעם אחת ב-frame (`rafLatest`). `attributionLogo` נשאר דלוק.
- `chart/theme.ts` קורא את הצבעים מ-`tokens.css`. נוספו `--color-chart-grid` ו-`--color-chart-crosshair`.
- `chart/seriesData.ts`: פונקציות טהורות, כמו המרה ל-series, טווח פתיחה (150 הנרות האחרונים ועוד 5 משבצות ריקות מימין), ו-`priceFormat` לפי `decimals` של הסימבול.
- `api/bars.ts`: `useBars` מעל `/api/bars` (עד 5,000 בארים, עם `keepPreviousData` כדי שהגרף הקודם יישאר על המסך בזמן טעינה).
- `store/chartStore.ts`: Zustand store לסימבול ול-interval, שנשמר ב-localStorage (`chartlab.chart`). ערכים פגומים חוזרים לברירת המחדל AAPL 1D.
- `LegendOHLC`: שם, interval, בורסה, O/H/L/C, שינוי מול הסגירה הקודמת, ו-Vol (לא מוצג לסימבולים בלי volume).
- `IntervalSwitcher` (D/W/M) בסרגל העליון. שורה ב-Watchlist נבחרת בלחיצה או ב-Enter/Space, והשורה הפעילה מודגשת.
- **באג שנתפס בבדיקה:** ה-view סומן כ"הוצג" כבר במערך הריק שלפני התשובה הראשונה, והגרף נפתח על הנרות הישנים. תוקן ב-`ChartView` (הסימון נעשה רק כשיש בארים).
- בדיקות: 71 ב-frontend (היו 28). כוללות `ChartEngine` מול mock של הספרייה, ו-`ChartArea` עם `FakeChartEngine` (`src/test/fakeChartEngine.ts`), כי ל-jsdom אין canvas.
- בדיקה בדפדפן (Playwright, Chromium, backend במצב `OFFLINE=1` עם נתונים סינתטיים ב-scratchpad שלא נכנסו לריפו): הגרף הראשון תוך 0.6 שניות, ה-legend עוקב אחרי העכבר, החלפת סימבול ו-interval עובדות, הבחירה נשמרת אחרי רענון, ואין שגיאות ב-console.

## עדכון אוטומטי באייקון (2026-11-22)
- `scripts/update.ps1` (ו-`update.sh`): `git pull --ff-only` של ה-branch הנוכחי. אחר כך `uv sync` רק אם `uv.lock`, `pyproject.toml` או `.python-version` השתנו, או שאין `.venv`. ו-`npm ci` רק אם `package-lock.json` או `package.json` השתנו, או שאין `node_modules`.
- `dev.ps1 -Open` (האייקון) מריץ אותו לפני ההפעלה. `-NoUpdate` מדלג. אם ה-pull נכשל (אין אינטרנט, שינויים מקומיים), מוצגת אזהרה צהובה והאפליקציה עולה עם הגרסה הקיימת. רק כשל בהתקנת ספריות עוצר את ההפעלה.
- שינויים ב-`dev.ps1` עצמו נכנסים לתוקף רק בהפעלה שאחרי ה-pull (PowerShell כבר קרא את הקובץ).
- נבדק: `update.sh` ב-7 תרחישים על clone זמני עם `uv`/`npm` מזויפים (נמצא ותוקן באג: תבנית ריקה ב-`grep` גרמה ל-`npm ci` מיותר). `update.ps1` נבדק ב-CI על Windows PowerShell 5.1 (checkout רגיל ו-remote לא זמין), כי בענן אין PowerShell.

## תיקון: האייקון נסגר מיד (2026-11-22, ערב)
- **תסמין אצל המשתמש:** חלון שחור מופיע לרגע ונסגר. בצילום: ה-backend עולה עד `Application startup complete`, ואז החלון נסגר בלי `Backend is up` ובלי `ERROR`.
- **סיבה (הסבר סביר, לא אומת על Windows):** `uvicorn --reload` ב-Windows מפעיל את השרת מחדש עם `os.kill(pid, CTRL_C_EVENT)` (`uvicorn/supervisors/basereload.py`). אירוע Ctrl+C של הקונסולה מגיע גם ל-PowerShell שחולק איתו את החלון, ולכן הסקריפט נעצר בלי לעבור ב-`catch`.
- **תיקון ב-`dev.ps1`:**
  - `-Open` (האייקון) מריץ את ה-backend בלי `--reload`. `dev.ps1` רגיל מהטרמינל נשאר עם reload.
  - זמן ההמתנה ל-backend הוגדל מ-30 ל-180 שניות, עם הודעת "still starting" כל 15 שניות, כי Defender סורק את pandas בהפעלה הראשונה.
  - אם ה-frontend יוצא עם קוד שגיאה, נזרקת שגיאה והחלון נשאר פתוח.
- **branch:** העבודה עברה ל-`main`. `update.ps1`/`update.sh` מעבירים checkout ישן מ-`claude/...` ל-`main` פעם אחת, רק כשאין שינויים מקומיים וכל ה-commits המקומיים כבר ב-`origin/main`. אחרת: אזהרה צהובה ונשארים במקום.
- **בדיקות:** 6 תרחישים של המעבר ל-`main` ב-bash (scratchpad); ב-CI ב-Windows: תרחישי המעבר תחת PowerShell 5.1, ובדיקת parse לכל קבצי `.ps1`.

## R1b — מה נבנה (2026-11-22)
- **Intervals:** `1h` (מ-Yahoo) ו-`4h` (resample מ-1h). `Interval` ב-backend: `1h`, `4h`, `1D`, `1W`, `1M`.
  - Yahoo שומר 1h רק ל-730 יום אחורה. ההורדה הראשונה מתחילה 729 ימים אחורה, וה-cache שומר גם היסטוריה ישנה יותר שכבר ירדה. רענון: 5 הימים האחרונים.
  - Tiingo לא מספק 1h אצלנו (מדולג אוטומטית). ל-`^IDX` של הבדיקות אין 1h, והתשובה היא 503 ברורה.
- **Sessions** (`app/data/sessions.py`): לכל נר שעתי יש session date, זהה לתאריך של הנר היומי.
  - ל-futures יש `session_start = "18:00"`, ל-DXY `"20:00"`, ול-forex `"17:00"` (שעון ניו יורק), כך שנר של יום ראשון 18:00 שייך ל-session של יום שני.
  - נרות 4h מעוגנים לנר הראשון של ה-session: מניות 09:30 ו-13:30 (ניו יורק), futures ב-18, 22, 2, 6, 10 ו-14.
  - ADJ לנרות שעתיים: כל נר מקבל את מקדם הדיבידנד של הנר היומי של אותו session.
  - `start`/`end`/`until` ב-intraday בוחרים sessions שלמים.
- **GOLD/SILVER/USOIL:** הוצגו מעכשיו כמו שהם באמת: `GC1!`, `SI1!` ו-`CL1!` (continuous futures, כמו `COMEX:GC1!` ב-TradingView). ה-provider symbol (`GC=F`) לא השתנה, ולכן הבחירה השמורה ב-localStorage ממשיכה לעבוד.
- **Frontend:**
  - כפתורי `1h` ו-`4h` ב-`IntervalSwitcher` (לפני D/W/M).
  - `chart/timeZone.ts`: המרה של UTC לשעון ישראל (`Asia/Jerusalem`), עם offset ששמור לכל יום UTC ומחושב לכל נר בימי מעבר שעון. מדויק גם בימי DST (נבדק מול golden model לכל נר, ב-3 אזורי זמן ובשני כיווני המעבר).
  - ציר הזמן מציג שעות ב-intraday (בלי שניות). השעון בסרגל התחתון מציג שעון ישראל עם `UTC+2`/`UTC+3`.
  - סימבול שמור שכבר לא קיים ב-universe חוזר ל-AAPL.
- **OpenAPI → TS** (ADR 0008):
  - `app/openapi_export.py` כותב את `frontend/src/api/openapi.json`, ו-`openapi-typescript` 7.13 מייצר ממנו את `schema.ts`. הפקודה: `scripts/gen-api.ps1`.
  - ה-parsers קוראים שדות דרך `fieldsOf<Schemas[...]>()`, כך ששינוי שם של שדה ב-backend שובר את `tsc`.
  - gate חדש `frontend: api types` (סה"כ 9 gates), ו-test ב-backend שבודק ש-`openapi.json` מעודכן.
  - openapi-typescript מצהיר על peer `typescript ^5`; פתרנו עם `overrides` ב-`package.json` (נבדק עם TS 6.0.3).
- **Fixtures:**
  - `scripts/make_fixtures.py` כותב `backend/fixtures/daily/` (2015-01-01 עד 2026-10-30) ו-`backend/fixtures/1h/` (2026-08-01 עד 2026-10-30).
  - `scripts/make-fixtures.ps1`: `git pull`, הורדה מ-Yahoo, הרצת `test_committed_fixtures.py`, commit של `backend/fixtures` בלבד, ו-`git push`. `-NoPush` כותב ובודק בלי commit.
  - `tests/unit/data/test_committed_fixtures.py`: לכל סימבול ב-universe: הקבצים נקיים, ה-sessions של 1h תואמים לימים של daily (לפחות 90%), וה-API מחזיר נרות תקינים בכל 5 ה-intervals במצב offline. סימבול בלי קובץ מדולג (כרגע: 175 skipped).
- **בדיקות:** backend 141 (coverage 98%), frontend 89. בדיקה בדפדפן (Playwright, `OFFLINE=1` עם נתוני הבדיקה): הנר הראשון של AAA ב-1h מוצג ב-16:30 (= 09:30 בניו יורק), 4h מציג 2 נרות ל-session, השעון מציג `UTC+2`, ואין שגיאות ב-console.

## R2b — מה נבנה (2026-11-22)
- **Backend:**
  - `app/analysis/transforms.py`: Heikin Ashi (`close = (O+H+L+C)/4`, `open_t = (open_{t-1} + close_{t-1})/2`). רץ על כל ההיסטוריה **לפני** החיתוך לעמוד, ולכן עמוד = אותו קטע מהחישוב המלא (נבדק).
  - `/api/bars`: פרמטרים חדשים `before` (epoch seconds, בלעדי; נר יומי = 00:00 UTC של התאריך) ו-`transform=none|heikin_ashi`. שדה `transform` בתשובה. ה-OpenAPI types עודכנו.
  - **T1 תוקן:** אין יותר `app = create_app()` ברמת המודול. `dev.ps1`/`dev.sh` מריצים `uvicorn --factory app.main:create_app`; `app.main:app` עדיין עובד (lazy) בשביל `dev.ps1` ישן שכבר בזיכרון.
- **Frontend:**
  - `api/bars.ts`: `useBarHistory` מעל `useInfiniteQuery`: עמוד ראשון = 5,000 הנרות האחרונים, עמודים ישנים עם `before`. העמוד הבא נטען כשנשארים פחות מ-50 נרות משמאל לחלון. `ChartEngine.setBars` מזיז את ה-logical range במספר הנרות שנוספו, כך שהגרף לא קופץ.
  - `ChartEngine`: `setChartType` (נרות, נרות חלולים, bars, line, area, Heikin Ashi), `setScale` (normal/log/%, auto), `setVisibleRange`, `onVisibleRangeChange`.
  - `chart/visibleRange.ts`: כפתורי הטווח כמתמטיקה טהורה. כל כפתור עובר ל-interval שמתאים לו (1D/5D/1M/3M → 1h, 6M → 4h, YTD/1Y → 1D, 5Y → 1W, All → 1M), טוען עמודים ישנים עד שהטווח מכוסה, ואז מציג אותו פעם אחת. 1D/5D סופרים ימי מסחר (לא ימים קלנדריים).
  - `chartStore` גרסה 2: סוג גרף, scale, auto, ADJ נשמרים ב-localStorage (רשומה מגרסה 1 משודרגת לבד). הטווח הנבחר נמחק כשמחליפים interval או סימבול.
  - `SymbolSearchDialog`: הקלדת אות או ספרה בכל מקום (לא בתוך שדה טקסט) פותחת חיפוש עם האות הזו. חצים, Enter, Esc, לחיצה בחוץ; קבוצות לפי ה-watchlist; דירוג: טיקר מדויק, תחילת טיקר, תחילת מילה בשם, מכיל. הפוקוס חוזר למקום שבו היה.
  - `ChartTypeMenu` בסרגל העליון (`role=menu`, `menuitemradio`, חצים/Home/End/Esc).
  - Loaders: פס התקדמות דק אחרי 150ms, skeleton אחרי שנייה כשאין נרות, ותווית "Loading older bars…" בזמן טעינת עמוד ישן.
  - **X3 תוקן:** ה-overflow של 29px ב-1280 נבע מ-tooltip שקוף של כפתור Fullscreen שבלט מימין. כפתורי הימין מקבלים tooltip מיושר לימין (`bottom-end`). בחלון צר (≤720px לאזור הגרף) השעון וטקסט ה-API badge מוסתרים כדי שהסרגל התחתון לא יישבר.
- **Playwright (E2E):** `frontend/e2e/` עם נתונים סינתטיים דטרמיניסטיים (`e2e/data/generate.py`, seed קבוע; AAPL עם 6,500 נרות יומיים כדי לבדוק דפדוף). `serve-backend.mjs` מריץ backend עם `OFFLINE=1` על port 8010 ו-Vite על 5183 (לא מתנגש באפליקציה שרצה). 4 בדיקות: חיפוש סימבול → NVDA → 1W → log → ערכי ה-legend מול ה-CSV (כולל נר שבועי ו-ADJ) → נשמר אחרי רענון; כפתורי טווח וסוגי גרף (HA close מול הנוסחה); גלילה שמאלה טוענת היסטוריה (`before=`); אין overflow ב-1280 וב-960. ב-CI: job חדש `e2e` (ubuntu, Chromium).
- **ביצועים** (Chromium headless, dev build לא ממוזער, בענן): 5,000 נרות יומיים מצוירים 0.36–0.85 שניות אחרי התשובה; 60 צעדי zoom על 5,000 נרות בכ-2 שניות כולל ה-round trips של Playwright. עומד ביעד (<1 שנייה).
- **בדיקות:** backend 148 (175 skipped = fixtures אמיתיים שעוד לא בריפו), frontend 133 (היו 89), E2E 4. 9/9 gates ירוקים.
- **חוזה lookback ל-indicators (E5):** הוגדר ב-[ARCHITECTURE §3.2](docs/ARCHITECTURE.md). הגרף מבקש indicator בדיוק על טווח הנרות הטעונים; ה-backend מוסיף `max(25·n, 250)` נרות warm-up. כשנטען עמוד ישן, ה-indicator מחושב מחדש לכל הטווח (בלי תפירה בצד הלקוח).

## R3a — מה נבנה (2026-11-23)
- **Backend (`backend/app/indicators/`):**
  - `core.py`: `fir(x, w)` (חלון מדויק עם `sliding_window_view @ w`, בלי drift של סכום רץ) ו-`ema_recursive(x, α, n)` (seed = SMA של n הערכים התקינים הראשונים). מעליהם `sma`, `wma`, `ema` ($\alpha=\frac{2}{n+1}$), `rma` ($\alpha=\frac1n$), `source` (close/open/high/low/hl2/hlc3/ohlc4/hlcc4) ו-`shift` (offset ≥ 0 בלבד, כדי שערך בנר t לא יקרא נר עתידי).
  - `registry.py`: `IndicatorSpec`/`ParamSpec`/`OutputSpec`, ולידציה של פרמטרים (טיפוס, min/max, options, שמות לא מוכרים → 422 `invalid_params`), ו-`lookback = max(25·n, 250)`.
  - `ma.py`: `MA_TYPES` (dispatcher שישמש גם את MA Cross, Ribbon, Envelope, BB, MACD) ו-factory לממוצע עם קו אחד. סדר הפרמטרים כמו ב-TradingView: Length, Source, Offset.
  - API: `GET /api/indicators` ו-`POST /api/indicators/compute`. התשובה בעמודות (`time[]` ו-`outputs{name: [value|null]}`), לא רשימת אובייקטים. החוזה עודכן ב-[ARCHITECTURE §4](docs/ARCHITECTURE.md).
- **אימות (כמו DUT):** golden model בלולאה סקלרית לכל ממוצע, על **כל** הנרות (`rtol=1e-9, atol=1e-12`, ומיקומי NaN זהים); TA-Lib (תלות בדיקות בלבד, מדולג אם החבילה חסומה) על כל האזור התקף. EMA של TA-Lib שווה ל-EMA שלנו עד 1e-9 גם בנר הראשון, וזה מאשר את קונבנציית ה-seed. Directed tests: ramp lag = $\bar k$ בדיוק, impulse response = $h_k$, קבוע נכנס = קבוע יוצא. Hypothesis: equivariance להזזה ולסקאלה, חסם convex hull, ו-`check_no_lookahead`. Scoreboard: `backend/.reports/indicator_scoreboard.csv` (גם כ-artifact ב-CI). בדיקת API: חישוב עם `start` שווה לחישוב על כל ההיסטוריה (חוזה ה-lookback).
- **TradingView cross-check:** תבנית ב-`backend/tests/golden/tv_crosscheck.json` (3 תאריכים של AAPL 1D × כל ממוצע). ממלאים את `tv_value` מה-legend של TradingView, מריצים `make-fixtures.ps1` פעם אחת, ואז `test.ps1`. שורה ריקה מדולגת; טולרנס 0.01.
- **Frontend:**
  - `api/indicators.ts`: parsing של ה-registry, `effectiveParams` (פרמטרים ישנים שנשמרו מתמזגים עם ה-defaults), `alignToBars` (ערכים לפי זמן הנר), ו-`useIndicatorComputes` עם `keepPreviousData` (שינוי length לא מהבהב).
  - `store/indicatorStore.ts`: מופעים (uid, id, params, styles, visible) נשמרים ב-localStorage, עם sanitize ועד 20 מופעים.
  - `IndicatorsDialog`: `/` בכל מקום (לא בתוך שדה טקסט) או כפתור Indicators; חיפוש, קטגוריות, חצים, Enter, Esc.
  - `IndicatorLegend`: שורה לכל מופע: "EMA 20 close" + הערך בנר שמתחת לעכבר (או בנר האחרון), ⚠ אם החישוב נכשל, וכפתורים: עין, גלגל שיניים, ספר ("coming in L1"), הסרה.
  - `IndicatorSettingsPanel`: פאנל צד שנבנה מה-`ParamSpec`/`OutputSpec`. מספרים מוחלים 250ms אחרי ההקלדה האחרונה, select ו-checkbox מיד. שגיאה מוצגת ב-blur ונמחקת מיד כשהערך תקין. יש בו צבע, עובי קו ו-"Reset to defaults".
  - `ChartEngine.setIndicatorLines`: קו לכל output על ה-pane של המחיר. נתונים נשלחים מחדש רק כשהערכים או הנרות השתנו, כך ששינוי צבע לא מצייר מחדש.
- **באג שנמצא ב-E2E ותוקן:** ה-canvas של lightweight-charts קיבל את הלחיצות על כפתורי ה-legend (ה-z-index הפנימי שלו התחרה ב-legend). תוקן ב-`isolation: isolate` על מיכל הגרף.
- **בדיקות:** backend 421 (+ skipped של fixtures אמיתיים ושל TV cross-check), frontend 161, E2E 5 (חדשה: EMA 9 → 20 → 50 → נשמר אחרי רענון → הסתרה → הסרה, והערך ב-legend מול EMA שחושב ב-TypeScript מה-CSV).

## R3b — מה נבנה (2026-11-23)
- **Backend (`backend/app/indicators/`):**
  - `core.py` מכיל 11 ממוצעים חדשים, וכל אחד מתועד עם הנוסחה שלו:
    - **לפי Pine:**
      - `dema`: $2E-E(E)$
      - `tema`
      - `hma`: $\mathrm{WMA}_{\lfloor\sqrt n\rfloor}(2\mathrm{WMA}_{n/2}-\mathrm{WMA}_n)$, ‏$n\ge2$
      - `lsma`: ה-FIR של קו הריבועים הפחותים, עם ה-offset של `ta.linreg`
      - `alma`: חלון גאוסי, כולל `floor`
      - `swma`: $[1,2,2,1]/6$
      - `vwma`: NaN כשה-volume בחלון הוא 0
      - `mcginley`
    - **לפי TA-Lib:**
      - `kama`: seed $x_{n-1}$, ER = 1 כשה-noise ≤ change
      - `t3`: שישה EMA מדורגים עם המקדמים של Tillson
    - **לפי Ehlers:**
      - `zlema`: $\mathrm{EMA}(2x_t - x_{t-d})$
  - `ma.py`: ‏`MA_TYPES` מכיל עכשיו 15 סוגים, כל אחד עם warmup, lookback ו-`min_length` (ל-HMA ‏2). ל-KAMA ‏lookback מיוחד, $25/s^2$ (בערך 6,000 נרות), כי ה-seed שלו דועך לאט בשוק צדדי. ל-T3 ‏lookback של $50n$.
  - **Composites:**
    - `moving_average` (id `ma`): enum `ma_type` לכל 15 הסוגים.
    - `ma_cross`: שני ממוצעים מכל סוג, ופלט `crosses` מסוג `markers` שערכיו +1/‑1/NaN. החצייה ידועה רק בסגירת הנר, ולכן אין lookahead.
    - `ma_ribbon`: ארבעה ממוצעים, ברירת מחדל EMA 20/50/100/200.
    - `envelope`: קטגוריה `bands`, $B(1\pm p/100)$, וה-basis מכל סוג.
  - `ParamSpec.option_labels`, ובהתאם `ParamInfo.option_labels` ב-API: שמות תצוגה ל-enum (למשל "HMA (Hull)"). ה-API types נוצרו מחדש.
- **אימות (DUT):**
  - **golden models:** מודל בלולאה סקלרית לכל אחד מ-15 הסוגים, בלי קוד משותף עם `core`. מכסה 474 צירופים של סוג × length × dataset על כל הנרות (`rtol=1e-9`) ועל כל ה-inputs (ALMA offset/sigma/floor, KAMA fast/slow, T3 factor, LSMA offset).
  - **TA-Lib:** זהה ב-DEMA, TEMA, KAMA, T3 (כולל factor) ו-LINEARREG, כולל מיקומי ה-NaN (204 בדיקות).
  - **Directed tests:**
    - hand vectors
    - ramp lag אנליטי בדיוק: 0 ל-DEMA/TEMA/LSMA, $(s+2m-n-2)/3$ ל-HMA, $(n-1)/2-d$ ל-ZLEMA, $3(1-v)(n-1)/2$ ל-T3
    - overshoot על מדרגה לכל הממוצעים שמפצים על lag
  - **Hypothesis:**
    - קבוע נכנס = קבוע יוצא
    - equivariance (ל-McGinley רק scale)
    - חסם חלון ל-FIR אי-שליליים
    - KAMA בין $K_{t-1}$ ל-$x_t$
    - no-lookahead לכל סוג ולכל composite
    - החיצים של MA Cross = בדיוק החלפות הסימן
    - Envelope = יחס קבוע
- **באג שנמצא ב-property test ותוקן:** ב-McGinley, כש-length = 1 ויש קפיצה של 50%, הרמה הופכת לשלילית ואחר כך ענקית. אז $(x/M)^4$ עושה underflow ל-0, והייתה חלוקה באפס (exception). עברנו לסמנטיקה של Pine: חלוקה באפס נותנת `na`, ובנר הבא ה-seed מחושב מחדש מה-EMA (`na(mg[1]) ? ta.ema : ...`).
- **Frontend:**
  - `ChartEngine`: פלט `markers` מצויר כחיצים על ה-series הראשי דרך `createSeriesMarkers`: ‏`belowBar`/`arrowUp` לחצייה למעלה ו-`aboveBar`/`arrowDown` לחצייה למטה. כל ה-markers מאוחדים ל-plugin אחד, שנבנה מחדש כשמחליפים סוג גרף.
  - ה-legend מדלג על ה-markers ומציג רק את ערכי הקווים.
  - בפאנל ההגדרות ה-select מציג את `optionLabels`, ואין שורת style ל-markers.
  - ה-label ב-legend: enum בשם הקצר ("MA Cross HMA 9 SMA 21 close"), bool רק כשהוא דלוק.
- **Learn stubs:** 15 קבצים חדשים ב-`docs/indicators/`. TV cross-check: נוספו 18 שורות, תאריכיים לכל אחד מ-DEMA/TEMA/HMA/LSMA/ALMA/VWMA/McGinley ול-Envelope upper/lower.
- **בדיקות:**
  - backend: 1,000+ בדיקות. מתוכן 474 golden, 204 TA-Lib, ו-hypothesis לכל מחלקה.
  - frontend: 165 בדיקות, כולל markers ב-`ChartEngine` ו-composite בבדיקת component.
  - E2E: 6. החדשה מוסיפה Envelope, משנה את ה-basis ל-EMA, ומוסיפה MA Cross. הערכים ב-legend נבדקים מול SMA/EMA שחושבו ב-TypeScript.

## R3b — תיקונים אחרי code review (2026-11-23)
הרצנו `/code-review high` על `bc41eb0..HEAD`. הסקירה העלתה 6 ממצאים, וכולם תוקנו:
1. 🔴 **offset לא נכלל ב-lookback.**
   - הבעיה: עם offset גדול, ערכים בתחילת החלון יצאו NaN או שגויים. הבאג היה קיים כבר מ-R3a.
   - התיקון: `IndicatorSpec.total_lookback` מוסיף את ה-offset במקום אחד מרכזי, וה-API משתמש בו.
   - בדיקה חדשה: כל 19 האינדיקטורים, עם offset של עד 500, יוצאים זהים בחלון ובהיסטוריה מלאה. וידאנו שהבדיקה נכשלת בלי התיקון (14 כשלים).
2. 🔴 **KAMA:** ה-lookback מחושב עכשיו לפי `max(fast, slow)`, ו-`fast > slow` נדחה עם 422.
3. **McGinley:**
   - ירידה של יותר מ-50% בנר אחד גרמה ב-Pine לתנודות של ±1e245. עכשיו רמה ≤ 0 מוחלפת ב-EMA באותו נר. זו סטייה מכוונת מ-Pine; בכל מקרה אחר הערכים זהים.
   - בדרך נמצא ותוקן `OverflowError` כשהיחס $(x/M)^4$ חורג מטווח float. ב-Pine זה inf, ולכן הצעד הוא 0.
4. **ARCHITECTURE:** עודכנו §3.2 (טבלת lookback לפי סוג, ו-offset), §4 (פורמט markers, משמעות `warmup`, שגיאות 422) ו-§5.1 (`option_labels`, ‏`lookback`, ‏`MA_TYPES`, ‏markers).
5. **Composites:** נוספו golden models ל-MA Cross (fast, slow ו-crosses מול `golden_crosses` לפי Pine), ל-Ribbon ול-Envelope, על 6 סוגים ועל כל ה-datasets. נוספו גם hand vectors ב-`test_composites.py`.
6. **`warmup`:** תועד ב-`IndicatorSpec` וב-API שה-warmup שייך ל-output שמתחיל אחרון. warmup נפרד לכל output יתווסף ב-P4 אם יידרש.

## R3b — simplify (2026-11-23)
הרצנו `simplify` על `bc41eb0..HEAD` עם ארבעה סוקרים (Reuse, Simplification, Efficiency, Altitude), תחת המגבלות: בלי לשנות ids, פרמטרים, פלטים או ערכים, ובלי לגעת ב-golden models. כל הפלטים וה-warmups של 111 מקרים על 5 datasets יצאו **זהים ביט-לביט** לפני ואחרי.
- **Backend:**
  - `IndicatorSpec.shift` (הזזת הגרף) מחליף את הניחוש לפי שם הפרמטר `"offset"`. ה-offset של LSMA הוא offset של רגרסיה, ולכן כבר לא מוסיף lookback.
  - `ma_warmup` ו-`offset_shift` ב-`ma.py`. ה-specs של t3, ‏kama, ‏alma, ‏lsma וה-composites לוקחים warmup ו-lookback מ-`MA_TYPES` במקום להעתיק נוסחאות.
  - `MA_TYPES` נכתב מחדש עם `_plain` ו-warmup ברירת מחדל `n-1`.
  - `ma_cross._legs`.
  - `core.shift` משתמש ב-`lagged`, ו-`ema_recursive` משתמש ב-`adaptive_recursion`, כך שיש לולאת IIR אחת בלבד.
  - קבועי ברירת המחדל של KAMA ו-ALMA עברו ל-`core`.
  - ה-lookback של KAMA לפי `slow` עם רצפה של 250.
- **Frontend:**
  - `toMarkers` עבר ל-`seriesData.ts` ונכתב כלולאה אחת לפי סדר הזמן, בלי מיון.
  - `setMarkers` שומר את מערך ה-markers המוכן, בלי השוואה ידנית של 7 שדות. החלפת סוג גרף משתמשת במערך השמור.
  - `IndicatorLine.plot` מקבל את כל סוגי ה-plot. ההחלטה "histogram/area כקווים עד R4" נמצאת עכשיו רק ב-`ChartEngine`.
  - `valueOutputs` משותף ל-legend ולחלון ההגדרות.
- **דילגנו (בכוונה):**
  - hook של `validate` ב-registry (KAMA ו-HMA בדחייה לפני טעינת נתונים): ההתנהגות זהה (422), ונשקול כשיהיו עוד בדיקות בין-פרמטריות.
  - kernel משולב ל-HMA: משנה ערכים ב-5e-16.
  - EMA inline ב-McGinley: חוסך 1.7ms ומסבך את הלולאה.
  - prefix sums ל-VWMA: משנה נומריקה.
  - איחוד `ma_indicator` עם ה-specs המותאמים: refactor גדול מדי.

## L1 — מה נבנה (2026-11-23, S4)
- **Backend:**
  - `app/analysis/response.py`: ה-filter response של כל אינדיקטור נמדד ע"י הרצת הקוד האמיתי על נתונים סינתטיים: impulse אחרי ה-warm-up, ‏step ו-ramp.
    - מה מחושב: DC gain, lag $\bar k$, ‏NRF, תגובת תדר (DTFT ישיר ב-121 periods לוגריתמיים 2–200), group delay ו-ramp lag.
    - לינאריות **נמדדת** (superposition על random walks ובדיקה שה-volume לא משנה את הפלט). VWMA, ‏KAMA ו-McGinley מקבלים רק step/ramp ו-`reason`.
    - מספר ה-taps הוא פי 2 מה-lookback, כדי שה-lag (moment ראשון) יהיה מדויק ל-1e-9.
  - `POST /api/indicators/response` (POST ולא GET כמו ב-PLAN, כי `params` הוא אובייקט חופשי) ו-`GET /api/learn/{slug}` (רק slugs של אינדיקטורים רשומים).
  - בדיקות directed: הערכים הנמדדים שווים לנוסחאות הסגורות של PLAN §5.3 לכל הממוצעים הלינאריים, ב-n=9/20/50.
- **Frontend:**
  - כפתור הספר ב-legend פותח drawer מימין. ה-drawer נטען lazy, והגרף נשאר גלוי.
  - טאב **Page**: Markdown עם KaTeX (react-markdown + remark-math + rehype-katex). ‏katex מוצמד ל-0.19 דרך `overrides` בגלל advisory בגרסה 0.16.
  - טאב **Filter view**: גרפי SVG של impulse (stems כשיש ≤64 taps), ‏step, ‏|H| ב-dB לפי period ו-group delay.
    - כל גרף כולל crosshair, ‏tooltip וקריאת ערכים עם החצים.
    - יש טבלת Lag / NRF / Lag on a trend / DC gain / Overshoot.
    - "Compare with" מציג ממוצע שני באורך שבוחרים, עם כפתור "Add … to chart".
  - צבעי סדרות: `--color-series-1/2` (פלטה מאומתת ב-validator של dataviz, dark ו-light).
- **תוכן:** 19 דפי learn מלאים ברמת MSc EE, עם גזירות של lag, ‏NRF ו-H(ω).
  - כל המספרים נמדדו ב-`filter_response` או נגזרו בצורה סגורה ונבדקו מולו.
  - הכול מתקמפל ב-KaTeX במצב strict.
  - נוספו נוסחאות סגורות ל-NRF של DEMA, ‏TEMA ו-ZLEMA, שב-PLAN היו "numeric".
- **תיקוני תיאור שעלו בכתיבה (בלי שינוי ערכים):**
  - ‏docstring של KAMA: ה-c בריבוע, ולכן אורכי ה-EMA הם 3.5 ו-479.5, לא F ו-S.
  - ה-seed residual של RMA הוא e^-24 ולא e^-25.
  - SWMA הוא טרפז (SMA2∘SMA3) ולא משולש.
  - SMA מסוכם במדויק לכל חלון.
- **ממצאים מעניינים בדפים:**
  - ה-lag של KAMA על נתונים "רועשים" ארוך פי ~190 מה-lag על step (ה-Filter view מראה רק את המקרה המהיר).
  - McGinley 14 מתנהג כמו RMA14 = EMA27.
  - האיתות של MA Cross מגיע מאוחר מממוצע שני ה-lags (SMA 9/21: ‏10 ברים לעומת הערכה של 7).
- **בדיקות:** ‏vitest ל-`plotScale`, לפרסור ול-drawer (כולל compare, אורך לא חוקי ו-"-0.00"), ו-E2E שפותח את ה-drawer של SMA 9 ובודק KaTeX, ‏Lag 4.00, ‏NRF 0.111 ו-DC gain 1.000.

## L1 — ponytail ו-code review (2026-11-23)
- **ponytail (full):**
  - ה-frontend כבר לא מפרסר את `linear` שלא היה בשימוש. ב-API הוא נשאר.
  - פונקציית `series` אחת ב-`FilterView` במקום שתיים.
  - שאר הקוד כבר היה רזה.
- **code-review high** (`0f913aa..HEAD`): 7 ממצאים, וכולם תוקנו.
  1. ‏`truncated` חושב לפי תקציב ה-lookback, ולכן סימן FIR ארוך (SMA 1500) כ-"approximate". עכשיו הוא נקבע לפי ה-tap האחרון שנמדד.
  2. פלט לא-לינארי עם gain ≠ 1 (Envelope על KAMA) נורמל כאילו ה-gain הוא 1, וה-ramp lag יצא −1305. עכשיו ה-gain נלקח מהבר השטוח.
  3. ה-tooltip היה נעול לטווח של הסדרה הראשונה. עכשיו הוא הולך לפי הסדרה הארוכה ומציג — אחרי סוף הסדרה הקצרה.
  4. ‏`keepPreviousData` הציג נתוני השוואה ישנים תחת השם החדש.
  5. שגיאה בבקשת השוואה לא הוצגה.
  6. ה-focus לא חזר לכפתור ה-Learn בסגירת ה-drawer, ועבר ל-tab הלא נבחר.
  7. נוסף ADR 0009 לצינור Markdown + KaTeX.
- **simplify:** לא הורץ. אחרי ponytail וה-review אין כפילות או מורכבות ששווה להוריד.
- 9/9 gates ירוקים, ‏backend 1,202, ‏frontend 183, ‏e2e 7/7.

## R3c — מה נבנה (2026-11-23, S5)
- **Backend:**
  - 8 אינדיקטורים חדשים: `bb`, ‏`rsi`, ‏`macd`, ‏`stoch`, ‏`atr`, ‏`obv`, ‏`vwap` ו-`vol_sma`, כל אחד בקובץ משלו ב-`app/indicators/`.
  - primitives חדשים ב-`core.py`: `stdev` (σ של אוכלוסייה, שני מעברים בבלוקים), `highest`, `lowest` ו-`true_range`.
  - `apply_ma_valid`: מריץ MA על הקלט החל מהערך התקף הראשון. משמש ל-smoothing של RSI ול-signal של MACD, עם כל 15 הסוגים. ה-basis של BB משתמש ב-`apply_ma` הרגיל.
  - `BarFrame.session`: עמודה אופציונלית ל-VWAP, נבנית ב-intraday בלבד. ב-daily התוצאה NaN.
  - `ParamSpec.requires` ו-`OutputSpec.requires`: פרמטר או קו שפעילים רק כשה-bool או ה-enum שהם תלויים בו דולק (True או לא `"none"`). ב-RSI זה חל על אורך ה-smoothing, על ה-BB ועל הקווים שלהם.
  - `filter_response` מודד רק outputs שעל ברים שטוחים הם כפולה קבועה של המחיר. לאוסילטורים מוחזר `outputs: []`.
- **בדיקות:** golden על כל הברים (`rtol=1e-9`), ‏TA-Lib על האזור המתכנס (הסטיות המתועדות מפורטות ב-docstrings), ‏properties כולל `check_no_lookahead` לכל אינדיקטור ולכל 15 סוגי ה-MA כ-smoothing, ועוד 12 שורות TV cross-check. ‏backend: 1,829 בדיקות.
- **Frontend:**
  - `overlay: false` פותח pane לכל instance. ה-pane נמחק אחרי שהקו האחרון שלו מוסר, ויש בו legend משלו בראשו וקווי levels מקווקווים.
  - מילוי בין קווים (`BandFill`, primitive), ‏histogram של MACD בארבעה צבעים, ‏Volume SMA על סקאלת ה-volume, ו-OBV בפורמט K/M/B.
  - פאנל ההגדרות מאפיר inputs לא פעילים, וה-legend משמיט אותם יחד עם הקווים הכבויים.
  - החיפוש בחלון ה-Indicators מציג קודם את הקבוצה עם ההתאמה הטובה ביותר. לפני כן "rsi" הציג EMA ראשון, כי ב-description שלו מופיעה המילה "Recursive".
- **E2E:** הוספת RSI ו-BB, בדיקה שה-smoothing מאפיר את השדות, שינוי האורך של BB ל-30 והסרת RSI. הערכים נבדקים מול מימוש ייחוס ב-TS.
- **ponytail ו-code review (high):** ‏ponytail מצא רק map מיותר אחד בחיפוש. ה-review מצא 6 ממצאים, וכולם טופלו:
  1. **(חשוב) lookback של Stochastic:** הוא קרא רק את `k_length`. עם smoothing ארוך, החלון הראשון של כל עמוד יצא ריק. עכשיו ה-lookback הוא $\max(25k, \text{warmup})$, ונוסף טסט שמוודא שחלון עם lookback נותן את ערכי ההיסטוריה המלאה.
  2. צבעי ה-histogram של MACD עכשיו כמו ב-TradingView (`hist[1] < hist`): בר ראשון או בר ששווה לקודם נחשב "לא עולה".
  3. ה-`ResizeObserver` מפסיק לעקוב אחרי pane שנסגר (קודם הייתה דליפה).
  4. ‏`lookback` ב-API: תועד הערך 1000000000, שמשמעו "כל ההיסטוריה" (OBV). שינוי המשמעות לבארים שנטענו בפועל היה שובר את החוזה הקיים.
  5. תוקן ב-HANDOFF מי משתמש ב-`apply_ma_valid`.
  6. קו על סקאלת ה-volume (Volume SMA) מוסתר בסימבול בלי volume (forex, מדדים).
- **פתוח:** ה-legend ב-pane מציג ערכים לפי מספר הספרות העשרוניות של הסימבול (ל-U1). בנוסף, ‏ARCHITECTURE §5.1 עודכן: `fills` ו-`intraday_only` לא קיימים, ובמקומם יש `style` ו-`session`.

## U1a — מה נבנה (2026-11-23, S6a)
קדמה לו סקירת UX/UI עם עמוד הצעות והדגמות חיות (Artifact). המשתמש בחר: להישאר עם הצבעים של TV, תנועה שקטה, חצי מסך מספיק, פרופיל UX, כל ההצעות, בשני סבבים.
- **פרופיל וטוקנים:** `.ux-profile.md`; ‏`--font-size-xs` (11px) נמחק, וכל ה-meta עובר ל-`--font-size-sm` (12px); ‏tokens לתנועה (`--duration-base` 200, ‏`--duration-exit` 150, ‏`--ease-out`/`--ease-in`); ‏`kbd` גלובלי אחד; צללים רכים עם קו הארה עליון (`--shadow-overlay`, ‏`--shadow-panel`) במקום 40–45% שחור.
- **כפתורים:** כפתורים של "coming in Rn" בשקיפות 50% עם נקודה כתומה. ה-tooltip הוא אלמנט אמיתי (ולא `::after`), והקיצור מוצג בתוכו כ-`kbd`. ה-tooltips מתחילים בפועל ("Add indicator", "Edit settings: EMA 9"). ב-ChartTypeMenu יש עכשיו טבעת focus.
- **אנימציות:**
  - `SlidingPill`: גלולה שמחליקה בין כפתורי ה-interval והטווח.
  - `usePresence`: פאנלים, דיאלוגים, התפריט וה-toast יוצאים באנימציה של 150ms, במצב `inert`. כשהמשתמש מבקש פחות תנועה, או ב-jsdom, הסגירה מיידית.
  - `usePriceFlash`: הבזק ירוק או אדום על המחיר האחרון ב-Watchlist ועל C ב-legend. ב-legend ההבזק מופיע רק כשמוצג הבר האחרון.
- **Legend:**
  - ריחוף או focus על שורה מעמעם את שאר הקווים ל-20% (`presentLines`; משנה רק options, לא data).
  - אינדיקטור חדש מצויר עבה ב-2px למשך 700ms, והשורה שלו מהבהבת פעם אחת.
  - שמות קצרים: מספרים תמיד, ו-source, סוג או מתג רק כשהם שונים מברירת המחדל ("MACD 12 26 9", "EMA 9", "EMA 9 hl2").
- **Undo:** הסרת אינדיקטור מציגה toast עם Undo ל-5 שניות, שמחזיר אותו למקומו עם ההגדרות (`remove` מחזיר `{instance, index}`, ו-`restore` מחזיר אותו).
- **גרף:**
  - שדה `level_fill` ב-registry (RSI 30–70, ‏Stochastic 20–80), שמצויר כ-`BandFill` בצבע הקו ב-8%.
  - volume ב-35%.
  - קו הפרדה בין panes בצבע הגבול, שנדלק בריחוף.
  - כפתור "»" שחוזר לבר האחרון אחרי גלילה אחורה.
  - `auto` מסונכרן: גרירת ציר המחיר מכבה אותו ולחיצה כפולה מדליקה (LWC משנה את `autoScale` בעצמו, וה-engine מדווח על כך).
- **חצי מסך:** מתחת ל-1100px ה-Watchlist נפתח כפאנל צף מכפתור ה-Watchlist ונסגר ב-Esc, בכפתור או בלחיצה בחוץ. במסך רחב אותו כפתור מקפל את העמודה.
- **מקלדת:** `?` (או כפתור המקלדת בסרגל העליון) פותח מפת קיצורים. עד שמוסיפים אינדיקטור ראשון, ה-legend מציג "Press / to add an indicator".
- **Watchlist:** `—` במקום `n/a`, ופחות padding, כך ש-Chg% כבר לא נחתך.
- **באגים שנתפסו בבדיקות:**
  1. **(E2E)** פאנל שיוצא באנימציה החזיר את ה-focus לכפתור שפתח אותו 150ms אחרי הסגירה, וגנב אותו מדיאלוג שנפתח בינתיים (אותיות שהוקלדו בחיפוש אבדו). עכשיו `restoreFocus` מחזיר focus רק אם הוא עדיין על ה-body או בתוך הפאנל.
  2. **(צילום)** בזמן ריחוף, מילוי ה-RSI נעשה חזק במקום חלש, כי `withAlpha` החזיר צבע rgba כמו שהוא. עכשיו הוא מכפיל את ה-alpha.
- **ניקוי (ponytail ← code-review high ← simplify):**
  - **ponytail:** איחוד של `CloseField` לתוך `Field`; ה-timer של ה-emphasis עבר ממשתנה גלובלי במודול ל-effect; ה-undo ב-toast הוא חובה.
  - **code review:** 10 ממצאים. תוקנו 9:
    - ה-Learn drawer לא הציג אנימציית יציאה.
    - דיאלוג הקיצורים לא חסם את ה-hotkeys האחרים, ונפתח modal על modal.
    - העמעום לא חל על histogram ועל fills.
    - הבזק שגוי בזמן החלפת ADJ.
    - פתיחה מחדש בזמן אנימציית יציאה החזירה state ישן (נוסף `key` ב-`usePresence`).
    - גרירת ציר שהסתיימה מחוץ לגרף לא כיבתה את `auto`.
    - משך ההבהוב של שורה חדשה לא תאם את משך ההדגשה.
    - Esc כפול סגר גם את ה-Watchlist הצף.
    - הדגשה עד 4px הוסברה בתיעוד.
    הממצא היחיד שלא שונה: שני רכיבים בקובץ `ShortcutsDialog.tsx`, באותה תבנית Dialog/Panel כמו `IndicatorsDialog` ו-`SymbolSearchDialog`.
  - **simplify** (4 סוקרים: שימוש חוזר, פישוט, יעילות, עומק):
    - `isBareKeyOutsideField` משותף ל-3 ה-hotkeys, ו-`selectModalOpen` אחד.
    - `usePresence` מחזיר `attrs` לפריסה, ונמחקו שכפולים.
    - ה-presence של ה-Learn drawer עבר ל-ChartArea, וה-latch נמחק.
    - עמעום של קו רגיל כבר לא שולח את ה-data מחדש.
    - blur בתוך השורה לא מאפס את העמעום.
    - `usePriceFlash` לא מרנדר פעמיים בתנועת crosshair.
    - `kbd` גלובלי; ‏`--font-size-xs` ו-`--duration-slow` נמחקו; משכי האנימציה של ה-toast וההבהוב נקבעים מ-TS.
    - **דולג:** keyframes משותפים, כי CSS Modules מחליף את שמות האנימציות בשמות מקומיים; רכיב `ModalDialog` משותף, ‏`useDismiss` ו-`useTimeout`, כי אלה שינויי מבנה גדולים מהסבב; ‏`BandFill` בזמן קבוע לפס קבוע (רווח קטן).
- **בדיקות:** ‏frontend: 208 (היו 189); ‏E2E: 10 (היו 8): Watchlist צף ב-960, ‏`?`, ‏Undo; ‏backend: 1,854. `test.sh`: כל 9 השערים ירוקים. ב-ux-audit אין גלישה ב-1280 וב-960, ואין שגיאות ב-console.

## U1b — מה נבנה (2026-11-23, S6b)
- **Backend:** `/api/quotes` מחזיר גם `spark` (20 הסגירות האחרונות), ‏`day_low`/`day_high` ו-`low_52w`/`high_52w` (‏365 ימים אחורה מהבר האחרון, low ו-high, לא מותאמים).
- **Watchlist:**
  - עמודת sparkline (‏36px; ירוקה כשהסגירה האחרונה מעל הראשונה).
  - כרטיס סימבול בתחתית, לסימבול שבגרף, שאפשר לקפל: מחיר גדול עם הבזק, שינוי, בורסה, סטטוס, וסרגלי טווח יומי ו-52 שבועות.
  - ה-sidebar הורחב ל-320px כדי ש-Chg% ייכנס.
- **סטטוס בורסה** (`marketHours.ts`): לפי שעות מסחר באזור הזמן של הבורסה, בלי חגים (ה-tooltip אומר זאת).
  - בלי `session_start`: ימים ב'–ו' 09:30–16:00.
  - עם `session_start` (futures, ‏forex, ‏ICE): מיום א' בשעת הפתיחה עד יום ו' 17:00, עם הפסקה יומית מ-17:00 עד הפתיחה.
  - מוצג גם כנקודה ב-legend.
- **Theme:** מתג light/dark בסרגל העליון (כהה כברירת מחדל, נשמר ב-`chartlab.theme`). `ChartEngine.setTheme` צובע מחדש בלי לאבד data או viewport.
- **צילום:** כפתור המצלמה פותח תפריט Copy image (`Alt+S`) / Download PNG.
  - בראש התמונה פס כותרת: סימבול, שם, interval, בורסה, OHLC אחרון ותאריך.
  - ‏toast מאשר את הפעולה או מסביר למה נכשלה.
  - `ActionMenu` הוא רכיב popup שמשמש גם את תפריט הקליק הימני.
- **קליק ימני:** Reset chart view, ‏Add indicator, ‏Copy price (המחיר בגובה הסמן, רק ב-pane של המחיר), ‏Copy chart image, ‏Log ו-% (כ-checkbox), ‏Remove all indicators.
  - ההסרה של כולם עוברת דרך `ConfirmDialog` שנוקב בשמות, ואחריה יש Undo.
  - `ChartView` מקבל prop אחד, `command` (latest/reset).
- **`Ctrl+K`:** פלטת פקודות על סימבולים, הוספת אינדיקטורים, פעולות גרף (interval, סוג גרף, טווחים, log, %, auto, ADJ), פעולות תצוגה (theme, ‏Watchlist, קיצורים) ופעולות על אינדיקטורים קיימים (עריכה, Learn, הסתרה, הסרה עם Undo).
  - מצב ה-Watchlist עבר ל-uiStore.
- **בדיקות:**
  - frontend: 230 (היו 208).
  - E2E: 13 (היו 10): הורדת PNG, ‏`Ctrl+K`, קליק ימני.
  - `test.sh`: כל 9 השערים ירוקים.
  - backend: 1,856.
  - נמצא ותוקן: הסבולת בבדיקת ה-property של VWAP הייתה שגויה במחירים שליליים (באג בבדיקה מ-R3c, שה-hypothesis מצא).
- **ניקוי (ponytail ← code-review high ← simplify):**
  - **ponytail:** מונה האינדיקטורים מה-views, ‏`onClose` יציב לתפריט, ו-div מיותר אחד נמחק.
  - **code review:** 9 ממצאים. תוקנו 8:
    - פס הכותרת בצילום לא התאים למסך HiDPI.
    - לחיצה שנייה על המצלמה לא סגרה את התפריט.
    - חלון האישור לא חסם את ה-hotkeys.
    - Undo פתח מחדש פאנל של אינדיקטור שהוסר.
    - Download PNG לא עבד ב-Firefox.
    - `Alt+S` לא עבד ב-Mac.
    - ה-toast כתב "1 indicators".
    - צבע הטקסט של כפתור המחיקה לא היה token.
    לא שונה בזמנו: `PalettePanel` בתבנית Dialog/Panel. ב-U1c כל הדיאלוגים עברו ל-`ModalShell` ול-`SearchDialog`, וכל רכיב בקובץ משלו.
  - **simplify** (4 סוקרים):
    - `setTheme` שולח מחדש רק את הנרות ואת ה-volume.
    - `MarketStatus` עם memo, ושעות המסחר משתמשות ב-`zoneOffsetSeconds` הקיים.
    - `useChartSnapshot` בונה את הטקסט רק כשמצלמים.
    - `indicatorActions`: הוספה והסרה משותפות לכל המקומות. ההוספה מהפלטה מודיעה כשהגרף מלא.
    - `useAppHotkeys` עם `useGlobalHotkey`: כל הקיצורים במקום אחד, וארבעה hooks נמחקו.
    - הפלטה נרשמת רק לשדות שהיא מציגה, ו-Tab נלכד בה.
    - `formatChange` משותף; ‏`themeStore` עם `sanitizePersisted`; ‏searchsorted ב-backend.
    - **דולג** (שינויי מבנה גדולים בקוד שקדם לסבב):
      - מעטפת משותפת לשלושת דיאלוגי החיפוש.
      - `ChartTypeMenu` מעל `ActionMenu`.
      - שדה `modal` אחד במקום דגלים נפרדים.
      - העברת ה-engine ל-ChartArea במקום props של "בקשה".
  - **E2E:** בדיקת הקליק הימני נכשלה לפעמים, כי היא לחצה לפני שהנרות נטענו. נוספה המתנה לנרות.
- **שמות קבצים:** `marketStatus.ts` שונה ל-`marketHours.ts`, כי לצד `MarketStatus.tsx` הוא היה שובר את Windows (כלל ב-CLAUDE.md).

## U1c — ניקוי מבני (2026-11-23)
- **`uiStore.modal`:** שדה אחד לדיאלוג הפתוח (`symbols`, ‏`indicators`, ‏`shortcuts`, ‏`palette`, ‏`confirmRemoveAll`) עם `openModal` ו-`closeModal`. דיאלוגים לא יכולים להיערם, ו-`selectModalOpen` הוא השוואה אחת.
- **`ModalShell`:** מטפל ב-backdrop, בכותרת, ב-Esc, בלכידת Tab ובהחזרת ה-focus.
- **`SearchDialog`:** שדה combobox מעל רשימה מקובצת. חיפוש הסימבולים, האינדיקטורים, הפלטה, הקיצורים וחלון האישור בנויים עליהם, כל רכיב בקובץ משלו (החלטת המשתמש: לשמור על הכלל, בלי חריגה).
- **`ActionMenu`:** תומך ב-radio, באייקונים ובפריט פעיל התחלתי. `ChartTypeMenu` בנוי עליו, ו-CSS התפריט עבר ל-`ActionMenu.module.css`.
- **גישה ישירה ל-engine:** `ChartView.onEngine` מוסר את ה-engine ל-ChartArea, שקורא לו ישירות ("חזרה להווה", Reset view, צילום). ה-props `command` ו-`snapshot` נמחקו.
- **code review (high):** 5 ממצאים, וכולם תוקנו:
  - תפריט שנפתח מחדש בזמן אנימציית הסגירה איבד את המקלדת (נוסף `key`).
  - חץ ברשימה ריקה השאיר את הבחירה במינוס 1. הבאג היה קיים עוד לפני הסבב.
  - מזהי האפשרויות מחושבים לפי מיקום, כדי שיהיו ייחודיים.
  - ה-memo של החיפוש חזר.
  - HANDOFF עודכן.
- **ponytail:** ‏CSS התפריט קיבל את שם הרכיב שמשתמש בו.
- **simplify:** לא הורץ, כי הסבב עצמו הוא פישוט: 23 קבצים, ‏225 שורות פחות.
- **בדיקות:** frontend: 231; ‏E2E: 13.

## R4a — כלי ציור, חלק א' (2026-11-23)
- **החלטות המשתמש:** ‏R4 מתפצל ל-R4a ול-R4b; עריכה בסרגל צף ובפאנל צד חי; תפריט נפתח לכל קבוצה בסרגל השמאלי.
- **Backend:**
  - `GET/PUT /api/drawings/{symbol}`: מסמך עם `schema_version` 1, שנשמר ב-SQLite ‏`app.db` עם revision. אם ה-revision לא תואם, מוחזר 409 `revision_conflict`.
  - מודלים ב-pydantic בודקים לכל כלי את מספר הנקודות ואת ה-props שלו (`text`: ‏text ו-font_size; ‏`rectangle`: ‏fill).
  - `migrate()` היא התשתית לגרסאות סכמה הבאות.
- **פונקציות טהורות** (`drawings/`, עם בדיקות יחידה):
  - גיאומטריה: מרחק מקטע, מקרן ומקו, פגיעה במלבן, חיתוך Liang–Barsky ונעילה ל-45°.
  - מיפוי זמן ↔ אינדקס בר: שבר בתוך בר; פער (סוף שבוע) שייך לבר שלפניו; אקסטרפולציה מעבר לקצוות.
  - magnet חלש וחזק ל-O/H/L/C.
  - `shapes.ts`: מודול אחד שמשמש גם את בדיקת הפגיעה וגם את הרינדור.
- **גרף:** ‏`DrawingLayer` הוא primitive אחד על הסדרה הראשית, שמקרין את העוגנים בכל ציור מחדש. ‏ChartEngine מספק `project`, ‏`unproject`, ‏`barAt`, ‏`paneSize` ו-`setPanZoom`.
- **`DrawingManager`:**
  - ציור בקליק-קליק או בגרירה; ריחוף, בחירה, הזזה, ידיות, ו-Shift לנעילה ל-45°.
  - magnet; ‏Del עם Undo; ‏Esc; לחיצה כפולה פותחת את ההגדרות.
  - "הישאר בציור", נעילת הכול והסתרת הכול.
- **ממשק:**
  - קבוצות בסרגל השמאלי עם תפריט נפתח. הכפתור חוזר על הכלי האחרון שנבחר בקבוצה.
  - `Alt+T`, ‏`Alt+H`, ‏`Alt+V` ו-`Alt+Shift+H`.
  - סרגל צף לציור נבחר: צבע, עובי, סגנון קו, הגדרות, נעילה ומחיקה.
  - פאנל צד חי: טקסט (שורה אחת), סגנון, מחיר לכל עוגן (מתעדכן גם בגרירה) ונעילה.
- **שמירה:** ‏`useDrawingsSync` טוען לפי סימבול ושומר עם debounce של 600ms. שמירה ממתינה נשלחת לפני מעבר סימבול, ואחרי 409 הציורים נטענים מחדש. רק שמירה אחת יוצאת בכל רגע, וכל אחת נבנית על ה-revision שהקודמת החזירה.
- **באגים שנתפסו בבדיקות:**
  - הקליק השני בקו לא עדכן את הנקודה אם לא הייתה תזוזה לפניו (למשל במגע).
  - בזמן מעבר סימבול, שמירה ממתינה לא נשלחה.
- **code-review ‏(high) על R4a:** עשרה ממצאים, תשעה חשובים ואחד קטן. כולם תוקנו:
  - במעבר סימבול, הציורים של הסימבול הקודם נשארו על הגרף עד שהחדש נטען, ואפשר היה לערוך אותם. עכשיו `unload()` מנקה אותם מיד.
  - ‏Undo אחרי מעבר סימבול החזיר את הציור לסימבול הלא נכון. עכשיו `restore` פועל רק על הסימבול שממנו נמחק.
  - שתי שמירות במקביל שלחו את אותו revision, והשנייה קיבלה 409 שגוי. עכשיו השמירות עוברות אחת אחרי השנייה.
  - קליק לפני שהציורים נטענו יצר ציור שנמחק בטעינה. עכשיו ה-manager מתעלם מקלט עד שיש סימבול.
  - ‏Esc ו-Del הגיעו לגרף גם כשדיאלוג פתוח. עכשיו `blocked()` חוסם אותם.
  - שחרור עכבר אחרי קליק בסרגל הכלים סיים ציור בטעות. עכשיו נספר רק שחרור שהתחיל על הגרף.
  - החלפת כלי באמצע ציור השאירה טיוטה, ו-pan/zoom נשאר כבוי. עכשיו הטיוטה נמחקת ו-pan/zoom חוזר.
  - שדות המחיר בפאנל לא התעדכנו בגרירה. עכשיו הם controlled.
  - "הסתר הכול" השאיר בחירה, ו-Del מחק ציור נסתר. עכשיו הבחירה מתאפסת. הוסרה גם תיבת ההסתרה לציור בודד, שלא הייתה דרך להחזיר ממנה.
  - (קטן) מלבן בלי `fill` צויר מלא אבל לא נתפס מבפנים. עכשיו הפגיעה תואמת לרינדור. ‏ChartView מדווח שה-engine נעלם לפני `dispose`.
- **ponytail:** עזר אחד (`follow`) מזיז את העוגנים שעוד לא הונחו; ה-manager משתמש בבדיקת `isBareKeyOutsideField` המשותפת; הוסרו exports שאיש לא משתמש בהם.
- **simplify:** לא הורץ. אחרי ה-review וה-ponytail לא נשארה כפילות או מורכבות שמצדיקה אותו.
- **בדיקות:**
  - frontend: 267 (היו 231).
  - E2E: 14: ציור קו מגמה, טעינה מחדש, הזזה ומחיקה ב-Del.
  - backend: 1,870.

## R4b — כלי ציור, חלק ב' (2026-11-23)
- **החלטות המשתמש:** טבלת רמות Fib מלאה (הצגה, יחס וצבע); קווים עם רצועות צבע ותוויות "יחס (מחיר)"; כלי מדידה כמו ב-TradingView; פח בתחתית הסרגל עם תפריט.
- **כלים:**
  - ‏Fib retracement ‏(`Alt+F`): הרמה 0 על העוגן השני, $p(r) = p_1 - r(p_1 - p_0)$.
  - ‏Fib extension: שלושה עוגנים, $p(r) = C + r(B - A)$. הרמות מתחילות ב-C, ורוחבן כרוחב A–B.
  - ערוץ מקביל: שלושה עוגנים, עם מילוי וקו אמצע מקווקו.
  - טווח מחיר, טווח תאריך וטווח מחיר+תאריך. התווית מציגה שינוי ואחוז, מספר ברים ומשך, ונפח בטווח המשולב.
  - הרמות הן מחירים שעוברים דרך סקאלת המחיר, ולכן הן נכונות גם בסקאלה לוגריתמית.
- **פח:** תפריט עם "הסר ציורים", "הסר אינדיקטורים" ו"הסר הכול". כל אפשרות פותחת דיאלוג אישור שמציין את הכמות ואת שמות האינדיקטורים. ‏Undo אחד מחזיר הכול. ‏`RemoveConfirm` מחליף את הדיאלוג שהיה ב-ChartArea.
- **באג של R4a שנתפס ב-E2E:** ‏`logicalToCoordinate` של lightweight-charts מחזיר 0 לאינדקס לא שלם. לכן ציור שעוגן שלו נופל באמצע בר (עוגן יומי ב-1W) קפץ לקצה השמאלי. ‏`logicalToX` עושה אינטרפולציה בין הברים השכנים.
- **ponytail:** פונקציית `plural` אחת, ורשימת התפריט מטבלה.
- **code-review ‏(high):** שמונה ממצאים, שניים חשובים ושישה קטנים. כולם תוקנו:
  - ‏Fib שכל הרמות שלו מוסתרות לא היה ניתן לבחירה. עכשיו גם קו המגמה המקווקו תופס אותו.
  - כשעוגן נופל באמצע בר (אחרי מעבר interval), הנפח ומספר הברים חושבו מבר שגוי, בגלל עיגול. עכשיו כל עוגן שייך לבר שמכיל אותו (floor), דרך הפונקציה הטהורה `spanBetween`.
  - ‏(קטן) הנפח חושב על N+1 ברים. עכשיו הוא על N הברים שאחרי העוגן הראשון.
  - ‏(קטן) כלי המדידה התעלמו מעובי הקו ומהדגשת הריחוף.
  - ‏(קטן) ‏Undo של "הסר הכול" לא עשה כלום אם צוירו ציורים חדשים בינתיים. עכשיו הציורים שהוסרו חוזרים לפני החדשים.
  - ‏(קטן) ‏Shift בגרירת ידית הרוחב של ערוץ נעל אותה ל-45°. עכשיו היא זזה חופשי.
  - ‏(קטן) עדכון התיעוד (README, ‏ROADMAP, ‏ARCHITECTURE §5.2).
  - ‏(קטן) כפתור הפח ללא מה להסיר הוכרז כתפריט. עכשיו הוא `aria-disabled`.
- **simplify:** לא הורץ. אחרי ה-review וה-ponytail לא נשארה כפילות שמצדיקה אותו.
- **בדיקות:**
  - frontend: 284.
  - E2E: 15. נוסף: Fib, טעינה מחדש, מעבר ל-1W והסרה מתפריט הפח.
  - backend: 1,878.

## R5 — מבנה שוק (2026-11-23)
- **החלטות המשתמש:** ‏gaps פתוחים בצבע וסגורים דהויים; קווי H/L/C של היום, השבוע והחודש הקודמים, **בלי** קווי 52 שבועות; ‏pivots כנקודה בלבד, ‏5/5; ‏Data window ו-Gaps כלשוניות בסרגל הימני.
- **החלטת תכנון:** קווי H/L/C ו-pivots הם **אינדיקטורים ב-registry** ‏(`prev_hlc`, ‏`pivots`), ולא endpoints נפרדים. כך הם מקבלים את כל ה-harness ‏(golden, ‏properties ו-no-lookahead), את ה-legend, את פאנל ההגדרות, ובהמשך גם את ה-replay, ממימוש אחד. ‏`/analysis/pivots` ו-`/analysis/levels` מ-ARCHITECTURE בוטלו.
- **‏Backend** (נכתב ע"י agent ברקע, ונבדק ושולב):
  - ‏`analysis/gaps.py` ו-`GET /api/analysis/gaps`: ‏gaps מלאים, ואופציונלית גם חלקיים; סף גודל; מעקב סגירה; עומק הסגירה; תמיכה ב-`until`.
  - ‏`prev_hlc`: תקופה (יום, שבוע או חודש) לפי תאריך ה-session. ב-intraday זה `frame.session`, כך ש-session של חוזים עתידיים שנפתח ב-18:00 בניו יורק נחשב יום אחד.
  - ‏`pivots`: שמירה ב-strict משני הצדדים. הערך נשמר בבר המאשר ‏(p+R), ולכן אין מידע מהעתיד. שדה התצוגה `display_shift` מצייר אותו על בר ה-pivot עצמו.
- **‏Frontend:**
  - תפריט Structure.
  - ‏`GapLayer` (primitive מתחת לנרות).
  - לשוניות בסרגל הימני, Data window ופאנל Gaps עם סף גודל, ‏gaps חלקיים ולחיצה שגוללת לבר.
  - קווי מדרגה ‏(`line_type: step`) ונקודות ‏(`shape: circle`).
  - ‏`chartDataStore` משתף נתונים בין הגרף לפאנלים.
- **פתוח אצל המשתמש:** ‏`nvda_gaps.json` נוצר מה-fixture הסינתטי של ה-E2E. כדי לבדוק אותו ידנית מול TradingView צריך את ה-fixture האמיתי מ-`make-fixtures.ps1`.
- **לא ודאי (נבדק מול TradingView בדמו):** כלל השוויון ב-pivots.
- **ponytail:** הקוד רזה, ולא נמצא מה לקצץ.
- **code-review ‏(high):** חמישה ממצאים, שלושה חשובים ושניים קטנים. כולם תוקנו:
  - ה-Data window הציג ערכי markers בבר הלא נכון. נקודת pivot מוצגת עכשיו עם ההזזה שלה, על הבר שבו היא מצוירת. חיצי ה-crosses נשמטים, כמו ב-legend.
  - "יום קודם" חושב לפי היום ב-UTC, ולכן בחוזים עתידיים ובמט"ח (session שחוצה חצות) הוא ערבב שני sessions. עכשיו הוא לפי `frame.session`. הבדיקות מול ה-golden מעבירות לו עכשיו את תאריך ה-session. ה-golden model עצמו לא שונה.
  - ‏gap חלקי שהבר שלו עצמו כבר סגר הוצג כפתוח. עכשיו הבר של gap חלקי נכלל בבדיקת הסגירה. זה שינוי הגדרה, ולכן ה-golden model עודכן יחד עם המימוש.
  - ‏(קטן) מעבר ל-Heikin Ashi או שינוי בהגדרות ה-gaps גרם להבהוב ריק. עכשיו מפתח השאילתה הוא סימבול, interval ו-adjusted בלבד, עם `keepPreviousData`.
  - ‏(קטן) הערות תיעוד היו מוצמדות לטיפוסים הלא נכונים ב-uiStore.
- **simplify:** לא הורץ. אין כפילות שמצדיקה אותו.
- **בדיקות:**
  - frontend: 288.
  - E2E: 16. נוסף: תפריט Structure, רשימת ה-gaps, וה-Data window עוקב אחרי ה-crosshair.
  - backend: 2,006.

## R6 — workspace (2026-11-23)
- **החלטות המשתמש:**
  - אחסון ב-backend; ‏layouts כמו ב-TradingView עם שמירה אוטומטית; סבב אחד, בלי פיצול.
  - ‏Undo כולל גם סימבול ו-interval, בהיסטוריה אחת לכל הגרף.
  - ‏watchlists כמו ב-TradingView; ‏object tree בלשונית רביעית.
  - בהגדרות: אזור זמן, צבעי נרות, קו מחיר אחרון ו-volume.
- **‏Backend** (נכתב ע"י agent ברקע ונבדק): ‏`storage/documents.py` גנרי, ‏`/api/layouts` ו-`/api/watchlists` עם revision. ‏layout מאמת סימבול, ‏id של אינדיקטור, פרמטרים (`resolve_params`) וסגנונות. ‏watchlist ‏`Default` סינתטי עד השמירה הראשונה. רשימה ריקה תקינה.
- **‏Layouts:**
  - נשמרים אוטומטית שנייה אחרי כל שינוי, וגם בסגירת הדף (`keepalive`). אחרי 409 הגרף של החלון הנוכחי גובר.
  - כל layout שומר גם את גובה ה-panes ואת הברים הנראים.
  - תפריט מימין: Save ‏(`Ctrl+S`), ‏Rename, ‏Make a copy, ‏Open (כולל מחיקה).
- **‏Watchlists:** בורר רשימות, ‏+ דרך חיפוש הסימבול, גרירה לסידור ולמעבר בין סקשנים, וקליק ימני (הסרה, העברה, שינוי שם או הסרה של סקשן). השמירות רצות אחת אחרי השנייה.
- **‏Undo/Redo:** היסטוריה אחת של snapshots ‏(`historyStore`). שינויים רצופים מאותו סוג (גרירה, הקלדה) מתמזגים לצעד אחד. פתיחת layout מנקה את ההיסטוריה.
- **עוד:** הגדרות (אזור זמן כולל "Exchange"), ‏object tree (אפשר להציג בו שוב ציור מוסתר), מסך מלא ו-`Alt+R`.
- **‏E2E:** כל בדיקה מתחילה מ-workspace ריק ב-backend ‏(`freshStart`), כי ה-layout השמור דלף בין בדיקות.
- **ponytail:** ‏`useMenuButton` מחליף שישה עותקים זהים של כפתור תפריט; ‏`apiDelete` אחד. סך הכול 49 שורות פחות.
- **code-review ‏(high):** עשרה ממצאים, שמונה חשובים ושניים קטנים. כולם תוקנו:
  - עריכה מהירה ב-watchlist, בזמן שהשמירה הקודמת עוד רצה, נמחקה. עכשיו תשובת השמירה מעדכנת רק את ה-revision.
  - פתיחת layout שה-bars שלו עוד נטענים שמרה עליו את הטווח הנראה ואת גובה ה-panes של הגרף הקודם. עכשיו, עד שה-view מוחל, נשמר ה-view של ה-layout עצמו.
  - כשטעינת ה-layout נכשלה (למשל ה-backend עוד עולה), השמירה האוטומטית דרסה את ה-layout השמור. עכשיו לא נשמר כלום עד שהטעינה מצליחה, והטעינה מנסה שוב (2, 5, 10 ו-30 שניות).
  - שינוי שם או מחיקה של layout או watchlist נכשלו באמצע, כי ה-revision היה ישן. עכשיו קודם מחכים לשמירות שבתור. שגיאת מחיקה מוצגת.
  - השמירה בסגירת הדף לא הייתה keepalive כששמירה אחרת רצה. עכשיו גם השמירה שאחריה נשלחת keepalive.
  - כותרת סקשן ארוכה מ-40 תווים נדחתה ב-backend. עכשיו הדיאלוג מגביל ל-40.
  - שתי כותרות סקשן זהות שברו את ה-keys של React. עכשיו ה-key הוא האינדקס, ושם כפול נדחה גם בדיאלוג וגם ב-backend.
  - סימבול שיצא מה-universe חסם כל שמירה של הרשימה. עכשיו הוא יוצא מהרשימה בעריכה הבאה.
  - ‏(קטן) שמות שהם רק נקודות ("." או "..") נדחים, כי הם צעדי נתיב ב-URL.
  - ‏(קטן) ‏`Ctrl+S` כשדיאלוג פתוח פתח את חלון השמירה של הדפדפן. עכשיו הקיצור פעיל תמיד.
- **simplify:** לא הורץ בנפרד. ה-ponytail כבר הוציא את הכפילות העיקרית.
- **בדיקות:**
  - frontend: 302.
  - E2E: 17.
  - backend: 2,047.

## R7 — Bar Replay (2026-11-23)
- **החלטות המשתמש:** התחלה בקליק על הגרף, בתאריך או בבר אקראי; רק הגרף חוזר לעבר (ה-Watchlist נשאר חי); ה-interval נעול; ציורים נשמרים כרגיל.
- **החלטת תכנון:** האינדיקטורים **לא מחושבים מחדש** בכל צעד. הערכים שחושבו על כל הברים פשוט נחתכים בסמן. זה מדויק, כי כל אינדיקטור עומד ב-`compute(bars)[k] == compute(bars[:k+1])[k]`. בדיקה חדשה, `test_replay_no_lookahead.py`, מריצה את זה על כל 29 האינדיקטורים, ב-1D וב-1h, ועל ה-gaps. ‏pivot שאושר אחרי הסמן נחתך גם הוא. ‏gap שנסגר אחרי הסמן מוצג כפתוח.
- **‏UI:**
  - כפתור Replay: בבחירה מופיע קו אנכי, והברים שאחריו מוצללים.
  - סרגל שליטה: ‏Play/Pause, ‏`Shift+→`, מהירות 0.5 עד 10 ברים לשנייה, תאריך הסמן, בחירת תאריך, בר אקראי, חזרה להווה.
  - כפתורי ה-interval והטווח מושבתים בזמן Replay. מעבר סימבול מסיים אותו.
- **‏E2E:** ‏AAPL מ-2024-01-02, חמישה צעדים; ה-legend מציג את בר 5, ואז ניגון ויציאה.
- **ponytail:** שני כפתורים עשו אותו דבר ("Back to the present" ו-Exit). נשאר אחד.
- **code-review ‏(high):** תשעה ממצאים, חמישה חשובים וארבעה קטנים. כולם תוקנו:
  - קליק לבחירת נקודת ההתחלה גם צייר כשכלי ציור היה פעיל. עכשיו ה-manager חסום בזמן הבחירה.
  - ה-interval היה נעול רק בכפתורים, ודרך הפלטה או Undo היה אפשר לשנות אותו. בשבועי, למשל, זה הציג נתונים מהעתיד. עכשיו הנעילה ב-`chartStore` עצמו, ופתיחת layout מסיימת את ה-Replay.
  - הקלדת תאריך הזיזה את ה-Replay כבר באמצע ההקלדה. עכשיו התאריך מוחל ב-Enter או ביציאה מהשדה, ותאריך לפני ההיסטוריה נשמט.
  - התחלה מתאריך או מבר אקראי לא הביאה את הבר לתצוגה. עכשיו `jumps` מבקש גלילה.
  - במגע נבחר הבר של ה-hover הקודם. עכשיו `barIndexAtClientX` קורא את הבר מנקודת הלחיצה עצמה.
  - ‏(קטן) ‏`Shift+→` נבלע בכל הדף גם בלי Replay. עכשיו הוא פעיל רק בזמן Replay, ובודק `defaultPrevented`.
  - ‏(קטן) ‏`fillPrice` של gap פתוח הגיע מהעתיד. בזמן Replay הוא מתאפס.
  - ‏(קטן) שדה התאריך היה לפי UTC והתווית לפי אזור הזמן של התצוגה. עכשיו שניהם לפי אזור הזמן של התצוגה.
  - ‏(קטן) יציאה מ-Replay לא חזרה להווה. עכשיו היא גוללת לבר האחרון.
- **simplify:** לא הורץ. הקוד קטן, ואין כפילות.
- **בדיקות:**
  - frontend: 303.
  - E2E: 18.
  - backend: 2,109 (נוספו 60 בדיקות no-lookahead).

## סקירת Phase 1 (2026-11-23)
- **החלטות המשתמש:** שדרוג patch ו-minor בלבד; על ADR 0004 רק המלצה; ‏Phase 2 = דף מלא לכל אינדיקטור; התוכנית ב-PLAN.md עם סיכום בעברית.
- **גרסאות:**
  - ‏zustand שודרג ל-5.1.0.
  - ה-backend כבר על הגרסאות האחרונות של כל הספריות.
  - נדחו: lucide-react, ‏typescript-eslint ו-react-query, כי יצאו פחות משבועיים לפני הסקירה (לשדרג אחרי 2026-12-07). ‏Playwright 1.65 נדחה כי הדפדפן ב-sandbox של הענן הוא של 1.63. ‏TypeScript 7 נדחה כי typescript-eslint עדיין לא תומך בו. ‏`@types/node` 26 הוא major.
- **ספקי נתונים:** ‏Tiingo עדיין 50 בקשות לשעה ו-1,000 ליום, ו-Yahoo עדיין לא מפרסם מגבלות. ההגדרות שלנו נשארות.
- **‏ADR 0004:** אושר מחדש. אף ספריית ציור עוד לא הגיעה ל-1.0.
- **מסמכים:** בדיקה מול הקוד מצאה 73 פערים ב-ARCHITECTURE, ‏README, ‏ROADMAP, ‏CLAUDE.md וב-ADRs, וכולם תוקנו. הקוד עצמו לא השתנה.
- **תוכנית Phase 2:** ‏P2a פלטפורמת לימוד; ‏P2b אוסילטורים; ‏P2c רצועות, תנודתיות ונפח; ‏P2d מבנה שוק, מושגים ותרגילים (PLAN.md §0.3).

## P2a — פלטפורמת לימוד (2026-11-23)
- **החלטות המשתמש:** ווידג'טים בתוך הטקסט ועוד לשונית "Try it"; מניה אקראית מתוך תרחישים; משוואות עם סמלים צבעוניים וטבלת "where"; הדפים באנגלית; הוכחות מתמטיות ועוד event study קטן; דף "Combinations" עם ווידג'ט תנאים; מניה אמיתית מכל ה-universe.
- **‏Backend:**
  - `app/analysis/synthetic.py`: שישה תרחישים דטרמיניסטיים (random walk, ‏uptrend, ‏range שהוא OU סביב 100, ‏reversal, ‏shock של ‎−15 %‎, ‏volatility regime פי 3.75).
  - `conditions.py`: ‏`lt`, ‏`gt`, ‏`crosses_above`, ‏`crosses_below` על פלט, מחיר או מספר, ו-AND ביניהם.
  - `events.py`: תשואת log קדימה של h ברים אחרי הסיגנל מול כל בר: ‏edge, ‏se, ‏t, ‏ci95 והיסטוגרמה. לכל היותר אירוע אחד בכל h+1 ברים, כך שחלונות קדימה לא חופפים.
  - `POST /api/learn/lab` (מקור סינתטי, או הברים היומיים האחרונים של סימבול), ‏`GET /api/learn` (אינדקס).
- **‏Frontend:** בלוקי ```` ```lab ```` בתוך ה-Markdown הופכים לווידג'טים:
  - `param`: slider לפרמטר אחד.
  - `event`: "מה קרה אחרי הסיגנל", עם סף, השוואה ו-look-ahead.
  - `combo`: עד שלושה כללים, וה-edge של כל אחד לבד.
  - `replay`: כפתור "Start in Replay", שעובר לסימבול על יומי, מוסיף את האינדיקטורים ומתחיל Replay מהתאריך.
  - בכל ווידג'ט: בורר נתונים (תרחיש, "New random sample", או סימבול אמיתי) וגרף SVG קטן (`MiniChart`).
  - לשונית "Try it" במגירה (כל הפרמטרים חיים), חלון "Learn pages" (כפתור בסרגל הצד, ו-`Ctrl+K` → "Learn: …").
- **תוכן:** 19 דפי משפחת הממוצעים כתובים מחדש לפי template v2, ע"י שלושה agents במקביל. בדקתי בעצמי את המתמטיקה ב-SMA וב-EMA.
  - הנגזרת המשותפת: מחיר פחות הקו = סכום משוקלל של תשואות אחרונות (משקלים שסכומם ה-lag), ולכן "מעל הקו" הוא מדד momentum.
  - על random walk אין edge לאף כלל (התשואה הצפויה קדימה היא $h\mu$ אחרי כל בר); ב-reversal יש edge חיובי; ב-range הסימן מתהפך, כי $\mathbb{E}[x_{t+h}-x_t] = -(1-0.92^{h})\,d$.
  - כל מספר נמדד עם seed 1 ונבדק על seeds 1–5. כל מסקנה מסומנת "not a backtest, not investment advice".
- **בדיקות חדשות:**
  - backend: lint לדפים (סדר הסעיפים ב-19 הדפים; כל בלוק lab תקין עם ids רשומים והשדות ההכרחיים).
  - frontend: כל נוסחה בכל דף עוברת KaTeX דרך ה-pipeline של המגירה.
  - ‏E2E: תרגיל replay מעביר את הגרף מ-AAPL שבועי ל-NVDA יומי, עם SMA 50, מ-2024-01-02.
- **ponytail:**
  - הוסרו `interval` ו-`adjusted` ממקור ה-symbol (לא היה בהם שימוש).
  - **באג:** ב-EventLab, ‏`useDebounced` קיבל אובייקט חדש בכל render, וזה גרם ל-render כל 200ms לנצח. עכשיו ההשוואה לפי תוכן.
  - ‏`LabOutcome` אחד במקום ארבעה עותקים של שגיאה / מחשב / תוצאה.
- **code-review ‏(high):** עשרה ממצאים, שלושה חשובים ושבעה קטנים. כולם תוקנו:
  - בלוק lab חסר שדה הפיל את כל האפליקציה. עכשיו מופיעה שורת שגיאה, וה-lint בודק את השדות.
  - ה-sliders לא היו על רשת ה-step (‏`bb_mult` 2.0 לא היה ניתן לבחירה), וקיצצו ל-200 ערך גדול יותר מהגרף.
  - ‏ParamLab שלח 14 קבוע לפני שה-registry נטען (‏422 ל-`factor` של T3).
  - ‏(קטן) אינדיקטור לא מוכר הציג "Computing…" לנצח.
  - ‏(קטן) אינדיקטור זהה עם פרמטרים שונים בכתיבה בלבד נספר פעמיים.
  - ‏(קטן) הסרת כל האינדיקטורים סגרה דף לימוד שנפתח מהאינדקס.
  - ‏(קטן) ‏`display_shift` לא שימש בגרפים.
  - ‏(קטן) האינדקס הציג דף בלי קובץ.
  - ‏(קטן) ה-docstring של episodes היה לא מדויק.
  - ‏(קטן) הוסר import ישיר של `hast`.
- **simplify:** לא הורץ. ה-ponytail כבר הסיר את הכפילות העיקרית.
- **בדיקות:** ‏frontend 349, ‏E2E 19, ‏backend 2,264. כל 9 ה-gates ירוקים.

## P2b — אוסילטורים ו-Combining indicators (2026-11-23)
- **תשתית:**
  - `/indicators/response` מודד עכשיו גם פלטים **band-pass**: לינאריים, עם DC gain אפס (MACD, ה-signal וה-histogram). יש להם impulse, ‏step ותגובת תדר, בלי lag.
  - בדיקת golden מול הנוסחה הסגורה $H = \mathrm{EMA}_{12} - \mathrm{EMA}_{26}$. השיא בערך במחזור של 55 ברים, ב-−8.66 dB.
  - בלוק lab חדש, `filter`, מציג את ה-Filter view בתוך הדף. ‏`output` בוחר את הקו שמוצג ראשון.
- **תוכן** (שלושה agents במקביל; בדקתי את המתמטיקה המרכזית בעצמי):
  - **RSI:**
    - $\mathrm{RSI} = 50 + 50\,\mathrm{RMA}(\Delta x)/\mathrm{RMA}(|\Delta x|)$, ועדכון מדויק של בר אחד: ה-RSI זז תמיד בכיוון השינוי של הסגירה.
    - על random walk: $\sigma_{RSI} \approx 62.7/\sqrt{2n-1}$.
    - ב-14, הרמות 70/30 הן בערך הזנבות של 5 %.
    - figure של ה-RMA ‏(SMMA 14).
  - **Stochastic:**
    - הוכחת חסם 0–100, ו-slow %K = fast %D.
    - ההתפלגות על random walk בצורת U ‏(Sparre Andersen: $P(\%K=100) = \binom{26}{13}/4^{13} = 0.155$).
  - **MACD:**
    - $G(z) = (\alpha_f-\alpha_s)(1-z^{-1})/((1-p_fz^{-1})(1-p_sz^{-1}))$.
    - ‏MACD = 7 × ממוצע משוקלל של שינויי מחיר, ו-hist = 4·EMA9 של השינוי ב-MACD.
    - שני figures מדודים.
  - **Combining indicators:**
    - שלושה תפקידים (filter, ‏trigger, ‏confirmation), $P(A\wedge B)$ ותוחלת מותנית, ו-n מול ה-standard error.
    - כללים כפולים זהים בר-בר.
    - ריבוי בדיקות: 280 בדיקות על 20 seeds של random walk, 1.8 % "מובהקות" במקרה, עם Bonferroni.
    - **תיקון של ה-agent לסיפור המקורי:** ב-range ה-trigger לא מוסיף מידע (נבדק על 200 דגימות), כי רק המרחק מהמרכז מנבא. הדף מציג את זה כאזהרה. המקרה המשלים האמיתי הוא reversal.
- **ponytail:** ענף ה-band-pass ב-`response.py` אוחד עם הענף הלינארי.
- **code-review ‏(high):** ארבעה ממצאים, שלושה חשובים ואחד קטן. כולם תוקנו:
  - ‏"Step overshoot" הציג ‎1e18 %‎ ל-MACD, כי ה-DC gain הוא שארית עיגול. עכשיו מוצג "—".
  - בלוק `filter` על אינדיקטור בלי פלט לינארי הציג "Measuring…" לנצח. עכשיו יש הודעה.
  - ה-figures של MACD נפתחו על ה-histogram, בזמן שהטקסט מתאר את קו ה-MACD. נוסף `output`, וה-lint בודק אותו.
  - ‏(קטן) ‏ARCHITECTURE עודכן.
- **simplify:** לא הורץ. הקוד של P2b קטן, והכפילות הוסרה ב-ponytail.
- **בדיקות:** כל 9 ה-gates ירוקים. ‏E2E: ‏20, כולל דף MACD עם figure של band-pass.

## P2c — רצועות, תנודתיות ונפח (2026-11-24)
- **החלטות המשתמש:**
  - ל-VWAP גם 1h סינתטי וגם 1h אמיתי.
  - נוסף תרחיש `accumulation`.
  - המילון בנוי כדף ועוד הגדרה ב-hover.
  - אזהרות לוח שנה נדחו ל-backlog.
- **תשתית:**
  - 1h סינתטי: שבעה ברים ל-session, עם `session` (‏VWAP מתאפס כל בוקר), פער פתיחה רחב פי 4 ונפח בצורת U. הברים היומיים לא השתנו, כך שכל המספרים בדפים נשארו תקפים.
  - 1h אמיתי במקור symbol, ומתג D / 1h בבורר הנתונים.
  - תרחיש `accumulation`: מחזורים של 100 ברים. זה התרחיש היחיד שבו הנפח נושא כיוון. בבדיקה: ‏OBV עולה ב-accumulation בזמן שהמחיר שטוח.
  - ‏`ago` בצד של כלל: הערך k ברים אחורה.
  - בלוק `replay` מקבל `"interval": "1h"`.
  - דגל `intraday_only` ב-registry, שבו "Try it" של VWAP משתמש כדי להיפתח על 1h.
- **תוכן:** ‏VWAP, ‏Bollinger, ‏ATR, ‏OBV ו-Volume SMA, כתובים ע"י agents. דגשים:
  - ב-Bollinger יוצאים מחוץ לרצועות בערך 12 % מהסגירות ב-random walk, ולא 5 %.
  - ‏squeeze מנבא את גודל התנועה, לא את הכיוון.
  - ‏OBV מוביל את המחיר רק ב-accumulation.
  - ל-VWAP לבד אין edge יציב: הוא שכבת תזמון ועלות.
- **באג שנמצא ע"י agent:** קו Volume SMA צויר על סקאלת המחיר ושיטח את הגרף. עכשיו יש לו pane עם הנפח.

## P2d — מבנה, מושגים, מילון ותרגילים (2026-11-24)
- **תשתית:**
  - ‏`[text](learn:slug#heading)` פותח דף בכותרת.
  - ‏`[term](glossary:term)` מציג הגדרה ב-hover או ב-focus, ובלחיצה פותח את המילון.
  - לכותרות יש anchors.
  - ‏replay מקבל `steps` ו-`reveal` (הסעיף "What to look for").
  - ה-lint בודק כל קישור וכל ערך במילון.
  - שמונה דפי concept נרשמו ב-`CONCEPT_PAGES`.
- **תוכן:**
  - ‏Pivots ו-Previous HLC ב-v2. ה-agent תיקן טענה שגויה: התקופות הן לפי תאריך ה-session, לא UTC.
  - דף Gaps.
  - חמישה דפי concept: bars and sessions, ‏adjusted prices, ‏warm-up, ‏lookahead and replay, ‏lag and noise. ה-agent תיקן גם טעות בתדריך שלי: ה-WMA עוקף את עקומת ‎SMA/EMA‎, ולכן היא לא חסם תחתון.
  - מילון של 59 מונחים, ו-413 קישורים אליו ב-36 דפים. הטקסט הנראה לא השתנה (נבדק).
  - דף "Guided exercises": תרגיל לכל משפחה, וכל עובדה נבדקה על נתונים אמיתיים דרך האינדיקטורים של האפליקציה.
- **ponytail:** הקוד היה רזה, והוסר רק כינוי מיותר.
- **code-review ‏(high), שני סבבים:** 18 ממצאים, כולם תוקנו. החשובים:
  - קישור לדף אחר נפתח באמצע הדף. עכשיו מונה ניווט, וגלילה לראש הדף או לכותרת.
  - מונח במילון הציג "Loading…" לנצח כשהמילון לא נטען.
  - ה-tooltip נחתך או יצא מהמגירה.
  - "Try it" של VWAP היה ריק על יומי.
  - שדות חדשים בבלוק (steps, ‏interval, ‏ago) לא נבדקו, וטעות הקלדה הפילה את המגירה.
  - ‏`ago` על ערך קבוע לא נדחה.
  - תרגילי 1h יפסיקו לעבוד כשיציאו מ-730 הימים ש-Yahoo שומר: NVDA ‏2025-01-24 בערך בינואר 2027, ושני תרגילי SPY ‏(‎2025-04-02‎, ‏‎2025-04-08‎) בערך באפריל 2027. עכשיו מוצגת הודעה ("No bars on or before …"), והדפים מציינים את זה.
  - כותרת שמטרתה מכילה מתמטיקה לא מקבלת anchor יציב, וה-lint דוחה קישור אליה.
  - גלילה ל-anchor נשמרת גם כשהווידג'טים מעליה גדלים.
- **simplify:** לא הורץ. אין כפילות של ממש.
- **בדיקות:** כל 9 ה-gates ירוקים. ‏E2E: ‏21, כולל המילון ותרגיל replay.

## P3 — כלי Return וכלי Statistics (2026-11-24)
- **בקשת המשתמש:**
  - כלי 1: שתי נקודות, שינוי באחוזים, ותשואה שקולה, כברירת מחדל שנתית, עם אפשרות ליחידת זמן T אחרת.
  - כלי 2: טווח זמן, היסטוגרמה של תשואות הנרות, תוחלת וסטיית תקן, ועקמומיות (השינוי של השינוי).
- **התשובות לשאלות לפני המימוש:**
  - כלי חדש, ולא הרחבה של כלי קיים.
  - יחידות: שנה, חודש, שבוע, יום ונר.
  - המחיר הוא המחיר בנקודת הלחיצה.
  - הטווח נבחר בגרירה.
  - סוג התשואה בבחירה חופשית: לוג או פשוטה, מהסגירה הקודמת או מהפתיחה.
  - עקמומיות = $r_t - r_{t-1}$.
  - לשונית בפאנל הצד, עם עקומה נורמלית ותוחלת ותנודתיות שנתיות.
  - בשיטת חישוב התשואה השקולה לא נבחר כלום, ולכן אומצה ההמלצה: ריבית דריבית על זמן קלנדרי (CAGR).
- **‏Return** (`return_range`):
  - התווית מציגה את השינוי, ‏$\approx (P_2/P_1)^{1/m}-1$ ליחידה, ואת משך הזמן ומספר הנרות.
  - $m$ = ימים קלנדריים לחלק לימים ביחידה (שנה = 365.25 ימים), או מספר נרות.
  - קצב גדול מ-‏999,999% (טווח קצר מאוד שמומר לשנה) מוצג כחסום.
  - ‏`unit` נשמר ב-props של הציור.
- **‏Statistics** (`stats_range`):
  - גוררים טווח, ולשונית Statistics נפתחת לבד.
  - שתי היסטוגרמות, בערך $\sqrt{n}$ תאים כל אחת (בין 5 ל-40), עם העקומה הנורמלית $n\,w\,\varphi$, ‏n, תוחלת, סטיית תקן מדגמית, מינימום ומקסימום.
  - לתשואות גם ערכים שנתיים: התוחלת מוכפלת ב-$k$, וסטיית התקן ב-$\sqrt{k}$, כש-$k$ הוא מספר הנרות בשנה בטווח עצמו.
  - החישוב ב-frontend על הנרות של הגרף, ולכן הוא מכבד ADJ ועוצר בסמן של Replay. ב-Heikin Ashi מוצגת אזהרה.
- **ponytail:** הגדרות Statistics נשארו רק בלשונית (הוסרו מפאנל הגדרות הציור).
- **code-review ‏(high):** שבעה ממצאים, שלושה חשובים. כולם תוקנו:
  - הפאנל דילג על הנר שהעוגן הראשון נמצא בתוכו (כשה-magnet כבוי). עכשיו נכללים הנרות שמכילים את שני העוגנים, כמו בספירה של התווית.
  - מספר הנרות בשנה חושב מהטווח עצמו, ולכן בטווח בלי סוף שבוע או לילה התנודתיות השנתית יצאה מנופחת. עכשיו הוא מחושב מכל הנרות הטעונים.
  - ב-Return שנלחץ מימין לשמאל, שורת השינוי ושורת התשואה השקולה הראו סימנים הפוכים. עכשיו שתיהן מתארות את הכיוון קדימה בזמן.
  - ‏(קטן) משך שלילי בתווית של טווח שנגרר משמאל לימין.
  - ‏(קטן) טווח מוסתר עדיין קבע מה הפאנל מציג.
  - ‏(קטן) ‏`Math.min(...values)` על טווח ארוך מאוד היה עלול לקרוס.
  - ‏(קטן) הופר הכלל של רכיב אחד לכל קובץ.
- **simplify:** לא הורץ. הקוד קטן ואין בו כפילות.
- **בדיקות:**
  - golden model ל-`equivalentReturn` ול-`rangeStats`.
  - בדיקות מודל backend לסוגי ה-props.
  - ‏E2E לשני הכלים: ציור, פאנל, שמירת הגדרות.
  - קובץ ה-E2E של הציורים מנקה עכשיו ציורים שנשארו מבדיקה קודמת.

## P3 F1 — חיזוי OHLC, ה-backend (2026-11-24)
- **בקשת המשתמש:**
  - אינדיקטור שנותן הסתברויות ל-OHLC של k הנרות הבאים, ברגרסיה לינארית.
  - שיהיה עקבי גם בתקופות עבר אחרות.
  - שחיזוי C ישתמש גם בעבר של O, ‏H ו-L.
- **החלטות המשתמש:** מודלים A ‏(OLS) ו-C ‏(Ridge ו-HAR), חיזוי ישיר לכל h, כוונון אוטומטי מחוץ לדגימה, קלטים של p נרות אחרונים ועוד ממוצעי טווח, ורק OHLC.
- **המודל** (`app/analysis/forecast.py`, ‏ADR 0010):
  - ארבעה יעדים לוגריתמיים מול $C_t$: פער, תשואה ושני פתילים. כל צירוף שלהם בונה נר תקין.
  - ‏C: רגרסיית HAR על לוג הטווח קובעת את הסקאלה, ו-ridge על היעדים המנורמלים קובע את המיקום.
  - ההתפלגות היא כל שורות השאריות של האימון יחד, כך שהתלות בין היעדים נשמרת.
  - ‏quantiles של סטטיסטי סדר מאפשרים חישוב וקטורי של האימות, פי 5 מהר יותר.
- **אימות walk-forward** על 500 התחזיות האחרונות, עם אימון מחדש כל 20 נרות:
  - ‏pinball, כיסוי של רצועות 50/80/95, ‏R² מחוץ לדגימה ו-hit rate.
  - הכוונון רץ על 500 הנקודות שלפני זה, כך שהציונים נשארים מחוץ לדגימה.
- **‏API:** ‏`GET /api/forecast`, עם cache של הכוונון ושל התשובות על `app.state` מאחורי lock.
- **מה נמדד:**
  - על random walk הכיסוי נומינלי ו-R² ≈ 0.
  - כשהתנודתיות מקובצת, ‏C טוב מהנאיבי בכ-10% ב-pinball.
  - הכוונון לוקח כשנייה לסימבול.
- **באגים שנמצאו בבדיקות:**
  - ‏hit rate של 0.056 לנאיבי: חציון 0 נספר כטעות. עכשיו נספרות רק תחזיות שבוחרות כיוון.
  - ‏quantiles עם אינטרפולציה לא מתחלפים עם החיתוך ב-0 של הפתילים. עבר ל-`inverted_cdf`.
- **ponytail:** הוסר פרמטר שלא היה בשימוש.
- **code-review ‏(high):** שמונה ממצאים, חמישה חשובים. כולם תוקנו:
  - מפתח ה-cache לא כלל את ערכי הנרות, ולכן נר אחרון שהתעדכן או היסטוריה שהותאמה מחדש לדיבידנד הגישו תחזית ישנה.
  - ה-cache היה גלובלי ובלי lock. עכשיו הוא ב-`app.state`.
  - הכוונון והאימות רצו על אותם נרות (בתוך הדגימה), וזה העדיף את C בגלל הרשת הגדולה יותר. עכשיו כל אחד בקטע נפרד.
  - ‏"הכל" השתמש רק ב-5000 הנרות האחרונים. עכשיו כל ההיסטוריה.
  - חלון ידני של 1–59 החזיר "not enough history". עכשיו הוא נדחה כ-`invalid_params`.
  - ‏(קטן) ‏h גדול מהנתונים קרס.
  - ‏(קטן) הכוונון חזר על עצמו בכל שינוי של k. עכשיו יש לו cache משלו.
  - ‏(קטן) ‏HANDOFF ו-README עודכנו.
- **simplify:** לא הורץ. אין כפילות.

## P3 F2 — החיזוי על הגרף, לשונית Forecast ודף לימוד (2026-11-24)
- **החלטות המשתמש:**
  - הפעלה דרך תפריט Structure ולשונית.
  - נרות ומניפה על הגרף.
  - ב-Replay החיזוי קופא בנר ההתחלה, וכפתור "Forecast from here" מעדכן אותו.
  - דף לימוד עם ווידג'ט על תרחישים.
- **‏backend:**
  - ‏`origin=` (שניות של פתיחת הנר) ל-`/api/forecast`: חיזוי מנר מסוים בכל interval.
  - ‏`POST /api/learn/forecast` על מקור lab (תרחיש או סימבול).
  - שתי נקודות הקצה עוברות באותו מסלול, עם cache משותף.
- **‏frontend:**
  - ‏`chart/forecastLayer.ts`: מניפה של 50/80/95 ל-Close, נרות חציוניים ושפמים של 80%. השוליים מימין גדלים לפי k.
  - ‏`useChartForecast`: שאילתה אחת שמשותפת לגרף וללשונית.
  - ‏`ForecastPanel` עם `ForecastHorizons` ו-`ForecastValidation`, שמשותפים גם לווידג'ט.
  - ‏`replayStore.forecastFrom`: נקודת ההתחלה הקפואה.
  - ההגדרות נשמרות ב-structureStore (בין ביקורים, כמו Gaps).
- **דף `forecasting.md` ‏(concept):** נוסחאות עם טבלאות "where", המודלים, ההתפלגות, איך לקרוא, אימות ו-pinball, ווידג'ט `forecast`, ותרגיל Replay עם שלבים.
  - המספרים נמדדו על seeds 1–3. ב-accumulation ‏C טוב מהנאיבי ב-1–1.2% בנר אחד, ועד 3.7% בחמישה. ב-random walk אין יתרון, והכיסוי נומינלי.
- **באג שנתפס ב-E2E:** ‏`applyOptions(rightOffset)` בכל עדכון גלל את הגרף ודרס את התצוגה ששוחזרה אחרי reload. עכשיו הוא חל רק כשיש שינוי.
- **ponytail:** הקוד היה רזה, ולא היה מה לקצץ.
- **code-review ‏(high):** שמונה ממצאים, חמישה חשובים. כולם תוקנו:
  - במעבר סימבול צויר החיזוי של הסימבול הקודם.
  - בתחילת Replay הלשונית הראתה לשנייה את חיזוי ההווה, וזה חשף את העתיד. עכשיו אין placeholder לחיזוי.
  - אי אפשר היה להקליד חלון (1–59 קפץ ל-500). עכשיו יש טיוטה שמוחלת ב-Enter או ביציאה מהשדה, ו-1–59 הופך ל-60.
  - טבלת האימות התרוקנה כשהורידו את k.
  - בווידג'ט, ההיסטוריה של מקור חדש הוצגה עם חיזוי של המקור הקודם.
  - ‏(קטן) שינוי k גלל את הגרף להווה. עכשיו התצוגה נשמרת כשהמשתמש גלל אחורה.
  - ‏(קטן) בלוק forecast עם model או scenario שגויים לא נתפס.
  - ‏(קטן) חלוקה באפס מול נאיבי.
- **simplify:** לא הורץ. אין כפילות.

## P3 V1 — מנוע התנודתיות וקונוס התנודתיות (2026-11-24)
- **הרקע:** המשתמש בחר ארבעה אינדיקטורים מהרשימה (3, 4, 5, 6), עם ההכללות המוצעות. סדר הסבבים: 1 (תנודתיות, 5 + מנוע משותף), אחר כך 3 (Trade plan).
- **החלטות המשתמש:** לשונית ושני אינדיקטורים; תנודתיות שנתית ב-% עם מתג לנר; אופקים לפי לוח שנה; ‏squeeze באחוזון 10 והתרחבות פי 1.5.
- **‏backend:**
  - ‏`app/indicators/hv.py`: חמשת האומדנים, ‏`bars_per_year` (ספירת הנרות בשנה הקלנדרית עד הנר, סיבתית ונכונה בכל interval ושוק), ‏`rolling_variance` ו-`hv`. מימוש אחד שמשמש את הגרף, הלשונית והכלים הבאים.
  - ‏`hv_percentile.py`: ‏`ta.percentrank` של השונות לנר.
  - ‏`app/analysis/volatility.py`: הקונוס לכל אופק; רווח סמך של 95% להיום; תחזית HAR ישירה לכל אופק (עם איבר האופק עצמו, ורק כשיש 30 תוצאות בלתי תלויות לפחות); בדיקת walk-forward (כיסוי 80% ו-QLIKE מול הנאיבי); ‏squeeze עם Wilson על אירועים מרוחקים; חלקי הלילה והירידות; ‏QLIKE לכל אומדן; ‏realized variance מ-1h כשיש מספיק ימים.
  - ‏`GET /api/volatility` ו-`POST /api/learn/volatility`. בלי cache: ‏0.1–0.6 שניות, גם ב-24 אלף נרות.
  - ‏ADR 0011.
- **‏frontend:** לשונית Volatility (אייקון Activity): ‏`VolatilityPanel` (הגדרות ב-`volatilityStore`, נשמרות), ‏`VolatilityDetails` (משותף לווידג'ט), ‏`VolatilityCone` (SVG). עוקבת אחרי סמן ה-Replay. סוג lab חדש: `volatility`.
- **דף לימוד `historical-volatility.md` ‏(v2):** הנוסחאות, טבלת יעילות והטיה שנמדדה על 40 אלף נרות בראוניים (Yang–Zhang יעיל פי 8, ‏0.93 כשחמישית מהשונות בלילה), ומדידות squeeze על seeds 1–3.
- **ממצא חשוב במדידה:** בהיסטוריה קצרה, ‏HAR לאופק של רבעון עד שנה הפסיד לנאיבי בסדר גודל, כי היו רק 7–15 תוצאות בלתי תלויות. לכן התחזית מוצגת רק עם 30 לפחות.
- **ponytail:** שני קיצוצים קטנים: הוסר alias מיותר של טיפוס, והוסרה בדיקת fallback של 1h שהופיעה פעמיים.
- **code-review ‏(high):** שבעה ממצאים, וכולם תוקנו:
  - ‏`hv` ב-intraday השתנה כשנטענה עוד היסטוריה, כי ה-lookback היה קצר משנה. עכשיו ה-lookback הוא 9,000 נרות (שנה של 1h מסביב לשעון).
  - בלשונית, כל צעד ב-Replay הראה "Measuring…". עכשיו הקונוס הקודם נשאר בצעד קדימה, ורק בו (צעד אחורה היה חושף עתיד).
  - ‏realized variance של יום שאחרי session חסר ב-1h כלל כמה ימים של תנועה. עכשיו יום כזה הוא NaN.
  - ‏(קטן) עמודה כפולה ב-HAR כשהאופק הוא 5 נרות.
  - ‏(קטן) ה-walk-forward של האופק הראשי רץ פעמיים.
  - ‏(קטן) בדיקת ה-golden של `hv_percentile` לא הייתה מקצה לקצה. עכשיו היא כן, וסוטה רק על ערכים שווים עד עיגול.
  - ‏(קטן) ערך שמור שלא מופיע ברשימות של הלשונית נשלח ל-API. עכשיו נשמרים רק ערכים מהרשימות.
- **simplify:** לא הורץ. אין כפילות של ממש.

## P3 T1 — כלי Trade plan (2026-11-25)
- **החלטות המשתמש:** כלי אחד שהכיוון שלו נקבע לפי היעד; כניסה שאינה בסגירה היא פקודה עם הסתברות מילוי; ‏Brownian bridge מלא לנר שנוגע בשתי הרמות; גודל פוזיציה, מפת חום של EV וכיול. בלי עמלות.
- **‏backend:** ‏`app/analysis/trade_plan.py`.
  - **נתיבים:** כל חלון של h נרות בהיסטוריה, מנורמל בתנודתיות של תחילתו ומוכפל בתנודתיות של היום (המנוע של V1). דטרמיניסטי.
  - **מילוי ויציאות:** פקודה מתמלאת במגע. פער מעבר לרמה יוצא בפתיחה. בנר המילוי נספר רק מגע שבטוח שבא אחרי המילוי.
  - **‏Bridge מדויק:** טור תמונות ושיקוף, ואינטגרציה של Gauss–Legendre. הטבלה נבנית פעם אחת בכשנייה, עם אינטרפולציה תלת-לינארית (שגיאה מתחת ל-0.002). אומת מול סימולציית bridges עם continuity correction, בסטייה של עד 0.02.
  - **התוצרים:** הסתברויות, ‏EV ב-R (על המחירים, גם ל-Short), הפסד ב-stop, ‏Kelly, מפת חום 6×6, כיול walk-forward על 36 תוכניות × 500 נקודות, ייחוס gambler's ruin, ומה קרה בפועל.
  - ‏`GET /api/trade-plan` עם `cursor` בשניות (לא תאריך, כדי שלא תהיה דליפה ב-replay של intraday). סוג ציור חדש: `trade_plan` (3 נקודות, ‏props `account` ו-`risk_pct`).
  - ‏ADR 0012.
- **‏frontend:** כלי Trade plan בסרגל המדידה (אזורי רווח והפסד, תוויות, ידית ה-stop על הקצה הימני), ולשונית Trade plan (‏`TradePlanPanel`, ‏`TradePlanHeat`, ‏`ReliabilityChart`). הלשונית נפתחת אוטומטית אחרי ציור.
- **דף לימוד `trade-plan.md` ‏(concept):** השיטה, ה-bridge, איך לקרוא, ובדיקות. בהליכה בלי סחף התקבל 33.6% מול 1/3. הכיול על seeds 1–3: ‏Brier של 0.13–0.18 מול 0.20–0.23.
- **ponytail:** שני קיצוצים: מסכה במקום רשימת אינדקסים בכיול, והסרת סינון מיותר בחישוב מה קרה בפועל.
- **code-review ‏(high):** תשעה ממצאים, וכולם תוקנו:
  - ב-buy stop, נר מילוי שנפתח מעבר ליעד ונגע ב-stop נספר פעמיים, וסכום ההסתברויות הגיע ל-2. עכשיו הוא נספר פעם אחת, כ-stop, ונכלל בטווח.
  - הטווח של P(יעד) לא כלל נרות מילוי שנגעו בשתי הרמות.
  - יעד משמאל לכניסה נשלח עם h=1. עכשיו האופק הוא רוחב הקופסה, לכל צד.
  - אי אפשר היה למחוק ולהקליד מחדש את שדות Account ו-Risk %. עכשיו יש `NumberField` עם טיוטה שנשמרת ב-Enter או ביציאה מהשדה.
  - חשבון מעל 1e12 היה חוסם את שמירת כל הציורים של הסימבול.
  - ‏(קטן) כניסה אחרי סמן ה-Replay חושבה בשקט בסמן. עכשיו היא נדחית עם הודעה.
  - ‏(קטן) תוצאה בפועל שנקבעה על ידי נר שנגע בשתי הרמות דווחה כוודאית. עכשיו היא מדווחת כ-"both".
  - ‏(קטן) צבעים קשיחים במקום tokens, במפת החום ובציור.
  - ‏(קטן) הערה שגויה על `ev_return`.
- **simplify:** לא הורץ. אין כפילות של ממש.

## P3 R2 — ‏VaR ו-Expected Shortfall (2026-11-25)
- **החלטות המשתמש:** לשונית, רצועות על הגרף ושבירות; רמות 90%, ‏95% ו-99%; אופקים של נר, שבוע וחודש לפי לוח שנה; שני הזנבות.
- **‏backend:**
  - ‏`app/indicators/var_bands.py`: רצועות FHS לנר הבא, על פני W תשואות מנורמלות, עם offset של נר אחד וסמני שבירה (±1). ‏golden model, ‏properties ו-hand vectors.
  - ‏`app/analysis/risk.py`: תשואות אמיתיות של h נרות, מנורמלות ב-$\sigma_t\sqrt h$. ארבע שיטות על `Sample` שמותאם פעם אחת: normal, ‏Cornish–Fisher, ‏FHS, ו-EVT עם GPD לפי PWM. ‏backtests של Kupiec, ‏Christoffersen ו-Acerbi–Székely Z2, עם p מ-500 סימולציות. ‏`unit_volatility` עבר ל-`volatility.py`.
  - ביצועים: מ-5.5 שניות ל-0.5 שנייה, בזכות היפוך נורמלי וקטורי (Acklam) ו-quantile על מדגם ממוין.
  - ‏`GET /api/risk`, ‏`POST /api/learn/risk`, ‏ADR 0013.
- **‏frontend:** לשונית Risk (אייקון מגן), עם בחירת צד, אופק ורמה, ‏ES על הפוזיציה, טבלת backtests והזנב. ‏`keepsPrevious` עבר ל-`api/replayPlaceholder.ts`, ומשותף ל-Volatility ול-Risk. סוג lab חדש: `risk`.
- **דף לימוד `value-at-risk.md` ‏(v2):** מדידות על seeds 1–3. ‏Cornish–Fisher קורס אחרי זעזוע אחד (0 שבירות ב-99%), ה-normal נכשל ב-ES ב-accumulation, ו-FHS ו-EVT עברו בכל המקרים.
- **ponytail:** הוסרה רשימת השבירות מה-API. אף רכיב לא הציג אותה, והסמנים על הגרף באים מהאינדיקטור.
- **code-review ‏(high):** שבעה ממצאים, וכולם תוקנו:
  - הווידג'ט הראשון בדף הלימוד הציג גרף ריק, כי חלון של 500 גדול מ-300 הנרות של ה-lab. עכשיו החלון הוא 50–250, ברמת 99%.
  - ‏`var_bands` העתיק את כל החלונות לזיכרון: מאות MB בהיסטוריה ארוכה. עכשיו החישוב נעשה בבלוקים, ושני ה-quantiles בקריאה אחת.
  - ‏`math.exp` יכול היה לגלוש ולהחזיר 500 בזנב ימני עבה. עכשיו יש exp מוגן, ‏ξ של 0.9 ומעלה נדחה, וערכים לא סופיים מושמטים.
  - ‏(קטן) ‏EVT ברמת 90% חושב לפעמים מנוסחת ה-GPD מתחת לסף. עכשיו הוא חוזר להערכה ההיסטורית.
  - ‏(קטן) ה-ES במחירים חושב כמחיר של הממוצע. עכשיו הוא ממוצע ההפסדים במחירים, וזה מתוקן לקמירות.
  - ‏(קטן) ה-n בכותרת ה-backtests היה של שיטה אחת. עכשיו מוצג n לכל שורה.
  - ‏(קטן) שיטה לא מוכרת הוצגה כ-FHS. עכשיו היא מושמטת.
- **simplify:** לא הורץ. אין כפילות של ממש.

## P3 G1 — משטר שוק: מגמה או חזרה לממוצע (2026-11-25)
- **החלטות המשתמש:** ‏pane, רקע ולשונית; חלון של שנה לפי לוח שנה; שני זוגות כללים ב-event study; ‏MF-DFA בלשונית.
- **‏backend:**
  - ‏`variance_ratio.py`: ‏$z^*$ של Lo–MacKinlay, עמיד להטרוסקדסטיות, ל-q=2,4,8,16, עם Chow–Denning (2.49). **באג שנתפס במדידה:** חסר $\sqrt W$ ב-z, וה-z יצא ‎±0.25 במקום ‎±4.
  - ‏`hurst.py`: ‏DFA מתגלגל ומדויק (רגרסיה דו-שלבית על חלונות של הפרופיל הגלובלי, שקול לפרופיל של החלון).
  - ‏`regime.py`: גוון רקע (±1), עם סוג פלט חדש בשם `background` ב-registry.
  - ‏golden models ב-rtol 1e-9, ו-properties של no-lookahead.
  - ‏`app/analysis/regime.py`: ‏wild bootstrap (999), ‏Hurst מול 199 ערבובים, ‏MF-DFA, מפת משטר מול תנודתיות, ו-event study.
  - תרחיש חדש: `regimes` (‏AR(1) עם $\phi$ של ‎+0.25 ואז ‎−0.25).
  - ‏`GET /api/regime`, ‏`POST /api/learn/regime`, ‏ADR 0014.
- **‏frontend:**
  - ‏`chart/backgroundLayer.ts`: רצפים של ±1 כרצועות בגובה מלא מאחורי הנרות. ‏ChartEngine מטפל בסוג `background`, והגרף המוקטן ב-lab מתעלם ממנו.
  - לשונית Regime (אייקון גלים), ‏`RegimeDetails` (משותף לווידג'ט), וסוג lab חדש: `regime`.
- **דף לימוד `market-regime.md` ‏(v2):** מדידות על seeds 1–5.
  - כללי החזרה תלויים במשטר: שבירה מתחת ל-BB התחתון נותנת ‎+0.37% בחזרה ו-‎−0.97% במגמה. כללי המגמה הם בעיקר רעש ב-10 נרות.
  - התרעות שווא בהליכה אקראית: 0–9% מהנרות, ברצפים.
- **ponytail:** הוסר wrapper של שורה אחת שהיה בשימוש פעם אחת.
- **code-review ‏(high):** שמונה ממצאים, וכולם תוקנו:
  - בגרף שעתי של forex, חוזים וקריפטו הלשונית נכשלה ב-422, כי שנה היא מעל 5,000 נרות, יותר ממה שפרמטר האחוזון מתיר. עכשיו האחוזון מחושב ישירות.
  - ‏MF-DFA על היסטוריה של 25 אלף נרות לקח 7 שניות ו-1.4GB. עכשיו החישוב רץ רק על קצות הקופסאות, פעם אחת לכל סקאלה, עד 256 נרות: פחות משנייה.
  - מחיר קבוע לאורך החלון החזיר 500. עכשיו הוא מחזיר 422 עם הסבר.
  - ‏(קטן) הסימון "(now)" במפה לא התאים לגוון ולמפה. עכשיו הוא לפי מבחן ה-2.49, והמבחן מוסבר בהערה.
  - ‏(קטן) צבע של פלט background לא השפיע. עכשיו הוא לא מופיע בשורות הסגנון.
  - ‏(קטן) סגירה פגומה אחת בעבר הרחוק ביטלה את כל הדוח.
  - ‏(קטן) התיאורים אמרו "שנה" ולא "252 נרות".
  - ‏(קטן) ‏NaN ב-cd, ב-vr וב-hurst_null לא עבר דרך `_num`.
- **simplify:** לא הורץ. שלושת ווידג'טי ה-lab (Volatility, ‏Risk, ‏Regime) דומים במבנה, אבל כל אחד קצר וברור, ואיחוד שלהם היה מוסיף הפשטה.

## יומן החלטות
| תאריך | החלטה | סיבה | ADR |
|---|---|---|---|
| 2026-11-22 | Stack: FastAPI + React/TS + Vite, uv, Python 3.13 | אקוסיסטם נומרי, ידידותי ל-Windows | [0001](docs/adr/0001-stack.md) |
| 2026-11-22 | TypeScript pinned ל-6.0.x | `typescript-eslint` תומך רק ב-`<6.1` | [0001](docs/adr/0001-stack.md) |
| 2026-11-22 | lightweight-charts `^5.3.0` מאחורי `ChartEngine` | Apache-2.0, panes ו-primitives | [0002](docs/adr/0002-charting-library.md) |
| 2026-11-22 | Indicators מחושבים ב-backend ב-Python | מימוש אחד לכל ה-phases | [0003](docs/adr/0003-indicators-in-backend.md) |
| 2026-11-22 | מסגרת drawings משלנו על series primitives | הספריות הקהילתיות עדיין v0.x | [0004](docs/adr/0004-own-drawing-framework.md) |
| 2026-11-22 | Bar cache ב-SQLite | upserts אינקרמנטליים, בלי תלות נוספת | [0005](docs/adr/0005-bar-cache-format.md) |
| 2026-11-22 | R2a: volume בתחתית ה-pane של המחיר (לא pane נפרד), זכירת הסימבול וה-interval ב-localStorage, כפתורי D/W/M | בחירת המשתמש | — |
| 2026-11-22 | `zustand` pinned ל-`~5.0.16` ולא 5.1.0 | 5.1.0 יצאה שבועיים לפני הסבב. **שודרג ל-`~5.1.0` בסקירת Phase 1 (2026-11-23).** | [0001](docs/adr/0001-stack.md) |
| 2026-11-22 | yfinance כ-default, Tiingo כ-fallback, fixtures ל-offline | Stooq דורש עכשיו API key | [0006](docs/adr/0006-default-data-provider.md) |
| 2026-11-22 | CSS Modules ו-CSS custom properties | אותם tokens משמשים גם את ה-canvas | [0007](docs/adr/0007-styling.md) |
| 2026-11-22 | EMA עם SMA seed; Bollinger עם population σ | קונבנציות של TA-Lib ו-Pine | research §5 |
| 2026-11-22 | `httpx2` כ-HTTP client (ל-tests ול-providers) | Starlette 1.x הוציא את `httpx` ל-deprecation | [0001 amendment](docs/adr/0001-stack.md) |
| 2026-11-22 | `lucide-react` לאייקונים | קל ו-tree-shaken, בלי assets קנייניים | [0001 amendment](docs/adr/0001-stack.md) |
| 2026-11-22 | Defaults לשאלות הפתוחות (עד שתשנה): Python 3.13; CI ubuntu ו-windows; Futures ו-Forex ב-universe; בלי PR ל-`main` עד שתבקש; fixtures ייוצרו בענן ב-R1 | ענית "בוא נתחיל" בלי לבחור | — |
| 2026-11-22 | במחשב של המשתמש: הכול נשאר ב-Windows ו-Smart App Control דלוק. משתמשים ב-**Python הרשמי מ-python.org** (חתום על ידי PSF) במקום ה-Python של uv, עם `UV_PYTHON_PREFERENCE=only-system`; ו-`uvicorn` בלי `[standard]` | SAC חסם את `_socket.pyd` של ה-Python של uv ואת ה-launcher `uvicorn.exe`. WSL נשקל ונדחה על ידי המשתמש (רוצה הכול ב-Windows). פתוח: האם SAC יאפשר `.pyd` של צד שלישי (`pydantic_core`, בהמשך `numpy`) | — |
| 2026-11-22 | `pyright` strict במקום `mypy` | `mypy` 2.x תלוי ב-`librt` הבינארי, ש-SAC חוסם. ל-`pyright` אין קבצים בינאריים (JavaScript על Node החתום) | [0001 amendment 2](docs/adr/0001-stack.md) |
| 2026-11-22 | כלל לתלויות חדשות: להעדיף Python טהור או wheels נפוצים, ולאמת כל native extension חדש ב-`test.ps1` אצל המשתמש. ב-R1 מאמתים קודם כול את numpy ואת pandas | SAC במחשב של המשתמש | [0001 amendment 2](docs/adr/0001-stack.md) |
| 2026-11-22 | `universe.toml` (TOML דרך `tomllib` של ה-stdlib) במקום YAML | בלי תלות נוספת | — |
| 2026-11-22 | `/api/quotes` ומחירים ב-Watchlist הוקדמו מ-R2 ל-R1a | המשתמש רוצה לראות התקדמות בממשק | — |
| 2026-11-22 | Tiingo מחזיר OHLC גולמי: מתאימים ל-splits לפי `splitFactor`, כדי ש-Yahoo ו-Tiingo יחזירו אותה סמנטיקה | עקביות בין providers | — |
| 2026-11-22 | רענון cache: הורדה של 10 הימים האחרונים כל 15 דקות. אם החפיפה לא תואמת (split או דיבידנד חדש), מורידים את כל ההיסטוריה | נכונות מול חיסכון בבקשות | ARCHITECTURE §8 |
| 2026-11-22 | אין workflow שעושה push אוטומטי של fixtures מ-CI (נחסם; דורש אישור מפורש של המשתמש). ה-fixtures ייווצרו אצל המשתמש | בטיחות | — |
| 2026-11-22 | R1b לפני R2b, לבקשת המשתמש | רוצה דברים מעניינים יותר (שעות) | — |
| 2026-11-22 | Fixtures: סקריפט אצל המשתמש (`make-fixtures.ps1`) שמוריד, בודק, עושה commit ו-push | בחירת המשתמש | — |
| 2026-11-22 | GOLD/SILVER/USOIL → `GC1!`/`SI1!`/`CL1!` (futures רציפים, בלי מקור spot) | בחירת המשתמש; אין מקור spot חינמי ואמין | — |
| 2026-11-22 | Intervals תוך-יומיים: `1h` ו-`4h`; 4h מעוגן ל-session (כמו TradingView) | בחירת המשתמש | ARCHITECTURE §6 |
| 2026-11-22 | נרות תוך-יומיים מוצגים בשעון ישראל (`Asia/Jerusalem`); הגדרה למשתמש ב-R6 | בחירת המשתמש | ARCHITECTURE §6 |
| 2026-11-22 | `openapi-typescript` ~7.13 עם `overrides` ל-TS 6 | types שנוצרים מה-backend, תלות dev קטנה | [0008](docs/adr/0008-openapi-typescript.md) |
| 2026-11-22 | R2b: כפתורי טווח מחליפים interval (כמו TradingView); Heikin Ashi מחושב ב-backend; דפדוף לאחור עם `before`; `@playwright/test` 1.63.0 (dev) | ROADMAP R2b, PLAN S1 | ARCHITECTURE §3.1 |
| 2026-11-22 | D2/D4/D6 לפי ההמלצה: TA-Lib אופציונלי לבדיקות, KAMA/T3/ZLEMA נכללים, פאנל הגדרות חי | המשתמש ביקש לממש S1–S3 בלי לבחור | PLAN §7 |
| 2026-11-23 | R3a: תשובת compute בעמודות (`time[]`, `outputs{}`); offset ≥ 0 בלבד; פאנל הגדרות צד חי (לא חלון OK/Cancel); סדר פרמטרים Length/Source/Offset כמו ב-TV; `ta-lib` כתלות dev בלבד | יעילות, no-lookahead, D6 | ARCHITECTURE §4, §5.1 |
| 2026-11-23 | R3b: markers מצוירים על ה-series הראשי, ולא על series נסתר, כדי שהחיצים יישבו מתחת לנר ומעליו; McGinley לפי Pine (חלוקה באפס = `na`, ואז seed חדש מה-EMA); KAMA ו-T3 לפי TA-Lib; ב-"Moving Average" הכללי, לסוגים עם inputs נוספים (ALMA, KAMA, T3, LSMA offset) יש defaults, ואת ה-inputs האלה חושפים האינדיקטורים הייעודיים | נאמנות ל-TV ול-TA-Lib, ממשק פשוט | PLAN §5 |
| 2026-11-23 | אחרי code review: offset נכלל ב-lookback (`total_lookback`); ב-KAMA ה-lookback לפי `max(fast, slow)` ו-`fast > slow` נדחה; ב-McGinley רמה ≤ 0 מוחלפת ב-EMA (סטייה מכוונת מ-Pine, שמתנודד ל-±1e200) | נכונות חוזה ה-lookback וגרף שמיש | ARCHITECTURE §3.2 |
| 2026-11-23 | **כלל קבוע:** אחרי כל סבב מימוש, מריצים לפי הסדר `ponytail` ← `code-review` ברמת high על ה-commits של הסבב ← `simplify` (רק אם צריך), אלא אם המשתמש אומר אחרת. לא מריצים אותם בסבבי סקירה או הצעות | קוד נקי לאורך כל הפרויקט | CLAUDE.md §9 |
| 2026-11-23 | U1 מתפצל ל-U1a (ליטוש, אנימציות, Undo, חצי מסך, מפת קיצורים) ו-U1b (Watchlist עשיר, `Ctrl+K`, קליק ימני, light/dark, צילום). להישאר עם הצבעים של TV ועם פונט המערכת; תנועה שקטה; תמיכה מ-960px (טלפון לא בהיקף) | בחירת המשתמש אחרי סקירת UX | `.ux-profile.md`, PLAN S6 |
| 2026-11-23 | מחיקת אובייקט בודד מיידית עם Undo ב-toast (בלי חלון אישור); פעולות גורפות (מחיקת כל הציורים, layout) עם חלון אישור שנוקב בשם | כמו ב-TV, ופחות חיכוך | `.ux-profile.md` |
| 2026-11-23 | U1b: נתוני ה-Watchlist (sparkline, טווח יומי ו-52 שבועות) בהרחבה של `/api/quotes`; סטטוס בורסה לפי שעות מסחר בלי חגים; `Ctrl+K` כפלטה חדשה לצד הקיצורים הקיימים; ‏theme כהה כברירת מחדל עם מתג; כפתור המצלמה כתפריט Copy image / Download PNG | בחירת המשתמש | PLAN S6b |
| 2026-11-22 | `PLAN.md` כתוכנית העבודה ל-sessions הבאים: R3 מתפצל ל-R3a/R3b/R3c, ו-L1 (דפי לימוד לממוצעים) ו-U1 (UX) נכנסים לפני R4 | בקשת המשתמש להתמקד בממוצעים נעים ובמתמטיקה שלהם וב-UX | [PLAN.md](PLAN.md) |
| 2026-11-24 | תנודתיות: מימוש אחד לאומדנים, ‏annualisation לפי ספירת נרות, ‏HAR רק עם 30 תוצאות בלתי תלויות | נכון בכל interval ושוק; היסטוריה קצרה הטעתה את HAR | [0011](docs/adr/0011-volatility-engine.md) |
| 2026-11-25 | ‏Trade plan: נתיבים היסטוריים מנורמלים, ‏Brownian bridge מדויק בטבלה, סמן replay בשניות | פערים וזנבות אמיתיים; בחירת המשתמש; בלי דליפה ב-intraday | [0012](docs/adr/0012-trade-plan.md) |
| 2026-11-25 | ‏VaR/ES: תשואות h אמיתיות מנורמלות, ‏GPD לפי PWM, ‏p של Z2 מסימולציה | בלי √h, בלי optimizer, ‏p מדויק לכל מודל | [0013](docs/adr/0013-value-at-risk.md) |
| 2026-11-25 | משטר: ‏Chow–Denning עם wild bootstrap, ‏DFA על פרופיל גלובלי, סוג פלט `background` | עמיד לתנודתיות; מדויק ומהיר; גוון שימושי גם לאינדיקטורים הבאים | [0014](docs/adr/0014-market-regime.md) |

## שאלות פתוחות אליך
1. **מקור ה-"Moving average crossover 9/21"** מהצילום (נדרש ל-R3).
2. החלטות D1–D6 ב-[PLAN.md §7](PLAN.md#7-decisions-needed-from-the-user): סדר הסבבים, TA-Lib כתלות בדיקות אופציונלית, KaTeX מול Temml, ממוצעים שאינם ב-TV (KAMA, T3, ZLEMA), ופאנל הגדרות חי מול חלון OK/Cancel.

## בעיות ידועות / tech debt
- ✅ **GOLD, SILVER ו-USOIL** (spot ב-TV מול futures אצלנו): נפתר ב-R1b בשינוי השם ל-`GC1!`/`SI1!`/`CL1!`. להשוואה ב-TradingView יש לפתוח `COMEX:GC1!`, `COMEX:SI1!`, `NYMEX:CL1!`. בימי roll השינוי היומי של continuous futures עדיין חריג (כך גם ב-TV).
- **1h לא אומת עם Yahoo אמיתי** (אין גישה מהענן). לבדוק בדמו: AAPL, `GC1!`, SPX ו-GBPUSD. אם Yahoo לא מחזיר 1h לסימבול מסוים, תוצג שגיאה ברורה בגרף.
- חלון ה-1h של ה-fixtures (2026-08-01 עד 2026-10-30) ייצא ממגבלת 730 הימים של Yahoo באמצע 2028. אז צריך להזיז אותו ב-`make_fixtures.py`.
- ✅ ייבוא של `app.main` כבר לא יוצר את `data/bars.db` (R2b: `uvicorn --factory`).
- הבדלים קטנים ב-DJI (0.01%), ב-DXY וב-Forex (Yahoo ו-TV חותכים את היום בשעות שונות). מניות, ETFs, SPX, NDX ו-VIX זהים ל-TV עד הסנט.
- **אין גישה ל-Yahoo מסביבת הענן של Claude** (ה-proxy מחזיר `403`). ה-fixtures וה-recorded responses ייווצרו על המחשב של המשתמש באמצעות סקריפט שירוץ אצלו.
- **ה-fixtures עדיין לא בריפו.** הם ייכנסו כשהמשתמש יריץ `.\scripts\make-fixtures.ps1`. עד אז הבדיקות משתמשות בנתונים קטנים שנבנו ידנית (`backend/tests/fixtures/`), `test_committed_fixtures.py` מדלג, ומצב `OFFLINE=1` עם ה-universe האמיתי לא יעבוד.
- הגישה ל-Yahoo מתבצעת רק מהמחשב של המשתמש. כאן בענן היא חסומה, ולכן בדקתי את `YahooProvider` עם DataFrame מזויף בפורמט של yfinance.
- ✅ ה-`.ps1` scripts אומתו ב-CI על `windows-latest` תחת PowerShell 5.1 (run #3 ירוק). הריצה הראשונה נכשלה בגלל התנגשות שמות `Clock.tsx`/`clock.ts` ב-file system שלא מבחין בין אותיות גדולות לקטנות. תוקן, ונוסף כלל ל-`CLAUDE.md`.
- ✅ ה-TS types של ה-API נוצרים מ-OpenAPI (R1b).
- ✅ ה-range buttons וה-scale toggles (`%`, `log`, `auto`, `ADJ`) מחוברים לגרף (R2b).
- ✅ `auto` נכבה כשגוררים את ציר המחיר ונדלק בלחיצה כפולה עליו (U1a).
- סוג הגרף נשמר אחד לכל הסימבולים (לא לכל סימבול בנפרד). Layouts ב-R6.
- ✅ Chg% ב-Watchlist כבר לא נחתך (U1a: padding צר יותר).
- צילום המסך ב-README עדיין של R0. יוחלף בצילום של גרף עם נתונים אמיתיים אחרי הדמו.
- EMA seeding: TA-Lib זהה לנו עד 1e-9. מול TradingView עצמו עוד לא אומת: צריך למלא את `tv_crosscheck.json` (3 תאריכים לכל ממוצע).
- **מצב `%` עם indicators:** lightweight-charts מחשב אחוזים לכל series מול הערך הראשון הנראה **שלו**, ולא מול המחיר (ב-TradingView הכול יחסי למחיר). לכן במצב `%` קו ה-MA מוזז קצת מהמחיר. במצבים normal ו-log הכול תקין. פתרון אפשרי: לממש את מצב האחוזים ב-`ChartEngine` בעצמנו. ל-U1 או R6.
- בגרף מסוג Line, צבע ברירת המחדל של SMA (`#2962FF`) זהה לצבע הקו של המחיר (כמו ב-TV). אפשר לשנות בפאנל ההגדרות.
- גלישה אופקית מתחת ל-960px (סרגל הכלים העליון). מחוץ להיקף לפי `.ux-profile.md` (תמיכה מ-960px); ב-960 וב-1280 אין גלישה.
- **U1a:** כשמרחפים על שורה ב-legend, ה-histogram של MACD לא מתעמעם, כי הצבעים שלו נשמרים בתוך ה-data ולא ב-options. גם חיצי MA Cross נשארים באותה עוצמה.
- **U1a:** בציר של ה-pane של RSI התוויות (80, ‏40) צפופות, ולפעמים התווית של הערך האחרון מסתירה אותן. זו התנהגות ברירת המחדל של lightweight-charts.
- **R3b:** החיצים של MA Cross קטנים (גודל ברירת המחדל של lightweight-charts), ואי אפשר לשנות את הצבעים שלהם בפאנל. ל-U1.
- **R3b:** כמה צבעי ברירת מחדל חוזרים על עצמם (ה-basis של Envelope, הקו המהיר של MA Cross וקו 2 של ה-Ribbon הם כתומים, כמו ב-TV). אפשר לשנות בפאנל.
- **R3b:** `code-review` הורץ ותוקן (ראה למעלה). `simplify` (PLAN §8) עדיין לא הורץ.
- Vitest מדווח שה-jsdom environment נוצר 5 פעמים (אופטימיזציה אופציונלית, לא דחוף).

## יומן sessions
### 2026-11-22 — Stage A
- ה-repo היה ריק. בוצעו A1–A8: מחקר, כל מסמכי התיעוד, `.gitignore` ו-`.env.example`.
- ממצאים: Stooq דורש key; TS 7 לא נתמך על ידי typescript-eslint; pandas-ta בסיכון ארכוב; LWC 5.3.0 תואם.

### 2026-11-22 — R0
- Scaffolding מלא ו-8 quality gates ירוקים מקומית (`./scripts/test.sh`). ה-UI נבדק ב-Chromium דרך Playwright, בלי console errors.
- ביקשת שאעשה clone אצלך. זה לא התאפשר: התיקיות ב-`DESKTOP-02U943G` לא זמינות ל-sessions בענן. כנראה צריך לעדכן את אפליקציית Claude ב-Windows, אבל זה לא ודאי.
- CI run #3 ירוק על ubuntu ועל windows.
- התקנה אצלך: Git, Node 24 ו-uv מוכנים, ה-clone הצליח ל-`C:\Users\User\chartlab`. בעיות שנפתרו בדרך: clone בתוך `System32` (אין הרשאה), ו-`uv` שלא היה ב-PATH.
- **אימות על המחשב של המשתמש (Windows 11, SAC = On, לא מנוהל על ידי ארגון):**
  - `uv run uvicorn` נחסם (launcher לא חתום). תיקון: `python -m`.
  - `_socket.pyd` של ה-Python של uv נחסם. תיקון: Python רשמי מ-python.org דרך `winget` ו-`UV_PYTHON_PREFERENCE=only-system`.
  - WSL הוצע ונדחה על ידי המשתמש.
  - `mypy` נחסם (`librt`). תיקון: `pyright`.
  - אחרי התיקונים: `dev.ps1` עובד (Backend is up, health 200, ה-shell מוצג), ו-**`test.ps1` עבר 8/8 על המחשב של המשתמש** (pyright 0 errors, 11 backend tests, 19 frontend tests), עם SAC דלוק. R0 אומת במלואו ב-Windows.
- המשתמש ביקש "ללחוץ על לינק ושהאפליקציה תיפתח". נוסף `scripts/install-shortcut.ps1`, שיוצר אייקון ChartLab בשולחן העבודה וב-Start. האייקון מריץ את `dev.ps1 -Open`: מפעיל backend ו-frontend ופותח דפדפן, ואם האפליקציה כבר רצה, רק פותח דפדפן. אפשרות של אתר בענן נדחתה לסוף Phase 1 (עלות, ו-Yahoo חוסם כתובות של שרתי ענן).
- ✅ המשתמש אישר: האייקון בשולחן העבודה עובד, והדפדפן נפתח לבד עם האפליקציה.

### 2026-11-22 — R1 (שלב 0: בדיקה מקדימה)
- `scripts/check_native.py` על המחשב של המשתמש: **ALL REQUIRED OK**. numpy 2.5.5, pandas 3.1.1, curl_cffi 0.17.0, protobuf 7.36.2 (upb), yfinance 1.8.0, lxml ו-ta-lib נטענים כולם עם SAC דלוק. הטעינה הראשונה של pandas איטית (Defender סורק), ובפעמים הבאות היא מהירה.
- Yahoo עונה מה-IP של המשתמש: AAPL close ב-2026-11-20 = **342.56**, זהה לצילום של TradingView.
- R1 פוצל ל-R1a (מנוע נתונים, API ומחירים ב-Watchlist) ו-R1b (Tiingo, 1h, OpenAPI types).
- הבא: R1 אחרי אישור.

### 2026-11-22 — R1a: דמו אצל המשתמש
- `git pull` ו-`setup.ps1` עברו. הטעינה הראשונה של המחירים (25 סימבולים, כולל טעינה ראשונה של yfinance ו-pandas תחת SAC) נמשכה בערך דקה, והסתיימה ב-`GET /api/quotes 200 OK`.
- השוואה ל-TradingView (20.11): SPX, NDX, VIX, AAPL, TSLA ו-NFLX זהים. DJI, DXY ו-Forex שונים מעט. GOLD, SILVER ו-USOIL שונים משמעותית (futures מול spot, ראה בעיות ידועות).
- המשתמש שאל אם אפשר לעבוד מהטלפון כשהמחשב כבוי. התשובה: כן לפיתוח ולבדיקות (הסשן רץ בענן); הדמו ונתוני Yahoo דורשים את המחשב שלו.

### 2026-11-22 — R2a: גרף הנרות הבסיסי
- המשתמש ביקש לראות גרפים, ולכן R2 פוצל ל-R2a (גרף בסיסי) ו-R2b. R1b נדחה לאחר R2b.
- החלטות המשתמש לפני המימוש: volume בתחתית הגרף, לזכור את הסימבול האחרון, וכפתורי D/W/M.
- נבנו `ChartEngine`, legend, interval switcher, Watchlist לחיץ ו-store. 8/8 gates ירוקים (backend 102 tests, frontend 71).
- הדמו עם נתונים אמיתיים ממתין למשתמש.
- המשתמש ביקש שאריץ בעצמי את `git pull` ו-`setup.ps1`. session בענן לא יכול להגיע למחשב שלו (התיקיות שלו לא זמינות ל-sessions בענן), ולכן נבחרה "דרך 2": האייקון מתעדכן לבד לפני כל הפעלה.

### 2026-11-22 — R1b: שעות, futures ו-OpenAPI types
- המשתמש ביקש לממש את R1b לפני R2b. השאלות לפני המימוש והתשובות: fixtures דרך סקריפט אצלו עם push; futures בשם `GC1!`; intervals של `1h` ו-`4h`; שעון ישראל.
- 5 commits: backend של 1h/4h, OpenAPI types, frontend של 1h/4h ושעון ישראל, סקריפט fixtures, ותיעוד.
- 9/9 gates ירוקים מקומית (backend 141 tests, coverage 98%; frontend 89). CI ירוק על ubuntu ו-windows.
- נמצא ותוקן בדרך: `has_more_before` ספר גם נרות אחרי `end` (נכתב מחדש ב-`_window`); תווית ה-crosshair הציגה שניות ב-intraday (`secondsVisible: false`).
- ממתין לדמו אצל המשתמש: `make-fixtures.ps1` ובדיקת 1h/4h מול TradingView.

### 2026-11-22 — סקירה ותוכנית עבודה (PLAN.md)
- המשתמש ביקש סיכום, סקירה רחבה ותוכנית לימים הבאים עם דגש על ממוצעים נעים (כולל המתמטיקה) ועל UX/UI, והמלצת מודל ו-effort לכל סבב.
- סקירת UX: צילומי Playwright ב-1280 וב-375 על נתוני הבדיקה, ובדיקה מול ה-UX skills. ממצאים עיקריים: כפתורי range ו-scale שנראים פעילים ולא עושים כלום, שבירה של הפריסה בחלון צר, גלילה אופקית של 29px ב-1280.
- נוסחאות ה-lag וה-NRF של 12 ממוצעים אומתו נומרית (impulse response על 4,000 נרות) ונכנסו ל-PLAN.md §5.
- בלי שינוי קוד. נוצר `PLAN.md`, ועודכנו ROADMAP, README ו-HANDOFF.

### 2026-11-22 — S1 / R2b: השלמת הגרף
- המשתמש ביקש לממש S1, S2 ו-S3 ברצף ("תמשיך לעבוד, לילה טוב"). לא היו שאלות פתוחות; D2/D4/D6 לפי ההמלצות.
- נבנו: Heikin Ashi ו-`before` ב-backend, היסטוריה עצלה, סוגי גרף, scale, כפתורי טווח, חיפוש סימבולים, loaders, Playwright עם 4 בדיקות ו-job ב-CI, ותיקון ה-overflow.
- נמצא ותוקן בדרך: ה-legend בבדיקת ה-E2E הראה את הנר שמתחת לעכבר ולא את האחרון (העכבר נשאר על הגרף אחרי בחירה בתפריט); `setState` בתוך effect הוחלף ב-focus נגזר (`useMemo`) ש-`ChartView` מפעיל פעם אחת לכל `seq`.
- 9/9 gates ירוקים, E2E 4/4.

### 2026-11-23 — S2 / R3a: מנוע indicators וממוצעים בסיסיים
- המשך ריצה אוטונומית (S1 → S2 → S3) לבקשת המשתמש.
- נבנו: core/registry/API, 4 ממוצעים, golden + TA-Lib + properties + scoreboard, תבנית TV cross-check, ובצד ה-frontend הדיאלוג, ה-legend, פאנל ההגדרות והקווים על הגרף. נוספו E2E ו-artifact של ה-scoreboard ב-CI.
- נמצא ותוקן: לחיצות על כפתורי ה-legend נבלעו ב-canvas (stacking context). התגלה (ולא תוקן): הבסיס של מצב `%` הוא per-series.

### 2026-11-23 — S3 / R3b: משפחת הממוצעים המוכללת
- המשך הריצה האוטונומית (S1 → S2 → S3) לבקשת המשתמש.
- נבנו: 11 ממוצעים חדשים ב-`core`, ‏`MA_TYPES` עם 15 סוגים, 4 composites, ‏`option_labels`, golden models לכל הסוגים, TA-Lib ל-5 נוספים, property tests לפי מחלקה, 15 learn stubs, 18 שורות TV cross-check, ובצד ה-frontend חיצי crossover ו-select עם שמות תצוגה. נוסף גם E2E.
- נמצא ותוקן: חלוקה באפס ב-McGinley (נמצאה ב-hypothesis). הכול ירוק.
- המשך באותו יום: `/code-review high` מצא 6 ממצאים, וכולם תוקנו. בדרך נמצא גם `OverflowError` ב-McGinley ותוקן. 9/9 gates ירוקים, ‏backend 1,118 בדיקות.
- `simplify` על R3b: ניקוי reuse ו-altitude בלי שינוי ערכים (אומת ביט-לביט). 9/9 gates ירוקים, ‏backend 1,119, ‏frontend 167, ‏e2e 6/6.

### 2026-11-23 — S4 / L1: דפי לימוד ו-Filter view
- המשתמש ביקש לממש S4 ו-S5 ברצף, כל אחד עם ponytail ו-code-review. התשובות לשאלות הפתיחה:
  - KaTeX.
  - דפים מלאים עם גזירות.
  - drawer מימין.
  - pane נפרד לכל אוסילטור.
  - כל 15 סוגי ה-MA ל-BB ול-MACD.
  - ‏RSI עם smoothing כבוי כברירת מחדל.
  - ‏Volume SMA על ה-histogram.
- נבנו: endpoint המדידה, ה-drawer, ה-Filter view ו-19 דפים (נכתבו במקביל ע"י 3 agents ונבדקו).

### 2026-11-23 — S5 / R3c: bands ואוסילטורים
- ה-backend נכתב ע"י agent ברקע (8 אינדיקטורים ו-harness מלא), נבדק ושולב. ה-frontend (panes, ‏fills, ‏histogram ו-legends) נכתב ישירות.
- נוסף `requires`, כדי שה-legend של RSI לא יציג "None 14 2" ואת הקווים הכבויים.
- נמצא ותוקן: החיפוש "rsi" הציג EMA ראשון.

### 2026-11-23 — סקירת UX/UI ו-S6a / U1a: מעבר UX ראשון
- ה-session רץ בסביבה "UX/UI Env". סקירה עם ux-audit (15 סקילים) ו-frontend-design, צילומים ב-1280, ‏960 ו-375, ועמוד הצעות עם הדגמות חיות (Artifact).
- שלושה סבבים של שאלות אמריקאיות; כל ההמלצות אומצו, חוץ מהבזק המחיר, שהמשתמש ביקש גם ב-legend.
- מימוש U1a בחמישה commits. ה-E2E תפס באג focus אחרי אנימציית יציאה, וצילום המסך תפס מילוי RSI חזק מדי. שניהם תוקנו.

### 2026-11-23 — S6b / U1b: Watchlist, ‏`Ctrl+K`, ‏theme וצילום
- ארבע שאלות לפני המימוש: הכרטיס מציג את הסימבול שבגרף; הפלטה כוללת פעולות גרף, תצוגה ואינדיקטורים קיימים; הקליק הימני כולל צילום, סקאלות והסרת הכול; הצילום כולל פס כותרת.
- מימוש בשישה commits, ובדיקה ויזואלית ב-light וב-dark, ב-1280 וב-960.

### 2026-11-23 — U1c ו-R4a: ניקוי מבני וכלי ציור, חלק א'
- שאלות לפני המימוש: דיאלוגים מפוצלים (רכיב לכל קובץ); ‏R4 מתפצל ל-R4a ול-R4b; עריכה בסרגל צף ובפאנל צד; תפריט נפתח לכל קבוצת כלים.
- ‏U1c בשלושה commits, ו-R4a בשישה. ה-code-review מצא עשרה ממצאים, וכולם תוקנו עם בדיקות חדשות. אחריו ponytail; ‏simplify לא נדרש.

### 2026-11-23 — R4b: ‏Fib, ערוץ וכלי מדידה
- שאלות לפני המימוש, ל-R4b ול-R5 יחד. ב-R5 המשתמש לא בחר בקווי 52 שבועות.
- בדיקה ויזואלית בדפדפן תפסה באג של R4a: עוגן שנופל באמצע בר צויר ב-x=0. הבאג תוקן.

### 2026-11-23 — R5: מבנה שוק
- ה-backend נכתב ע"י agent ברקע במקביל ל-frontend, עם חוזה API מוגדר מראש. אחרי השילוב כל 9 ה-gates עברו.
- בדיקה ויזואלית: קווי מדרגה שבועיים, נקודות pivot, רשימת gaps, וגלילה ל-gap מ-2009 בלחיצה.

### 2026-11-23 — R6: ‏workspace
- שמונה שאלות לפני המימוש, ל-R6 ול-R7 יחד.
- ה-backend נכתב ע"י agent ברקע. ה-E2E תפס שני דברים: רשימה ריקה נדחתה (תוקן), ו-layout שמור דלף בין בדיקות (נוסף `freshStart`).

### 2026-11-23 — R7: ‏Bar Replay; ‏Phase 1 גמור
- השאלות נשאלו מראש יחד עם R6. בדיקת ה-no-lookahead הכוללת עברה מיד על כל 29 האינדיקטורים.

### 2026-11-23 — סקירת Phase 1
- ארבע שאלות לפני העבודה. בדיקת התיעוד מול הקוד נעשתה ע"י agent, והתיקונים ע"י agent שני. נבדקו ואושרו.

### 2026-11-23 — P2a: פלטפורמת לימוד
- שבע שאלות לפני המימוש, ל-P2a ול-P2b יחד. ה-backend נכתב ע"י agent ברקע; 19 הדפים ע"י שלושה agents במקביל, כל אחד עם תדריך משותף וסקריפט שמריץ את ה-lab offline כדי לאמת כל מספר. לא נמצאה אף טענה קיימת שגויה.

### 2026-11-23 — P2b: אוסילטורים
- המשתמש ביקש לשרשר את P2a ו-P2b בסבב אחד. ה-figure של MACD דרש הרחבה של `/indicators/response` ל-band-pass. ‏agent ה-Combinations מצא שהסיפור המבוקש (trigger משפר את ה-range) לא מחזיק כשמאחדים 200 דגימות, ושינה את הדף בהתאם.

### 2026-11-24 — P2c ו-P2d; ‏Phase 2 גמור
- ארבע שאלות לפני המימוש: ‏VWAP 1h, ‏accumulation, צורת המילון, לוח שנה. התשתית נבנתה ראשונה, והתוכן נכתב ע"י שבעה agents במקביל עם תדריכים משותפים.
- כמה agents הורידו נתוני Yahoo אמיתיים כדי לאמת את התרגילים ואת סטטיסטיקות הנפח. נראה שהגישה ל-Yahoo מהענן פתוחה עכשיו, אבל זה לא נבדק בבדיקות.

### 2026-11-24 — ‏P3: ‏Return ו-Statistics
- המשתמש ביקש להגדיר אינדיקטורים בדיון ולא לכתוב plugins. שמונה שאלות, בעברית לבקשתו, לפני המימוש.

### 2026-11-24 — ‏P3 F1: חיזוי OHLC ‏(backend)
- חמש הצעות (A עד E). המשתמש בחר A ו-C. אחר כך ארבע שאלות ומפרט, שהמשתמש אישר לפני המימוש.

### 2026-11-24 — ‏P3 F2: חיזוי על הגרף
- ארבע שאלות לפני המימוש. ריצת vitest אחת נכשלה פעם אחת תחת עומס בהרצה המלאה, ועברה בשתי הרצות נוספות ובהרצה המלאה.

### 2026-11-24 — ‏P3 V1: מנוע התנודתיות
- המשתמש ביקש הצעות מוכללות ל-3, 4, 5 ו-6, ואחר כך סבב 1 ואז סבב 3. ארבע שאלות (בעברית) לפני המימוש, וכל ההמלצות אושרו.

### 2026-11-25 — ‏P3 T1: כלי Trade plan
- ארבע שאלות ומפרט. המשתמש אישר, וביקש Brownian bridge מלא במקום הקירוב שהצעתי.

### 2026-11-25 — ‏P3 R2: ‏VaR ו-ES
- המשתמש ביקש סבב 2 ואז סבב 4. שמונה שאלות לשני הסבבים יחד, ברמות נבחרו 90/95/99.

### 2026-11-25 — ‏P3 G1: משטר שוק
- השאלות נשאלו מראש יחד עם R2. כל ההמלצות אושרו.

### 2026-11-25 — ‏Replay: בוחר תאריך בלוח שנה
- המשתמש ביקש תאריך בתבנית dd/mm/yyyy, לוח שנה שבו אפשר לבחור רק ימים עם נתונים, וכפתור ליום האחרון.
- ‏`components/DatePicker.tsx` (חדש) ו-`components/calendar.ts` (עזרי תאריך טהורים) מחליפים את `<input type="date">` ב-`ReplayBar`:
  - כפתור שמציג DD/MM/YYYY ופותח לוח חודשי כלפי מעלה, עם בורר חודש ושנה (רק שנים עם נתונים);
  - רק ימים עם נרות פעילים; חיצים, PageUp/PageDown, ‏Esc; נסגר בלחיצה בחוץ או ב-Tab.
- נוסף כפתור "Go to the last bar". הימים ונר הסיום של כל יום מחושבים במעבר יחיד עם `toZoneSeconds`.
- ‏token חדש: `--color-on-accent`.
- צינור הניקוי: ponytail (שני קיצוצים קטנים); ‏code-review high (שבעה ממצאים, כולם תוקנו: פוקוס שאבד בכפתור חודש מושבת, ביצועים ב-intraday, אות מוקלדת שפתחה את חיפוש הסימבולים, שנים בלי נתונים, סגירה ב-Tab, צבע קשיח, שורת JSDoc ארוכה); ‏simplify לא הורץ (שינוי קטן, בלי כפילות).
- בדיקות: ‏Vitest ‏433, ‏E2E ‏32, כולן עוברות.

### 2026-11-25 — ‏Forecast מול המציאות, כיול, ופאנלים רחבים
- ההחלטות של המשתמש: השוואה גם בגרף וגם בלשונית; זמינה ב-Replay ומכל נר בעבר; המדדים הם הטווח, השגיאה מול החציון והאחוזון; גרף כיול ל-Validation.
- ‏backend (`analysis/forecast.py`, ‏`api/forecast.py`):
  - ‏`close_percentiles`: אחוזוני הסגירה 1..99 לכל אופק;
  - ‏`pit`: היסטוגרמת PIT בעשרה תאים לכל מודל ואופק, מחושבת מהשאריות הממוינות;
  - בדיקות golden מול לולאה סקלרית, ו-PIT שטוח על random walk.
- ‏frontend:
  - ‏`forecastOutcome.ts` (טהור): טווח, שגיאה, אחוזון, סיכום ו-`pitVerdict`;
  - נקודות צבעוניות על הסגירות בפועל ב-`forecastLayer`;
  - ‏`ForecastVsActual.tsx`: סיכום, מקרא, מניפה עם המסלול בפועל (`ForecastFanChart` הורחב), וטבלה;
  - ‏`ForecastCalibration.tsx`: עמודות כיסוי מול יעד, והיסטוגרמת PIT עם פסק דין;
  - "Forecast from this bar" ו-"Forecast from the last bar" בקליק הימני (`store/forecastOriginStore.ts`, ‏`usePastOrigin`).
- ‏`ResizeHandle.tsx` ו-`store/panelWidthStore.ts`:
  - גרירת הקצה השמאלי של לוח הלשוניות ושל דפי ההסבר, ‏←/→, ולחיצה כפולה לברירת המחדל;
  - נשמר ב-localStorage, והגרף שומר לפחות 360px;
  - משוואות display גדולות פי 1.3.
- הערה: הקובץ `ForecastOutcome.tsx` שונה ל-`ForecastVsActual.tsx`, כי הוא התנגש באותיות עם `forecastOutcome.ts` (כלל ה-Windows).
- בדיקות: ‏backend ‏2653, ‏Vitest ‏442, ‏E2E ‏34, כולן עוברות.
- צינור הניקוי:
  - ‏ponytail: קיצוץ אחד (בדיקת אורך כפולה ב-`pitVerdict`).
  - ‏code-review high: תשעה ממצאים, כולם תוקנו: השוואה על Heikin Ashi, ‏PIT בקצוות תאים (`pit_histogram`), תקרת רוחב לפאנל, השוואת הנר האחרון לפי זמן, מינימום 83+k נרות, שוליים מיותרים בגרף, ניקוי מקור החיזוי, גרירה רק בכפתור ראשי, צבעים כ-tokens (`--color-band-*`).
  - ‏simplify לא הורץ: אין כפילות או מורכבות שכדאי להסיר.
- בדיקות אחרי התיקונים: ‏backend ‏2654, ‏Vitest ‏443, ‏E2E ‏34.

### 2026-11-25 — מראה: ערכות צבע, רקעים, מפת חום
- ההחלטות של המשתמש:
  - ערכות Midnight, ‏Graphite, ‏Amber terminal ו-Paper;
  - לשונית Appearance בהגדרות;
  - דלוקים כברירת מחדל: ‏watermark, ‏Market pulse, ‏Volume שקט ומפת חום;
  - רקעים מובנים: קווי גובה ו-Ghost history, בנוסף לתמונה שהמשתמש מעלה;
  - בלי רקעים מונפשים (סבב 3 לא מומש).
- ערכות הצבע הן סטים של tokens על `html[data-theme]`; צבע ההדגשה על `html[data-accent]`; גודל הטקסט ב-`--text-scale`.
- קנבס הגרף שקוף. `ChartBackdrop` נמצא בתוך המארח המבודד של `ChartView` ומצייר את הרקע, ה-pulse וה-watermark. הפונקציות הטהורות נמצאות ב-`backdrop.ts`. ‏ADR 0015.
- התמונה מוקטנת ל-1920px בפורמט JPEG ונשמרת ב-localStorage (`store/backdropImageStore.ts`).
- ‏Ghost history: נרות שבועיים עד הנר האחרון שמוצג, כך שאין הצצה לעתיד ב-Replay.
- ‏Volume שקט: 15% מגובה הגרף בשקיפות 0.2. ‏`WatchlistHeatmap` מתחת לרשימה. הסרגל התחתון נמתח עכשיו גם מתחת לסרגל הצד, וה-drawer נגמר מעליו.
- ‏`.ux-profile.md` עודכן: רקעים סטטיים מותרים רק מאחורי הגרף.
- מלכודת ששווה לזכור: ‏`isolation` על `.area` של הגרף "כלא" את ה-drawer ואת תפריט הקליק הימני מתחת לסרגל הצד. לכן הבידוד נמצא על המארח של `ChartView`.
- בדיקות: ‏Vitest ‏452, ‏E2E ‏35, כולן עוברות.
- צינור הניקוי:
  - ‏ponytail: אין קיצוצים.
  - ‏code-review high: תשעה ממצאים, כולם תוקנו:
    - ה-drawer הסתיר את כפתורי הסקאלה בסרגל התחתון: הסרגל התחתון נמתח עכשיו לכל הרוחב;
    - ‏Ghost history הציג בזמן Replay את סגירת השבוע הנוכחי: ‏`ghostCloses` עם בדיקה;
    - תמונה גדולה מדי נעלמה בשקט: עכשיו יש try/catch והודעה;
    - הטבעת של סמן ה-crosshair נעלמה על רקע שקוף;
    - ניגודיות הטקסט על צבע הדגשה Amber ו-Teal;
    - צבעי הדוגמאות בהגדרות נלקחים עכשיו מה-tokens;
    - ה-watermark הפך ל-primitive של הספרייה, ו-CLAUDE.md §7 עודכן;
    - התווית של Market pulse: "latest change";
    - ‏memo ל-`dayChange`.
  - ‏simplify לא הורץ: אין כפילות שכדאי להסיר.

### 2026-11-26 — ‏U3: כלי הגרף, ‏Compare ורקעים מונפשים
- ההחלטות של המשתמש: ‏Patterns ‏(XABCD, ‏ABCD, ראש וכתפיים); ‏Compare כקווים באחוזים, עד 3; זום בזמן ובמחיר; כל שלושת הרקעים המונפשים.
- ‏Go to date: ‏`GoToDate.tsx` (‏`DatePicker` עם `iconOnly`, ‏`dayEnds` עבר ל-`calendar.ts`).
- ‏Eraser ו-Zoom in: ‏`drawingStore.pointerTool`; המנהל מוחק עם Undo ומצייר מלבן מקווקו; ‏`ChartEngine.zoomTo`.
- ‏Forecast: ‏`ChartEngine.onPointer`/`onClick`; ‏`ForecastTooltip`; לחיצה בתוך ה-95% פותחת את הלשונית (`uiStore.openSidebar`); קישורים לדף ההסבר; פקודות Ctrl+K לכל הלשוניות.
- ‏Icons ו-Patterns: סוגים חדשים ב-backend וב-frontend; ‏`iconPaths.ts` (נתוני Lucide שחולצו, ISC); ‏`patterns.ts` (יחסים טהורים); ציור ב-`render.ts`; בחירת אייקון וגודל בפאנל.
- ‏Compare: ‏`chartStore.compare` (נשמר גם ב-layouts, ה-backend מנרמל); ‏`useCompareBars`; ‏`compareLine` (רק על זמני הגרף, בלי הצצה ב-Replay); ‏`CompareLegend`.
- רקעים מונפשים: ‏`AnimatedBackdrop` ו-`animatedScenes.ts`; ‏30fps לכל היותר, עצירה בלשונית מוסתרת וב-Replay Play, פריים סטטי ב-reduced motion; ה-ticker מוסתר ב-Replay.
- ‏ADR 0016, ועדכונים ל-ADR 0015 ולפרופיל ה-UX.
- באג שנמצא בהרצה המלאה (מ-G1): ‏`hurst_dfa` על תשואות כמעט שוות נתן ערך שמשתנה עם נרות נוספים. ‏hypothesis מצא את זה. עכשיו מוחזר NaN, ונוספה בדיקה.
- צינור הניקוי:
  - ‏ponytail: אין קיצוצים.
  - ‏code-review high: עשרה ממצאים, ותשעה תוקנו (commit ‏553fe83):
    - זום על ציר log או %: עכשיו רק בזמן, כי הטווח שם ביחידות של הציר;
    - ‏Esc בזמן זום השאיר את הגרף נעול לגרירה;
    - לחיצה לציור, למחיקה או לבחירת ציור בתוך המניפה פתחה גם את לשונית Forecast;
    - סימבול השוואה שלא נטען היה בלתי נראה ואי אפשר היה להסיר אותו. עכשיו הוא מופיע ב-legend, וה-backend משמיט סימבול שיצא מה-universe במקום לדחות את ה-layout;
    - הרקע המונפש התאפס בכל רענון מחירים, ולא התעדכן בהחלפת ערכה;
    - ה-tooltip של החיזוי גלש מעבר לקצה הגרף;
    - ‏setSymbol לסימבול שכבר בהשוואה צייר אותו פעמיים;
    - החלפת ה-watermark לבדה בנתה מחדש את כל הסדרות.
  - ‏simplify לא הורץ: אין כפילות שכדאי להסיר.
- **הממצא העשירי, נסגר באישור המשתמש (אפשרות א):**
  - ‏`golden_dfa` ב-`tests/golden/models.py` קיבל את אותו כלל: ‏NaN כשסטיית התקן של התשואות בחלון היא עד ‎10⁻⁶‎ מהממוצע.
  - גרסת `hurst_dfa` עלתה ל-2.
  - נוסף מקרה golden מכוון: מחיר אקספוננציאלי ואחריו רעש. האינדיקטור והמודל מסכימים: ‏NaN בחלק הישר, ומספר אחריו.
- בדיקות: ‏Vitest ‏469, ‏E2E ‏37, ‏backend ‏2665, כולן עוברות.

### 2026-11-26 — סקירה 2 ותוכנית Phase 4
- סקירה, בלי מימוש, ולכן בלי צינור ניקוי.
- הגרסאות: ‏lightweight-charts ‏5.3, ‏yfinance ‏1.8 (נעול), ‏React 19, ‏TS 6.0, ‏Vite 8. אין צורך בשינוי.
- ה-providers: ‏Yahoo לא מפרסם מגבלות; ‏Tiingo חינמי: 50 בקשות לשעה ו-1,000 ליום. המדיניות שלנו נשארת.
- ‏ADR 0004 נבדק בפעם השנייה: ההחלטה לא משתנה.
- עודכנו: ‏README (סטטוס וצילום עדכני `docs/img/chartlab.png`), ‏ROADMAP, ‏ARCHITECTURE (מודולים ו-hooks ל-Phases 4–5), ‏PLAN.md §00 ואינדקס ה-ADR.
- ‏`docs/PHASE4_PLAN.md`: שבעה סבבים (B0 עד B6) עם המוסכמות (מילוי בפתיחה של הנר הבא, סטופ לפני יעד באותו נר), הבדיקות לכל סבב, יעדי ביצועים ושש שאלות למשתמש.
- עדכון הנתונים: אוטומטי. ה-cache מרוענן אחרי 15 דקות כשנדרש גרף, המחירים ב-watchlist נשלפים כל דקה, וה-backend מוריד מחדש את 10 הימים האחרונים ואת כל ההיסטוריה אם השתנתה התאמה (פיצול או דיבידנד).
- עדכון לתוכנית לבקשת המשתמש: ‏Phase 4 מאורגן סביב **ארבעה פרופילי סוחרים** לפי תדירות מסחר:
  - ‏Day: עד 10 עסקאות ביום, נרות 5m, בלי פוזיציות ללילה;
  - ‏Swing: עד 10 בשבוע, ‏1h;
  - ‏Position: עד 10 בחודש, ‏1D;
  - ‏Long-term: עד 12 בשנה, ‏1W.
  - הפרופיל קובע מגבלת עסקאות שהמנוע אוכף, אינטרוולים, אופקי חיזוי, עלויות, חלונות walk-forward ומדדים.
  - ‏B7 מספק את "המודלים הסופיים": סט מאומת אחד לכל פרופיל, עם leaderboard לפי Deflated Sharpe מחוץ למדגם.
- סבב D0 חדש: נתוני 5m ו-15m לפרופיל Day. ‏Yahoo נותן רק 60 יום, ולכן ההיסטוריה תצטבר ב-cache, עם איסוף יומי במשימה מתוזמנת ב-Windows. מקור נתונים בתשלום הוא האפשרות השנייה.
- שאלות פתוחות למשתמש לפני B0: שבע, ב-`docs/PHASE4_PLAN.md`.

### 2026-11-26 — ‏D0: אינטרוולי דקות
- בקשת המשתמש: גרנולריות מתחת לשעה, גם אם ההיסטוריה קצרה, עם הערה כמה ימים אחורה יש נתונים.
- תשובות המשתמש לשאלות לפני המימוש:
  - רק האינטרוולים ש-Yahoo נותן: ‏1m, ‏2m, ‏5m, ‏15m, ‏30m, ‏90m;
  - הורדת בסיס אחד ובנייה ממנו;
  - צבירה עם איסוף יומי;
  - הערה גם בתפריט וגם בגרף.
- ה-backend:
  - ‏`Interval` קיבל את אינטרוולי הדקות, עם `base` ו-`seconds`. נרות הבסיס: ‏1m, ‏5m, ‏1h, ‏1D. ‏2m נבנה מ-1m; ‏15m, ‏30m ו-90m נבנים מ-5m, מעוגנים לנר הראשון של יום המסחר.
  - ממשק הספקים: `fetch_hourly` הוחלף ב-`fetch_intraday(symbol, base, start, end)`.
  - ‏Yahoo: עד 29 יום לנרות 1m, בחלקים של 7 ימים לכל בקשה, ועד 59 יום לנרות 5m.
  - ה-cache לא מוחק נרות. אחרי split, נרות ישנים מחוץ לחלון מותאמים לפי היחס החציוני בחפיפה (`rescaled_before`).
  - נרות דקה מתרעננים אחרי 60 שניות. במצב `OFFLINE=1` החלון לא חל, כדי שה-fixtures לא "יתיישנו".
  - ‏`/api/bars` מחזיר `history_start` ו-`provider_window_days`.
- האיסוף: `python -m app.data.collect` מרענן 1m, ‏5m ו-1h לכל סימבול ב-watchlists.
  - ‏`scripts/collect-intraday.ps1` מריץ אותו ורושם ל-`data\collect-intraday.log`.
  - ‏`install-collector.ps1` מתזמן אותו בימי חול ב-23:30 (ניתן לשנות עם `-At`), ו-`-Remove` מבטל.
  - ‏`collect-intraday.sh` מקביל ל-Linux.
- ה-frontend:
  - תפריט דקות משמאל לכפתורי האינטרוול, עם "~30 days" או "~60 days" לכל אינטרוול;
  - שורה מתחת ל-legend בגרף תוך-יומי, למשל "5m data since 2026-10-01 (56 days); the provider keeps ~60 days";
  - גרף דקות נשלף מחדש כל דקה, חוץ מבזמן replay;
  - כפתורי הטווח: ‏1D לנרות 1m, ‏5D ל-5m, ‏1M ל-30m;
  - מתחת ל-1100px כפתורים עם אייקון מאבדים את הטקסט, כדי שהסרגל ייכנס.
- ‏E2E: נוספו נרות AAPL של 1m ו-5m לנתונים הסינתטיים, ובדיקה של 15m והשורה.
- סקריפטי ה-PowerShell לא הורצו כאן (אין pwsh). ה-CI בודק שהם עוברים parse ב-PowerShell 5.1.
- צינור הניקוי:
  - ‏ponytail הסיר את `BarService.hourly`, שנשאר בלי קוראים, ואת רכיב `HistoryNote` של שורה אחת.
  - ‏code-review ברמת high מצא 7 ממצאים, וכולם תוקנו:
    - ‏Yahoo זורק שגיאה על חלק בלי נרות (סוף שבוע, לפני הפתיחה), וזה הפיל את כל הורדת ה-1m. עכשיו חלק כזה פשוט ריק;
    - תיקון קטן של Yahoo לנר אחרון זוהה כ-split. עכשיו שינוי חציוני של פחות מ-1% נחשב תיקון, ואין הורדה מלאה וגם לא שינוי קנה מידה;
    - נר פתיחה חסר הזיז את כל רשת ה-2m/15m/30m/90m של אותו יום. עכשיו הרשת מעוגנת לשעת הפתיחה הרגילה (`session_offsets`);
    - רענון הגרף טען מחדש את כל הדפים. עכשיו רק הדף החדש ביותר (`withLatest`);
    - במצב offline לא מוצג "the provider keeps"; העומק עצמו עדיין מוצג;
    - האיסוף נכשל רק אם לא נאסף כלום, כי לחלק מהסימבולים אין נרות דקה בכלל;
    - בדיקת backend מוודאת שהמספרים בתפריט הדקות תואמים ל-`INTRADAY_MAX_DAYS`.
  - ‏simplify לא הורץ: אין כפילות שכדאי להסיר.
- בדיקות: ‏backend ‏2685, ‏Vitest ‏479, ‏E2E ‏38, כולן עוברות.
  - בדיקת ה-E2E של U3 (השוואה ו-tooltip של חיזוי) נכשלה פעם אחת תחת עומס, ועברה בהרצה החוזרת וחמש פעמים ברצף.
- תוספת לבקשת המשתמש: ‏10m. ל-Yahoo אין 10m, ולכן הוא נבנה משני נרות של 5m (39 נרות ביום מסחר רגיל, 60 יום אחורה).
  - כפתורי הטווחים הארוכים לא השתנו: ‏YTD ו-1Y בנרות 1D, ‏5Y בנרות 1W, ‏All בנרות 1M. בדיקת ה-E2E מכסה עכשיו את כולם.
  - צינור הניקוי ל-10m:
    - ‏ponytail: השינוי הוא שורה ברשימות ובבדיקות, ואין מה לקצץ.
    - ‏code-review ברמת high: אין באגים. שלושה ממצאים קלים, וכולם תוקנו:
      - ב-ADR 0017 ה-10m הופיע ברשימת "מה ש-Yahoo נותן";
      - בדיקת ה-E2E של 10m בדקה רק את הסגירה, שזהה לכל האינטרוולים. עכשיו היא בודקת גם את הפתיחה של הנר האחרון מול נר ה-5m של 15:50;
      - הערה ישנה במחולל הנתונים.
    - ‏simplify לא הורץ: אין מה לפשט.
  - בדיקות: ‏backend ‏2686, ‏Vitest ‏479, ‏E2E ‏38, כולן עוברות.

### 2026-11-26 — תוכנית Phase H: דירה מול שוק ההון
- תכנון בלבד, בלי מימוש, ולכן בלי צינור ניקוי.
- בקשת המשתמש: להשוות קניית דירה מול השקעה בשוק ההון, כל אחד לבד או שניהם יחד (A/B ו-A+B), עם היסטוריה וסטטיסטיקה.
  - בצד שוק ההון: הפקדות בתאריכים ובהפקדה חודשית, עם שער דולר או בלי, טבלה לכל הפקדה, ורווח ברוטו ונטו (מס 25% כברירת מחדל).
  - בצד הדירה: משכנתא, שכירות, ושווי נקי = נכסים פחות התחייבויות.
  - סטטיסטיקה: היסטוגרמה של הסכום הסופי או של התשואה השנתית נטו, והסתברות לטווח [a, b].
- תשובות המשתמש:
  - שכירות: מתג, גר בדירה או משכיר;
  - משכנתא: תמהיל של עד 3 מסלולים;
  - ערך הדירה: גם מדד היסטורי וגם הנחה;
  - הסדר: לפני Phase 4.
- נתונים שנבדקו מכאן ב-API של בנק ישראל (SDMX), כולם נגישים:
  - שער דולר יציג יומי מ-1980;
  - מדד המחירים לצרכן חודשי מ-1951 (`PRI/CP`);
  - מדד מחירי הדירות של הלמ"ס, ארצי ולפי מחוז, חודשי מ-1994 (`REAL_ES_DF/IND_FLT_M`);
  - ריביות משכנתא לפי מסלול (`BIR_MRTG_99`).
  - ה-API של הלמ"ס עצמו לא ענה מכאן.
- ‏`^SP500TR` ו-`^TA125.TA` ב-Yahoo לא נבדקו מכאן. הבדיקה ב-H0, במחשב של המשתמש.
- המדדים שהוצעו למשתמש:
  - שווי סופי נומינלי וריאלי, ו-XIRR (CAGR לא נכון כשיש הפקדות רבות);
  - ‏P(A > B) על אותה ריאליזציה והחציון של A − B;
  - זמן נקודת האיזון;
  - ‏CVaR ‏5%, ‏drawdown של השווי הנקי, Sharpe ו-Sortino, וסכום ודאי שווה ערך (CRRA);
  - נזילות, יחס החזר להכנסה, מבחן לחץ ריבית, וסך הריבית שנשלמה.
- ‏ADR 0018 ו-0019 שמורים ל-Phase H. ה-ADR של Phase 4 עברו ל-0020 ו-0021.
- שאלות פתוחות (עם ברירות מחדל בתוכנית): נכס ברירת המחדל בשוק, בסיס המס, מס רכישה, ושעת ההפקדה.
- סבב החלטות שני (2026-11-26), עודכן ב-`docs/HOME_VS_MARKET_PLAN.md`:
  - שוק ההון: ברירת המחדל S&P 500. אפשר תמהיל סימבולים לפי משקלות, וטווח ההתחלה האפשרי נקבע לפי הסימבול הצעיר בתמהיל. בלי איזון מחדש כברירת מחדל.
  - עמלות:
    - דמי הפקדה באחוזים;
    - עמלת קנייה ומכירה באחוזים (נכנסת לבסיס המס);
    - דמי ניהול שנתיים באחוזים;
    - דמי ניהול חודשיים בשקלים, שנלקחים מהחשבון במכירת יחידות.
  - בסיס המס: נומינלי או ריאלי, לבחירת המשתמש.
  - אינפלציה: מונחת, עם μ, ‏σ ו-φ (AR(1)), ונוסחה מוצגת למשתמש. אופציה במצב ההיסטורי: המדד האמיתי מ-1994 (ממוצע 3.0%, ‏σ ‏3.6%).
  - מס רכישה: טבלאות מדרגות שאפשר לערוך ולשמור. ברירות המחדל ל-2026 נלקחו ממקורות משניים, ויאומתו מול רשות המסים ב-H2.
    - דירה יחידה: 0% עד 1,978,745, ‏3.5%, ‏5%, ‏8%, ‏10%;
    - דירה נוספת: 8% עד 6,055,070, ו-10% מעל.
  - מס שבח: לפי פרמטרי החוק:
    - 25% מהשבח הריאלי;
    - פטור לדירה יחידה עד תקרה (כ-5 מיליון);
    - חישוב ליניארי לדירה שנקנתה לפני 2014;
    - ובנוסף, מדרגות מותאמות כאופציה.
  - מודל המילוי בתוך נר: גשר בראוני מנורמל לטווח, וטבלה מותנית ב-(u, v, t).
    - הסימולציה הראתה ש-(H+L)/2 קרוב לאופטימלי למחיר בזמן לא ידוע (RMSE ‏0.073 מהטווח); OHLC4 ‏0.12; סגירה ‏0.33.
    - כשהשעה ידועה, הטבלה טובה יותר (0.21).
    - המנוף הגדול: הנר הקטן ביותר שמכיל את זמן הקנייה.
    - ברירת המחדל: הסגירה.
  - ‏H1 גדל ל-L.
- סקירת האלגוריתם של המשתמש לאמידת מחיר הקנייה בתוך נר (Monte Carlo עם דחייה, ABC):
  - הוא נכון מתמטית, וזה האומד שהתוכנית מבוססת עליו.
  - בדוגמה (1/3, 2/3) הוא נותן 0.5006, אבל דורש 24 שניות ו-1.5 מיליון מסלולים לנר אחד.
  - לכן ב-H1 הוא ירוץ פעם אחת offline, כשכל מסלול משויך לתא שלו במקום להידחות. התוצאה היא טבלה של m(t) ואחוזונים, עם אינטרפולציה בילינארית.
  - ‏validation מול נתוני 1m אמיתיים, ופרופיל תנודתיות σ(t) כהרחבה.
- המשתמש ביקש שהמהירות קודמת לדיוק. לכן שש אפשרויות מילוי, כולן O(1) להפקדה:
  - סגירה (ברירת מחדל);
  - פתיחה;
  - אמצע הטווח;
  - קו ישר O→C;
  - קווים שבורים O→H→L→C או O→L→H→C, לפי כיוון הנר או באקראי;
  - הטבלה המשוערכת (ABC), עם פרמטר גרנולריות של שלוש טבלאות מחושבות מראש: גסה, בינונית (ברירת מחדל) ועדינה.

### 2026-11-26 — ‏H0: נתוני מאקרו מבנק ישראל
- החלטות המשתמש:
  - שער הדולר של המתכנן: שער שוק מ-Yahoo (`ILS=X`), עכשיו ב-universe. השער היציג של בנק ישראל הוא גיבוי לפני הנר הראשון של Yahoo.
  - קבוצת Benchmarks חדשה ב-universe: ‏`^SP500TR`, ‏`^XNDX`, ‏`^TA125.TA`.
- ‏`app/macro`:
  - רישום סדרות (`SERIES`):
    - שער דולר יציג;
    - מדד המחירים לצרכן;
    - מדד מחירי הדירות, ארצי ולפי 6 מחוזות;
    - ריבית בנק ישראל;
    - ריבית ממוצעת למשכנתאות חדשות בקבועה לא צמודה ובקבועה צמודה.
  - ‏`BoiSource`: ‏SDMX CSV, ‏token bucket, ‏backoff על 429, ‏circuit breaker.
  - ‏`MacroService`: ‏cache ב-`bars.db`, טבלאות `macro` ו-`macro_fetch`. אחרי 6 שעות הסדרה כולה יורדת מחדש, וכשכל המקורות נופלים מוגשת העתקה עם stale.
  - ‏`MacroFixtureSource` למצב offline.
- ‏API: ‏`GET /api/macro/series` ו-`GET /api/macro/series/{id}?start&end`. מזהה לא מוכר מחזיר 404 `series_not_found`.
- ‏snapshots אמיתיים ב-`backend/fixtures/macro`, ירדו מכאן עם `scripts/make_macro_fixtures.py`. העומק:
  - דולר: יומי מ-1976;
  - מדד המחירים לצרכן: מ-1951;
  - מדד הדירות הארצי: מ-1994;
  - המחוזות: רק מ-2017-10;
  - ריבית בנק ישראל: מ-1994;
  - ריביות המשכנתא: מ-2011-07.
- המשתמש צריך לבדוק את עומק `^SP500TR`, ‏`^XNDX` ו-`^TA125.TA` אצלו: לפתוח את הסימבול ולבחור All, או לקרוא `/api/bars?symbol=^SP500TR&limit=1`.
- צינור הניקוי של H0:
  - ‏ponytail: איחוד הכפילות של `MacroSeriesInfo` ב-API.
  - ‏code-review ברמת high: 8 ממצאים, כולם תוקנו:
    - ‏circuit breaker משותף לכל הסדרות: סדרה שבורה אחת השהתה את כולן. עכשיו יש breaker לכל זוג מקור וסדרה;
    - ערך לא קריא או NaN מבנק ישראל הפיל את הבקשה ב-500. עכשיו NaN נחשב חסר, ושורה לא קריאה מוגשת מה-cache;
    - ‏TA-125 הציג סטטוס מסחר לפי שעות ארה"ב. נוספו `cash_hours` ו-`friday_hours` ל-SymbolInfo: ‏TASE ‏09:59–17:14, בשישי 10:00–14:00, לפי מקורות משניים ובקירוב;
    - עותק שנשמר ב-cache ממצב OFFLINE אחר הוגש כטרי. עכשיו הוא מתרענן;
    - קורא ה-fixtures לא מיין ולא דחה קובץ ריק. עכשיו הוא מיין, מסיר כפולים ודוחה קובץ ריק;
    - ‏day numbers במקום epoch seconds: נרשם כחריג מנומק ב-ADR 0018;
    - ה-TTL הוא עכשיו `MACRO_TTL_S` ב-Settings;
    - עומק סדרת הדולר יושר בכל המסמכים: יומי מ-1976, ונקודות בודדות מ-1954.
  - ‏simplify לא הורץ: אין כפילות שכדאי להסיר.

### 2026-11-26 — ‏H1: מנוע שוק ההון ועמוד Planner בסיסי
- תשובות המשתמש לפני המימוש:
  - טיקרים בהקלדה חופשית במתכנן;
  - תאריך ההתחלה מוגבל לנכס הצעיר בתמהיל;
  - דיבידנד בניכוי 25% מס כברירת מחדל;
  - עמוד בסיסי כבר ב-H1.
- ‏`app/planner`:
  - ‏`fills.py`: שש אפשרויות מילוי (סגירה, פתיחה, אמצע הטווח, קו ישר, קווים שבורים לפי כיוון או באקראי, משוערך). כל אחת עובדת בזמן ידוע, כתוחלת, או כהגרלה.
  - ‏`fill_table.npz`: נוצר ב-`scripts/make_fill_table.py` מהאלגוריתם של המשתמש בגרסה הממיינת. ‏8 מיליון מסלולים, שלוש רמות גרנולריות, לפחות 3,412 דגימות בכל תא עדין.
  - ‏`inflation.py`: מודל AR(1) שנתי שנפרס על חודשים, או המדד האמיתי מ-1994.
  - ‏`deposits.py`: הפקדות חד-פעמיות וחוזרות, עם הצמדה שנתית אופציונלית.
  - ‏`xirr.py`: בחצייה.
  - ‏`market.py`: מנוע החשבון.
    - תמהיל לפי משקלות, שער דולר, ארבע העמלות;
    - דיבידנד נטו שנכנס לבסיס העלות;
    - מס על סכום הרווחים, בבסיס נומינלי, ריאלי או צמוד למטבע הנכס;
    - שורה לכל הפקדה, ומסלול שווי חודשי.
  - ‏`data.py`: טיקר חופשי, שער `ILS=X` עם גיבוי בנק ישראל, ומילוי לפי שעה מהנר הקטן ביותר (1m, ‏5m, ‏1h).
- ‏API: ‏`POST /api/planner/assets` (עומק כל הטיקרים בקריאה אחת) ו-`POST /api/planner/market`. תוכנית שלא יכולה לרוץ מחזירה 422 `invalid_plan`.
- ‏frontend: ‏`src/planner/`. כפתור Planner בסרגל העליון פותח את העמוד מעל הגרף, והגרף נשאר טעון. הקלטים נשמרים בדפדפן.
- בדיקות:
  - המנוע שווה למודל golden עצמאי (לולאה יומית עם מצב לכל lot) בדיוק 1e-9, בשלושת בסיסי המס;
  - וקטורי יד לכל עמלה, מס ודיבידנד;
  - הטבלה: שתי הסימטריות, קצוות מדויקים, והתאמה לדגימת הדחייה הישירה.
- שני דברים שהבדיקות תפסו:
  - הגדרת דמי הניהול השנתיים תוקנה: ניכוי חודשי של ‎1 − (1 − μ)^(1/12)‎, כך ששנה משאירה ‎1 − μ‎;
  - שער דולר חסר לפני ההפקדה הראשונה זיהם את הסכומים ב-NaN. המנוע חותך עכשיו כל נכס לנר הקנייה הראשון.
- תוספות מעבר לבקשה, לשיקול המשתמש:
  - בסיס מס שלישי: רווח במטבע הנכס;
  - תשואת דיבידנד מונחת למדד מחיר.
- עדיין פתוח: העומק של `^SP500TR`, ‏`^XNDX`, ‏`^TA125.TA` ו-`ILS=X` ב-Yahoo. המשתמש יראה אותו בעמוד, בכפתור "Check data history".
- צינור הניקוי של H1:
  - ‏ponytail: הוסרו שדה שלא בשימוש (`Lot.final_units`) ועקיפה מיותרת בבחירת בסיס המס.
  - ‏code-review ברמת high: 10 ממצאים ועוד 4 הערות קלות, כולם תוקנו:
    - שני טיקרים שגויים השהו את Yahoo לכל האפליקציה ל-10 דקות. עכשיו טיקר לא מוכר הוא תשובה ריקה, ולא כשל של הספק;
    - תאריך סיום אחרי הנר האחרון של נכס נתן תשואה שנתית שגויה בשקט. עכשיו יותר מ-7 ימים אחרי הנר האחרון מחזיר 422;
    - ‏XIRR בתוכנית של יותר מ-77 שנה החזיר 10,000% בגלל overflow. עכשיו הגבול התחתון נבחר כך שהערך הנוכחי סופי;
    - תאריך סיום לפני ההפקדה הראשונה עם אינפלציה מוגרלת החזיר 500. עכשיו 422;
    - אזור זמן לא מוכר החזיר 500. עכשיו 422;
    - הפקדה עם שעה ביום בלי מסחר נקנתה באמצע יום המסחר הבא. עכשיו בפתיחה שלו;
    - סרגל ה-replay וה-toasts צוירו מעל עמוד ה-Planner. ה-z-index של העמוד עלה ל-50;
    - טיקר `.TA` שאינו ב-universe הומר בשער הדולר. עכשיו הוא תמיד בשקלים, עם שעות TASE;
    - מס דיבידנד של 100% דווח כ-0. עכשיו המס נצבר ישירות;
    - שדה מספר שהוקלד בו ערך מעל המקסימום שמר קידומת שלו (250 הפך ל-25). עכשיו חוזר הערך שלפני העריכה.
    - ההערות הקלות:
      - ‏`path_deposited` סופר הפקדה מהיום שהושקעה;
      - ברירת המחדל של המחולל היא 8 מיליון מסלולים;
      - מפתח שורה ייחודי בטבלת הנכסים;
      - הרצה שנכשלה מנקה את התוצאות הקודמות.
  - ‏simplify לא הורץ: טפסי הקלט חוזרים על עצמם במבנה, אבל כל שדה שונה בתווית, בטווח ובשדה היעד, והפשטה תסתיר יותר ממה שתחסוך.
- בדיקות: ‏backend ‏2780, ‏Vitest ‏492, ‏E2E ‏39, כולן עוברות.

### 2026-11-26 — מטריקות ההשוואה ל-H3
- המשתמש אישר את כל 15 המטריקות, והן נוספו ל-`docs/HOME_VS_MARKET_PLAN.md` בשלוש שכבות:
  - מה עדיף: ‏P(A > B) וחציון ההפרש, ‏XIRR, שיעורי איזון, מפת ניצחונות, שווי נקי ממוצע לאורך הזמן;
  - כמה מסוכן: הזנב הרע, חרטה, סיכוני הדרך (הון שלילי, לחץ תזרימי, זמן מתחת למים), דומיננטיות סטוכסטית, סכום ודאי שווה ערך;
  - במה המסקנה תלויה: פירוק תשואת הדירה, רגישות, זמן לנקודת האיזון, נזילות, היתרון של שילוב.
- ‏H3 גדל ל-XL, וייתכן שיפוצל ל-H3a ו-H3b.
- ה-ADR של H2 יהיה 0020 (0019 נתפס על ידי H1), ושל Phase 4 יזוזו בהתאם.

### 2026-11-26 — ‏H2: מנוע המשכנתא והדירה, ולשונית Apartment
- תשובות המשתמש לפני המימוש:
  - מסלול בריבית משתנה, צמוד או לא צמוד;
  - ריבית בנק ישראל גם מההיסטוריה וגם כהנחה;
  - גרייס לבחירה בכל מסלול;
  - שכר הדירה גדל לפי בחירת המשתמש, כברירת מחדל לפי המדד.
- ‏Backend (`app/planner`):
  - ‏`mortgage.py`: מסלולים (קבועה, פריים, משתנה; צמוד או לא), ארבעה סוגי החזר (שפיצר, קרן שווה, גרייס חלקי או מלא, בלון), ולוח סילוקין לכל מסלול ולכל התמהיל;
  - ‏`home.py`: רכישה (מס רכישה במדרגות, עו"ד, תיווך, שיפוץ), עלויות שוטפות, שכר דירה (גר בדירה או משכיר), מסלול ערך, מכירה, מס שבח, שווי נקי בכל חודש ו-XIRR;
  - ‏`home_data.py`: ריבית בנק ישראל ומדד מחירי הדירות מתוך `app/macro`;
  - ‏`tax_presets.py`: טבלאות ברירת המחדל;
  - ‏`app/api/home.py`: ‏`GET /api/planner/tax-presets` ו-`POST /api/planner/home`.
- ‏Frontend (`src/planner`, ‏`src/store/plannerHomeStore.ts`):
  - לעמוד ה-Planner יש שתי לשוניות, Market ו-Apartment. שתיהן נשארות טעונות, כך שכל אחת שומרת את התוצאות שלה;
  - טופס הדירה: מחיר, הון עצמי, תאריכים, מסלול ערך, עד שלושה מסלולי משכנתא, ריבית בנק ישראל (הנחה עם זעזוע, או היסטוריה), שכר דירה, עלויות, מס רכישה ומס שבח;
  - טבלאות המס ניתנות לעריכה ולשמירה בשם. הן נשמרות בדפדפן (`chartlab.planner.home`), ולא ב-document store של ה-backend כפי שהוצע בתוכנית;
  - תוצאות: 16 כרטיסים, שורה לכל מסלול, החודשים עד המכירה ("שווי נקי אם אמכור עכשיו"), ולוח הסילוקין המלא;
  - רכיבים משותפים חדשים: ‏`PlannerField`, ‏`PlannerSelect`, ‏`PlannerTable`, ‏`PlannerCards`, ‏`PlannerInflation` (האינפלציה משותפת לשתי הלשוניות).
- **טבלאות המס אומתו מול המקור הראשי**: הוראת ביצוע מיסוי מקרקעין 1/2026 של רשות המסים (2026-01-18). מדרגות מס הרכישה לדירה יחידה ולדירה נוספת ותקרת הפטור ממס שבח (5,008,000) זהות למה שבקוד.
- בדיקות:
  - מסלולים: נוסחה סגורה לשפיצר, קרן שווה, גרייס, בלון, צמוד שווה ללא צמוד כפול המדד, פריים ומשתנה;
  - ‏golden model בלולאה סקלרית לכל מסלול (hypothesis), בדיוק 1e-9;
  - דירה: מסים מול הדוגמאות המפורסמות, רכישה במזומן, מינוף, תזרים חודשי ביד;
  - ‏API: ‏600,000 ב-4% ל-20 שנה נותן 3,635.88 לחודש; מדדים היסטוריים נכנסים כיחס ליום הרכישה.
- שני דברים שהבדיקות תפסו במנוע המשכנתא: ריבית משתנה שלילית (עכשיו הריבית נעצרת ב-0), ואיבוד דיוק באנואיטה בריבית זעירה (עכשיו `expm1` ו-`log1p`).
- צינור הניקוי של H2:
  - ‏ponytail: הוסרה `Schedule.outstanding`, שלא הייתה בשימוש;
  - ‏code-review ברמת high: ‏10 ממצאים ועוד 2 הערות על כללי הפרויקט, כולם תוקנו:
    - רכישה בסוף חודש נמכרה חודש אחד מוקדם מדי (31.1 עד 28.2 נספר כאפס חודשים). הספירה נעשית עכשיו באותו חשבון חודשים של התאריכים;
    - מספר לא שלם בשדה של מספר שלם (שנות עדכון, חודשי גרייס, חודשים עד הזעזוע) נתן 422 בלי שם השדה. עכשיו הערך מעוגל, ו-Run חסום כשתאריך ריק;
    - טבלת מס שהטופס מצביע עליה ואינה קיימת השאירה את הטופס על "Loading" לתמיד. עכשיו היא נקראת כטבלה המובנית הראשונה;
    - לוח הסילוקין שאחרי המכירה חושב על מדד או ריבית קפואים בלי אזהרה. עכשיו יש אזהרה נפרדת;
    - הגרלת מסלול הערך והגרלת האינפלציה השתמשו באותו seed, ולכן זזו יחד. עכשיו לכל אחת seed משלה;
    - מזהה מדד דירות לא מוכר החזיר 404. עכשיו 422;
    - הטקסט של "Paid to the bank" הציג את ההצמדה כחלק מהתשלומים. הוא נוסח מחדש;
    - טבלת מס שהמדרגה האחרונה שלה חסומה השאירה את מה שמעליה בלי מס. עכשיו 422;
    - תאריכים רחוקים מאוד החזירו 500. עכשיו יש גבול: עד שנת 2200, ועד 100 שנות החזקה;
    - החישוב הלינארי פטר ממס דירה שנמכרה לפני 2014. עכשיו הוא חל רק על מכירה מ-2014 והלאה;
    - טקסט בעברית ב-docstring של `tax_presets.py` הוסר, וה-HANDOFF עודכן.
  - ‏simplify לא הורץ: הטפסים החדשים כבר בנויים על `PlannerField` ו-`PlannerSelect`. הכפילות שנשארה היא כ-12 שורות של טיפול בהרצה בשתי הלשוניות, שה-state שלהן שונה. את טופס האפשרויות של H1 אפשר להעביר ל-`PlannerField` ב-H4, כשהטפסים ייבנו מחדש.
- בדיקות: ‏backend ‏2820, ‏Vitest ‏507, ‏E2E ‏40, כולן עוברות.
- מגבלות ידועות של המודל (מתועדות ב-ADR 0020):
  - המודל חודשי: אין "מדד ידוע" (פיגור של כשישה שבועות) ואין עיגולי בנק, ולכן תשלום יכול לסטות בכמה שקלים;
  - מסלול משתנה עוקב אחרי ריבית בנק ישראל, ולא אחרי תשואות האג"ח שהבנקים משתמשים בהן כעוגן;
  - תנאי החוק במס שבח (תקופת החזקה, מי זכאי לחישוב הלינארי) אינם ממודלים;
  - טבלת "דירה נוספת" היא הוראת שעה עד 2026-12-31;
  - המדדים המחוזיים מתחילים ב-2017-10.
- הרצה היסטורית מלאה על תמונת הנתונים שבריפו (2015 עד 2025, ריבית, מדד ומדד דירות היסטוריים) עברה: פריים התחיל ב-1.25% (ריבית בנק ישראל 0.25% + 1.5% − 0.5%), ערך הדירה עלה פי 1.71, והמדד עלה ב-16.6%.
- טבלת מס שהתוכנית מצביעה עליה ואינה קיימת מוצגת בהודעה בטופס, והטבלה המובנית הראשונה משמשת במקומה. ליד הטבלאות כתוב שהטבלה חלה בכל שנת רכישה.
- ‏Vitest עלה ל-508.
- עדיין פתוח אצל המשתמש: להשוות הצעה אמיתית אחת מהבנק לעמוד, ולבדוק את עומק הנתונים של `^SP500TR`, ‏`^XNDX`, ‏`^TA125.TA` ו-`ILS=X`.

### 2026-11-26 — פיצול H3
- המשתמש חושש מ-xhigh בגלל צריכת הטוקנים, ולכן H3 פוצל לשלושה סבבים ב-high: ‏H3a (תרחישים ושכבה 1), ‏H3b (‏bootstrap, ‏Monte Carlo ושכבה 2), ‏H3c (שכבה 3).
- מה שמפצה על הרמה הנמוכה יותר: בדיקות תשובה ידועה לפני הקוד, ‏golden model עצמאי לתזרים המראה, וסקירה לכל סבב בנפרד.
- ‏H2 עדיין ממתין לדמו ולאישור של המשתמש.

### 2026-11-26 — אישור H2, והצעת מודל ו-effort לסבבים הבאים
- המשתמש אישר את H2. הבא בתור: ‏H3a.
- הוצעה טבלת מודל ו-effort לכל סבב, באפשרות מומלצת ובאפשרות חסכונית. המשתמש עוד לא בחר, ולכן ההחלטה הקודמת (‏H3a, ‏H3b ו-H3c ב-Fable ברמת high) נשארת בתוקף:
  - סבבי H3a, ‏H3b ו-H3c: מומלץ Fable 5.2 ברמת high, חסכוני Opus 5.5 ברמת high.
  - סבבי H4 ו-H5: מומלץ Opus 5.5 ברמת high, חסכוני Sonnet 5.5 ברמת high.
  - מטלות קטנות (תיעוד, סקריפט שנכשל, עדכון גרסה): מומלץ Sonnet 5.5 ברמת low, חסכוני Haiku 5.5 ברמת low.
- יחס מחירי המחירון ל-token (נכון ל-2026-11-03): ‏Fable 5.2 יקר פי 2 מ-Opus 5.5 ופי 4 מ-Sonnet 5.5. לא ידוע איך מגבלות השימוש באפליקציה משקללות את המודלים.
- שאלה פתוחה לתחילת H3a: האם הסבב מוסיף תצוגה בסיסית לעמוד ה-Planner, או נשאר מנוע, API ובדיקות בלבד.

### 2026-11-26 — ‏H3a: תרחישים, חלונות מתגלגלים ושכבה 1 של המטריקות
- החלטות המשתמש לפני הסבב:
  - שלושת סבבי H3 נשארים נפרדים.
  - לשונית Compare כבר בסבב הזה, עם win map צבעוני.
  - הזזת ריביות לפי בנק ישראל בחלונות היסטוריים, כמתג (ברירת המחדל: פועל).
  - מנוע כללי: בכל אפשרות דירה, תיק השקעות, שניהם או כלום. הלשונית הבסיסית משווה דירה מול שוק ההון, והטפסים לאפשרות שנייה חופשית נדחו ל-H4.
  - השוואת הכסף: הצד שמוציא פחות משקיע את ההפרש בשוק ההון.
  - הכלל הלינארי במס שבח כבוי בחלונות.
- מה נבנה (‏ADR 0021):
  - ‏`app/planner/scenario.py`: שתי אפשרויות על אותו כסף. בכל יום שתיהן מוציאות `max(f_X, f_Y, 0)`, וכל אחת משקיעה את השארית בתיק שלה. יום המכירה מסולק במזומן, ולכן המנוע של H1 לא השתנה.
  - ‏`app/planner/study.py`: המטריקות של שכבה 1 (‏P(A > B) עם תיקו כחצי, חציון ההפרש, מספר הדגימות האפקטיבי, ‏breakeven ב-bisection, ‏win map, שווי נקי ממוצע בזמן). כל פונקציה מקבלת callable שמריץ זוג אחד, כך ש-H3b ישתמש באותו קוד.
  - ‏`app/planner/scenario_data.py`: בניית תרחיש מוזז בזמן או עם קלט אחד מוחלף. בחלון היסטורי: סדרה שנגמרת פוסלת את החלון, כל נכס חייב נתונים מיום ההתחלה, הכלל הלינארי כבוי, והריביות הלא צמודות זזות עם ריבית בנק ישראל.
  - ‏`POST /api/planner/run` ו-`POST /api/planner/study`, ולשונית Compare ב-Planner.
  - מודלי הבקשה של השוק ושל הדירה פוצלו ל-`MarketOptionIn` ו-`HomeOptionIn`, ובניית מסלול ה-CPI וסדרות הדירה רוכזה ב-`app/planner/data.py` וב-`home_data.py`. ההתנהגות של `/planner/market` ו-`/planner/home` לא השתנתה.
- בדיקות:
  - הבדיקות של המנוע ושל המטריקות נכנסו ב-commit לפני הקוד שלהן (`d8ac27e` לפני `1bab5a6`).
  - ‏golden model עצמאי לזוג (שלושה seeds): שווי סופי זהה עד 1e-9, ובכל יום ההוצאה העצמית ועוד ההשלמה שוות לתקציב.
  - תשובות ידועות: מראה בתשואה אפס מסתיימת כמו הדירה; מראה בתשואה קבועה מרוויחה בדיוק אותה; ‏breakeven של עליית ערך לדירה שנקנתה במזומן שווה לתשואת השוק.
  - נתוני מאקרו סינתטיים נוספו ל-`frontend/e2e/data/macro` (מדד דירות, ‏CPI וריבית בנק ישראל במדרגות), ובדיקות ה-API ובדיקת ה-E2E רצות עליהם.
- ביצועים: זוג אחד של 20 שנה לוקח כ-8ms, ו-study על כל ההיסטוריה כמה שניות.
- מגבלות שכתובות בעמוד: אותם סכומים ואותו שכר דירה בכל חלון (אין סדרת שכירות היסטורית), וחלונות חופפים אינם בלתי תלויים.
- עדיין פתוח אצל המשתמש: להריץ השוואה על נתונים אמיתיים (הבדיקות רצות על סדרות סינתטיות), ושתי הנקודות הפתוחות מ-H2.
- צינור הניקוי של H3a:
  - ‏ponytail: הוסר שדה מת (`last_flow`), הוסר מה-API השדה `skipped` שהעמוד לא מציג, ונוקתה בדיקה. כרטיסי השווי הסופי מציגים עכשיו ממה השווי מורכב.
  - ‏code-review ברמת high על `f1811c5..HEAD` מצא עשרה ממצאים, וכולם תוקנו עם בדיקה לכל אחד:
    - ‏study על תוכנית קצרה מחודש החזיר 500 (חלוקה באפס). עכשיו 422.
    - תאריכי `first_start` ו-`last_start` קיצוניים החזירו 500. הטווח נחתך עכשיו להיסטוריה (1900 עד היום), ותאריך סיום אחרי 2200 נדחה.
    - כרטיס ה-breakeven של שכר הדירה חושב מהטופס החי ולא מהבקשה שרצה.
    - אפשרות שנמחקה (דירה שנמכרה מתחת ליתרת ההלוואה) הופיעה ב-win map כ"לא ניתן להריץ" ונשמטה מחציון התשואה. עכשיו התשואה שלה היא ‎-100%.
    - הפקדות ביום המכירה או אחריו נשמטו בלי אזהרה.
    - האזהרות של החלונות לא הגיעו לתשובת ה-study, וגם לא אזהרת שער היציג לחלון המוקדם.
    - הממוצע בזמן דילג בשקט על חודשי יציאה שלא רצו.
    - פער שמתעגל ל-0.00 נצבע כניצחון.
    - שני רכיבים בקובץ אחד (פוצל ל-`PlannerScenario.tsx` ו-`PlannerStudy.tsx`).
    - השדה `skipped` נשאר ב-`ARCHITECTURE.md` אחרי שהוסר.
  - ‏simplify לא הורץ. הכפילות שנשארה: כ-12 שורות של טיפול בהרצה בשלוש הלשוניות (ה-state שלהן שונה, ו-H4 בונה את הטפסים מחדש), ועוזר תאריך של שתי שורות.
  - שני תיקונים נוספים אחרי הסקירה:
    - נקודת הייחוס של הזזת הריביות היא הריבית האחרונה שפורסמה (הריביות בטופס הן הצעות של היום), כפי שהמשתמש אישר, ולא הריבית ביום הרכישה של התוכנית. לכן החלון שמתחיל ביום של התוכנית עצמה שונה מהתוכנית כפי שהוזנה, אלא אם היא מתחילה היום.
    - ה-study מזהיר כשהמתג פועל אבל ריביות הדירה מונחות, וכשערך הדירה מונח (אז החלונות נבדלים רק בשוק).
- אחרי הצינור, על העץ הסופי: ‏backend ‏2861 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏516, ו-41 בדיקות E2E.
  - בהרצת ה-E2E המלאה האחרונה נכשלה בדיקה אחת שאינה קשורה לסבב (`structure.spec.ts`, ‏U3 compare: שני פריטים ברשימת Compared symbols במקום אחד). היא רצה במקביל לחבילת ה-backend, עברה בהרצה המלאה שלפניה ועוברת בהרצה נפרדת. כדאי לעקוב אם היא חוזרת ב-CI.

### 2026-11-26 — ‏H3b: עולמות מדומים ושכבה 2 של המטריקות
- המשתמש אישר את H3a.
- החלטות המשתמש לפני הסבב:
  - רמת ריבית בנק ישראל נוסעת עם הבלוק.
  - פרמטרי השוק ב-Monte Carlo נאמדים מההיסטוריה של התמהיל ואפשר לערוך אותם, ונוסף מתאם בין הדירה לשוק. סטיית תקן של דירה בודדת נדחתה.
  - היסטוגרמה עם ידיות גרירה כבר בסבב הזה.
  - לחץ החזר עם הכנסה חודשית נטו שצמודה למדד.
- מה נבנה (‏ADR 0022):
  - ‏`app/planner/paths.py`: מחולל העולמות. עולם נוצר מה-seed וממספרו בלבד, כך ששתי האפשרויות, תוכנית ארוכה יותר ו-H3c רואים את אותם עולמות.
  - כלל אחד לשתי השיטות: מה שמסומן historical נדגם מחדש בבלוקים משותפים, ומה שמסומן assumed מוגרל מהמודל שלו. השיטה קובעת רק את השוק.
  - נכס נדגם כשלוש סדרות (מחיר, דיבידנד, שער), כדי שמס הדיבידנד יישמר.
  - ‏`app/planner/risk.py`: מטריקות שכבה 2 כפונקציות טהורות על מערכים (זנב רע, חרטה, דומיננטיות, שווה ודאות, ‏drawdown, ‏Sharpe ו-Sortino).
  - ‏`study.outcome`: סיכוני המסלול מתוך מה שהרצה אחת כבר מחזירה, על בסיס אחיד לפני מס יציאה.
  - ‏`POST /api/planner/simulate`, ובלשונית Compare: טופס סימולציה, היסטוגרמה של שתי האפשרויות על ציר אחד עם ידיות a ו-b, וטבלת סיכונים.
- הגדרות שנקבעו תוך כדי הסבב:
  - ‏drawdown של שווי נקי שלילי נספר כאובדן מלא של השיא.
  - הכסף שהוכנס כולל את התשלום של יום המכירה, שהפנקס מסלק במזומן.
  - ידית בקצה הציר סופרת גם את הזנב שמעבר לו.
- בדיקות:
  - הבדיקות של `risk.py` ושל `paths.py` נכנסו ב-commit לפני הקוד (`69edba3` לפני `316383c`), והחשבון הידני הורץ לפני כן. הבדיקות של סיכוני המסלול ושל חיבור העולמות לתרחיש נכנסו יחד עם הקוד שלהן, וכמה ערכים צפויים תוקנו אחר כך (שלושה מהם חשפו הגדרה שהייתה חסרה).
  - תשובות ידועות לכל הצינור: שוק מונח בלי תנודתיות הוא תשואה קבועה; היסטוריה בסדר המקורי משחזרת את ההרצה הרגילה עד 1e-9; מתאם 1 עם פרמטרים זהים נותן לדירה את מסלול השוק.
- ביצועים: בקשת ברירת המחדל (1,000 עולמות, שלושה מסלולים) לוקחת כ-6.5 שניות לתוכנית של 10 שנים וכ-9 שניות ל-20 שנה, על נתוני ה-e2e.
- סטייה מהתוכנית: נבנה endpoint נפרד, `POST /api/planner/simulate`, ולא הרחבה של `/planner/study`, כי התשובות שונות לגמרי (חלונות ו-win map מול מדגמים וסיכונים).
- תיקון צדדי: לכותרות בעמוד ה-Planner לא היה מרווח עליון, כי הכלל השתמש ב-token שלא קיים (`--space-5`).
- עדיין פתוח אצל המשתמש: להריץ סימולציה על נתונים אמיתיים, ושלוש הנקודות הפתוחות מהסבבים הקודמים.
- צינור הניקוי של H3b:
  - ‏ponytail לא מצא קוד מת או שכבה מיותרת.
  - ‏code-review ברמת high על `d9d4c5b..HEAD` מצא עשרה ממצאים, וכולם תוקנו עם בדיקה:
    - צד עם דירה ותיק נעקב רק מההפקדה הראשונה לתיק, ולכן ה-drawdown, ‏Sharpe ו-Sortino שלו התעלמו מהחודשים שלפניה.
    - אומדן השוק התעלם מתשואת דיבידנד מונחת של נכס בלי דיבידנדים במחיר.
    - אזהרת שווא על CPI שלא פורסם בכל סימולציה עם מסלול צמוד ארוך מתקופת ההחזקה.
    - הידיות נשארו במקומן אחרי סימולציה חדשה כשרק צד השוק השתנה.
    - שתי הידיות נתקעו יחד בקצה הימני למשתמשי עכבר.
    - בסיס מס currency בשוק מונח הפך בשקט לנומינלי (נוספה אזהרה).
    - הדגל estimated היה שגוי כשרק אחד משני פרמטרי השוק הוזן (עכשיו חצי מודל נדחה).
    - ההכנסה של לחץ ההחזר צמחה מיום הרכישה ולא מהיום הראשון של התרחיש.
    - שנה חלקית אחרונה לא נכנסת לתשואות השנתיות (נכתב בעמוד).
    - ה-tooltips של עמודות הקצה לא אמרו שהן מכילות את הזנבות.
  - שלושה תיקונים נוספים אחרי הסקירה: האומדן ממלא את שדות הממוצע והתנודתיות (כפי שהמשתמש אישר), אורך הבלוק מוצג בשתי השיטות, ויש אזהרה כשהמתאם לא משפיע. תיקון הידיות שונה כך שהפוקוס נשמר.
  - ‏simplify לא הורץ. הכפילות שנשארה: משפט אזהרה אחד שמופיע גם ב-study וגם בסימולציה, ועוזר התאריך מהסבב הקודם.
- הגדרות שנקבעו בלי לשאול: ‏drawdown מוגבל ל-100%; התשלום של היום האחרון נספר ככסף שהוכנס; ידית בקצה הציר סופרת את הזנב; חצי מודל שוק נדחה; שנה חלקית אחרונה לא נכנסת לתשואות השנתיות; ‏Sharpe ו-Sortino נמדדים מול תשואה אפס.
- אחרי הצינור, על העץ הסופי: ‏backend ‏2903 עוברות בהרצה המלאה (ruff ו-pyright נקיים; אחרי התיקון האחרון הורצו שוב בדיקות ה-planner וה-API, ‏456), ‏Vitest ‏529, ו-42 בדיקות E2E עוברות.
  - בהרצת E2E מלאה אחת נכשלה `workspace.spec.ts` בזמן שערכתי קבצים והשרת טען מחדש; בהרצה נקייה אחריה כל ה-42 עברו.

### 2026-11-26 — ‏H3c: ממה התשובה תלויה (שכבה 3)
- המשתמש אישר את H3b.
- החלטות המשתמש לפני הסבב:
  - פירוק תשואת הדירה בשיטת Shapley, כך שארבעת הרכיבים מסתכמים ל-XIRR (התוכנית המקורית אמרה כיבוי אחד בכל פעם).
  - תועלת השילוב: חלוקת אותו כסף בין שתי האפשרויות מתוך עולמות הסימולציה, ולידה המתאם ההיסטורי.
  - רגישות על התוכנית כפי שהוזנה, בכל לחיצה על Compare.
  - גם גרף "מי מוביל לאורך הזמן" כבר עכשיו.
- מה נבנה (‏ADR 0023):
  - ‏`app/planner/explain.py`: ערך Shapley, כיבוי רכיבי הדירה, מכירה כפויה עם מס שבח מחושב מחדש, מי מוביל ומאיזה חודש, ומתאם של תשואות שנתיות עם רווח סמך.
  - ‏`risk.split`: חלוקת אותו כסף בין שתי האפשרויות.
  - שלוש הזזות חדשות ב-`scenario_data` (‏`value_drift`, ‏`market_drift`, ‏`tax_shift`) ופונקציית `sensitivity`. הזזה מטה את המסלול הקיים ולא מחליפה אותו.
  - ‏`/planner/run` מחזיר פירוק, רגישות, הובלה, נזילות ומתאם, ומקבל `forced_discount_pct`; ‏`/planner/simulate` מחזיר את החלוקה.
  - בלשונית Compare: טבלת הפירוק, גרף tornado עם טבלה, כרטיסי הובלה וגרף קווים עם מכירה כפויה, טבלת נזילות, ובסימולציה טבלת החלוקה.
- בדיקות:
  - כל בדיקות הסבב נכנסו ב-commit אחד לפני הקוד (`892c80f`), כולל בדיקות ה-API, ה-Vitest וה-E2E, אחרי הרצת החשבון הידני.
  - ארבע ציפיות תוקנו אחרי שהקוד רץ: סימן שהנחתי לחלק של המינוף (אין לו סימן מובטח), טענה שחלק שכר הדירה זהה עם ובלי שכר דירה עולה (שני הרכיבים חולקים את העלייה), ושני נתוני בדיקה שלא תיארו את מה שהבדיקה התכוונה לו. בנוסף צומצם בורר ב-E2E ותוקנו טיפוסים בבדיקות. הבדיקות של תיקוני הסקירה נכנסו יחד עם התיקונים.
- ממצא שכדאי לזכור: החלק של המינוף בפירוק יכול להיות שלילי גם כשההלוואה משתלמת, כי הוא ממוצע גם על סדרים שבהם הדירה עוד לא מרוויחה. זה כתוב בעמוד.
- ביצועים: ‏`/planner/run` לוקח כשנייה עם כל התוספות.
- עדיין פתוח אצל המשתמש: להריץ על נתונים אמיתיים, והנקודות הפתוחות מהסבבים הקודמים.
- צינור הניקוי של H3c:
  - ‏ponytail לא מצא קוד מת או שכבה מיותרת.
  - ‏code-review ברמת high על `d79a091..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
    - בפירוק, שכר דירה שצמוד לערך הדירה המשיך לעלות גם כשעליית הערך כבויה, ולכן קיבל חלק ממנה.
    - תשואה שלא קיימת (הון עצמי אפס, או שיעור מעבר לטווח החיפוש של XIRR) הפכה לחלקים של מאות נקודות. עכשיו אין פירוק במקרה כזה.
    - ה-parsers ב-frontend לא בדקו את השדות החדשים, כך ש-backend ישן היה מפיל את הלשונית.
    - שם האפשרות נחתך בקצה גרף ההובלה כשצד הדירה כולל תיק, ושתי התוויות עלו זו על זו.
    - ציר הזמן הראה חצאי שנים בתוכניות קצרות.
    - תווית המכירה הכפויה עיגלה את ההנחה (7.5% הוצג כ-8%).
    - הגרפים הסטטיים חסמו גלילה במגע.
    - כל Compare טוען עכשיו את מדד הדירות הארצי גם כשערך הדירה מונח. זו תלות חדשה של `/planner/run`, והיא תועדה ב-ADR.
    - הערה בבדיקה תיארה מקרה שה-backend לא מייצר.
  - אחרי הסקירה, לפי ה-advisor: בדיקת מתאם עם ערך אמיתי דרך כל השרשרת (עד אז הוא חזר ריק בכל הבדיקות), ותיקוני תצוגה: "עד העיגול המוצג", סולם ערכים בגרף ההובלה, פרטי המתאם וצעד היציאה בטקסט גלוי, שורה שמסבירה למה אין פירוק, וגרף tornado בגוון אחד.
  - ‏simplify לא הורץ: לא נמצאה כפילות ששווה להסיר (הבניות של `_changed_accounts`, ‏`_series` ו-`_mix_growth` כבר הופרדו בזמן הסבב).
- הגדרות שנקבעו בלי לשאול: אין פירוק כשהתשואה לא קיימת; שכר דירה שצמוד לערך נשאר קבוע כשעליית הערך כבויה; שיעורי המס מוחזקים בין 0 ל-100% וטבלת מדרגות מותאמת של מס שבח לא זזה; הזזה מכפילה את המסלול הקיים; תיקו ביציאה האחרונה פירושו שאין מוביל; קו המכירה הכפויה מוסתר בהנחה 0; המתאם משתמש במדד הארצי כשערך הדירה מונח; החלוקה מחושבת על שווי סופי ריאלי.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏2929 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏541, ו-42 בדיקות E2E.

### 2026-11-26 — ‏H4: שתי אפשרויות, תרחישים שמורים ו-CSV
- המשתמש אישר את H3c וביקש לממש את H4 ואחריו H5 באותו session, עם עצירה אחת בסוף.
- החלטות המשתמש לפני הסבב:
  - שתי אפשרויות עם טפסים מלאים (מתג A/B בלשוניות Market ו-Apartment, ולשונית Compare קובעת מה כל אפשרות מכילה).
  - תרחישים שמורים בשרת המקומי (`app.db`), כמו layouts ו-watchlists.
- מה נבנה (‏ADR 0024):
  - ‏backend: ‏`/api/planner/scenarios` (רשימה, קריאה, שמירה עם revision, מחיקה) מעל `DocumentStore`; ‏`value.own_sd_pct` (תנודתיות עצמית של דירה מעל המדד, בסימולציה בלבד); אזהרה כשלשתי האפשרויות תמהילים שונים.
  - ‏stores: שתי אפשרויות בכל store (‏`form`/`other`, ‏`home`/`other`), הדגל `same`, תוכן האפשרויות והגדרות Compare; ‏persist בגרסה 2 עם קריאה של גרסה 1.
  - ‏`PlannerSlot`: תיבת "Option B is the same as option A" (מסומנת כברירת מחדל) ומתג A/B אחד לשתי הלשוניות.
  - ‏Compare: ארבע תיבות סימון לתוכן האפשרויות, שמות שנגזרים מהתוכן, ‏`PlannerScenarios` (שמירה, החלפה, טעינה, מחיקה עם אישור).
  - ‏CSV: כפתור ליד כל טבלת תוצאות (הפקדות, מסלול הדירה, לוח הסילוקין, חודשי היציאה, רגישות, חלונות ההיסטוריה, דגימות הסימולציה).
- שינוי עיצוב באמצע הסבב (נקבע בלי לשאול, מתועד ב-ADR):
  - הגרסה הראשונה החזיקה שתי אפשרויות נפרדות תמיד. בדיקת ה-E2E הוותיקה של ההשוואה הבסיסית נכשלה מסיבה אמיתית: התמהיל שנערך בלשונית Market היה של אפשרות A, וצד השוק בהשוואה קרא את של B.
  - התיקון: דגל `same` שנפתר בזמן קריאה (ההשוואה ותרחיש שמור לוקחים את A פעמיים). שתי בדיקות ה-E2E הוותיקות עוברות בלי שינוי בצעדים.
  - בדיקת backend מוכיחה שהבקשה החדשה (כל אפשרות שולחת את התמהיל שלה) נותנת תשובה זהה לישנה בשלושת ה-endpoints, גם כשיש עודף שכירות להשקעה.
- בדיקות:
  - בדיקות ה-backend וה-frontend נכנסו ב-commits לפני הקוד (`992a58d`, ‏`0eb768b`).
  - ציפיות שתוקנו אחרי שהקוד רץ: ‏`Blob.text()` ו-`trim()` מוחקים את ה-BOM, ולכן הוא נבדק בבייטים; בדיקות `PlannerSlot` וה-E2E נכתבו מחדש אחרי שינוי העיצוב (תיבת סימון במקום כפתור העתקה, ‏radio מקורי); כפתור אחרי reload דרש בחירה מחדש של התרחיש.
- צינור הניקוי של H4:
  - ‏ponytail: רשימת האפשרויות `SLOTS` אוחדה למקום אחד; נמצא באג: שדה שם התרחיש הרשה 80 תווים ו-"/" בזמן שה-backend מרשה 60 ובלי "/". תוקן עם בדיקה.
  - ‏code-review ברמת high על `18a8ffd..HEAD` מצא עשרה ממצאים, וכולם תוקנו:
    - שתי דירות שנרכשו ביום שונה בחודש נכשלו ב-422 בלי שדה לתקן. עכשיו העמוד מסביר וחוסם את ההרצה.
    - האומדן של Monte Carlo דרס הגדרות שהשתנו בזמן שהסימולציה רצה.
    - ‏`mixes_differ` לא זיהה תמהילים שנבדלים רק בהמרת השקל או בתשואת הדיבידנד.
    - אחרי התנגשות revision השמירה לא יכלה להצליח עד טעינה מחדש; ‏Save היה פעיל לפני שהרשימה נטענה.
    - ‏Enter בשדה שם התרחיש הריץ Compare במקום לשמור.
    - ‏"Reset inputs" הפסיק לאפס את האינפלציה.
    - תרחיש שנטען הציג "Changed" על טבלאות מס מובנות ו-"lost" על טבלה שנשמרה בתוכו.
    - לשוניות Market ו-Apartment המשיכו להציג תוצאות של האפשרות הקודמת.
    - הורדת ה-CSV ביטלה את ה-URL מיד, מה שעלול להיכשל בדפדפנים אחרים.
    - ‏`HANDOFF.md` לא עודכן (עודכן כאן).
  - ‏simplify לא הורץ: הכפילות היחידה (רשימת האפשרויות) כבר אוחדה ב-ponytail.
- הגדרות שנקבעו בלי לשאול: אפשרות B זהה ל-A כברירת מחדל; סימון מחדש שם בצד את הטפסים של B, וביטול הסימון מחליף אותם בהעתק חדש; יום מכירה אחד לכל ההשוואה (של הדירה הראשונה שסומנה, או סוף השוק של A); שתי דירות חייבות להירכש באותו יום בחודש; האינפלציה משותפת לשתי האפשרויות; תרחיש שמור נושא טבלת מס שמורה בעצמה וטבלה מובנית בשמה; ה-CSV עם BOM ו-CRLF, מספרים גולמיים, ותא טקסט שמתחיל ב-`=`, ‏`+`, ‏`-` או `@` מקבל גרש.
- מה נשאר בחוץ: מכירת דירה שנייה ביום משלה; גרף מסלולי שווי לשני תיקי שוק; טעינת תרחיש לא מריצה את ההשוואה.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏2946 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏576, ו-43 בדיקות E2E.

### 2026-11-26 — ‏H5: דפי לימוד, מבחן לחץ ריבית וליטוש
- אותו session כמו H4, לפי בקשת המשתמש. הדגש שלו: הסברים ברורים, משוואות ברורות, ומשמעות לכל משתנה.
- החלטות המשתמש לפני הסבב: שמונה דפי לימוד, עם גזירות קצרות.
- מה נבנה (‏ADR 0025):
  - שמונה דפים ב-`docs/indicators/`: ‏`xirr`, ‏`mortgage-tracks`, ‏`rent-or-buy`, ‏`same-money`, ‏`overlapping-windows`, ‏`simulated-worlds`, ‏`risk-metrics`, ‏`what-the-answer-depends-on`. רשומים ב-`CONCEPT_PAGES`.
  - מבנה אחיד לכל דף: ‏What it answers, ‏Formula, ‏Worked example, ‏How to read it, ‏Where it comes from, ‏Limits.
  - אחרי כל נוסחה טבלת סימנים (‏Symbol, ‏Meaning, ‏Units / typical range). בדיקה אוכפת את סדר הסעיפים, את הטבלה, ‏`\%` בתוך נוסחה, וקו אנכי בתוך נוסחה בשורת טבלה.
  - סימון אחיד אחד לכל הדפים, מתועד בטבלה ב-ADR. האותיות ב-docstrings של הקוד התנגשו בין המודולים.
  - כל דוגמה מקובעת פעמיים ב-`tests/unit/planner/test_learn_examples.py`: הנוסחה של הדף נכתבת כחשבון פשוט, מושווית למנוע, והמספר המודפס נמצא בטקסט הדף.
  - קישור לדף המתאים בכל מקטע של ה-Planner (‏`PlannerLearn`). המגירה מורמת מעל ה-Planner, ונסגרת במעבר בין chart ל-Planner.
  - מבחן לחץ ריבית: ‏`rate_stress` ב-`app/planner/home.py`, השדה `stress` ב-`/planner/home`, וטבלה בתוצאות הדירה. ריבית בנק ישראל גבוהה ב-1, 2 ו-3 נקודות מהחודש השני; התשלום הגבוה ביותר נמדד על כל חיי ההלוואה.
  - מדדי המחוזות לא דרשו עבודה: הם בשדה "Region of the index" מאז H2 (מ-2017-10).
- בדיקות:
  - בדיקות מבחן הלחץ נכנסו לפני הקוד (`a528846`, ואחריו הקוד ב-`552977a`). ערך אחד בבדיקה תוקן לפני הקוד: ניחוש ידני של 686.52 הוחלף בתוצאת הנוסחה הסגורה, 689.67.
  - ב-commit של מבחן הלחץ נכנסה בדיקת Vitest אחת כושלת (בורר שלא דילג על שורת הכותרת בטבלה). תוקנה ב-commit הבא.
  - המספרים בדפים תוקנו לפי הבדיקות בחמישה מקומות (עיגול של ספרה אחרונה), ומשפט אחד עודכן ("14 החודשים הראשונים").
- ביקורת UX (‏`ux-audit`) על ה-Planner מול `.ux-profile.md`. שלושה ממצאים תוקנו:
  - סימון מחדש של "Option B is the same as option A" שואל קודם כשהטפסים של B שונים.
  - כפתורי ההורדה נקראים "Download CSV" (פועל בהתחלה).
  - רווח בין שורת הערה לרשת השדות שמתחתיה.
  - נשארו כפי שהם: ‏checkbox מקורי עם התווית כשטח לחיצה, ‏"Reset inputs" בלי אישור, ואין פריסה לטלפון (הפרופיל תומך מ-960px).
- צינור הניקוי של H5:
  - ‏ponytail: מקטע מבחן הלחץ מוסתר ברכישה בלי הלוואה, ושני תנאים אוחדו.
  - ‏code-review ברמת high על `f598769..HEAD` מצא עשרה ממצאים, וכולם תוקנו:
    - שאלת האישור נשארה פתוחה בלשונית אחת אחרי שנענתה באחרת. עכשיו היא אחת (ב-store).
    - דף מדדי הסיכון אמר שה-shortfall ריאלי; המנוע משווה שקלים נומינליים. הדף תוקן.
    - המגירה כיסתה את ה-Planner כשנשארה פתוחה מה-chart. עכשיו היא נסגרת במעבר תצוגה.
    - טבלת הלחץ הציגה שלוש שורות זהות למסלול משתנה שלא מתעדכן בתוך תקופתו. עכשיו היא ריקה כשאף תשלום לא זז.
    - שאלת האישור לא הוכרזה ולא קיבלה פוקוס. עכשיו `alertdialog` עם פוקוס על התשובה הבטוחה.
    - ארבע דוגמאות נבדקו רק מול הטקסט. עכשיו המכירה הכפויה, ההטיה, רווח הסמך של Fisher וריבית החלון עוברים דרך המנוע.
    - דף החלונות לא ציין שהתאמת הריבית דורשת ריביות היסטוריות.
    - משפט שגוי בדף ה-XIRR ("חצי מההפקדה השנייה"), והגדרה כפולה של החודש האחרון בנוסחת התזרים.
    - ‏`HANDOFF.md` לא עודכן (עודכן כאן).
  - ‏simplify לא הורץ: לא נמצאה כפילות ששווה להסיר; עוזרי הבדיקות (‏`table`, ‏`ledger`, ‏`root`) כבר משותפים.
- הגדרות שנקבעו בלי לשאול: שמות הדפים וה-slugs; סדר הסעיפים; סימון אחיד (למשל `q` לריבית מצוטטת, ‏`i` לחודשית, ‏`κ` להנחת מכירה כפויה, ‏`β` לקלט איזון, ושיעורי עלות כמילים); הלחץ מהחודש השני ועל כל חיי ההלוואה; סגירת המגירה במעבר תצוגה; הדפים באנגלית כמו שאר ה-UI.
- עדיין פתוח אצל המשתמש: הרצה על נתונים אמיתיים (הכול רץ עד עכשיו על נתונים סינתטיים), והנקודות שנשארו בחוץ ב-H4.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏2983 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏588, ו-44 בדיקות E2E.
- אחרי הצינור, לפי ה-advisor, שתי בדיקות נוספות ותיקון CI:
  - נוספו בדיקות לשדרוג החד-פעמי של מה שכבר שמור אצל המשתמש: ‏state בגרסה 1 ב-`localStorage` (טפסים וטבלאות מס שמורות) נקרא כאפשרות A, ו-`app.db` קיים מקבל את הטבלה `scenarios` לצד הקיימות.
  - ה-quality gates של ה-CI על Windows נכשלו בכל ריצה מאז 2026-11-23 (ריצה 66, סבב ה-drawings), ולא נבדקו בסבבי Phase H. הסיבה: ‏`openapi_export.openapi_schema()` בנה אפליקציה על תיקייה זמנית והשאיר ארבעה חיבורי SQLite ל-`app.db` פתוחים, ו-Windows לא מוחק קובץ פתוח (‏`WinError 32`). שלוש בדיקות ב-`test_openapi_export.py` נכשלו שם, וגם `gen-api.ps1` ו-`test.ps1` נכשלים מאותה סיבה על המחשב של המשתמש. התיקון: ‏`close_stores(app)` ב-`app/main.py`, שנקרא לפני מחיקת התיקייה. בדיקה חדשה שאינה תלויה בפלטפורמה תופסת חיבור שנשאר פתוח.
  - בדיקת Vitest אחת של מגירת הלימוד נכשלה פעם אחת על Windows ב-timeout של הטעינה הראשונה (ריצה 164). ה-timeout של הפתיחה הראשונה הוארך ל-5 שניות. זו השערה לגבי הסיבה, לא אימות.
  - כלל לסבבים הבאים: לבדוק את תוצאת ה-CI (כולל ה-job של Windows) אחרי ה-push של כל סבב, ולא להסתפק בהרצה המקומית על Linux.
  - ריצה 167 אישרה את תיקון ה-backend: ‏pytest עובר על Windows (‏2985). נכשלה שם בדיקת Vitest אחרת וישנה (`Indicators.test.tsx`, שגיאת חישוב ב-legend): ‏retry של שנייה מתחרה ב-timeout ברירת המחדל של Testing Library (שנייה). שתי הנפילות, בשתי בדיקות שונות, הן אותה בעיה. התיקון: ‏`asyncUtilTimeout` של 4 שניות ב-`src/test/setup.ts` ו-`testTimeout` של 15 שניות ב-`vite.config.ts`; ההארכה הנקודתית בבדיקת המגירה הוסרה.

### 2026-11-27 — אישור H4 ו-H5
- המשתמש אישר את H4 ואת H5. ‏Phase H סגור.
- ‏CI ירוק על `5465ae0` (ריצה 168), כולל Windows, לראשונה מאז 2026-11-23.
- המשתמש בחר ב-Phase J לפני Phase 4: לשונית משיכה ב-Planner (הון התחלתי בתיק, בדירה או בשניהם; משיכה בסכום קבוע או באחוז; מה נשאר לאורך זמן; חסם המס של 75% מהברוטו; חלונות זמן כמו ב-Phase H). התוכנית נכתבה ב-`docs/WITHDRAWAL_PLAN.md` (סבבים J0 עד J4), **בלי קוד**. שש שאלות בסופה מחכות לתשובת המשתמש לפני J0. פנסיה וקרן השתלמות, שהוצעו קודם, נשארו מחוץ לסבבים (‏"Later, if wanted").

### 2026-11-27 — ‏Phase J (תוכנית) ו-Phase K (השלמות לעתיד)
- ‏Phase J: התוכנית ב-`docs/WITHDRAWAL_PLAN.md`. ממתין לתשובות המשתמש לשש השאלות שבסופה. אין קוד.
- ‏Phase K: המשתמש ביקש לרשום השלמות למימוש עתידי ולאגד אותן ל-phase אחד. ההיקף כתוב ב-`docs/ROADMAP.md` תחת "Phase K" (סבבים K0 עד K4). עוד לא תוכנית סבב-אחר-סבב, ואין קוד.
  - ‏K0, המסגרת: ‏`SyntheticProvider` מאחורי `DataProvider`, שמות, הגדרות שמורות ב-`app.db`, וסימון "synthetic" בכל מקום שהסימול מוצג.
  - ‏K1, "מניה" של מחירי הדירות: ה-close הוא מדד מחירי הדירות (ארצי ומחוזות), מנורמל ל-1 בתאריך הראשון. בתאריכי המדד ה-close שווה למדד בדיוק; ביניהם אינטרפולציה גיאומטרית עם רעש אופציונלי שחוזר למדד. ה-open, ה-high וה-low מוגרלים סביב ה-close. להגיד בעמוד: רק ה-close נושא מידע.
  - ‏K2, מניה "עצמאית": המשתמש קובע תוחלת תשואה שנתית, תנודתיות, ופרמטרים של צורת הנר (פער לילה, טווח יומי, זנבות עבים, זיכרון, קפיצות), וגם seed, מחיר ותאריך התחלה ואורך.
    - הערה שנרשמה: אי אפשר לתת פילוג נפרד לכל אחד מ-O, H, L, C, כי נר חייב לקיים low ≤ open, close ≤ high. הפרמטרים מתארים את תשואת ה-close, את הפער ואת הטווח, ומהם נבנים הארבעה. ‏`app/analysis/synthetic.py` כבר עושה את זה לתרחישי המעבדה.
  - ‏K3, מניה מעורבבת: חיתוך הנרות ל-k בלוקים, ערבוב הסדר (seed) וחיבור מחדש.
    - החיבור נעשה על תשואות ולא על מחירים, אחרת כל תפר הוא קפיצה.
    - זו תמורה: התשואה של כל התקופה נשמרת, ורק הסדר משתנה. מתאים לבדיקת סיכון רצף ולבדיקת אסטרטגיה שהותאמה להיסטוריה אחת.
    - ערבוב נפרד ל-O, H, L, C אפשרי רק עם תיקון (‏high = הגדול מהארבעה, ‏low = הקטן), והוא שובר את הקשר בתוך הנר. יוצע כאפשרות מסומנת.
  - ‏K4, השלמות פתוחות שנאספו: מכירת דירה שנייה ביום משלה; טעינת תרחיש שמריצה את ההשוואה; גרף מסלולי שווי לשני תיקים; הרצת Phase H על נתונים אמיתיים אצל המשתמש; אימות עובדות המס מול רשות המסים (‏FIFO, רף מס היסף, תקרת הפטור על שכירות). (עדכון: ‏J4 נעשה ב-Phase J, ומ-J3 נוסף ל-K4 טקסט קבוע בגרפי ה-SVG של ה-Planner; הרשימה העדכנית ב-ROADMAP.)
  - שאלות לפני K0: אילו סדרות דירות קודם; כמה רעש סביב ה-close כברירת מחדל; האם סימול סינתטי נכנס ל-watchlist ול-layout; והאם K לפני או אחרי Phase 4 (המניה המעורבבת משרתת את ההערכה ההוגנת של ה-backtester, ‏B4).
- הסדר כרגע: ‏Phase J (אחרי תשובות המשתמש), ואז Phase 4 או Phase K לפי בחירתו.
- תשובות המשתמש לשאלות של Phase K (2026-11-27), רשומות ב-ROADMAP תחת "Decided":
  - סדרת הדירות: ארצי קודם, מחוזות בהמשך אם יש.
  - רעש סביב ה-close של הדירות: קטן כברירת מחדל.
  - סימול סינתטי נכנס ל-watchlist ול-layout כמו סימול רגיל, ונושא פרמטרים משלו (שאין לסימול שוק).
  - ‏Phase K לפני Phase 4. הסדר: משיכות, השלמות, ואז Phase 4 עם פרופילי הסוחרים.
  - עוד לשאול לפני K0: איך עורכים הגדרה של סימול סינתטי, האם עריכה משנה אותו במקום או יוצרת חדש, וברירות המחדל של צורת הנר ב-K2.

### 2026-11-27 — ‏J0: מנוע המשיכה ולשונית Withdraw
- תשובות המשתמש לפני הסבב: ברירות המחדל לשש שאלות התוכנית; בכלל האחוז האחוז הוא מה שנמכר; מצב תשואה מונחת כבר ב-J0; חלק עלות 50% כברירת מחדל.
- מה נבנה (‏ADR 0026):
  - ‏`app/planner/withdraw.py`: ליבה על רשת חודשית (‏`Grid`), ‏`sample()` שבונה אותה מנרות יומיים, ‏`assumed_grid()` לתשואה מונחת, ו-`run()`: ‏lot אחד לכל נכס עם חלק עלות, עמלה, מכירה ומס כאירוע אחד בתאריך החודשי, הפסד מועבר קדימה, השבר למכירה בנוסחה סגורה, וחודש ההתרוקנות.
  - ‏`POST /api/planner/withdraw`: מריץ שלוש פעמים (חלק העלות שהוזן, 0 ו-1) ומחזיר שלושה סיכומים ושורה לכל תאריך חודשי.
  - לשונית רביעית, ‏Withdraw: טופס, כרטיסים לפי הכלל (סכום קבוע: מתי הכסף נגמר; אחוז: ההכנסה), טבלת שני חסמי המס, גרף יתרה והכנסה, טבלה לפי שנה ו-CSV. ההגדרות נשמרות ב-`chartlab.planner`.
- בדיקות:
  - כל הבדיקות נכנסו לפני הקוד: מנוע (`44818d6`), ‏API (`f5a313b`), ‏frontend ו-E2E (`d0f0eac`).
  - 40 בדיקות המנוע עברו בריצה הראשונה של הקוד, כולל מודל הזהב הסקלרי וההצלבה מול תיק השוק של H1 (בלי משיכות, מכירת הכול בסוף משאירה בדיוק את מה ש-`run_market` משאיר).
  - ציפיות שתוקנו אחרי שהקוד רץ: "אבק" של עיגול (‏3.7e-11 ש"ח) נשאר בחשבון ונמשך בחודש שאחרי, ולכן נוסף כלל חצי האגורה; דוגמה בבדיקת ה-API שבה שני החסמים התרוקנו (הסכום הוקטן); טיקר לא ידוע מחזיר 503 כמו בלשונית Market ולא 422; ושדה `fill` שהטיפוס דרש.
- צינור הניקוי של J0:
  - ‏ponytail: לא נמצא מה לקצץ.
  - ‏code-review ברמת high על `24338b6..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
    - תשואה מונחת נכשלה כשבלשונית Market אין טיקר, למרות שהתמהיל לא בשימוש.
    - חיצי השדה Years הוסיפו חודש (צעד מ-min של 1/12); אותו דבר בהון, בסכום ובאחוז.
    - כלל האחוז יכול להתרוקן (עמלה גדולה מהיתרה, או 1200%) ולא דווח; ההערה אמרה "never runs out".
    - תוכנית שעוברת את שנת 9999 החזירה 500. עכשיו תוכנית שעוברת את שנת 2200 נדחית ב-422.
    - עמלת מכירה של 100% דווחה כהתרוקנות בזמן שהיתרה נשארה.
    - הגדרות שמורות עם ערך לא מוכר (כלל או מקור) שרדו טעינה.
    - תוכנית של חודש אחד לא ציירה קו הכנסה. נפתר על ידי מינימום של שנה בשדה.
    - ‏"All 1 years".
    - ‏`HANDOFF.md` לא עודכן (עודכן כאן).
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- הגדרות שנקבעו בלי לשאול: המשיכה הראשונה חודש אחרי ההתחלה; העמלה, המכירה והמס הם אירוע אחד בתאריך החודשי (ב-H1 העמלות בסוף חודש קלנדרי והמס בסוף); תשואה מונחת היא שיעור שנתי אפקטיבי בשקלים נומינליים; פחות מחצי אגורה אינו יתרה ואינו חוסר; הגרף בשקלים של היום הראשון כברירת מחדל; בבסיס מס "currency" עם תשואה מונחת משתמשים בנומינלי עם אזהרה; שדה Years ממינימום שנה.
- עוד לא ב-J0, לפי התוכנית: הדירה (‏J1), חלונות וסימולציה (‏J2), דף לימוד והלשונית בתרחישים שמורים (‏J3).
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏3045 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏602, ו-45 בדיקות E2E.

### 2026-11-27 — אישור J0
- המשתמש אישר את J0. ה-CI ירוק בשלושת ה-jobs, כולל Windows (ריצה 174, `c3f64c7`).
- הבא: ‏J1, הדירה במאזן. לפני המימוש שואלים את השאלות של הסבב.

### 2026-11-27 — ‏J1: דירה שבבעלות המשתמש במאזן המשיכה
- תשובות המשתמש לפני הסבב, כולן לפי ההמלצה:
  - פרטי הדירה בסעיף משלהם בלשונית Withdraw, לא מלשונית Apartment.
  - משכנתא: אין, או מסלול אחד.
  - מס שבח: פטור דירה יחידה כברירת מחדל, עם שדות אופציונליים לעלות ולתאריך הקנייה.
  - דירה שנשמרת והחשבון לא יכול לשלם את עלויותיה נמכרת באותו חודש (מכירה כפויה).
- מה נבנה (‏ADR 0027):
  - המנוע (`withdraw.py`) מקבל את הדירה כשני מערכים: המזומן שהיא נותנת כל חודש (שכירות פחות משכנתא ועלויות), ומה שמכירתה הייתה משאירה. שניהם מחושבים ב-`run_home`, ולכן המנוע לא יודע דבר על שכירות, הלוואות או מס שבח.
  - סדר החודש: העמלה והחוסר של הדירה קודמים למשיכה. עודף שכירות בכלל הסכום הקבוע מושקע בחשבון; בכלל האחוז המזומן של הדירה מצטרף להכנסה.
  - שלושה תפקידים: נשמרת, נמכרת בתאריך, נמכרת כשהחשבון נגמר. בכל תפקיד יש מכירה כפויה כשהחשבון לא יכול לשלם את העלויות. תמורת המכירה מושקעת בחשבון, עם עמלת הקנייה.
  - ב-`HomePlan` נוספו שני שדות אופציונליים, `cost` ו-`bought`, למס שבח של דירה שנקנתה לפני התוכנית. העלות מוצמדת למדד שפורסם מיום הקנייה.
  - ב-API: שדה `home` בבקשה, ובסיכום ובשורות: שווי הדירה, המזומן שלה, מה הושקע, ומתי ולמה נמכרה (לכל אחד משלושת חלקי העלות).
  - בלשונית: סעיף "The apartment", כרטיסים "The apartment" ו-"Net worth at the end", עמודה בטבלת חסמי המס, עמודות בטבלה לפי שנה, וקו שני בגרף (החשבון עם הדירה).
- בדיקות:
  - כל הבדיקות נכנסו לפני הקוד: מנוע ו-API (`e3e92d3`), ‏frontend ו-E2E (`b2d0755`).
  - מודל זהב סקלרי נפרד עם bisection לכל שבר, על שלושת התפקידים ושני הכללים, עם מזומן ושווי אקראיים, תואם למנוע ב-`rtol=1e-9`.
  - ציפיות שתוקנו אחרי שהקוד רץ (המנוע צדק בכולן): אחרי מכירה כפויה גם העלויות של הדירה נפסקות; חודש המכירה עדיין משלם את עלויותיו, ולכן החוב הוא 50,500 ולא 49,500; ומאפיין "שכירות גבוהה יותר לא משאירה פחות" שגוי כשהשכירות מזיזה את חודש המכירה (התמורה נקנית במחירים אחרים), ולכן צומצם לדירה שלא נמכרת.
- צינור הניקוי של J1:
  - ‏ponytail (הסקיל עצמו, ברמת full): helper אחד ל-`invest` ואחד למצב החשבון במקום קוד כפול, משתנה `owned` במקום דגל, וביטול ייצוא מיותר.
  - ‏code-review ברמת high על `8058531..HEAD` מצא חמישה ממצאים, וכולם תוקנו:
    - מכירה שמשאירה חוב (הלוואה מעל השווי) מחקה את החוב, והשווי הנקי קפץ למעלה. עכשיו החוב נשאר, משולם ראשון ומוצג כשווי שלילי של הדירה.
    - בכלל האחוז עם "נמכרת כשהחשבון נגמר", מכירה בגלל עלויות סומנה "empty" ולא "forced", בלי אזהרה. עכשיו הבדיקה הכפויה קודמת.
    - הדף זרק בשקט עלות בלי תאריך קנייה (או להפך). עכשיו נשלח מה שהוקלד, וה-API אומר מה חסר.
    - "Net worth at the end" חיבר חשבון לפני מס עם דירה אחרי מס. עכשיו זה ה-liquidation: מה שמכירת שניהם הייתה משאירה.
    - אזהרה על לוח סילוקין אחרי סוף התוכנית הופיעה גם לדירה שלא נמכרת. הוסרה, כי המנוע לא קורא את החודשים האלה.
  - ‏simplify לא הורץ: ponytail כבר איחד את הכפילות היחידה.
  - בדיקת ה-advisor אחרי הסקירה מצאה עוד שני דברים, ושניהם תוקנו:
    - כשהכסף חוזר אחרי מכירה כפויה (דירה נשמרת עם עלויות ברירת המחדל: חודש 92 חסר, מכירה בחודש 93, תשלום מלא עד הסוף), הדף אמר "The money ends". עכשיו "הכסף נגמר" הוא תחילת רצף החודשים החסרים עד הסוף, והחודשים החסרים שבאמצע נספרים ומוצגים בכרטיס "Lasts".
    - מסמכים שנכתבו לפני הסקירה (ARCHITECTURE, התוכנית, ה-ADR) עודכנו. בנוסף: חוב שנשאר אחרי מכירה לא נושא ריבית, וזה רשום כקיצור מוצהר.
- הגדרות שנקבעו בלי לשאול (במסמך התוכנית וב-ADR): רק מזומן נחשב (שכירות חסוכה לא); השכירות צמודה למדד; עודף שכירות מושקע לפי משקלי התוכנית; ההון יכול להיות 0 עם דירה; "הכסף נגמר" בכלל האחוז רק כשאין חשבון ואין דירה.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏3120 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏608, ו-46 בדיקות E2E.

### 2026-11-27 — אישור J1
- המשתמש אישר את J1. ה-CI ירוק בשלושת ה-jobs, כולל Windows (ריצה 177, `7558ee5`).
- בקשה ל-J2: היסטוגרמה של הסכום הסופי על פני כל החלונות שנדגמים, או באחוזים מהתיק ההתחלתי.

### 2026-11-27 — ‏J2: תוכנית המשיכה על הרבה תרחישים
- תשובות המשתמש לפני הסבב:
  - הכול בסבב אחד (חלונות, עולמות מדומים, סכום בר-קיימא וסדר הפוך).
  - היסטוגרמה של מה שנשאר על פני כל החלונות, בשקלים או באחוזים מההתחלה (בקשה שלו). עם דירה, "התיק" הוא השווי הנקי.
  - היסטוגרמה אחת בחלק העלות שהוזן, ושני חסמי המס כמספרים לידה.
- מה נבנה (‏ADR 0028):
  - מנוע אחד: `run_many` הוא הלולאה של J0 ו-J1 עם ציר נוסף, שורה לכל תרחיש. ‏`run` הוא אצווה של אחד, ולכן מודלי הזהב של J0 ו-J1 בודקים את אותו קוד שהמחקרים מריצים. ‏1,000 עולמות של 30 שנה רצים ב-0.15 שניות לריצה.
  - מודול טהור `app/planner/withdraw_study.py`: מה נשאר מול מה שהיה, השיעור שעדיין משלם, מניפת ההכנסה, הסכום בר-הקיימא ב-bisection, וחודשי השוק בסדר הפוך.
  - שתי נקודות קצה: `/api/planner/withdraw/study` (כל התחלה שההיסטוריה מאפשרת) ו-`/simulate` (עולמות של H3b: ‏bootstrap של התמהיל, או שוק ממודל).
  - בלשונית: סעיף "History and simulated worlds", כפתורים Run history ו-Simulate, ודוח: כרטיסים, היסטוגרמה עם שני מתגים (אחוזים/שקלים, ריאלי/נומינלי) ועמודה נפרדת למי שנגמר, עקומת "עדיין משלם" (סכום קבוע) או מניפת הכנסה (אחוז), טבלת חסמי המס, עומק הראיות ו-CSV. בתוכנית הבודדת נוספה טבלת "The order of the months".
- בדיקות:
  - כל הבדיקות נכנסו לפני הקוד: מנוע (`e2cd0ae`), ‏API (`8fb876b`) ו-frontend (`13906af`).
  - אחרי המעבר למנוע הווקטורי כל 99 בדיקות המנוע של J0 ו-J1 עברו בלי שינוי, ו-13 בדיקות ה-API של המחקר עברו בריצה הראשונה.
  - תשובה ידועה דרך כל המערכת: שוק ממודל בלי תנודתיות נותן בכל עולם בדיוק את תוכנית התשואה המונחת (400,000).
- צינור הניקוי של J2:
  - ‏ponytail (הסקיל, ברמת full): הוסרו שדות טווח וצעד של המחקר שאף אחד לא ביקש.
  - ‏code-review ברמת high על `ba761f5..HEAD` מצא עשרה ממצאים, וכולם תוקנו:
    - מחקר נזרק כשהתוכנית הבודדת של ההתחלה שהוזנה נכשלה (למשל סימולציה לתוכנית שנגמרת אחרי סוף הנתונים). עכשיו המחקר מוצג עם הסיבה.
    - היסטוגרמה בלי אף תרחיש ששרד הדפיסה `NaN%` על הציר.
    - "מה שהיה ביום הראשון" לא ניכה מס שבח לדירה שנקנתה לפני התוכנית, ולכן עולם שלא זז הראה פחות מ-100%. תוקן ב-`run_home` (חודש 0 ממוסה כשהעלות ניתנה).
    - אזהרת השער היציג נבדקה רק מול ההתחלה שהוזנה ולא מול החלון המוקדם ביותר.
    - שדות Worlds, ‏Seed ו-Block קיבלו שברים והשרת דחה אותם. עכשיו מעוגלים.
    - שיעור היעד של הסכום בר-הקיימא דרש תרחיש אחד יותר בגלל עיגול float.
    - ההערה על סדר הפוך טענה שכלל האחוז נגמר באותה יתרה גם עם דירה. תוקנה.
    - מניפת הכנסה של שנה אחת צוירה ריקה. עכשיו לא מוצגת.
    - שוק ממודל עם בסיס מס "currency" חושב נומינלית בלי אזהרה.
    - ‏`HANDOFF.md` לא עודכן (עודכן כאן).
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
  - בדיקת ה-advisor אחרי הסקירה מצאה עוד שניים, ושניהם תוקנו: בחלונות הכלל הליניארי של מס השבח (תלוי ב-2014-01-01) מיסה חלונות שונים באופן שונה, ועכשיו הוא כבוי בחלונות כמו ב-H3a, עם הערה בדף; ותרחישים ש"נגמרו" עם דירה נשארים בעמודות ההיסטוגרמה, כי הם עדיין מחזיקים את שווי הדירה.
- הגדרות שנקבעו בלי לשאול (בתוכנית וב-ADR): חלונות דורשים את התמהיל ונדחים על תשואה מונחת; המדד בחלון הוא זה של לשונית Market (שפורסם או מונח, והדף אומר איזה); הדירה הולכת לפי "It grows by" בכל תרחיש, והעלות שלה נקבעת פעם אחת; תרחיש "מחזיק" כשהחודש האחרון שולם במלואו; מחקר אחד בכל פעם לצד התוכנית, כמו בלשונית Compare.
- לא נבנה, ורשום ב-ADR: היסטוגרמה נפרדת של חודש ההתרוקנות (העקומה מראה את אותו דבר, והחודש נמצא ב-CSV).
- זמני ריצה שנמדדו דרך ה-API: ‏1,000 עולמות של 30 שנה 4 עד 10 שניות, רובן בבניית העולמות. מחקר החלונות לא נמדד בנפרד.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏3158 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏616, ו-47 בדיקות E2E.

### 2026-11-27 — אישור J2 והסדר J4 לפני J3
- המשתמש המשיך ל-J4 בלי הסתייגות מ-J2, ולכן J2 נרשם כמאושר. ה-CI ירוק בשלושת ה-jobs (ריצה 180, `b63a52f`).
- המשתמש ביקש לממש קודם את J4 ולשמור את J3 לסוף.

### 2026-11-27 — ‏J4: מס מדויק לפי מנות, ושתי תוכניות זו לצד זו
- תשובות המשתמש לפני הסבב, כולן לפי ההמלצה:
  - המנות באות מתוכנית לשונית Market: ההפקדות נצברות עד תאריך הסיום שלה, והמשיכות מתחילות באותו יום.
  - מס מדויק לפי מנות בתוכנית הבודדת בלבד. היסטוריה וסימולציה ממשיכות עם חלק עלות ושני חסמים.
  - שתי תוכניות זו לצד זו: כל הגדרות Withdraw נפרדות לכל אפשרות.
- מה נבנה (‏ADR 0029):
  - במנוע נוסף ציר מנות. מנה אחת מאוגדת היא J0 עד J2 בלי שינוי, עם הנוסחה הסגורה. עם מנות ידועות המכירה היא FIFO בתוך כל נכס, כסף שמושקע אחר כך הוא מנה חדשה שנמכרת אחרונה, והשבר למכירה נמצא ב-bisection.
  - ‏`handover()` קורא את המנות של `run_market` ביום הסיום, כך שמכירת הכול באותו יום משלמת בדיוק את המס של לשונית Market.
  - ב-API: שדה `plan` בבקשה (התוכנית של לשונית Market). בתשובה אין חסמים, ויש `accumulated`. מחקרים מתוכנית משתמשים בהון שנצבר ובחלק העלות הכולל שלו, עם הערה.
  - בלשונית: בחירה "The account is" (הון שמוזן, או מה שהתוכנית צברה), המתג A/B גם בלשונית Withdraw, טבלת "Side by side", והכותרת מציינת איזו אפשרות מוצגת.
- כלל סדר המכירה: FIFO לפי תקנה 5 בתקנות חישוב רווח הון במכירת נייר ערך (2002), כפי שמצוטטת במקורות משניים (בנק לאומי, סיכום פסיקה, פורום מס). נוסח התקנה עצמו לא נקרא, והדף אומר שזה מודל.
- בדיקות:
  - כל הבדיקות נכנסו לפני הקוד: מנוע (`9bbfa31`), ‏API (`464f752`) ו-frontend (`f541c6d`).
  - מודל זהב סקלרי למנות (48 צירופים) תואם למנוע; המסירה שווה ל-`run_market` בשני בסיסי המס, כולל עמלות.
  - ציפייה שתוקנה אחרי שהקוד רץ: בבדיקת המסירה השוויתי שני ימים שונים (נתוני הבדיקה נמשכים מעבר לתאריך שהנחתי). המנוע צדק.
- צינור הניקוי של J4:
  - ‏ponytail (הסקיל): פישוט אחד בבניית צמד התוכניות.
  - ‏code-review ברמת high על `7ec1577..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
    - מסירה ביום בלי מסחר: החשבון הוערך לפי הנר האחרון לפני הסיום והרשת קראה את הראשון אחריו, ולכן תנועת המחיר ביניהם אבדה לכל התוכנית.
    - עם מנות, מכירת הכול השאירה "אבק" של יחידות, וחודש ההתרוקנות דווח באיחור של חודש.
    - ‏Simulate מתוך תוכנית שלח תנודתיות נסתרת כשהבחירה הנסתרת הייתה "assumed".
    - טעינת תרחיש שמור כשאפשרות B על המסך החליפה את הגדרות המשיכה בין A ל-B.
    - כששתי האפשרויות נכשלו לא הוצגה הודעת שגיאה.
    - תוכנית בהפסד דווחה כאילו עלותה 100% מהשווי, והמחקרים התעלמו מההפסד בלי לומר.
    - תוכנית עם אלפי הפקדות יכלה לרוץ דקות: נוספו תקרה של 2,000 מנות ודילוג על ה-bisection כשאין מה לפתור.
    - ‏`HANDOFF.md` לא עודכן (עודכן כאן).
    - שורת J4 בתוכנית טענה שהכלל אומת ממקור ראשוני. נוסחה מחדש.
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- הגדרות שנקבעו בלי לשאול (בתוכנית וב-ADR): ‏FIFO בתוך כל נכס, כשהמכירה לוקחת אותו שבר מכל נכס; עלות המנה במסירה היא מה ש-`run_market` היה ממסה; מחקרים מתוכנית משתמשים בהון אחד בחלק העלות הכולל; "Side by side" הוא שתי התוכניות הבודדות, והתוצאות המלאות והמחקרים הם של האפשרות שעל המסך.
- לא נבנה: הזנת מנות ידנית, מנות בתוך החלונות והעולמות, וסדר מכירה אחר.
- בדיקת ה-advisor אחרי הסקירה הוסיפה בדיקת מסירה עם שני נכסים (עוברת: כל מנה נשארת על הנכס שלה), ומדידות: תוכנית של 30 שנה מ-120 מנות לוקחת 1.3 שניות לריצה, ו-1,000 עולמות מאוגדים עדיין 0.12 שניות.
- אחרי הצינור, על העץ הסופי: ‏backend ‏3225 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏622, ו-48 בדיקות E2E. ה-commit האחרון הוסיף בדיקה אחת ומסמכים בלבד.

### 2026-11-27 — אישור J4 ותחילת J3
- המשתמש המשיך ל-J3 בלי הסתייגות מ-J4, ולכן J4 נרשם כמאושר.
- תשובות לפני J3, כולן לפי ההמלצה: שלושה דפי לימוד; התרחיש השמור שומר את הגדרות המשיכה של שתי האפשרויות, ותרחיש ישן לא נוגע בהן; בליטוש: קישורי לימוד, סעיפים מתקפלים, סקירת ux-audit מלאה, וגם סדר התוצאות.

### 2026-11-27 — ‏J3: דפי לימוד, תרחישים שמורים וליטוש (סוגר את Phase J)
- תשובות המשתמש לפני הסבב, כולן לפי ההמלצה, ועוד "סדר התוצאות": שלושה דפי לימוד; התרחיש השמור שומר את הגדרות המשיכה של שתי האפשרויות, ותרחיש ישן לא נוגע בהן; בליטוש: קישורי לימוד, סעיפים מתקפלים, סקירת ux-audit מלאה וסדר התוצאות.
- מה נבנה (‏ADR 0030):
  - שלושה דפים: `withdrawals` (החודש כאירוע אחד, נטו ביד, שני הכללים, מתי הכסף נגמר, הדירה), `cost-basis` (חלק העלות ושני החסמים, הפסד מועבר, מנות FIFO, המסירה מתוכנית Market), `sustainable-withdrawals` (שיעור "עדיין משלם", הסכום בר-הקיימא, סדר החודשים, מניפת ההכנסה, עומק הראיות). הסימונים מרחיבים את הטבלה של ADR 0025 בלי להשתמש מחדש באף אות.
  - כל דוגמה מעוגנת דרך המנוע (`test_learn_examples.py`): מיליון בחצי עלות שמחזיק 87 חודשים, אותו דבר עם דירה שנמכרת כשהחשבון נגמר, שתי מנות מול מנה אחת, הסכום בר-הקיימא של שני עולמות, ושני חודשים בשני הסדרים.
  - תרחיש שמור: שדה `withdraw` לשתי האפשרויות, נקרא שדה-שדה. הגרסה נשארת 1, ולכן תרחישים ישנים נטענים בלי לגעת בהגדרות שעל המסך.
  - הלשונית: קישור לימוד מתחת לכל סעיף; הדירה והמחקרים מתקפלים (`PlannerFold`), והסיכום שלהם אומר מה ירוץ; המחקר שנלחץ מופיע לפני התוכנית; בכל בלוק התשובה, אחר כך הטבלאות, אחר כך הגרפים, וה-CSV בסוף; התוצאות נשמרות במעבר בין A ל-B ומציינות לאיזו אפשרות הן שייכות.
- סקירת ux-audit (הסקיל עצמו, ב-960 וב-1280 מול `.ux-profile.md`): שני כשלים בשער הקשה ושניים בסקילי התחום, וכולם תוקנו. טבלאות התוצאות קיבלו מסגרת (משטח L1) עם גלילה רוחבית (ב-960 טבלה נחתכה); נוסף רווח בין שתי שורות שדות; שתי התוויות בהיסטוגרמה כבר לא עולות זו על זו. נמדד בדפדפן: אין גלילה רוחבית לדף, אין יעד לחיצה מתחת ל-28 פיקסלים, תאי טבלה 13 פיקסלים, טבעת פוקוס על ה-summary, והפוקוס חוזר לקישור אחרי סגירת מגירת הלימוד. לא תוקן ונרשם ל-K4: טקסט בגרפי SVG של ה-Planner מוקטן יחד עם הגרף, וב-960 הוא נראה כ-8 פיקסלים.
- בדיקות:
  - הבדיקות נכנסו לפני הקוד: תרחיש שמור (`3bec76f`), דפים ודוגמאות (`397a776`), הלשונית ו-E2E (`0664c16`).
  - טעות בבדיקה שלי שתוקנה: ב-E2E לחצתי על קישור שנמצא בתוך סעיף מקופל, וחיפשתי כותרת h1 במגירה שבה הכותרת היא h2.
- צינור הניקוי של J3:
  - ‏ponytail (הסקיל): הסרת בדיקה כפולה בקורא התרחיש.
  - ‏code-review ברמת high על `3ceb1eb..HEAD` מצא שישה ממצאים, וכולם תוקנו:
    - אחרי מעבר בין אפשרויות, התוצאות של האפשרות הקודמת נשארו בלי שם. עכשיו הן מציינות לאיזו אפשרות הן שייכות.
    - כששני הסימונים בהיסטוגרמה קרובים לקצה, תווית יכלה לצאת מהגרף. עכשיו הן יוצאות החוצה רק כשהן נכנסות, ואחרת בשתי שורות.
    - סעיף הדירה לא נפתח כשעוברים לאפשרות שיש לה דירה.
    - שדה `withdraw` פגום בתרחיש שמור איפס את שתי האפשרויות לברירת המחדל. עכשיו הוא נחשב חסר.
    - טבלה רחבה בתוך חלונית גלילה יצאה מהמסגרת שלה.
    - הערת תיעוד מיושנת על `applyScenario`.
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- אחרי הצינור, על העץ הסופי, בריצה רציפה בלי עריכות: ‏backend ‏3237 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏636, ו-48 בדיקות E2E.

### 2026-11-27 — אישור J3: Phase J סגור
- המשתמש אישר את J3 ("זה נראה טוב"). ה-CI ירוק בשלושת ה-jobs, כולל Windows (ריצה 186, `4c94ef4`).
- הבא: ‏Phase K, החל מ-K0. לפניו שלוש שאלות: איך עורכים הגדרה של סימול סינתטי, האם עריכה משנה אותו במקום או יוצרת סימול חדש, וברירות המחדל של צורת הנר ב-K2.

### 2026-11-27 — תשובות המשתמש לפני K0
- כל ההחלטות רשומות ב-`docs/ROADMAP.md` תחת "Decided by the user before K0". בקצרה:
  - בלי מסמך תוכנית ל-Phase K: מתחילים ישר ב-K0. הסוג הראשון הוא תרחישי המעבדה.
  - עריכה בדיאלוג, מהחיפוש, מעיפרון ב-legend ומהתפריט הימני ב-watchlist. העריכה היא במקום, עם אזהרה על מה שמצביע על הסימול וכפתור "Save as copy".
  - שם: קידומת קבועה `SYN:` וחלק שהמשתמש בוחר (A–Z, ספרות, `.`, `-`, `_`, באורך 1–12, מתחיל באות). הסיבה: ה-Planner מקבל כל טיקר של Yahoo, ושם בלי קידומת היה מסתיר טיקר אמיתי.
  - תאריך התחלה קבוע, מחיר ראשון ואורך (100–10,000, ברירת מחדל 2,500). הנר האחרון לא אחרי היום.
  - גם 1h ו-4h: הנרות השעתיים הם הבסיס (שעות מניה אמריקאית), והיומי נבנה מהם. דקות מושבתות. המעבדה לא משתנה.
  - מטבע USD או ILS, ברירת מחדל ILS.
  - מחיקה עם אישור: יוצא מה-watchlists, הציורים נמחקים, layout נפתח על AAPL, ותרחיש Planner מציג שגיאה.
  - סימון: קידומת, תגית "SYN" ו-watermark "Synthetic" על הגרף.
  - הוספה ל-watchlist ידנית. נפח מהתרחיש, בלי cache, בלי סטטוס שוק, ה-collector מדלג, ועד 100 הגדרות.

### 2026-11-27 — ‏K0: המסגרת של הסימולים הסינתטיים (‏ADR 0031)
- **מה נבנה ב-backend:**
  - ‏`app/models/synthetic.py`: הגדרה (`ScenarioDefinition`) עם שם בסגנון טיקר אחרי `SYN:`, שם מלא, תרחיש, seed, תאריך ומחיר ראשון, אורך (100–10,000) ומטבע (ILS כברירת מחדל). הנר האחרון לא יכול להיות אחרי היום.
  - ‏`app/data/synthetic.py`: מחולל שעתי. לכל יום יש שורה משלו של הגרלות. ה-close וה-open היומיים הולכים לפי הנוסחה היומית של התרחיש מהמעבדה, ושבעת הנרות השעתיים (09:30–16:00 ניו יורק) נעים מה-open ל-close לאורך Brownian bridge. הנר היומי הוא הצבירה של השעות. המעבדה עצמה לא השתנתה.
  - ‏`app/data/providers/synthetic.py` ו-`BarService`: סימול סינתטי הולך ישר ל-provider, בלי cache, גם במצב `OFFLINE=1`. ‏1h הוא הבסיס, ‏4h נבנה ממנו, ‏1D הוא הצבירה, ו-1W ו-1M נבנים מה-1D. דקות מחזירות 422.
  - ‏`app/storage/synthetic.py`: טבלה `synthetic` ב-`app.db` ואינדקס בזיכרון, עד 100 הגדרות. ‏`Universe.with_extra` גורם לכל `resolve` ולכל `search` לראות את הסימולים הסינתטיים, ו-`Universe.symbols` נשאר רק ה-universe המקורי, כך שה-watchlist של ברירת המחדל לא משתנה.
  - ‏`/api/synthetic`: רשימה, קריאה, שמירה במקום עם revision, ‏`references` (‏layouts, השוואות, watchlists, ציורים ותרחישי Planner), ומחיקה שמנקה קודם את ה-watchlists ואת הציורים. ה-Planner מודיע כשסימול סינתטי נמחק.
- **מה נבנה ב-frontend:**
  - ‏`SyntheticSymbolDialog`: יצירה, עריכה במקום עם רשימה של מה שמצביע על הסימול, "Save as copy…" ו-"Delete…". תאריך ההתחלה ממולא מראש כך שהסדרה מסתיימת ביום המסחר האחרון לפני היום.
  - נקודות הכניסה: כפתורים בתחתית החיפוש ("New synthetic symbol…" ו-"Edit …"), עיפרון ב-legend, ותפריט ימני ב-watchlist (‏Edit ו-Delete).
  - תגית "SYN" ב-watchlist, בחיפוש, ב-legend, ב-Compare ובכרטיס הסימול. "Synthetic" נכתב על הגרף בלי קשר להגדרת ה-watermark. אין סטטוס שוק, וה-tape של Market pulse לא כולל סימולים סינתטיים.
  - תפריט הדקות מושבת בסימול סינתטי, וגרף שעומד על אינטרוול של דקות עובר ל-1h.
- **בדיקות:**
  - ‏backend: ‏golden model בלולאה סקלרית לכל שמונת התרחישים (`rtol=1e-9`); היומי שווה בדיוק לצבירה של השעות; 09:30 ניו יורק בשני מעברי השעון; property tests (תקינות, דטרמיניזם, מחיר ראשון שרק מכפיל); ‏prefix רק בתרחישים בלי מעבר באמצע; ‏replay; ‏28 בדיקות API; ה-collector מדלג.
  - ‏frontend: בדיקות לדיאלוג, לטופס, לחיפוש, לתפריט הדקות ול-watermark; ‏E2E מלא: יצירה, גרף, watchlist, רענון, עריכה ומחיקה.
- **לא נכלל (מתוכנן):** ‏K1 עד K3 (דירות, פרמטרי, מעורבב) ו-K4 (השלמות).
- **צינור הניקוי:**
  - ‏ponytail (‏full): נמחק שדה `lastDate` שלא היה בשימוש בצד הלקוח. שאר הקוד כבר מינימלי.
  - ‏code-review (‏high, ‏`5414be0..HEAD`): עשרה ממצאים, וכולם תוקנו:
    - הפקדה מתוזמנת ב-Planner על סימול סינתטי נכשלה ב-422 (דקות) ועכשיו קוראת מה-1h.
    - עריכה שנייה התחילה מהגדרה ישנה מה-cache (‏`gcTime: 0`).
    - תאריך התחלה לפני 1970 התקבל בלי נרות: עכשיו 1970-01-01 לפחות.
    - אישור מחיקה אמר "Nothing points at it" בזמן טעינה או אחרי שגיאה: עכשיו Delete מושבת עד שהרשימה מגיעה, ושגיאה נאמרת.
    - סימול סינתטי בהשוואה על גרף דקות הוצג ריק: עכשיו "no minute bars", בלי בקשה.
    - מחיקה ומחיקת ציורים לא היו אטומיות מול עריכה במקביל: הניקוי רץ תחת הנעילה אחרי בדיקת ה-revision.
    - סדרה שמסתיימת היום הגישה נרות שעתיים מהעתיד: הנר האחרון חייב להיות לפני היום.
    - כל poll של מחירים יצר את כל הסדרה מחדש: memo בזיכרון לפי ההגדרה כולה (‏JSON), כך שעריכה עדיין חלה מיד.
    - שדה Bars ענק הקפיא את הדיאלוג: חישוב התאריכים רץ רק בטווח החוקי.
    - שני רכיבים בקובץ אחד: הטופס עבר ל-`SyntheticForm.tsx` (וקובץ הבדיקות ל-`syntheticChecks.ts`, בלי התנגשות שמות באותיות).
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- אחרי סקירה נוספת (advisor): ה-watchlist נחתך כשנוסף סימול סינתטי ארוך (עמודת Chg% יצאה מהפאנל). עכשיו השם מוצג בלי הקידומת, מקוצר לרוחב העמודה, והתגית מתחת לו; אריח ה-heatmap מקצר את התווית. נוספו בדיקות: ‏`BarService` במצב online לא פונה ל-provider של השוק, המערכים המשותפים של ה-memo נעולים לכתיבה, וב-E2E: העמודות נשארות בפאנל, עריכת watchlist אחרי מחיקה, ו-layout על סימול שנמחק נפתח על AAPL.

### 2026-11-27 — אישור K0 והחלטות לפני K1
- המשתמש אישר את K0. ה-CI על `a49e696` ירוק בכל ה-jobs, כולל Windows.
- החלטות לפני K1 (ב-ROADMAP): שדה סיבתיות (אינטרפולציה כברירת מחדל, או סיבתי עם איחור פרסום מונח, חודשיים כברירת מחדל); רעש 0.2% ליום; ימים שני עד שישי; מחיר ראשון לבחירה (100); הארצי ושש המחוזות; גם 1h ו-4h מומצאים; דף לימוד שמקושר מהדיאלוג.
- ל-K2 המשתמש ביקש בחירה של משפחת התפלגות לתשואה היומית: נורמלית, ‏Student-t, אחידה, ‏Laplace ועם צידות. התוחלת וסטיית התקן השנתיות נשמרות בכל אחת מהן.

### 2026-11-27 — ‏K1: מחירי הדירות כסימול (‏ADR 0032)
- **מה נבנה ב-backend:**
  - ההגדרה היא union לפי `kind`: ‏`scenario` (K0) או `dwelling`. בסיס משותף לשם, לשם המלא, ל-seed ולמחיר הראשון. הגדרות K0 השמורות נקראות כמו קודם.
  - ‏`dwelling`: סדרה (הארצית מ-1994, או אחד משישה מחוזות מ-2017-10), רעש באחוזים ליום (0.2 כברירת מחדל), סיבתיות (`causal`) ואיחור פרסום (`lag_months`, ‏2 כברירת מחדל). מחירים בשקלים, בלי volume.
  - המחולל: הערך הראשון של המדד הוא המחיר הראשון. בין עוגנים הלוגריתם של ה-close עובר בקו ישר, ועליו Brownian bridge שמתאפס בכל עוגן. במצב אינטרפולציה העוגנים הם תאריכי החודשים (הסדרה מסתכלת קדימה). במצב סיבתי העוגנים הם תאריכי הפרסום המונחים, כל ערך מוחזק עד הבא, ואין נר מהיום והלאה. לכל מקטע הגרלות משלו, ולכן חודש חדש לא משנה נרות קודמים.
  - השעות והצבירה של K0 יצאו לפונקציות משותפות. ה-provider קורא את המדד מ-`MacroService`, ומפתח ה-memo כולל את ערכי המדד (ואת היום, במצב סיבתי).
- **מה נבנה ב-frontend:** בורר "Kind" בדיאלוג, ושדות לכל סוג: מדד, רעש, "Between months" (אינטרפולציה או סיבתי) ואיחור פרסום. דף הלימוד נפתח בתוך הדיאלוג, וכפתור "Back to the form" שומר את מה שהוקלד, כי המודל מכסה את מגירת הלימוד.
- **דף לימוד:** `docs/indicators/synthetic-symbols.md` (דף מושג במבנה של דפי ה-Planner): הנוסחאות של שני הסוגים, הגשר, דוגמה מחושבת שנבדקת מול המחולל, ומגבלות (רק ה-close נושא מידע, המדד מוחלק, אין שכר דירה, lookahead באינטרפולציה).
- **בדיקות:** ‏golden model בלולאה סקלרית (‏`rtol=1e-9`) לארצי ולשני מחוזות; כל עוגן נוחת בדיוק על המדד; שונות הגשר מול הנוסחה על 600 seeds; סיבתיות: ערך לא משנה אף נר לפני הפרסום שלו; חודש חדש לא משנה נרות קודמים; properties; ‏API (‏1D, ‏1h ו-4h, סיבתי שמסתיים אתמול, מחוז, עריכה בין סוגים, 422, ‏Planner); בדיקות דיאלוג; ‏E2E לסימול דירות.
- **צינור הניקוי:**
  - ‏ponytail (‏full): אין מה לקצץ. ה-union, המחולל של הסוג החדש והשדות בדיאלוג נחוצים כולם.
  - ‏code-review (‏high, ‏`bae64a4..HEAD`): שבעה ממצאים, וכולם תוקנו:
    - קישור לדף לימוד אחר מתוך הדף שבדיאלוג נפתח מאחורי המודל: עכשיו הוא מוחלף בתוך הדיאלוג (`LearnNavigation`).
    - הערך האחרון של המדד לא הגיע לגרף כשתאריך החודש שלו נפל בסוף שבוע: הזמן רץ עכשיו בימי עבודה, ועוגן בסוף שבוע נוחת ביום העבודה הבא, כך שכל ערך של המדד הוא close.
    - מדד ישן (רענון שנכשל) הוצג כטרי: הדגל והאזהרות עוברים עכשיו לנרות.
    - ה-open של היום הראשון לא התאים ל-docstring: עכשיו הוא שווה ל-close.
    - בקשה בלי `kind` נדחתה: עכשיו היא תרחיש מעבדה, כמו ב-K0.
    - ה-provider קרא את "היום" מסוף החלון: עכשיו מהשעון שלו.
    - טענה לא מדויקת במצב סיבתי: ערך שמגיע אחרי הפרסום המונח משכתב את הנרות מאז. תוקן ב-ADR, בדף הלימוד וברמז בדיאלוג.
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- אחרי הצינור, בריצה מלאה: ‏backend ‏3,349 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏675, ו-50 בדיקות E2E.

### 2026-11-27 — אישור K1 והחלטות לפני K2
- המשתמש אישר את K1. ה-CI על `c3836d9` ירוק בכל ה-jobs, כולל Windows.
- ההחלטות לפני K2 (ב-ROADMAP):
  - ‏μ היא תוחלת התשואה הפשוטה השנתית.
  - דיוק הוא שדה: בהתפלגות (ברירת מחדל) או מדויק במסלול.
  - ההתפלגות עם הצידות היא skew-normal בלבד.
  - פרמטרים נוספים: זיכרון (AR(1)), קפיצות (Merton) ואשכולות תנודתיות (GARCH(1,1)). פער הלילה והטווח נשארים כמו ב-K0.
  - תצוגה מקדימה בדיאלוג: היסטוגרמה מול הצפיפות, ומתחתיה התוחלת, סטיית התקן, הצידות והקורטוזיס שיצאו בפועל.
  - הנוסחאות בפרק חדש בדף `synthetic-symbols`.
  - השעות כמו ב-K0.
  - ברירות מחדל: ‏μ 7%, ‏σ 18%, נורמלית.

### 2026-11-27 — ‏K2: סימול פרמטרי עם בחירת התפלגות (‏ADR 0033)
- **מה נבנה ב-backend:**
  - סוג שלישי ב-union: ‏`parametric`. השדות: תוחלת שנתית (`mean_pct`), תנודתיות שנתית (`vol_pct`), התפלגות (normal, ‏Student-t, ‏uniform, ‏Laplace, ‏skew-normal), ‏`df`, ‏`skew`, ‏`exact`, וזיכרון, קפיצות ו-GARCH. שני כללים בין שדות: ‏α + β < 1, ושונות הקפיצות קטנה מ-σ².
  - ‏`app/data/synthetic_returns.py`: הזעזועים של כל משפחה מתוקננים לתוחלת 0 ושונות 1; הדיפוזיה (GARCH מהשונות ארוכת הטווח, ‏AR(1) מעליה); קפיצות Merton מפוצות; התוחלת היומית m כך ש-(1+m)^N = 1+μ, עם תיקון לזיכרון. ‏N = 365.25 × 5/7 ימי מסחר בשנה ממוצעת.
  - מצב Exact: כל המסלול מוזז ומוכפל כך שהתוחלת וסטיית התקן שלו עצמו הן היעדים. רצפה: ירידה של 99% ביום לכל היותר, מופעלת אחרונה.
  - הנרות: השעות של K0, עם סטיית התקן של הדיפוזיה של היום; הקפיצה נכנסת ל-open (פער); ה-volume גדל עם תנועת היום.
  - ‏`POST /api/synthetic/preview`: היסטוגרמה של התשואות היומיות שהוגרלו, צפיפות המשפחה כספירות צפויות, והמספרים שיצאו מול המבוקשים. לא נשמר כלום.
- **מה נבנה ב-frontend:** סוג "Statistics (parametric)" בדיאלוג: היעדים, ההתפלגות (עם השדה שלה בלבד: ‏ν ל-t, ‏α ל-skew-normal), ‏Exact, השכבות (מקופלות כשכולן כבויות), ותצוגה מקדימה שמתעדכנת 300ms אחרי השינוי האחרון (`ParametricFields.tsx`, ‏`ReturnPreview.tsx`, ‏`DistributionChart` עם עקומה משלו). האורך, התאריך הראשון והמטבע משותפים לתרחיש המעבדה. הטופס בודק את כל הכללים בעצמו (`noValidate`).
- **דף לימוד:** פרק חדש ב-`synthetic-symbols`: המשפחות (צפיפות, צידות, קורטוזיס), השכבות, איך μ ו-σ נשמרים, ‏Exact והרצפה, ודוגמה מחושבת שנבדקת ב-backend.
- **בדיקות:** מומנטים של כל משפחה; צפיפות מתוקננת; ‏golden model בלולאה סקלרית (‏`rtol=1e-9`) על שמונה צירופי שכבות; כיול μ ו-σ ב-Monte Carlo (סבולות כתובות), גם על שנים קלנדריות של הנרות; ‏Exact עד 1e-12; הרצפה; יציבות prefix; נרות תקינים; ‏API; בדיקות דיאלוג; ‏E2E.
- **צינור הניקוי:**
  - ‏ponytail (‏full): שני קיצוצים בצד הלקוח. `blankDated` חזרה לתוך `blankScenario`, ו-`ParametricFields` ו-`ReturnPreview` מקבלים את ההגדרה עצמה במקום seed, אורך ובעיה בנפרד (20 שורות פחות).
  - ‏code-review (‏high, ‏`e46adfb..HEAD`): שבעה ממצאים, וכולם תוקנו:
    - קטע השכבות נסגר באמצע הקלדה (כשמחקו ערך של שכבה כדי להקליד חדש): עכשיו רק המשתמש פותח וסוגר אותו.
    - הנרות היומיים של סימול פרמטרי נבנו מחדש בכל בקשה: עכשיו יש להם memo, כמו לתרחישים.
    - שדה מוסתר (‏ν או α) עם ערך לא תקין חסם את השמירה: כשמחליפים משפחה הוא חוזר לברירת המחדל.
    - הצידות של t עם ν ≤ 3 הוצגה כ-0, אבל היא לא קיימת: עכשיו null, ובתצוגה "none".
    - במצב Exact הפער ב-open השתמש בקפיצה לפני הסקיילינג: עכשיו הקפיצה וסטיית התקן של הפתילים מוכפלות באותו פקטור כמו התשואות.
    - שורה ב-README עוד אמרה שהסימול הפרמטרי ב-Roadmap: עכשיו היא על K3 בלבד.
    - שורות ב-HANDOFF שהתחילו ב-inline code בלי RLM: תוקנו.
  - ‏simplify לא הורץ: אין כפילות ששווה להסיר.
- אחרי הצינור, בריצה מלאה: ‏backend ‏3,407 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏693, ‏build, ו-51 בדיקות E2E.
- **אחרי ייעוץ:** הודעת השגיאה של הטופס (למשל שם ריק) נוצרה מתחת לקצה החלון בטופס הפרמטרי הארוך, כך שהלחיצה על "Create symbol" נראתה כאילו לא עשתה כלום. עכשיו השגיאה והאזהרה נמצאות בתחתית הדביקה, יחד עם הכפתורים, בכל הסוגים. בדיקת E2E מוודאת שהשגיאה בתוך החלון (`toBeInViewport`). בנוסף: ה-docstring ודף הלימוד אומרים ש-Exact מכפיל גם את הפער ב-open ואת הפתילים, ויש בדיקה לצידות שאינה קיימת ("none").

### 2026-11-28 — אישור K2 והחלטות לפני K3
- המשתמש אישר את K2. ה-CI על `d5bd7a0` ירוק בכל ה-jobs, כולל Windows.
- ההחלטות לפני K3 (ב-ROADMAP):
  - בלוקים לפי אורך בימי מסחר (21 כברירת מחדל), ותמורה בלבד: כל בלוק פעם אחת בדיוק.
  - טווח לבחירה וקפוא: תאריך ראשון ואחרון נשמרים בהגדרה, והעותק לא משתנה מעצמו.
  - התאריכים של המקור, כדי שב-Compare העותק והמקור יתיישרו נר מול נר.
  - שעות 1h ו-4h מומצאות, שנוחתות בדיוק על ה-open, ה-high, ה-low וה-close היומיים האמיתיים.
  - העותק מתחיל במחיר הראשון של המקור; רק נרות שלמים; מחירים מותאמים לדיבידנדים.
  - בדיאלוג: גרף קטן של המקור מול העותק, ומדדי רצף (תשואה כוללת, ירידה מקסימלית, השנה הגרועה, רצף הימים היורדים הארוך).
  - רק סימולים של שוק כמקור; אחרי היצירה העותק נפתח עם המקור ב-Compare; פרק חדש בדף הלימוד עם דוגמה מחושבת.

### 2026-11-28 — ‏K3: עותק מעורבב של סימול אמיתי (‏ADR 0034)
- **מה נבנה ב-backend:**
  - סוג רביעי ב-union: ‏`shuffle`. השדות: מקור (סימול של שוק בלבד), תאריך ראשון ואחרון, אורך בלוק בימים (21) ו-seed. המחיר הראשון יצא מהבסיס המשותף ל-mixin של שלושת הסוגים האחרים, כי לעותק אין מחיר משלו. המטבע, ה-volume ומספר הספרות מועתקים מהמקור בשמירה.
  - ‏`app/data/synthetic_shuffle.py`: כל נר מהשני והלאה נשמר כיחסים ל-close של אתמול; הנרות נחתכים לבלוקים לפי הסדר, והבלוקים עוברים תמורה (אף פעם לא הסדר המקורי); העותק נבנה מחדש מהנר הראשון של המקור, על התאריכים שלו. לכן הנר הראשון, ה-close האחרון, התשואה הכוללת ואוסף הימים זהים, ורק הסדר משתנה.
  - שעות שנוחתות בדיוק על הנר היומי האמיתי: גשר מה-open ל-close בתוך הטווח, שעה אחת נוגעת ב-high ושעה אחת ב-low.
  - ה-provider קורא את המקור דרך `BarService` (ה-cache והרענון שלו) ומעביר את דגל ה-stale. ה-memo לפי ההגדרה ותקציר SHA-256 של נתוני המקור.
  - ‏`POST /api/synthetic/shuffle/preview`: הטווח (ברירת מחדל: כל ההיסטוריה מ-1970 עד הנר האחרון לפני היום), נקודות לגרף, ומדדי רצף לשני המסלולים.
- **מה נבנה ב-frontend:** הסוג "Shuffled copy of a symbol" בדיאלוג (`ShuffleFields.tsx`, ‏`ShufflePreview.tsx`). בחירת מקור ממלאת את הטווח; גרף לוגריתמי של המקור מול העותק וטבלת מדדים; בלי שדה מחיר ראשון. אחרי היצירה העותק נפתח עם המקור ב-Compare.
- **דף לימוד:** פרק חדש ב-`synthetic-symbols`: היחסים, הבלוקים, הבנייה מחדש, מה נשמר ומה משתנה, השעות, ודוגמה מחושבת (‏100, 120, 108, 86.4, 108 בשני בלוקים) שנבדקת ב-backend.
- **בדיקות:** תמורה של בלוקים שלמים ואף פעם לא הזהות; ‏golden model בלולאה סקלרית (‏`rtol=1e-12`); מה שתמורה שומרת; רמה שעוקבת אחרי ההתאמה; שעות שנוחתות על הנר (ימי קצה ו-properties); בדיקות טווח; מדדי רצף על וקטור ידני; ‏stale דרך ה-provider; ‏API על נתוני ה-E2E; בדיקות דיאלוג; ‏E2E.
- **צינור הניקוי:**
  - ‏ponytail (‏full): שלושה קיצוצים. `today()` אחד לטופס ולשדות העותק (במקום שניים), ‏`ts_to_date` הקיים במקום פונקציית עזר חדשה ב-API, ופונקציית `numbers` אחת במקום שתיים בפענוח התשובות.
  - ‏code-review (‏high, ‏`9da20c4..HEAD`): עשרה ממצאים, וכולם תוקנו:
    - נר של המקור שה-open או ה-close שלו חורגים מהטווח בתוך סבולת ה-validator נתן שעות לא תקינות: עכשיו ה-high וה-low מורחבים אליהם.
    - כשרשימת ה-Compare הייתה מלאה, המקור לא נוסף אחרי היצירה: עכשיו, רק כשהרשימה מלאה, הקו הוותיק ביותר יורד כדי לפנות מקום.
    - עם ADJ כבוי, המקור והעותק לא הסתיימו באותו מחיר: עכשיו ה-ADJ נדלק כשהעותק נפתח, וזה כתוב ברמז.
    - ‏`last_date` של עותק יכול היה להיות סוף שבוע: עכשיו הטווח נשמר על הנר הראשון והאחרון שבו.
    - התצוגה המקדימה קיבלה טווח שהשמירה דוחה: עכשיו אותן בדיקות (מ-1970, לפני היום).
    - מקור שנשמר לפי שם תצוגה (`SPX`) לא הוצג בדיאלוג: עכשיו נשמר הסימול של ה-universe (`^GSPC`).
    - שגיאה של מקור שנבחר קודם הוצגה אחרי שבחרו מקור אחר: עכשיו תשובה לבחירה ישנה נזרקת.
    - כל בקשה קראה את נתוני המקור פעמיים: עכשיו `generate` אחד מחזיר את הנרות ואת דגל ה-stale מקריאה אחת (גם למדד הדירות).
    - מקור שנסחר בסופי שבוע: התאריכים שלו נשמרים, והשעות מסומנות 09:30–16:00 ניו יורק. זה מתועד בדף הלימוד וב-docstring.
    - ל-`measures` לא היה docstring עם נוסחאות, ו-`block_order` תואר לא נכון: תוקן.
  - ‏simplify לא הורץ: הכפילות היחידה (`numbers`) הוסרה כבר ב-ponytail.
- **בדיקת E2E לא יציבה (קיימת מלפני הסבב):** ‏`U3: compare` (‏`structure.spec.ts`): לפעמים הסרת MSFT מה-Compare אחרי reload לא נקלטת. בהרצות בודדות היא נכשלה 3 פעמים מתוך 9 על HEAD ו-0 מתוך 5 לפני הסבב. במדידה מסודרת (‏`--repeat-each 15`, אחת אחרי השנייה) היא נכשלה פעם אחת מתוך 15 גם על HEAD וגם על `9da20c4`, כלומר באותו קצב. אין בה קוד של K3. כדאי לתקן את המרוץ בסבב השלמות (K4).
- אחרי הצינור, בריצה מלאה: ‏backend ‏3,447 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏705, ו-52 בדיקות E2E.
- **אחרי ייעוץ:** התצוגה המקדימה לא משתמשת עוד ב-memo של הנרות (כל ניסיון בדיאלוג היה תופס בו מקום); בדיקה למקור עם תאריכי ראשון עד חמישי (כמו `^TA125.TA`) ב-1h, ‏4h ו-1W.

### 2026-11-28 — ‏K3: עותק בלי נתוני מקור (בקשת המשתמש)
- **הבקשה:** במקום שגיאה כשאין נתונים למקור, להציג ערך של 100 ולהזהיר שנתוני המקור לא נמשכו. ההחלטות (בדיאלוג שאלות): קו שטוח ב-100 על כל הטווח, אזהרה בשורת המצב של הגרף, ויצירה של עותק חדש עדיין דורשת נתונים.
- **מה נבנה:** כשקריאת המקור נכשלת (אין נתונים ואין cache, הסימול לא ב-universe, או פחות מדי נרות בטווח), ה-provider מחזיר נר ב-100 בכל יום חול בטווח, בלי volume, מסומן stale, עם האזהרה "No data for SOURCE: a flat placeholder at 100 until it can be fetched (הסיבה)". שורת המצב בגרף מציגה לסימול סינתטי את האזהרה שלו (בלי הסיבה שבסוגריים), ולסימול שוק נשאר "Cached data (refresh failed)". כשהנתונים חוזרים, העותק האמיתי חוזר מעצמו.
- **בדיקות:** ‏provider (אין נתונים, סימול שנעלם, מעט מדי נרות), ‏API (עותק שמור של סימול בלי fixtures נטען שטוח עם אזהרה; יצירה שלו נדחית ב-503), ‏Vitest לשורת המצב.
- **‏code-review (‏high, ‏`7691bc1..HEAD`):** שישה ממצאים, וכולם תוקנו (‏ponytail: אין מה לקצץ; ‏simplify לא הורץ, אין כפילות):
  - (חשוב) תוכנית ב-Planner עם עותק כזה הייתה מחושבת בשקט על קו שטוח: עכשיו ה-Planner מסרב לנכס כזה ומציג את האזהרה (422).
  - כל סימול סינתטי עם נתונים ישנים הציג את האזהרה הגולמית שלו בשורת המצב: עכשיו רק קו חלופי (לפי `PLACEHOLDER_PREFIX`), והשאר נשארים עם "Cached data (refresh failed)".
  - האזהרה אמרה תמיד "until it can be fetched", גם כשזה לא יקרה: עכשיו לפי הסיבה. כשהמקור יצא מה-universe או כשאין מספיק נרות בטווח, היא אומרת "it cannot be rebuilt", כלומר צריך לערוך או למחוק את העותק.
  - ‏`ValueError` נתפס סביב קוד רחב מדי: עכשיו רק סביב בדיקות הטווח.
  - הקו החלופי לא כלל תאריך ראשון או אחרון שנופלים ביום ראשון (מקור שנסחר ראשון עד חמישי): עכשיו הוא כולל אותם תמיד.
  - ה-volume ריק בזמן קו חלופי, אבל `has_volume` נשאר של המקור: תועד ב-ADR.
- אחרי התיקונים, בריצה מלאה: ‏backend ‏3,451 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏706, ו-52 בדיקות E2E.

### 2026-11-28 — אישור K3 והחלטות לפני K4
- המשתמש אישר את K3 וביקש לממש את K4 בלי שאלות, ובכל החלטה לבחור באפשרות המומלצת. ההחלטות (ב-ROADMAP):
  - כל דירה נמכרת ב-"Sold on" שלה; ההשוואה נגמרת במכירה המאוחרת, והכסף ממכירה מוקדמת עובר לתמהיל של אותה אופציה עד הסוף.
  - טעינה של תרחיש שמור מריצה מחדש את ההשוואה הבסיסית.
  - גרף חדש של השווי הנקי של שתי האופציות לאורך התוכנית, חודש אחר חודש (גם לשני חשבונות שוק).
  - הטקסט בגרפי ה-Planner בגודל קבוע (הגרף מודד את הרוחב שלו).
  - תיקון בדיקת ה-E2E הלא יציבה `U3: compare`.
  - בדיקת עובדות המס מול מקורות רשמיים.
  - ההרצה על נתונים אמיתיים: מדריך מדויק להרצה במחשב של המשתמש (אי אפשר להריץ אותה מהענן).

### 2026-11-28 — ‏K4: השלמות פתוחות (‏ADR 0035)
- **מה נבנה:**
  - כל דירה בהשוואה נמכרת ב-"Sold on" שלה (שדה `sold_on` לכל אופציה). ההשוואה נגמרת במכירה המאוחרת, והכסף ממכירה מוקדמת עובר לחשבון של האופציה עד הסוף (כסף שלה, לא מהתקציב; מכירה עם חוב משולמת כחשבון חודשי והצד השני משווה). בקשה שכל המכירות בה ביום הסיום זהה לבקשה הישנה, ב-run, ‏study ו-simulate. דירות שנקנו בימים שונים בחודש עכשיו רצות.
  - טעינה של תרחיש שמור מריצה את ההשוואה הבסיסית (אחרי שהטפסים והטבלאות על המסך; הטעינה האחרונה גוברת).
  - גרף חדש: השווי הנקי של שתי האופציות לאורך התוכנית, עם CSV (אותה פונקציה של מדדי הסיכון במסלול).
  - הטקסט בששת גרפי ה-Planner בגודל אמיתי: הגרף מודד את הרוחב שלו (`useChartWidth`). ב-960px התווית 12px במקום כ-8.4px (בדיקת E2E).
  - תיקון הבדיקה הלא יציבה `U3: compare`: זה היה באג אמיתי. שינוי שהמשתמש עשה מיד אחרי reload נדרס כשה-layout השמור הגיע. עכשיו השינוי המקומי גובר ונשמר. ‏50 הרצות רצופות עברו.
  - עובדות מס: מס היסף (‏3% מעל ‏721,560 ₪ בשנה, ועוד ‏2% על הכנסה הונית) ותקרת הפטור על שכר דירה (‏5,654 ₪ לחודש) אומתו בלוח העזר של רשות המסים ל-2026. אין שינוי במספרים. ‏FIFO נשאר ממקורות משניים (חמישה שמסכימים): את נוסח תקנה 5 אי אפשר לקרוא מהענן.
- **מדריך: הרצה של Phase H על נתונים אמיתיים (במחשב שלך, ב-PowerShell משורש הריפו):**
  ‏1. `.\scripts\update.ps1` (משיכה של `main`).
  ‏2. `.\scripts\make-fixtures.ps1`: מוריד מ-Yahoo נרות יומיים ושעתיים לכל סימול ב-universe, בודק אותם, ועושה commit ו-push רק ל-`backend/fixtures` (כמה דקות; בפעם הראשונה ייתכן חלון התחברות ל-GitHub).
  ‏3. `cd backend; uv run python ..\scripts\make_macro_fixtures.py`: מוריד את סדרות בנק ישראל ל-`backend/fixtures/macro`. אחר כך `git add backend/fixtures/macro`, ‏commit ו-push.
  ‏4. `.\scripts\test.ps1`: עכשיו ירוצו גם בדיקות ה-fixtures שהיו מדולגות (‏`test_committed_fixtures`).
  ‏5. `.\scripts\dev.ps1 -Open`, ואז ב-Planner: השוואה בסיסית עם ערך וריביות היסטוריים, "Over history" ו-"Simulate". לשמור צילומי מסך ו-CSV של מה שנראה מוזר (אזהרות, מספרים קיצוניים, שגיאות), ולהעביר לסשן הבא.
- **בדיקות:** מנוע (מכירה מוקדמת, מכירה עם חוב, מכירה אחרי הסוף, מכירה מוקדמת בלי תמהיל), ‏API (שישה מקרים, כולל זהות לבקשה הישנה בשלוש נקודות הקצה ומסלולי שווי), ‏Vitest (הבקשה, הטעינה, הגרף, הסנכרון), ‏E2E (גודל הטקסט, הגרף החדש).
- **צינור הניקוי:**
  - ‏ponytail (‏full): כמעט אין מה לקצץ. ביטוי אחד פושט, ונוספה הערה למה הטעינה מכריחה render.
  - ‏code-review (‏high, ‏`9137e01..HEAD`): שמונה ממצאים, וכולם תוקנו:
    - (חשוב) טעינה בזמן שהשוואה, ריצה היסטורית או סימולציה עוד רצה הייתה מתחילה השוואה נוספת, והישנה הייתה דורסת את התוצאות. עכשיו הטעינה מחכה לסיום.
    - (חשוב) ה-term (חודשי היציאה, האופקים, מספר החלונות האפקטיבי) נלקח מהדירה הראשונה גם כשהשנייה נמכרת אחריה. עכשיו הוא של הדירה שנמכרת אחרונה, ובמכירה באותו יום של הראשונה, כך שבקשות ישנות לא משתנות.
    - (חשוב) אחרי מכירה מוקדמת, עלויות היציאה הופיעו כנפילה במסלול השווי, והגדילו את ה-drawdown רק לאופציה הזו. עכשיו הן מוחזרות למסלול, כמו לדירה שמוחזקת עד הסוף.
    - (חשוב) תרחישים שנשמרו לפני K4 עם שתי דירות היו משנים תוצאה בשקט, כי ה-"Sold on" של B התעלם עד עכשיו. תרחיש בגרסה 1 נקרא עכשיו עם התאריך של A ל-B, כמו שחושב אז. תרחישים נשמרים מעכשיו בגרסה 2.
    - (חשוב) בעמודה צרה השוליים הקבועים יכלו להפוך את הסקאלה. עכשיו הם קטנים כשצריך, ונשארים כ-120px לשרטוט.
    - גרף שהופיע לראשונה בלי figure לא נמדד: עכשיו callback ref.
    - ה-"deposited" של חשבון כלל את כסף המכירה המוקדמת: עכשיו הוא בשדה נפרד, `from_sale`.
    - ‏`sold_on` בלי דירה, או אחרי תאריך הסיום, התקבל בשקט: עכשיו 422, ותיאור `end` מדויק.
  - ‏simplify לא הורץ: הכפילות היחידה (שורות שמרחיקות את שמות הקווים בשני גרפים) קטנה מכדי להצדיק פונקציה משותפת.
- אחרי הצינור, בריצה מלאה: ‏backend ‏3,461 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏710, ‏build, ו-53 בדיקות E2E.

### 2026-11-28 — מחקר Alpaca ותוכנית Phase A
- המשתמש ביקש phase חדש של נתונים מ-Alpaca: מחקר לעומק, הסבר איך מקבלים נתונים מדויקים יותר, וחלוקה לסבבים. זה מחקר ותוכנית בלבד, בלי קוד, ולכן בלי צינור הניקוי.
- התיעוד הרשמי (`docs.alpaca.markets`) ושרתי הנתונים חסומים מהענן. העובדות אומתו בקוד של ה-SDK הרשמי `alpaca-py` (גרסה 0.45.0 מ-PyPI): ה-feeds, ה-timeframes (אין שניות), השרתים, ה-headers וסוגי ה-corporate actions. השאר הגיע מחיפוש, ומסומן במסמך לאימות ב-A0.
- הממצא המרכזי: חשבון paper-only מקבל לפי התנאים רק IEX, בורסה אחת עם כמה אחוזים מהמחזור (הערכה). בתוכנית Basic הנתונים המאוחדים (SIP) תמיד 15 דקות מאחור. עם IEX, ‏Alpaca עמוק יותר מ-Yahoo אבל פחות מדויק. עם SIP (חשבון live מאושר בתוכנית Basic להיסטוריה של יותר מ-15 דקות, או Algo Trader Plus ב-‏99 דולר לחודש) הוא גם עמוק וגם מדויק.
- נוצרו `docs/ALPACA_PLAN.md`, שורה ופרק חדשים ב-`docs/ROADMAP.md`, והפניה ב-`docs/PHASE4_PLAN.md` (שאלה 5).
- פתוח: תשע שאלות לפני A0 (במסמך). ‏K4 עדיין ממתין לאישור המשתמש.

### 2026-11-28 — אישור K4, ומיקוד ב-Phase A
- המשתמש אישר את K4. ‏**‏Phase K סגור.** פתוחים אצל המשתמש: ההרצה על נתונים אמיתיים, וקריאה של תקנה 5.
- המשתמש ביקש להתמקד ב-Phase A. קיבל רשימה של מה לבדוק בדשבורד של Alpaca, בדיקה ידנית ב-PowerShell (‏feed ‏iex מול sip, ‏2016 מול 10 הדקות האחרונות, בלי להדפיס מפתחות), ומה להחזיר (הפלט, סוג החשבון, התוכנית). ‏A0 מתחיל אחרי שהתוצאות יגיעו והשאלות ייענו.

### 2026-11-28 — סבבי B: הסבר, שאלות ותשובות
- המשתמש ביקש הסבר קצר על סבבי B0 עד B7, ואיזה מודל ו-effort מתאימים לכל סבב. ההמלצה: ‏Opus ב-xhigh לסבבים של נכונות מספרית (B1, ‏B4, ‏B7), ‏Opus ב-high ל-B0 ול-B2, ו-Sonnet לסבבי ה-M שמרחיבים תשתית (B3, ‏B5, ‏B6).
- תשובות המשתמש (נרשמו ב-`docs/PHASE4_PLAN.md`): גם rule builder וגם קבצי Python (תיקייה `strategies/` בריפו); תמיד long ו-short; מילוי ב-open של הנר הבא; קודם Position, אחריו Swing ו-Long-term, ובסוף Day; נתוני Day ממה שנאסף; המדד הראשון הוא רווח נטו (או תשואה שנתית נטו) אחרי עלויות; לתיק גם equal weight וגם risk parity, עם בחירה של רמת סיכון.
- **תקרת העסקאות:** ה-10 הוא רק ברירת מחדל ופרמטר. הפרופילים נבדלים בתקופה שעליה סופרים (יום, שבוע, חודש, שנה), ותקרה גבוהה יותר שמרוויחה יותר מחוץ למדגם מותרת (B4, ‏B7).
- **התנגשות (כניסת long וכניסת short על אותו נר):** המשתמש ביקש לבחור את הצד שמרוויח יותר ביחס לזמן (תשואה שנתית שקולה נטו). כדי שזה יישאר סיבתי, ההכרעה נעשית רק לפי עסקאות שנסגרו לפני הנר, וכל עוד אי אפשר להכריע לא נכנסים לאף צד. ב-B0 שני ה-signals נשמרים ומסומנים, וההכרעה עצמה נבנית במנוע ב-B1.

### 2026-11-28 — ‏B0: פרופילים, מודל אסטרטגיה ו-signals (‏ADR 0036)
- **‏Backend** (`app/backtest/`, `app/api/strategies.py`):
  - ‏`TraderProfile`: ארבעה פרופילים עם אינטרוולי החלטה (Day ‏5m או 15m, ‏Swing ‏1h, ‏Position ‏1D, ‏Long-term ‏1W או 1M), אינטרוולי הקשר ארוכים יותר, תקופת התקרה (יום, שבוע, חודש, שנה) וברירת המחדל שלה (10, 10, 10, 12). יש גם החזקה בלילה (Day: שטוח בסגירה). הדקות בלי כניסות לפני הסגירה ב-Day ייכנסו ב-B1, יחד עם המנוע שמשתמש בהן.
  - מסמך אסטרטגיה ב-`DocumentStore("strategies")`. סוג `rules`: עד 12 אינדיקטורים, וקבוצות כניסה ויציאה ל-long ול-short. כל קבוצה היא AND של תנאים, ובין הקבוצות יש OR. יש פילטרים שחוסמים רק כניסות, ויציאות (הצד השני, stop, ‏target ו-trailing באחוזים או ב-ATR, ‏time stop) שהמנוע יריץ ב-B1. סוג `python`: קובץ ב-`strategies/` עם הפרמטרים שלו. ‏`max_trades` הוא פרמטר (‏null = ברירת המחדל של הפרופיל).
  - אינטרוול הקשר בלי lookahead: ערך של שבוע מגיע רק לנר הראשון של השבוע הבא, ולא לנר האחרון של אותו שבוע (שישי של חג מזיז אותו). ‏1h ל-5m מגיע רק כשהשעה נגמרה.
  - ‏`POST /strategies/signals` מחשב על כל ההיסטוריה עד `until` (עד 20,000 נרות), כך שה-signal של נר לא תלוי במקום שבו מתחיל חלון. בנוסף: ‏`GET /strategy-profiles`, ‏`GET /strategies` (שמורות, דוגמאות וקבצי Python) ו-`GET/PUT/DELETE /strategies/{name}`.
  - אסטרטגיות Python: ‏`SPEC` ופונקציה `signals(bars, params, ind)`. ה-`ind` הוא ה-registry של האינדיקטורים, ועם `interval` הוא מחזיר אינטרוול הקשר. הנרות לקריאה בלבד, ויש טעינה מחדש לפי mtime. שגיאה מוחזרת כ-422 עם הקובץ והשורה. כל ריצה חוזרת על prefixes, ו-signal מוקדם שמשתנה כשנרות נוספים מגיעים נדחה (‏`strategy_lookahead`). **אין sandbox**: הקובץ רץ עם כל ההרשאות של ה-backend, וזה כתוב ב-ADR וב-`strategies/README.md`.
  - שתי דוגמאות Position (חציית SMA 20/50 עם מגמה שבועית, ו-RSI reversion מחוץ למגמה), ודוגמת Python: ‏`strategies/breakout_weekly_trend.py`.
- **‏Frontend:** טאב Strategy (אייקון מבחנה). הוא כולל בוחר פרופיל (הגרף עובר לאינטרוול ההחלטה), רשימת אסטרטגיות לפי פרופיל, הכללים במילים או הפרמטרים של הקובץ, ותקרת עסקאות. "Show signals on the chart" מציג על הגרף ‏▲ ירוק מתחת לנר לכניסת long, ‏▼ אדום מעל לכניסת short, עיגולים ליציאות וריבוע כתום להתנגשות, ומתחתיו טבלת ספירות. יש גם שמירה ומחיקה (עם אישור). ‏`ChartEngine.setSignals` ממזג את הסימונים עם ה-markers של האינדיקטורים.
- **בדיקות:**
  - ‏backend: ‏hand vectors (יישור שבוע עם חג, חודש מול שבוע, שעה מול 5m, יום מול שעה, ‏OR/AND, פילטרים, התנגשות); ‏golden model סקלרי ליישור; ‏properties של prefix על ה-signals ועל כל אופרנד (כולל הקשר שנבנה מה-prefix עצמו).
  - בדיקת מוטציה: דליפה של השבוע הנוכחי נתפסת בשלוש בדיקות ה-properties.
  - ‏Python: שלוש רמאויות נתפסות (‏t+1, ממוצע של כל ההיסטוריה, אקראיות), יחד עם קובץ שבור, תוצאה שגויה ונרות לקריאה בלבד. ‏API: ‏CRUD, ‏409, ‏422, ‏Swing על 1h, ו-`until`.
  - ‏Vitest: טקסט הכללים, ה-markers, ה-parsers, הפאנל, ‏ChartArea ו-ChartEngine. ‏E2E: ‏`e2e/strategy.spec.ts`.
- **צינור הניקוי:**
  - ‏ponytail (‏full): חמישה קיצוצים של קוד בלי צרכן. נמחקו `Signals.take`, הדקות בלי כניסות ב-Day (ייכנסו ב-B1 עם המנוע), ה-`warnings` בתגובת ה-signals (אף אחד לא הציג אותן), ‏`capText`, ושדות שה-parser קרא ואף רכיב לא השתמש בהם.
  - ‏code-review (‏high, ‏`94045c9..HEAD`): עשרה ממצאים, וכולם תוקנו:
    - (חשוב) אסטרטגיית Python שנשמרה איבדה את שדות הפרמטרים בטאב. עכשיו הקובץ נמצא לפי ה-module, ולא לפי המקור.
    - (חשוב) אסטרטגיה בשם `profiles` לא נפתחה, כי הנתיב `GET /strategies/profiles` תפס אותה. הפרופילים עברו ל-`/strategy-profiles`.
    - (חשוב) קובץ אסטרטגיה עם dataclass נכשל בטעינה. עכשיו הוא נרשם ב-`sys.modules` כמו כל import.
    - (חשוב) ה-docstring אמר שקבצים עם `_` הם עזרים, אבל אי אפשר לעשות להם import. הנוסח תוקן: קובץ עם `_` הוא טיוטה שלא מופיעה ברשימה.
    - (חשוב) ב-Long-term על נרות 1M, הקשר 1M נדחה. עכשיו הוא נחשב לנרות ההחלטה עצמם.
    - שגיאת נתונים בתוך `ind()` דווחה כשגיאה בקובץ של המשתמש. עכשיו היא חוזרת עם הסטטוס שלה.
    - הסדר של האינטרוולים נקבע לפי המיקום ב-enum, ושם 90m מופיע לפני 1h. עכשיו הוא לפי אורך הנר.
    - פרמטרים שלמים ותקרת העסקאות לא עוגלו, ו-0.3 הפך ל-0, ערך שה-backend דוחה. עכשיו הם מעוגלים, והתקרה לא יורדת מתחת ל-1.
    - הרכיב `Rules` הועבר לקובץ משלו (`StrategyRules.tsx`), לפי הכלל של רכיב אחד לקובץ.
    - צבע ההתנגשות היה hex קבוע. עכשיו הוא ה-token `--color-warning`, דרך ה-theme של הגרף.
  - ‏simplify לא הורץ: אחרי ponytail וה-review לא נשארה כפילות ששווה פונקציה משותפת. הפאנל ארוך בגלל הפיצ'רים שלו, לא בגלל חזרות.
- **ריצה מלאה אחרי הצינור:** ‏backend ‏3,526 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏718, כל 9 השערים של `test.sh`, ו-54 בדיקות E2E. ה-ResourceWarnings של SQLite בריצה עם coverage היו גם לפני הסבב (‏2,330 בבסיס).
- **פתוח:** דמו ואישור של B0. אחריו B1, מנוע ה-backtest: הכרעת ההתנגשות לפי העסקאות הסגורות, התקרה לפי תקופה, ‏session rules, והדקות בלי כניסות ב-Day.

### 2026-11-28 — אישור B0, ושאלות לפני B1
- המשתמש אישר את B0 וביקש לשאול את כל השאלות לפני B1. התשובות נרשמו ב-`docs/PHASE4_PLAN.md`:
  - **‏signal הפוך בזמן פוזיציה:** המשתמש ביקש לחשב את הרווח המקסימלי לפי חלון עתידי. הוסבר לו שבזמן ריצה זה lookahead, והוא בחר "מהעבר ועוד תקרת תאוריה". המנוע בוחר בין היפוך, סגירה והחזקה לפי מה שכל אחד מהם הרוויח לשנה נטו בחלון של H נרות אחרי signals הפוכים קודמים שהחלון שלהם נגמר. עד 5 חלונות הוא מתהפך. "תקרת התאוריה" (ההחלטות עם העתיד) מוצגת כמספר נפרד, ולא כתוצאה.
  - **התנגשות:** הכרעה לפי עסקאות סגורות, אחרי 5 עסקאות בכל צד.
  - **גודל:** ‏100% מההון, מצטבר. **עלות:** אחוז קבוע לכל מילוי, 0.05% כברירת מחדל. **ממשק:** טבלת תוצאות מינימלית. **‏Sharpe:** ריבית חסרת סיכון 0.

### 2026-11-28 — ‏B1: מנוע ה-backtest (‏ADR 0037)
- **‏Backend** (`app/backtest/engine.py`, `metrics.py`, `market.py`, `app/api/backtest.py`):
  - לולאה על הנרות, כ-7ms ל-25 שנה של נרות יומיים. מילוי ב-open של הנר הבא. ‏stop, ‏target ו-trailing בתוך הנר: ה-open קודם (gap מתמלא ב-open), ואם stop ו-target באותו נר ה-stop קודם. ה-trailing זז רק אחרי הנר. יש גם time stop.
  - תקרת העסקאות נספרת לכל תקופה של הפרופיל, וכניסה מעבר לתקרה נספרת בדוח. עלות לכל מילוי. כל ההון בכל עסקה. ‏short שמפסיד את כל ההון נסגר, והמסחר נעצר ("ruin").
  - ‏Day: שטוח ב-close של הנר שנגמר בשעת הסגירה (`cash_hours`), ובלי כניסות שהיו מתמלאות ב-15 הדקות האחרונות. ביום מקוצר שאינו ידוע מראש, פוזיציה שנשארה פתוחה נסגרת ב-open הראשון של ה-session הבא.
  - ההחלטות: היפוך, סגירה או החזקה לפי חלונות עבר, והתנגשות לפי עסקאות סגורות. ההחלטה עם העתיד היא תקרה בלבד.
  - מדדים נטו, ו-buy-and-hold על אותם נרות עם אותה עלות. ‏`POST /api/backtest`. החישוב של ה-signals משותף עם `/strategies/signals` (`evaluate`), והוא נעשה על כל ההיסטוריה.
  - לפרופילים נוספו `no_entry_last_minutes` ו-`reversal_window` (H: ‏12, ‏70, ‏20, ‏12).
- **‏Frontend:** חלק Backtest בטאב Strategy: הון, עלות לכל מילוי ו-Run. טבלה של האסטרטגיה מול buy-and-hold (רווח נטו, תשואה שנתית נטו, ‏drawdown, ‏Sharpe, עסקאות, אחוז הצלחה, ‏profit factor, ‏exposure), תקרת התאוריה, ושורת החלטות.
- **בדיקות:**
  - ‏golden model שנכתב מהכללים ולא מהמנוע (`tests/golden/backtest_model.py`). הוא שווה למנוע עד 1e-9 בכל נר ובכל עסקה, ב-400 מקרים אקראיים.
  - שש מוטציות במנוע נתפסו כולן: target לפני stop, ‏trailing שזז לפני הבדיקה, התקרה ב-off-by-one, ‏`decide_after` ב-off-by-one, ‏ATR של נר המילוי, וחלון תקרה קצר בנר אחד.
  - ‏18 תרחישים מכוונים בחישוב ידני, ו-properties: ריצה שנחתכת בנר k זהה לריצה המלאה לפני k, ההון הסופי הוא מכפלת העסקאות, דטרמיניזם, ואסטרטגיה שלא סוחרת נשארת במזומן.
  - בדיקות מדדים על סדרות ידועות. בדיקות שעון ה-session (15m, יום שישי מקוצר, שוק של 24 שעות). ‏API: עלות, ‏start ו-until, תקרה בקובץ Python, ו-Day שאין לו אף עסקה דרך הלילה.
  - ‏Vitest לטבלה, ו-E2E שמריץ backtest אמיתי.
- **ממצא מהבדיקות:** תשואה קבועה השאירה רעש עיגול בסטיית התקן (כ-1e-17) ו-Sharpe ענק. נוסף סף של 1e-12.
- **צינור הניקוי:**
  - ‏ponytail (‏full): ה-`capital` שחזר בתגובה כהד הוסר. הציונים של ההיפוך וה-H, שחזרו בלי שאף אחד הציג אותם, מוצגים עכשיו בשורה בטאב, כך שאפשר לבדוק את ההחלטה.
  - ‏code-review (‏high, ‏`b0fb32b..HEAD`): שבעה ממצאים, וכולם תוקנו:
    - (חשוב) ‏ruin נבדק רק כשהייתה פוזיציה פתוחה. ‏short שעשה gap דרך ה-stop השאיר הון שלילי, והמסחר המשיך. עכשיו נבדק אחרי כל מילוי, ובלי הון לא נפתחת עסקה.
    - (חשוב) ‏`expm1` ו-pow בשנתיות זרקו OverflowError (שגיאת 500) בטווח קצר של נרות דקה. עכשיו ההחלטות משוות שיעור לוגריתמי לנר (אותו סדר), ותשואה שנתית מעבר לטווח של float היא null.
    - (חשוב) ‏`start` בנרות intraday הושווה לחצות UTC ולא לתאריך ה-session. עכשיו `first_bar`, עם `bar_days` משותף.
    - (חשוב) ב-Day, הוראה מה-close של ה-session הקודם (יום מקוצר) התמלאה ב-open של ה-session הבא. עכשיו היא מבוטלת.
    - הערת העלות הציגה את השדה החי במקום את העלות של הריצה המוצגת.
    - הציונים חושבו רק בזמן החלטות. עכשיו הם על כל חלון שנגמר.
    - תקרת התאוריה בהתנגשות חייבה עמלה אחת במקום שתיים.
  - **ה-golden model:** ארבעה מהתיקונים שינו כללים (ruin, ההוראה ב-Day, העמלה הכפולה, השוואת השיעור). מערכת ההרשאות חסמה עדכון של ה-golden לפי הכלל ב-CLAUDE.md. **המשתמש אישר במפורש לעדכן אותו לכללים החדשים**, והוא עודכן בארבע עריכות קטנות, כל אחת מהכלל הכתוב ב-ADR. אחרי העדכון נתפסות שמונה מוטציות: השש הקודמות ועוד שתיים לכללים החדשים.
  - ‏simplify לא הורץ: הכפילות היחידה שה-review חשף (חישוב תאריך ה-session בשלושה מקומות) אוחדה ל-`bar_days` כחלק מהתיקונים.
- **ריצה מלאה אחרי הצינור:** ‏backend ‏3,570 עוברות (ruff ו-pyright נקיים), ‏Vitest ‏720, כל 9 השערים של `test.sh`, ו-54 בדיקות E2E.
- **פתוח:** דמו ואישור של B1. אחריו B2: עקומת equity ו-drawdown, טבלת עסקאות שלחיצה עליה מזיזה את הגרף, מפת חום חודשית, ועסקאות כקופסאות על הגרף.

### 2026-11-28 — אישור B1, ותוכנית סבבי C (לפני B2)
- המשתמש אישר את B1 וביקש סבב חדש לפני B2: הזנת אסטרטגיה נוחה בטאב (לוח שנה ועורך כללים, ושפה חופשית דרך Claude API), מחקר עמידות, ותשתית Research ו-Ideas לחקירה והמצאה בהמשך.
- הוחלט לפצל לארבעה סבבים, C0 עד C3, וכל אחד עם דמו ואישור. התשובות נרשמו ב-`docs/PHASE4_PLAN.md`:
  - ה-SDK הרשמי `anthropic`, והמודל נבחר בטאב (‏Opus 5.5 כברירת מחדל, ‏Sonnet 5.5 או Haiku 5.5). למשתמש יש מפתח, והוא ישים אותו ב-`.env`.
  - חגים מ-`exchange_calendars`. מילוי באותו נר רק לכללי לוח שנה.
  - ‏Claude עונה בשפה שבה המשתמש כתב.
  - סיכום המחקר בתבנית קבועה, והסבר של Claude כאפשרות נוספת.
- ‏`docs/PHASE4_PLAN.md`: נוספו C0 עד C3. ‏B2 מתמקד בתוצאות (ה-rule builder עבר ל-C0). ‏B4 הוא מקור רעיונות ו-DSR לפי מונה הניסיונות. ‏B5 משתמש ברץ ה-watchlist של C2, ומוסיף תיק equal weight ו-risk parity עם רמת סיכון. ‏B7 מקבל leaderboard באזור Research. נרשם גם להמשך (B3): הסגירות המוקדמות של Day מלוח הבורסה.
- ממצא: לוח תל אביב (XTAE) ב-`exchange_calendars` 4.13.3 נכשל בבנייה בגלל המעבר לימי שני עד שישי ב-2026. לכן TASE עובר לקירוב לפי ימי מסחר, בלי חגים.

### 2026-11-28 — ‏C0: כללי לוח שנה ועורך כללים (‏ADR 0038)
- **‏Backend:**
  - **לוחות מסחר** (`app/data/trading_calendar.py`, עם `exchange_calendars` 4.13.3, ‏Python טהור):
    - ‏NYSE עם החגים והימים המקוצרים, מ-1990 ועד כשנה קדימה.
    - ‏TASE לפי ימי המסחר בלבד, כי XTAE בספרייה לא נבנה.
    - ימי שני עד שישי לשווקים של 24 שעות ולסימולים סינתטיים.
  - **אינדיקטור `calendar`:** יום בשבוע (שני = 1), יום בחודש, חודש, שעה ודקה (intraday, לפי שעון הבורסה), ויום המסחר בחודש מההתחלה ומהסוף. ‏"By exchange" נקבע לפי הסימול (‏hook כללי `IndicatorSpec.for_symbol`), והתגובה שומרת "auto".
  - **‏`eq` ו-`in`** ב-`conditions.py`.
  - **מילוי באותו נר:** ‏`entry_fill` ו-`exit_fill` לכל צד. ‏`open` ו-`close` מותרים רק לכללי לוח שנה, כולל הפילטרים של הכניסות. המנוע מבצע יציאה ואז כניסה ב-open של הנר, ואחרי סוף ה-session ב-close. יציאה ב-open סוגרת רק פוזיציה שהוחזקה לפני אותו open.
  - דוגמה חדשה: "Monday open to Wednesday close".
- **‏Frontend:** עורך כללים בטאב Strategy ("New rules strategy", או "Edit rules" לכל אסטרטגיית כללים):
  - שורות של אופרנד, אופרטור ואופרנד: מחיר, ‏output של אינדיקטור עם הפרמטרים והאינטרוול שלו, מספר, או "is one of".
  - קבוצות and/or, ‏long ו-short, כניסות ויציאות.
  - ימים וחודשים בשמות. בחירת המילוי מוצעת רק כשהכלל הוא כלל לוח שנה.
  - הטקסט המתאר את הכללים מציג גם את זמן המילוי.
- **בדיקות:**
  - **לוח שנה:** ‏golden סקלרי (‏`datetime`, יום אחרי יום, הספרייה נשאלת לכל יום) על כל סט נתונים ושלושת הלוחות, ‏intraday, ‏`check_no_lookahead`, ‏hand vectors על תאריכים ידועים (MLK, ‏Thanksgiving, המעבר של TASE), ‏API.
  - **‏eq ו-in:** ‏hand vectors וולידציה.
  - **מילוי:** ה-golden model של המנוע הורחב לכללי המילוי. המקרים האקראיים מגרילים זמני מילוי, וארבע מוטציות חדשות נתפסות.
  - **תרחישים ו-API:** שני ב-open עד רביעי ב-close, בחישוב ידני ועל AAPL אמיתי.
  - **‏Frontend:** ‏Vitest לטיוטה (round trip, איחוד אינדיקטורים, כלל לוח שנה) ולעורך. ‏E2E שבונה את הכלל בעורך, מריץ backtest ושומר.
- **ממצאים בדרך:**
  - הוראה מה-close הקודם שנפתחה ב-open, ויציאה "ב-open של הנר" שסגרה אותה מיד באותו מחיר: עסקה בלי זמן, עם שתי עמלות וחלוקה באפס. הכלל תוקן גם במנוע וגם ב-golden.
  - אזהרת numpy על חשבון החודשים (`months + 1`) תוקנה.
- **צינור הניקוי:** ‏ponytail רץ (שורת כלל אחת כברירת מחדל, ואסטרטגיה חדשה נבנית מהטיוטה). ‏code-review ב-high על `f4a2c24..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
  - **מנוע:** אין כניסה חוזרת לאותו צד באותו מחיר שבו הוא בדיוק נסגר (ב-close, או ב-open אחרי הוראה מה-close הקודם).
  - **מנוע:** ה-time stop סופר רק ברים שלמים, כך שכניסה ב-close מוחזקת מהבר הבא.
  - **‏golden:** שני החוקים נוספו גם למודל, באישור המשתמש (2026-11-28). ביטול של כל אחד מהם במנוע נתפס גם ב-golden וגם בבדיקות מכוונות.
  - **לוח שנה:** פרמטר `zone` לשעה ולדקה (‏By exchange, ‏New York, ‏Jerusalem, ‏UTC), שנקבע לפי הסימול גם כשבוחרים לוח אחר.
  - **‏Learn lab:** על סימול אמיתי ה-lab מחבר את לוח השנה לסימול, כמו בגרף.
  - **עורך:** ‏`ago` ("bars ago") נשמר ומוצג.
  - **עורך:** החלפת output של אותו אינדיקטור שומרת את הפרמטרים.
  - **עורך:** ‏`=` על יום או חודש מחזיר ערך בצד הימני.
  - **עורך:** שדה "is one of" מציג את הקבוצה הנכונה אחרי שהשורה זזה.
  - **בדיקות:** ‏hypothesis ללוח השנה (תאריכים ולוחות אקראיים, שוויון ל-golden, ‏`check_no_lookahead`). ‏Vitest לארבעת תיקוני העורך, וכל אחד מהם נתפס ב-mutation.
  - ‏simplify לא רץ: התיקונים קטנים ומקומיים, ואין בהם כפילות שכדאי להסיר.

### 2026-11-28 — ‏C1: אסטרטגיה במילים דרך Claude (‏ADR 0039)
- **החלטות המשתמש לפני C1:** תשובה שנכשלת בבדיקות נשלחת ל-Claude לתיקון פעם אחת אוטומטית; תיקון ממשיך את אותה שיחה (רק בטאב הפתוח); ה-effort נבחר בטאב (‏low, ‏medium או high); ליד כל תשובה מוצגים הטוקנים והעלות המשוערת.
- **‏Backend:**
  - **תלות חדשה:** `anthropic` 2.14 (ה-SDK הרשמי, באישור המשתמש לפני C0).
  - **המפתח:** `ANTHROPIC_API_KEY` ב-`.env` (`Settings.anthropic_api_key`, ‏`SecretStr`; ריק = אין). הלקוח נבנה רק כשיש מפתח. בלי מפתח `GET /api/assistant` מחזיר `enabled: false`, והטאב מסביר איך להפעיל.
  - **הקריאה** (`app/assistant/translate.py`): בקשה אחת ל-Messages API עם adaptive thinking, ‏effort מהטאב, ‏structured output לפי `Draft` ו-`max_tokens` של 16,000. ל-Opus ול-Sonnet מופעל ה-fallback בצד השרת (`fallbacks: "default"`), ול-Haiku לא.
  - **הפרומפט** (`app/assistant/prompt.py`): שני בלוקים שנשמרים ב-cache. הראשון כולל את מודל האסטרטגיה, הפרופילים, קטלוג האינדיקטורים עם ברירות המחדל והטווחים, ואת החוזה של `strategies/README.md`. השני הוא רשימת הסימבולים. ההקשר (היום, הסימבול והאינטרוול של הגרף, הפרופיל) נכנס להודעת המשתמש. לא נשלחים נרות.
  - **ממצא:** ב-structured outputs שדה `dict` חוזר תמיד ריק (‏`additionalProperties: false` בלי properties), ולכן Claude ממלא את הפרמטרים כרשימה של זוגות שם וערך (`DraftRules`), והקוד ממיר אותם ל-`RulesStrategy`. המחלקה `_Common` שונתה ל-`StrategyBase`.
  - **בדיקות התשובה:** ‏`RulesStrategy` מלא (כל הכללים של ADR 0036 ו-0038), סימבול מה-universe, אינטרוול החלטה של הפרופיל, ותאריך התחלה לפני הסוף. קובץ Python עובר רק `ast.parse` ולא רץ. תשובה שנכשלת נשלחת חזרה פעם אחת עם השגיאה.
  - **שגיאות כ-problem+json:** ‏503 `claude_not_configured`, ‏502 `claude_key_rejected`, ‏429 `claude_rate_limited`, ‏502 `claude_unavailable`, ‏422 `claude_answer` (סירוב, תשובה שנקטעה, או שתי תשובות שנכשלו).
  - **שמירת Python:** ‏`POST /api/strategies/python` עם `confirmed: true`. נכתב קובץ חדש בלבד (409 אם קיים), ורק אחרי בדיקת תחביר.
- **‏Frontend** (טאב Strategy):
  - **"Describe a strategy":** טקסט, ‏Model, ‏Effort, והכפתורים Translate, ‏Send correction ו-Start over.
  - **התשובה:** מה Claude הבין, ההנחות, השאלות הפתוחות, הכללים כטקסט, ההרצה המוצעת, ושורת טוקנים ועלות. טקסט בעברית מוצג מימין לשמאל (`dir="auto"`).
  - **"Use this strategy":** מכניס את האסטרטגיה כ-"From Claude", מעביר את הגרף לסימבול ולאינטרוול של ההרצה, וממלא את From ו-To של ה-backtest (שדות חדשים).
  - **קובץ Python:** מוצג במלואו עם שם קובץ שאפשר לערוך. "Save to strategies/" נפתח רק אחרי "I have read this code".
- **בדיקות:**
  - **‏Backend:** לקוח `anthropic` אמיתי על `httpx2.MockTransport`, בלי socket. נבדקים: מה נשלח (מודל, ‏effort, סכמה, בלוקים ב-cache, ‏fallback רק ל-Opus ול-Sonnet, המפתח רק ב-header), תמחור, תיקון אחד, שתי דחיות, תיקון שממשיך את השיחה, סירוב, תשובה שנקטעה, שגיאות API, שהמפתח לא מופיע בלוג ה-debug של ה-SDK, ו-Python שנשמר רק באישור.
  - **סכמה:** בדיקות יחידה לפרומפט ולסכמה (בלי מילות מפתח שה-API דוחה, והפרמטרים כמערך).
  - **‏Frontend:** ‏Vitest לטאב (כולל mutation על שמירת ההיסטוריה), ו-E2E שבו התשובה של Claude מדומה בדפדפן וה-backtest אמיתי.
- **סיכון פתוח:** הסכמה לא נשלחה ל-API האמיתי באף בדיקה, כי בדיקות לא יוצאות לרשת. הבקשה האמיתית הראשונה בדמו היא הבדיקה שה-API מקבל אותה.
- **צינור הניקוי של C1:**
  - **‏ponytail:** עברתי על ה-diff ולא מצאתי מה לקצץ.
  - **‏code-review (high, ‏`5c52f12..HEAD`):** תשעה ממצאים, כולם תוקנו:
    - ה-E2E מכבה את Claude (`ANTHROPIC_API_KEY` ריק ב-`serve-backend.mjs`).
    - תשובה בלי טקסט מחזירה 422 ולא 500, ותשובה ארוכה (קובץ Python גדול) נכנסת להיסטוריה.
    - כל קריאה מתומחרת לפי המודל שענה לה.
    - הנחות ושאלות מקבלות key לפי אינדקס.
    - שגיאה של `GET /api/assistant` מוצגת עם Retry.
    - שיחה נעצרת אחרי 20 תשובות, עם הודעה.
    - קובץ Python שנשמר נכנס לטאב עם הפרופיל וההרצה של Claude.
    - התאריכים שייכים לאסטרטגיה.
    - החוזה של Python בפרומפט נלקח מה-docstring של `python_loader`, ולא מנתיב קבוע בריפו.
  - **‏simplify (רץ, כי היו כפילויות):**
    - `errorText` אחד, ו-`list`/`strings` משותפים.
    - הטיפוסים של ה-API הם כינויים לסכמה שנוצרה.
    - `history` נגזר מהתשובה האחרונה.
    - `switchProfile` אחד לכפתור הפרופיל ולאסטרטגיה מ-Claude.
    - הטווח (From ו-To) עבר ל-`CurrentStrategy`, והאיפוסים הידניים נמחקו.
    - כלל שם הקובץ ובדיקת התחביר עברו ל-`python_loader`, וה-API של האסטרטגיות כבר לא מייבא את מודול Claude.
    - ה-SDK נטען רק כשיש מפתח או קריאה: ההפעלה ירדה מ-1.57 ל-1.07 שניות.
    - הפרומפט עם הסימבולים הוא בלוק cache אחד, ונוסף `cache_control` לשיחה, כך שתיקון קורא את ההיסטוריה ממחיר ה-cache.
    - נוספה בדיקה ש-`DraftRules` מכיל כל שדה של `RulesStrategy`.
  - **ממצאים שלא תוקנו:**
    - נעילת המודל וה-effort באמצע שיחה: זו התנהגות שנבחרה.
    - `memo` על התשובה.
    - החזרת שתי התורות החדשות בלבד: שינוי בחוזה ה-API, בשביל חיסכון על localhost.
    - בדיקת אינטרוול משותפת ל-`evaluate`: סוגי שגיאה שונים.
    - תיקון הסכמה של `RulesStrategy` לפי שם ה-def במקום `DraftRules`: הוחלף בבדיקה שמגינה מסטייה.


### 2026-11-28 — מפתחות Alpaca ב-`.env`
- המשתמש פתח חשבון paper בתוכנית Basic (נראה בדשבורד: "Apply for your Live account", ‏Basic מסומן Current Plan) ויצר מפתחות.
- נוספו `ALPACA_API_KEY_ID` ו-`ALPACA_API_SECRET_KEY` (ריקים) ל-`.env.example`, ו-`scripts/alpaca-keys.ps1`: יוצר `.env` אם חסר, מוסיף את שתי השורות אם חסרות, מדפיס `set`/`empty` לכל מפתח (בלי הערך) ופותח את `.env` ב-Notepad. ה-backend עוד לא קורא אותם (`extra="ignore"`).
- הבא: המשתמש מריץ את בדיקת ה-PowerShell (בצ'אט) ושולח את הפלט; אחר כך A0, אחרי אישור התיקון ל-§10.
- נוסף `scripts/alpaca-probe.ps1`: הבדיקה שהייתה בצ'אט, כסקריפט. שבע שורות (עומק מ-2016 לכל feed, ‏IEX מול SIP על אותה חצי שעה, ‏SIP בתוך ומחוץ ל-15 הדקות, rate limit), פונה רק ל-`data.alpaca.markets`, ושומר את הדוח ב-`data/alpaca-probe.txt` (ב-gitignore). ב-A0 הוא יורחב (stream, ‏fixtures).
- **תוצאות ה-probe (‏2026-11-28, חשבון paper בתוכנית Basic):** ‏SIP היסטורי עובד (מ-2016, עד 15 דקות אחורה; ‏403 בתוך 15 הדקות), ‏IEX רק מ-2020-07-27 ועם 4.7% מהנפח של SIP באותה חצי שעה, ‏200 קריאות לדקה. כלומר: נתונים מאוחדים בחינם, בלי מפתחות live ובלי תוכנית בתשלום. הכלל "paper = IEX בלבד" מהחיפוש הופרך. נרשם ב-`docs/ALPACA_PLAN.md` ("Probe results"). פתוח: אישור התיקון ל-§10, הרצה חוזרת בשעות מסחר (שורות 5 ו-7).
- **התוכנית עודכנה אחרי ה-probe** (`docs/ALPACA_PLAN.md`): טבלת מקורות לפי זמן (‏15 הדקות האחרונות מ-IEX/snapshots/Yahoo כזנב זמני שלא נשמר; מ-15 דקות אחורה SIP, הסדרה השמורה), ‏IEX אף פעם לא היסטוריה, תקציב קריאות משותף, חלופות שנדחו (Finnhub, ‏IBKR, סקריפט נפרד עם ה-SDK), הסבבים A0–A4 מחדש (A0: ‏probe מלא עם trades, ‏quotes, ‏snapshots ו-streams כולל `delayed_sip`; ‏A3: ‏snapshots ל-watchlist ו-catch-up מ-SIP), טבלת מודל ו-effort לכל סבב (מומלץ וחסכוני), וחמש שאלות פתוחות (§10 חוסם את A0).

### 2026-11-28 — ‏A0: כלל הבטיחות, הגדרות, probe מורחב והקלטות (ADR 0040)
- **החלטות המשתמש לפני A0 ו-A1:** אישר את התיקון ל-§10; נרות ה-intraday שנאספו מ-Yahoo יימחקו כש-Alpaca מקבל סימבול; פתיחה ראשונה = חלון אחרון וגלילה אחורה עד 2016; ‏15 הדקות האחרונות מ-Yahoo בצבע חיוור; ‏backfill לסימבולים שהוא בוחר; נתוני בדיקה מדומים ב-repo (הוא ציבורי) והקלטות אמיתיות רק אצלו; ‏A1 ב-session הזה אחרי הדמו של A0; ה-streams נבדקים ב-A3.
- **§10 ב-CLAUDE.md:** נוסף התיקון (נתוני שוק בלבד, שני שרתי הנתונים, בלי SDK ובלי endpoints של מסחר).
- **`backend/tests/unit/test_alpaca_safety.py`:** סורק את `backend/app`, ‏`backend/tests`, ‏`pyproject.toml`, ‏`scripts` ו-`frontend/src`: שום שרת של Alpaca חוץ משני שרתי הנתונים, אין import של `alpaca`, אין `alpaca-py`, אין `/v2/orders` וכו'. בדיקת מוטציה ידנית: שורה עם `paper-api.alpaca.markets` בסקריפט הכשילה אותו. ‏`docs/` לא נסרק בכוונה.
- **`Settings`:** ‏`alpaca_api_key_id` ו-`alpaca_api_secret_key` כ-`SecretStr`, ריק = אין מפתח; בדיקה עם ערכי sentinel שהם לא מופיעים ב-repr או ב-JSON.
- **סקריפטים:** ‏`scripts/_alpaca.ps1` (קוד משותף: קריאת המפתחות, קריאה ל-`data.alpaca.markets` בלבד, ‏`Assert-NoAlpacaKeys`); ‏`alpaca-probe.ps1` גרסה 2 (21 שורות: יישור נרות 1Hour ו-30Min, נר שנחתך ב-`end`, חצי יום 27.11, דף של 10,000 ו-token, ‏NVDA ‏raw מול split, עסקאות, quotes, ‏snapshots, שעות מורחבות); ‏`record-alpaca.ps1` (תשובות אמיתיות ל-`data/alpaca-recordings/`, לא נכנס ל-git, מסרב לשמור אם מפתח מופיע).
- **לא הורץ על Windows:** אין PowerShell בענן. ה-CI בודק שכל `.ps1` עובר parse ב-PowerShell 5.1.
- **הבא:** המשתמש מריץ `alpaca-probe.ps1` ו-`record-alpaca.ps1` ושולח את הפלט של ה-probe; אחר כך A1.

### 2026-11-28 — ‏C2: מחקר עמידות על backtest (‏ADR 0041)
- **החלטות המשתמש לפני C2:**
  - המחקר רץ מכפתור Research אחרי backtest.
  - כל מספר זז ב-‎±10%, ‏‎±25% ו-‎±50%, אחד בכל פעם, וכל הווריאציות נספרות.
  - בדיקת המזל רצה על 50 עותקים מעורבבים.
  - ה-watchlist היא הפתוחה באפליקציה, רק מה-cache.
  - ההסבר של Claude באנגלית.
  - העלויות: 0, הבסיס, פי 2 ופי 4.
  - המחקרים נשמרים ברשימה משלהם.
  - בפרופיל Day אין בדיקת מזל, ומוצגת הודעה.
- **‏Backend:**
  - **ריצה אחת משותפת:** ‏`app/backtest/runs.py` (‏`trade`, ‏`hold`, ‏`start_of`) הוצא מ-`/api/backtest`, והתשובות שלו לא השתנו.
  - **‏`evaluate`:** שומר את מקור האינדיקטורים, כך שנרות ה-context נטענים פעם אחת לכל הווריאציות, ומקבל `cached_only`.
  - **‏`BarService.get_bars(cached_only=True)`:** קורא רק מה-cache ולא מוריד.
  - **‏`app/backtest/research.py`, החלקים הטהורים:**
    - שנים (מסגירת השנה הקודמת).
    - עלות האיזון (אינטרפולציה לינארית).
    - ווריאציות: פרמטרי אינדיקטורים שפעילים, ספים של gt, ‏lt וחציות, רמות יציאה, time stop, ה-cap ופרמטרים של Python. עיגול לשלמים, הגבלה לטווח, וכל ערך רץ פעם אחת. `eq`/`in` ואפסים לא זזים.
    - משטר השוק בבר ההחלטה.
    - חלק המזל (תיקו נספר חצי).
    - תבנית הסיכום.
  - **‏`app/api/research.py`:**
    - `POST /api/research/run`, כולל 50 עותקים מעורבבים (‏seeds 0–49) שעוברים resample לאינטרוול ההחלטה ול-context.
    - `POST /api/research/explain`: ‏Claude באנגלית, מהכללים ומהמספרים, בלי 50 התשואות.
    - ‏CRUD של `/api/research` (‏`DocumentStore("research")`).
  - **‏Claude:** החלקים הכלליים מ-C1 עברו ל-`app/assistant/claude.py`.
- **‏Frontend:**
  - **‏`StrategyResearch` (מתחת לתוצאות ה-backtest):**
    - כפתור Research וסיכום.
    - טבלאות לפי שנה, עלות, ווריאציות (בתוך `<details>`), ‏watchlist ומשטר שוק.
    - ‏`LuckHistogram`: ‏SVG, סדרה אחת בצבע ה-accent (נבדק בסקריפט של dataviz בשני המצבים), עשרה bins, סימון של "this run", ‏tooltip לכל bin וטבלה.
    - "Explain in words" עם מודל, ‏effort ועלות.
    - "Save research".
  - **‏`SavedResearch`:** פתיחה ומחיקה. הסבר שנוצר אחר כך נשמר עם המחקר.
- **בדיקות:**
  - **ידניות:** שנים, עלות איזון, ווריאציות (עיגול, הגבלה, ערך שנוסה פעם אחת, פרמטר כבוי, קובץ Python), משטר שוק ומזל.
  - **כיול:** על random walk, החלק של המזל אחיד (ממוצע קרוב ל-1/2, בלי הצטברות בקצוות).
  - **‏API:** הריצה שווה ל-backtest, השנים מצטברות לתוצאה הכוללת, ‏watchlist עם סימבול שמור, לא שמור ולא מוכר, 50 עותקים, תוצאה זהה בהרצה חוזרת, ‏Day, שמירה, והסבר דרך mock transport.
  - **‏Frontend:** ‏Vitest ו-E2E.
- **זמנים:** בנתונים היומיים של ה-E2E, אסטרטגיית MA לקחה כ-1.5 שניות ו-RSI כ-12 שניות (54 ווריאציות).
- **צינור הניקוי של C2:**
  - **‏ponytail:** עברתי על ה-diff ולא מצאתי מה לקצץ.
  - **‏code-review (high, ‏`4dcdde5..HEAD`):** עשרה ממצאים, כולם תוקנו:
    - המחקר נשמר ומוסבר עם הבקשה שאיתה רץ, וה-key מאפס אותו כשה-backtest משתנה.
    - השנה הראשונה נמדדת מההון ההתחלתי.
    - שנה אחרי ruin מוחזרת כ-null.
    - סימבול שזורק `ValueError` מופיע כשורה עם הערה ולא מחזיר 500.
    - הרשימה קוראת שני שדות, כך שמסמך ישן לא מסתיר את האחרים.
    - כשעלות הבסיס היא 0 נבדקות עלויות קבועות.
    - הסיכום כבר לא טוען "no cached bars" לכל סימבול שדולג.
    - שמירה חוזרת מקבלת revision.
    - הודעת "Deleted" נשארת, ו-`ResearchView` מקבל key.
    - מילוי ב-close נבדק לפי משטר השוק של הבר שלו.
  - **‏simplify (רץ, כי היו כפילויות):**
    - **‏Backend:**
      - `BarService.cache_only()` (עותק בלי providers) במקום דגל שעבר דרך שש חתימות.
      - memo לאינדיקטורים על נרות ההחלטה ב-`IndicatorSource` (מוחזרים כעותקים): ‏RSI ירד מ-11.7 ל-7.1 שניות, ו-MA מ-1.5 ל-1.0.
      - תוויות משטר השוק נלקחות מ-`app.analysis.regime.LABELS` (‏trend, ‏random, ‏reversion).
      - `ERRORS` ו-`ClaudeChoice` משותפים ב-`claude.py`.
      - `hold()` מקבל את הריצה.
      - `partial` במקום קריאות ארוכות.
      - `_scores` משותף לשורות.
      - `DEFAULT_COST_PCT` משותף.
      - פרמטרי Python עוברים דרך `resolve_values`.
      - הטקסט של הצעדים נגזר מ-`STEPS`.
      - ‏CAGR של 0 כבר לא נחשב כמו ‏-1.
    - **‏Frontend:**
      - `ClaudeOptions.tsx`, ‏`usageText` ו-`formatFraction` משותפים.
      - ההיסטוגרמה משתמשת ב-`DistributionChart` עם prop חדש בשם `marker`.
      - `records`/`activeWatchlist` משותפים.
      - `fieldsOf` ב-parsers.
      - מצב אחד ב-`StrategyResearch`.
      - בדיקה שהשם פנוי.
      - אישור לפני מחיקה (`ConfirmDialog`).
  - **לא תוקן:**
    - `Trade.at_close` במנוע: היה מחייב לגעת במודל ה-golden.
    - דילוג על בדיקת ה-lookahead בעותקים: זו בדיקת בטיחות, וההחלטה שלך.
    - `build_market` פעם אחת: חיסכון של כ-2%.
    - factory ל-CRUD: נוגע בחמישה routers.
    - `useQuery` למחקר.
    - הסרת המשפטים שחוזרים על הסיכום: הם חלק מהתצוגה.
  - **ממצא קיים מ-B1, לא תוקן:** `metrics.compute` מודד את התשואה הכוללת מ-`equity[0]` (אחרי הבר הראשון) ולא מההון. ב-buy-and-hold זה משמיט את עלות הכניסה ואת תנועת הבר הראשון. אציע לתקן ב-B3.


### 2026-11-28 — ‏A1: נרות 1m, ‏5m ו-1h מ-SIP של Alpaca (ADR 0042)
- **אישור A0:** המשתמש הריץ את ה-probe המורחב ואת ההקלטה (11 קבצים, ‏`git status` ריק) ואמר להתקדם.
- **ממצאי ה-probe השני:** נרות `1Hour` מתחילים בשעה עגולה (לכן 1h נבנה מ-`30Min` מיושר ל-09:30); ‏`end` מסנן לפי שעת ההתחלה של הנר; בחצי היום יש 174 נרות after-hours אחרי 13:00; דף = 10,000 נרות (כ-12 ימי מסחר של 1m); ‏`split` מתאים מחיר ונפח (פי 10 בדיוק ב-NVDA); ‏snapshots של `delayed_sip` עובדים בחינם (ל-A3); עסקאות ו-quotes מגיעים עם condition codes (ל-A2).
- **`app/data/providers/alpaca.py`:** ‏`feed=sip`, ‏`adjustment=split`, דפים עם token וניסיון חוזר לכל דף; כל בקשה נגמרת לפני 16 דקות ונשמרים רק נרות שהסתיימו; חיתוך לשעות המסחר לפי `trading_calendar.nyse_hours` (חדש, כולל סגירות מוקדמות); ‏1h מחצאי שעה; שגיאות: מפתח שגוי מול חסימת 15 הדקות, והמפתחות מוסתרים גם אם השרת מחזיר אותם.
- **`bar_service`:** סדרת intraday מתרעננת רק מה-provider שמילא אותה; ‏Alpaca מחליף סדרה של Yahoo (הנרות שלה נמחקים, לפי בחירת המשתמש); סדרה של Alpaca בלי Alpaca מוצגת stale עם סיבה; חלון ראשון 60/365 יום ו-1h מ-2016; גלילה אחורה מורידה חלקים (30/180 יום, עד 4 לדף) עד 2016; ‏`backfill()`; זנב זמני מ-Yahoo בזמן המסחר (לא נשמר, פעם בדקה לכל סדרה) ו-`provisional_from` בתשובה.
- **‏collector:** ‏`collect --backfill SINCE SYMBOL...` ו-`collect-intraday.ps1 -Backfill 2016-01-01 AAPL SPY`. ‏**scoreboard:** ‏`python -m app.data.scoreboard AAPL 1m`.
- **frontend:** נרות ונפח זמניים ב-40% שקיפות (`fadeFrom` ב-`seriesData.ts`), הערה "Faded bars: provisional (Yahoo)", ושורת העומק אומרת "Alpaca SIP, older bars load as you scroll back (to 2016)".
- **בדיקות:** 31 ל-provider, ‏17 לכללי השירות (עם בדיקות מוטציה: ביטול כלל המקור, ביטול ההחלפה וביטול סינון הזנב נתפסו), scoreboard, שרשרת ה-providers, ו-`test_alpaca_recordings.py` שרץ רק אצל המשתמש על ההקלטות האמיתיות (נבדק בענן על הקלטות סינתטיות זמניות שנמחקו).
- **מיזוג:** ה-session השני החליף את `cached_only` בשירות `cache_only()` בלי providers; הקונפליקט נפתר (בשירות כזה אין גלילה אחורה ואין זנב).
- **הפעלה אצל המשתמש:** ‏`DATA_PROVIDERS=alpaca,yahoo,tiingo` ב-`.env`.

### 2026-11-28 — ‏C3: אזור Research ו-Ideas (‏ADR 0043)
- **החלטות המשתמש לפני C3:**
  - ‏Claude רואה רק את תוצאות ה-in-sample (70% הראשונים). ה-out-of-sample לא נשלח אליו אף פעם.
  - כל רעיון נשמר מיד ונספר, גם רעיון שנכשל או נמחק.
  - רעיונות הם כללים בלבד (בלי Python), ויכולים להיות גם אסטרטגיות חדשות.
  - ‏Research deeper רץ רק על ה-in-sample.
  - בוחרים 3, ‏4 או 5 רעיונות לבקשה (ברירת מחדל 3).
  - פיצול קבוע 70/30, והתאריכים שלו מוצגים.
  - הטקסט של רעיון בשפת המטרה, ושמות המדדים באנגלית.
  - המונה מקובץ לפי מטרה + סימבול, לאורך sessions.
- **‏Backend:**
  - **‏`app/backtest/holdout.py`:** הפיצול (70% מהברים מהבר הראשון שנסחר, מוזז לתחילת יום חדש כדי שבכל צד יהיו ימים שלמים) והאזהרות מתבנית קבועה.
  - **ריצת in-sample:** נטענת עם `until` של היום שלפני הפיצול, ולכן שום בר מאוחר יותר לא מגיע אליה (גם לא ההתאמה לדיבידנד מאוחר). היא שווה ל-backtest עם אותו `until`.
  - **ריצת out-of-sample:** סוחרת מהפיצול על כל ההיסטוריה, והאינדיקטורים מתחממים על הברים שלפניו. היא שווה ל-backtest מאותו `start`.
  - **‏`app/assistant/ideas.py`:** ה-prompt (פתיח קצר ועוד חלק הכללים של C1) וה-schema של הרעיונות.
  - **‏`POST /api/ideas/propose`:**
    - נשלחים: המטרה, מספר הרעיונות, הפרופיל, האינטרוול, מספר ברי ה-in-sample, ‏buy-and-hold ב-in-sample, והאסטרטגיה בטאב עם תוצאות ה-in-sample שלה (אם מסומן).
    - לא נשלחים: הסימבול, תאריכים, ברים או משהו מה-out-of-sample. ‏Claude עשוי לדעת מהאימון שלו מה קרה בשוק אחרי תאריך מסוים, ולכן לא נאמר לו איזה שוק ומתי.
    - כל רעיון נבדק כאסטרטגיה של הפרופיל ורץ ב-in-sample. מספר שגוי של רעיונות או רעיון שנכשל מחזירים את התשובה פעם אחת עם השגיאות. אחרי התיקון, רעיון שעדיין נכשל נשמר כ-failed עם השגיאה.
  - **‏`GET /api/ideas`, ‏`DELETE /api/ideas/{id}`:** ‏`DocumentStore("ideas")`. מחיקה מסתירה את הרעיון, והוא נשאר נספר.
  - **בדרך:** ‏`claude.checked` (סבב התיקון של C1, משותף), ‏`prompt.rules()`, ‏`source_of()`, ו-`hold()` בלי הריצה (אותם מספרים).
- **‏Frontend:**
  - **‏`ResearchArea`:** מטרה, מודל ו-effort, ‏3 עד 5 רעיונות, ‏"From <האסטרטגיה בטאב>", ‏Propose ideas ועלות התשובה.
  - **‏`IdeaCard`:** המילים, הכללים, שתי טבלאות (‏in sample, ‏out of sample, מול buy-and-hold) עם התאריכים, האזהרות והמונה. כפתורים: ‏Show on chart, ‏Research deeper (in sample), ו-Delete idea (עם אישור).
  - **‏`MetricsTable`:** טבלת התוצאות היא רכיב אחד, משותף ל-backtest ולרעיונות.
- **בדיקות:**
  - **ידניות:** הפיצול (יומי, דקות, מעט מדי ברים), ‏property שבכל צד יש ימים שלמים, והאזהרות.
  - **‏API עם Claude מדומה:** ריצת ה-in-sample שווה ל-backtest עם `until`, וריצת ה-out-of-sample שווה ל-backtest עם `start`. ‏Claude לא קיבל סימבול, תאריך או מספר out-of-sample. רעיון שנכשל חוזר פעם אחת ואז נשמר כ-failed. מספר שגוי חוזר. המונה כולל רעיונות שנמחקו. אין מפתח: ‏503.
  - **מוטציות:** הוספת מדד out-of-sample ל-facts, וריצת in-sample על כל ההיסטוריה. שתיהן נתפסו.
  - **‏Frontend:** ‏Vitest ו-E2E (התשובה של Claude מדומה, והגרף, ה-backtest והמחקר אמיתיים).
- **צינור הניקוי של C3:**
  - **‏ponytail:** הוסרו `created_at` והטיפוס `Idea`, שאף אחד לא קרא, ולולאת ה-out-of-sample פושטה (בלי `_replace` כפול ובלי `default_name`).
  - **‏code-review (high, ‏`93ae801..cb5ce54`):** תשעה ממצאים, כולם תוקנו:
    - **חשוב:** ריצת ה-in-sample מוצאת את הבר הראשון שלה לפי זמן. כל טעינה שומרת את 20,000 הברים האחרונים שלה, כך שבהיסטוריה ארוכה הן התחילו בברים שונים.
    - **חשוב:** התיאור ושם הקובץ של האסטרטגיה בטאב לא נשלחים ל-Claude, כי הם יכולים לכלול את הסימבול.
    - **חשוב:** מהשגיאות שנשלחות ל-Claude בסבב התיקון מוסרים הסימבול והתאריכים.
    - הרעיונות נבדקים בהון ובעלות של ה-backtest בטאב (עברו ל-store), והכרטיס מציג את העלות.
    - הרשימה ממוינת לפי הבקשה החדשה, ובתוכה לפי הסדר של Claude.
    - כש-CAGR חסר, האזהרות מבחינות בין ruin לרווח עצום לפי התשואה הכוללת.
    - רעיונות מהתשובה הראשונה שהתיקון השמיט נשמרים מוסתרים ונספרים. יש מגבלה של 5 רעיונות במקום חיתוך שקט.
    - כל שגיאה (לא רק של האפליקציה) נשמרת כרעיון failed, במקום 500 אחרי ש-Claude כבר שולם.
    - תוקן ה-docstring: מחירים מותאמים כוללים דיבידנדים מאוחרים (פקטור קבוע, התשואות לא משתנות).
  - **מוטציות:** הבדיקות החדשות (שש) נכשלו על הקוד הקודם ועוברות על המתוקן.

### 2026-11-28 — ‏A1 אושר; ‏A2a שלב 1: הקלטת עסקאות ולמידת הכללים מהנרות של Alpaca
- **אישור:** המשתמש אישר את A1 (בלי לשלוח עדיין את הפלט של `test_alpaca_recordings.py` ושל ה-scoreboard: מבוקש בשלב הזה).
- **החלטות המשתמש ל-A2:** לפצל ל-A2a ו-A2b; ‏A2a: אינטרוולים 1s, ‏5s, ‏10s, ‏15s, ‏30s; גלילה לכל יום עד 2016; פתיחה ראשונה = יום המסחר האחרון.
- **התיעוד של Alpaca חסום גם ל-WebFetch** (DNS), לכן כללי קודי התנאי נלמדים מהנרות של Alpaca עצמם ולא מהזיכרון.
- **`app/data/seconds.py`:** בניית נרות מעסקאות דף אחרי דף (`partial` ואז `merge`, כך ששנייה שמתפצלת בין דפים יוצאת שלמה); כלל: עסקה קובעת מחיר/נפח רק אם כל התנאים שלה מתירים; תנאי לא מוכר = לא במחיר, כן בנפח; שנייה בלי עסקה שקובעת מחיר = אין נר (הנפח שלה נזרק). ‏`RULES` ריק עד שהאבחון ירוץ על הנתונים האמיתיים.
- **`app/data/trade_rules.py`:** ‏coordinate ascent לכל tape בנפרד (צעדים בודדים ואחר כך זוגות) שממקסם התאמה מדויקת של O/H/L/C/V לנרות הדקה של Alpaca; אימון על חלונות הפתיחה והאמצע, בדיקה על הסגירה וחצי היום. נבדק על נתונים סינתטיים עם כלל ידוע: שוחזר בדיוק, כולל בחלונות שלא ראה.
- **`record-alpaca.ps1`:** מקליט גם עסקאות של 3 דקות בפתיחה, אמצע וסגירה של 24.11 ל-AAPL ‏(C), ‏SPY ‏(B), ‏BRK.B ‏(A), סגירת חצי היום, נרות 1m של BRK.B, רשימת התנאים של Alpaca (אם קיימת), בדיקה אם עסקאות מקבלות `adjustment=split`, ומדידת זמן של יום שלם של AAPL.
- **בדיקות:** ‏`test_seconds.py` (וקטורים ידניים, ‏golden model סקלרי, ‏hypothesis על כל חלוקה לדפים, 60 שניות = דקה, שחזור כלל ידוע).
- **הבא:** המשתמש מריץ `record-alpaca.ps1` ו-`python -m app.data.trade_rules` ושולח פלט; במקביל שלב 2 (האינטרוולים, ה-cache, הגרף).

### 2026-11-28 — ‏A2a שלב 2: אינטרוולי שניות מקצה לקצה (הכללים עוד ריקים)
- **מודל:** ‏`Interval` קיבל `1s`, ‏`5s`, ‏`10s`, ‏`15s`, ‏`30s` (בסיס `1s`, ‏`is_seconds`); ‏`BLOCKS_PER_SESSION` הוגדל ל-2^17 (יום של שניות); בדיקה שכל אינטרוול ממופה לבסיס שהוא בנוי ממנו (אחרת היה נופל בשקט ל-1D).
- **provider:** ‏`fetch_seconds` בונה נרות 1s מדפי עסקאות (`/v2/stocks/{s}/trades`, ‏`feed=sip`) דף אחרי דף, חותך לשעות המסחר ולנרות שהסתיימו לפני הפער של 16 דקות, ומתאים לפיצול לפי יחס הנפח של נרות היום raw מול split (נשמר לכל יום בזיכרון).
- **`bar_service`:** מסלול נפרד `_ensure_seconds` (לא נוגע ב-`_ensure` של A1): פתיחה = הסשן החדש ביותר; רענון כל דקה רק מהשנייה שאחרי האחרונה ב-cache; אם ה-cache מפגר ביותר מסשן אחד הוא מתחיל מחדש; גלילה אחורה = סשן קודם אחד לכל דף; ‏`has_seconds()`.
- **שינוי ב-A1 שנמצא בדרך:** ‏`get_bars` מוריד חלקים ישנים רק עם `load_older=True` (רק `/api/bars`); קודם בקשת אינדיקטורים עם `end` הייתה מורידה עד 4 חלקים.
- **שניות רק לגרף ולאינדיקטורים:** ‏`get_bars(seconds=True)` רק מ-`/api/bars` ו-`/api/indicators`; כל ניתוח אחר מקבל 422 ברור.
- **API:** ‏`has_seconds` בכל סימבול ב-`/api/symbols`.
- **frontend:** אינטרוולי שניות בראש תפריט הדקות (רק לסימבול עם `hasSeconds`, רמז "SIP trades"); מעבר אוטומטי ל-1m לסימבול בלי שניות; ‏Compare בגרף שניות רק לסימבולים עם שניות; ציר זמן עם שניות; ‏`formatBarTime` מראה `:SS` מחוץ לדקה; רענון כל דקה גם לשניות.
- **בדיקות:** backend ‏3,774, ‏frontend ‏750, הכל ירוק. ‏**חסר:** ‏`RULES` ב-`app/data/seconds.py` ריק עד שהמשתמש ישלח את הפלט של `trade_rules`; עד אז כל עסקה "לא מוכרת" ולא קובעת מחיר, כלומר אין נרות שניות בפועל. ‏ADR, ‏README, ‏ARCHITECTURE וצינור הניקוי אחרי שהכללים ייכנסו.

### 2026-11-28 — ‏B2: תוצאות מתחת לגרף ועסקאות על הגרף (‏ADR 0044)
- **החלטות המשתמש לפני B2:**
  - פאנל תחתון מתחת לגרף, כמו strategy tester.
  - כל עסקה על הגרף כסמנים וקופסה.
  - בגרף ה-equity: האסטרטגיה, ‏buy-and-hold ושני ה-drawdowns.
  - מפת החום מציגה רק את האסטרטגיה (‏buy-and-hold ב-tooltip).
  - כפתור Results בכרטיס של רעיון, עם קו הפיצול.
  - עמודות All, ‏Long ו-Short כבר עכשיו.
  - הפאנל נפתח אחרי כל Run backtest.
  - התוצאות לא נשמרות אחרי רענון.
- **‏Backend:**
  - **‏`metrics.trade_stats`:** מדדי העסקאות לכל צד: מספר, רווח נטו, אחוז הצלחה ו-profit factor (כמו ב-`compute`), תשואה ממוצעת, הטובה והגרועה, רווח והפסד ממוצעים, וברים בממוצע.
  - **‏`research.by_month`:** חולק את הכלל של `by_year` דרך `_by_period` (מההון, ואין תשואה אחרי ruin).
  - **‏`/api/backtest`:** מחזיר גם `sides` ו-`months`.
- **‏Frontend:**
  - **ריצה משותפת ב-store:** ה-backtest האחרון (ה-query, ולרעיון גם יום הפיצול) נמצא ב-store של הטאב. הטאב, הפאנל והגרף קוראים את אותה רשומה של react-query, וכלום לא רץ פעמיים.
  - **‏`BacktestPanel`:** שורה ב-grid מתחת לגרף, רק כשהוא פתוח, עם ארבע לשוניות:
    - **‏Overview:** ‏`EquityChart`, ‏SVG עם סקאלה לוגריתמית, קו פיצול, drawdowns וקריאה של הבר שמתחת לסמן. הדילול שומר את הנמוך והגבוה בכל עמודת פיקסלים.
    - **‏Performance:** ‏`MetricsTable` ו-`TradeStatsTable`.
    - **‏Trades:** ‏`TradesTable` עם רווח מצטבר. לחיצה עוברת לסימבול של הריצה וטוענת דפים ישנים עד שהעסקה בגרף.
    - **‏Monthly:** ‏`MonthlyReturns`.
  - **גובה:** ‏`ResizeHandle` קיבל קצה עליון, והגובה נשמר ב-`panelWidthStore`.
  - **על הגרף:** ‏`chart/tradeLayer.ts`, קופסה מהכניסה ליציאה עם התשואה, וסמני כניסה ויציאה דרך המרקרים של הסדרה. כפתור בטאב מדליק ומכבה.
  - **כרטיס רעיון:** כפתור Results.
- **בדיקות:**
  - **ידניות ב-backend:** ‏`trade_stats` (כולל התאמה ל-`compute`) ו-`by_month` (‏ruin וחודש אחריו).
  - **‏API:** הצדדים מסתכמים, והחודשים מצטברים ל-equity הסופי מההון.
  - **‏Vitest:** ‏drawdown, דילול (בלי לאבד קפיצה), רשת מפת החום והגוונים, הסמנים, הלשוניות של הפאנל, לחיצה על עסקה, הקופסאות בגרף, וטעינת דפים ישנים עד עסקה.
  - **‏E2E:** הפאנל, ו-Results של רעיון.
- **צינור הניקוי של B2:**
  - **‏ponytail:** ‏`array` כפול הוחלף ב-`list` הקיים, וכ-20 שורות CSS של לשוניות הוחלפו בסגנון הלשוניות של חלון ההגדרות.
  - **‏code-review (high, ‏`efb20c8..e307fd5`):** שמונה ממצאים, כולם תוקנו. ה-refactor של `by_year` לא שינה מספרים.
    - **חשוב:** לחיצה על עסקה של סימבול אחר גללה את הברים הישנים, שנשמרים בזמן הטעינה. עכשיו היא מחכה לברים של הסימבול החדש.
    - **חשוב:** בקשת גלילה לבר שלא קיים נשארה תלויה וקפצה מאוחר יותר. עכשיו היא מתבטלת, וגם החלפה שה-replay עוצר לא שולחת בקשה.
    - **חשוב:** עסקאות של ריצה קודמת נשארו על הגרף אחרי שבחרת אסטרטגיה אחרת. עכשיו הן מוצגות רק לאסטרטגיה שבטאב.
    - **חשוב:** הסקאלה הלוגריתמית קרסה כשהעלייה הייתה גדולה מפי 26 (ריפוד ליניארי מתחת לאפס, ונקודות NaN). עכשיו הריפוד הוא ביחס.
    - **חשוב:** ‏`Math.min(...array)` על היסטוריה של דקות יכול להפיל את הפאנל. הוחלף בלולאה.
    - גובה שנשמר במסך גבוה יותר כבר לא מעלים את הגרף: יש תקרה, והגרף שומר 200px.
    - ניצחון הוא תשואה מעל אפס בכל מקום, כמו ב-backend: בסטטיסטיקה, בצבעי הטבלה ובקופסאות.
    - תא מפת החום הוא פונקציה ולא רכיב שני בקובץ.
  - **מוטציות:** שש הבדיקות החדשות נכשלו על הקוד הקודם ועוברות על המתוקן.
  - **‏simplify:** לא רץ. החלקים המשותפים כבר נלקחו מהקוד הקיים (`MetricsTable`, ‏`ResizeHandle`, ‏`list`, סגנון הלשוניות, ‏`plotScale`, ‏`useChartWidth`, ‏`focusBar`), ולא נשארה כפילות שמצדיקה שינוי.

### 2026-11-28 — ‏A4a: לשונית איכות נתונים ושעות מסחר מורחבות (ADR 0045)
- **הקשר:** המשתמש ביקש לעבוד רק על סבבים שלא דורשים בדיקות במחשב שלו. ‏A4 פוצל: ‏A4a (איכות נתונים ו-ETH) עכשיו; ‏A4b (‏corporate actions, ‏Day ו-spread ל-Phase 4) מחכה להקלטות. ‏A2a נשאר פתוח עד שה-RULES ייכנסו.
- **החלטות המשתמש:** הלשונית בסרגל הימני וגם לחיצה על שורת העומק; תוכן: מקור ועומק, והשוואה ל-Yahoo בלחיצה (בלי חוסרים); ‏ETH מ-1m עד 30m; כפתור ETH בסרגל התחתון עם הצללה.
- **backend:** ‏`GET /api/data-quality` (רק מה-cache, ‏`BarCache.stats`) ו-`/api/data-quality/scoreboard` (מוריד מ-Yahoo רק כשמבקשים; סדרה שאינה של Alpaca = 422). ‏`/bars?extended=true` ו-`extended` בבקשת האינדיקטורים: סדרה נפרדת ב-cache (`1m+ext`, ‏`5m+ext`, ‏`series_key`), ‏`fetch_extended` ב-Alpaca (יום ניו יורק של סשן, 04:00–20:00, בלי חיתוך לשעות הרגילות) וב-Yahoo (`prepost=True`); הזנב הזמני גם בשעות המורחבות; ‏`regular_hours` בתשובה להצללה; ‏`has_extended_hours` בסימבולים; בקשה לא חוקית = 422.
- **מצאתי בדרך:** import מעגלי (`scoreboard` ← `app.main`) נפתר בייבוא בתוך `main()` של ה-CLI; ‏20:00 בניו יורק נכנס בטעות לשעות המורחבות, תוקן (מסנן מפורש 04:00 ≤ שעה < 20:00).
- **השניות מוסתרות:** ‏`has_seconds` שקר כל עוד `RULES` ריק, כדי שלא יוצע גרף שניות ריק.
- **frontend:** ‏`DataQualityPanel` (לשונית "Data quality"), שורת העומק היא כפתור שפותח אותה; כפתור ETH ליד ADJ (פעיל רק במניה/ETF אמריקאי ו-1m–30m, ההגדרה נשמרת); הצללה בשכבת רקע נפרדת (`outsideRuns`); ‏Compare נשאר על הנרות הרגילים.
- **בדיקות:** ‏backend ‏3,795 עוברות (ועוד הכישלון הקיים למטה), ‏frontend ‏778, ‏E2E ירוק; בדיקות חדשות לכל אלה.
- **שרשרת הניקוי:**
  - **‏ponytail:** שינוי אחד. כפתור ה-ETH חישב בעצמו מתי ETH זמין, ועכשיו הוא קורא לעזר הקיים `extendedHoursOn`, כמו הגרף.
  - **‏code-review ‏(high), ‏7 ממצאים, כולם תוקנו:**
    - **חשוב:** ההצללה נלקחה רק מהעמוד האחרון שנטען. עכשיו `regularHours` מתמזג על כל העמודים.
    - **חשוב:** ‏`_sip_behind` בשעות המורחבות טעה אחרי חצות UTC (הזנב של אחרי הצהריים). עכשיו נבדקים גם היום הקודם.
    - **חשוב:** בסימול דליל, בלוקים של ETH יכלו לחצות את 09:30. נוסף הפרמטר `grid` ל-resample, והבלוקים יושבים על רשת של 09:30.
    - ההשוואה ל-Yahoo לא הייתה ניתנת לניסיון חוזר אחרי שגיאה; עכשיו Retry קורא ל-`refetch`.
    - ה-scoreboard עקף את ה-circuit breaker; עכשיו הוא עובר דרך `BarService.yahoo_window`.
    - ‏`outsideRuns` היה ריבועי; עכשיו לינארי בשני מצביעים.
    - ההצללה שמרה את צבע ה-theme הישן; עכשיו היא נצבעת מחדש ב-`setTheme`.
  - **‏E2E:** שורת העומק נהייתה כפתור עם הטקסט "(25 days)", והיא התנגשה עם ה-locator של `'5 days'`. ה-locators בטווחים עברו ל-`exact: true`.
  - **‏simplify:** לא רץ. אין כפילות שמצדיקה שינוי: הפאנל משתמש בפונקציות הפרסור הקיימות, וה-ETH עובר באותו מסלול של הסדרה הרגילה.
- **סטטוס:** ‏A4a הושלם ומחכה לדמו ולאישור. ‏A2a מחכה להקלטה ול-`trade_rules` אצל המשתמש; ‏A2b, ‏A3 ו-A4b מחכים לבדיקות אצלו.
- **כישלון קיים שלא קשור לסבב:** ‏`tests/property/test_volatility_properties.py::test_regime_indicators_have_no_lookahead` נכשל גם בלי השינויים של A4a (‏`hurst_dfa` שונה ב-2e-12 מול tolerance של 1e-12, דוגמה ש-hypothesis מצא). לא נגעתי, כי זו סובלנות של בדיקת אינדיקטור (CLAUDE.md §6: רק עם סיבה כתובה). פתוח להחלטת המשתמש.

### 2026-11-29 — ‏B3: גודל פוזיציה, מודל עלויות מלא וסגירות מוקדמות (‏ADR 0046)
- **החלטות המשתמש לפני B3:**
  - ה-sizing שייך לאסטרטגיה ונשמר איתה. העלויות שייכות ל-backtest.
  - מודל עלויות מפורט, עם ברירות מחדל שלא משנות תוצאות קיימות.
  - יחידות שלמות במניות ובתעודות סל, ושברים בשאר.
  - בלי מינוף.
  - ‏volatility targeting לפי HAR.
  - תקרת VaR כאופציה, כבויה כברירת מחדל.
  - תיקון המדדים מ-B1 עכשיו.
  - סגירות מוקדמות ב-Day מלוח הבורסה.
  - הרחבת ה-golden (אושר).
  - ‏fixed risk בלי stop נחסם בשמירה.
  - מזומן לא מושקע לא מרוויח ריבית.
- **‏Backend:**
  - **‏`Sizing`** באסטרטגיה (‏`kind`, ‏`value`, ‏`var_cap`): ‏equity, ‏units, ‏money, ‏risk ו-volatility. אף פעם לא יותר מההון, ועיגול כלפי מטה ליחידות שלמות. גודל שלא אפשר לחשב נספר ב-`decisions.unsized`.
  - **‏`app/backtest/sizing.py`:** ‏`har_volatility` (‏HAR של V1 ב-walk-forward, ‏refit כל 20 ברים, שבוע קדימה) ו-`var99` (היסטורי, ‏250 תשואות). שניהם סיבתיים.
  - **עלויות ב-`Settings`:** עמלה באחוזים, ליחידה ולמילוי; ‏slippage ב-bps ובאחוז מהטווח של הבר הקודם (ידוע בזמן המילוי); ושאילה לשורט בכל close.
  - **תשואה של עסקה:** הרווח הנקי חלקי הערך שנסחר בכניסה. עם 100% מההון זה אותו דבר כמו ב-B1.
  - **‏buy-and-hold:** משלם את אותן עלויות, ביחידות שלמות כשצריך.
  - **‏`compute`:** מודד מההון. ‏`by_year` ו-`by_month` כבר עבדו כך.
  - **סיום סשן ב-Day:** מ-`nyse_hours()` (‏13:00 בחצאי ימים), אלא אם ה-universe נותן שעות משלו.
  - **סריקת העלויות של C2:** נשארה על העמלה בלבד, כדי ש-`break_even_cost_pct` ומחקרים שמורים לא ישתנו.
  - **המדריך של Claude:** מתאר את `sizing`.
- **‏Frontend:**
  - **‏`SizingEditor`:** מתחת לתקרת העסקאות. ‏fixed risk מוצע רק כשיש stop.
  - **טקסט הכללים:** ‏"Trades ...".
  - **עלויות:** עמלה ו-slippage ליד ההון, והשאר ב-"More costs". ‏`DEFAULT_COSTS` ו-`CostSettings` משותפים ל-backtest, לרעיונות ול-store.
  - **‏`toStrategy`:** שומר את ה-sizing.
- **בדיקות:**
  - **‏golden:** מורחב ל-sizing, עמלות, ‏slippage, שאילה ויחידות שלמות, ונבדק על 400 צירופים אקראיים. ארבע מוטציות נתפסו.
  - **ידניות:** כל גודל וכל עלות.
  - **תכונות:** עלות גבוהה יותר לא מעלה את ה-equity הסופי. ‏fixed risk מפסיד את האחוז שלו ב-stop, או את המרחק עד ה-stop על כל ההון כשהגודל היה עובר אותו.
  - **סיבתיות:** ‏HAR ו-VaR.
  - **נוסף:** סגירה ב-13:00, וקטורי המדדים מההון, ‏API, ‏Vitest ו-E2E.
- **שימו לב:**
  - תוצאות של מניות השתנו מעט, כי יחידות שלמות משאירות מזומן בצד.
  - ה-buy-and-hold והמדדים כוללים עכשיו את עלות הכניסה ואת הבר הראשון.
  - ‏ADR 0045 נלקח על ידי Alpaca, ולכן B3 הוא 0046.
- **צינור הניקוי של B3:**
  - **‏ponytail:** נוסחאות העמלה וה-slippage עברו למקום אחד (`Settings.fee` ו-`Settings.slipped`), ו-IdeaCard מעביר את `idea.settings` כמו שהוא.
  - **‏code-review (high):** שבעה ממצאים, כולם תוקנו:
    - **חשוב:** ה-drawdown בגרף ה-equity מתחיל עכשיו מההון, כמו ב-metrics. קודם הוצגו שני drawdowns שונים לאותה ריצה.
    - **חשוב:** ‏VaR של אפס (אין בר מפסיד בחלון) כבר לא חוסם כניסה, כי התקרה לא יכולה לחול. גם המנוע וגם ה-golden מימשו את הכלל השגוי, ושניהם תוקנו.
    - ההחלטות (היפוך, קונפליקט) וה-hindsight מתמחרים מילוי בעמלה ועוד ה-slippage במחיר. גם ה-golden תוקן.
    - מכירה לא מתמלאת מתחת לאפס.
    - התחזית וה-VaR מחושבים פעם אחת לכל frame (‏`lru_cache`). ‏HAR לוקח 0.14 שניות על 6,500 ברים ו-1.2 שניות על 20,000, ומחקר מריץ את המנוע כ-80 פעם.
    - ה-buy-and-hold מדווח מחירים אחרי slippage ותשואה על מה שנקנה. כשאי אפשר לקנות יחידה שלמה, נשאר מזומן.
    - כל העלויות שהוגדרו מופיעות בהערה של הריצה, בפאנל ובאזור Research, והסיכום של המחקר אומר כשיש עוד עלויות. נוספה הסיבה "אין עדיין היסטוריית VaR" לכניסות בלי גודל.
  - **בדרך:** סדר הפעולות של המזומן במנוע יושר לזה של ה-golden (‏`cash + value - fee`). hypothesis מצא P&L של 0.001 שהעיגול שלו הבדיל ב-7e-12. התוצאות זהות עד כדי עיגול.
  - **מוטציות:** ‏VaR אפס והרצפה למחיר נתפסו.
  - **‏simplify:** לא רץ. החלקים המשותפים כבר נלקחו (‏`Settings.fee`/`slipped`, ‏`CostSettings`, ‏`DEFAULT_COSTS`, ‏`NumberField`, ‏`har_fit` של V1).

### 2026-11-29 — ‏B4: הערכה כנה (‏ADR 0047)
- **החלטות המשתמש לפני B4 (שלושה סבבי שאלות):**
  - חלק Evaluate מתחת ל-backtest, והתוצאות בלשוניות חדשות בפאנל התחתון. הנקודה שנבחרה נשמרת כ-Idea עם מספר הניסיונות.
  - המשתמש בוחר טווח וצעד לכל מספר. עד 400 נקודות ב-sweep, ועד 100 ב-walk-forward.
  - מדד הבחירה לבחירת המשתמש: ‏Sharpe כברירת מחדל, וגם תשואה שנתית, ‏Calmar ורווח נקי.
  - ‏walk-forward מתגלגל: שלוש שנים in-sample ושנה out-of-sample, ואפשר anchored. האורכים ניתנים לעריכה.
  - מונה ניסיונות קבוע לכל אסטרטגיה וסימבול, בין sessions. נספרים בו נקודות sweep ו-walk-forward, הווריאציות של C2 והרעיונות של C3.
  - ‏PBO לפי CSCV עם 10 בלוקים, ו-bootstrap של עסקאות ושל תשואות, ‏1,000 דגימות כל אחד.
  - הפיצול 70/30 של C3 נשאר, ובכל כרטיס רעיון נוסף כפתור Walk-forward.
  - "אותה אסטרטגיה" היא מבנה הכללים בלי המספרים. קובץ Python מזוהה לפי השם שלו.
  - טבלה לפי שליש תנודתיות במחקר של C2.
- **‏Backend:**
  - **‏`app/backtest/evaluation.py`:** הסטטיסטיקה הטהורה: ‏PSR, ‏DSR, ‏PBO ושני ה-bootstraps (קומיט `f1a895d`).
  - **‏`app/api/trials.py`:** מונה הניסיונות ב-`DocumentStore("trials")`. מסמך אחד לכל צירוף של מבנה וסימבול, ובו Sharpe שנתי לכל קונפיגורציה. נכתב מ-`/api/backtest`, מהמחקר של C2 (הריצה וכל וריאציה), מריצות ה-in-sample של C3, מכל נקודת sweep ומכל נקודה בכל חלון walk-forward.
  - **‏`app/api/evaluate.py`:** ‏`/evaluate/numbers`, ‏`/sweep`, ‏`/walk-forward` ו-`/luck`.
    - ב-walk-forward, ה-signals מחושבים פעם אחת על כל ההיסטוריה ונחתכים בכל חלון. ה-in-sample רץ רק על הברים שלפני הפיצול (`frame.take`).
    - הנקודה הטובה ביותר נסחרת בחלון הבא מה-equity שהחלונות הקודמים השאירו. פוזיציה פתוחה נסגרת בסוף החלון.
  - **רעיונות מ-B4:** ‏`Idea` קיבל את השדות `source`, ‏`first`, ‏`last`, ‏`trials` ו-`deflated_sharpe`. השדה `split` יכול להיות ריק (ב-sweep), והאסטרטגיה יכולה להיות קובץ Python. האזהרות נבנות מתבנית קבועה.
  - **‏C2:** נוספה הטבלה `volatility`, שמחלקת את העסקאות לפי השליש של תחזית ה-HAR בבר שבו הוחלט על הכניסה. ה-regimes והשלישים משתמשים באותה פונקציה. הסיכום וה-prompt של Claude מפנים עכשיו ל-Evaluate.
- **‏Frontend:**
  - **‏`StrategyEvaluate`:** חלק Evaluate מתחת ל-backtest. בוחרים מספר ומספר שני, מ-עד-צעד, מדד, שנים ו-anchored. יש כפתורי Sweep, ‏Walk-forward ו-Luck & skill, ומספר הנקודות מוצג.
  - **הפאנל התחתון:** שלוש לשוניות חדשות:
    - ‏Sweep: מפת חום, והנקודה הטובה ביותר מסומנת.
    - ‏Walk-forward: עקומת equity תפורה מול buy-and-hold, המדדים וטבלת החלונות.
    - ‏Luck: שני ה-bootstraps.
  - הלשונית הפעילה נשמרת ב-store. כל הערכה רצה פעם אחת לכל שאילתה ונשמרת לאורך ה-session (`gcTime: Infinity`), כי הרצה חוזרת הייתה שומרת את הרעיון שוב.
  - **‏`IdeaCard`:** מציג רעיון מ-sweep (בלי פיצול), רעיון מ-walk-forward וקובץ Python, ונוסף לו כפתור Walk-forward. ב-C2 נוספה טבלת Volatility.
- **בדיקות:**
  - **‏API:** כל תא ב-sweep וכל חלון ב-walk-forward נבדקו מול `/api/backtest`, שהוא מסלול עצמאי דרך המנוע. נבדקו נקודות ה-in-sample, הבחירה, ה-out-of-sample וה-buy-and-hold.
  - **בלי lookahead:** ‏walk-forward שנחתך בסוף חלון נותן את אותם חלונות.
  - **מונה הניסיונות:** נבדק בין ה-endpoints. המבנה בלי המספרים זהה, ומבנה אחר או סימבול אחר מתחילים מאחד.
  - **‏DSR ו-PSR:** נבדקו מתוך ה-equity עצמה.
  - **גבולות:** 422 על חריגה מהתקרות או מהטווח.
  - **חלונות:** וקטורים ידניים לחלונות, ובדיקת האזהרות.
  - **מוטציות:** שלוש מוטציות נתפסו: כל ההיסטוריה ב-in-sample, בלי העברת equity בין חלונות, ובחירת הנקודה הגרועה ביותר.
  - **‏Vitest ו-E2E:** ‏Vitest לחלק ה-Evaluate, ללשוניות, לכרטיסים ולטבלת התנודתיות. ‏E2E: ‏sweep, ‏walk-forward, ‏luck, ואחר כך walk-forward מכרטיס.
- **מצאתי בדרך:**
  - ‏`App.tsx` שמר שורה לפאנל רק כשהיה backtest, והפריסה נשברה כשהפאנל נפתח רק עם הערכה. תוקן.
  - ברירת המחדל של walk-forward בחרה מספר שהבסיס שלו 0 (offset של SMA). עכשיו נבחרים רק מספרים שזזים.
- **שימו לב:**
  - ה-DSR שמרני בכוונה: אחרי מאות ניסיונות, ‏Sharpe צנוע נקרא מזל.
  - חלון walk-forward סוגר פוזיציה בסופו, ולכן יש הלוך-חזור נוסף בכל חלון.
- **צינור הניקוי של B4:**
  - **‏ponytail:**
    - ‏`evaluate.py` משתמש עכשיו ב-`ideas.why` וב-`holdout.pct`, שגם מנסח תשואה שנתית אינסופית במילים.
    - ‏`_Stitch` הוחלף בשלוש רשימות.
    - ‏`LuckResponse.strategy`, שלא הוצג בשום מקום, הוסר.
    - לשוניות הפאנל מסוננות מרשימה אחת.
    - ‏`metricOf` המיותר הוסר.
  - **בדרך:**
    - השדות From ו-To של Evaluate התנגשו עם התאריכים של ה-backtest ב-E2E של C1, ולכן נקראים עכשיו Min ו-Max.
    - ל-mock של הרעיון ב-E2E של C3 נוסף `source`, כמו שה-backend שולח.
    - שגיאות ruff בקובץ הבדיקות החדש תוקנו.
  - **‏code-review (high, ‏`abfdd1e..HEAD`):** תשעה ממצאים, כולם תוקנו:
    - **חשוב:** ציר ברירת המחדל של מספר שלילי (למשל `roc < -5`) יצא עם Min גדול מ-Max וצעד שלילי. עכשיו הערכים ממוינים.
    - **חשוב:** נקודה אחת שנכשלה הפילה walk-forward שלם, לפעמים כשגיאת 500. עכשיו מדלגים עליה בחלון. כשהנקודה שנבחרה נכשלת out-of-sample מתקבלת 422 עם שם החלון, וחלון מתגלגל שומר שני ברים in-sample גם אחרי פער בנתונים.
    - **חשוב:** ‏PBO דיווח 100% כשכל הנקודות זהות, למשל stop שלא נוגעים בו. עכשיו נספר רק λ < 0, ונקודות שנסחרו אותו דבר נספרות פעם אחת.
    - **חשוב:** מונה הניסיונות ספר לא נכון: סף של 0 לא נחשב מספר, ו-`max_trades: null` או פרמטר שהושמט נספרו כקונפיגורציה אחרת. עכשיו ה-hash מחושב אחרי מילוי ברירות המחדל, וסף של 0 נחשב מספר (‏C2 לא מזיז אותו).
    - **חשוב:** אחרי שלוש התנגשויות, ה-`record` יצא בלי לשמור. עכשיו הוא מנסה עד שהשמירה מצליחה.
    - שדות השנים קיבלו 0.2 ו-0.09, וה-backend דחה אותם. עכשיו הגבולות זהים בשני הצדדים.
    - אחרי ruin, חלונות שלא נסחרו חסרו בטבלה. עכשיו יש להם שורה עם "ruined before".
    - שורת ה-roadmap ב-README מנתה את B4. עכשיו היא B5–B7.
    - ‏`_rulenumbers` חזר להיות `_rule_numbers`.
  - **מוטציות:** ארבע הבדיקות החדשות (‏PBO בתיקו, ‏cap קנוני, סף אפס, פער בחלונות) נכשלות על הקוד הקודם.
  - **‏simplify:** לא רץ. ה-ponytail כבר איחד את הכפילויות שנשארו, והחלקים המשותפים כבר נלקחים מהקוד הקיים (‏`MetricsTable`, ‏`EquityChart`, ‏`shade`, ‏`NumberField`, ‏`with_number`, ‏`_grouped`).

### 2026-11-29 — ‏B5: אסטרטגיה על ה-watchlist, תיק ו-screener (‏ADR 0048)
- **החלטות המשתמש לפני B5 (שלושה סבבי שאלות):**
  - חלק Watchlist בטאב Strategy, מתחת ל-Evaluate. התוצאות בלשוניות חדשות בפאנל.
  - ההרצה על ה-watchlist הפתוחה. הנתונים מה-cache, ורק מה שישן מתרענן.
  - הון משותף: כל כניסה לוקחת את המשקל שלה מה-equity של התיק באותו רגע.
  - רמת הסיכון היא תנודתיות יעד שנתית. ‏risk parity לפי תחזית HAR. ההשוואה היא buy-and-hold במשקל שווה.
  - התוצאות לא נשמרות, מריצים שוב.
  - ‏screener: כניסות ויציאות בבר הסגור האחרון, וכמה ברים עברו מהכניסה האחרונה. משטר ותנודתיות תמיד, ו-P(up) רק בבקשה.
  - כל ריצה של סימבול נספרת בניסיונות שלו.
- **‏Backend:**
  - **‏`app/backtest/portfolio.py` (טהור):** ה"תאים" (הריצה של כל סימבול) על רשת זמנים מאוחדת.
    - כשתא שהיה שטוח נכנס, הוא מקבל `min(w × equity בסגירה הקודמת, מזומן)`, כלומר בלי מינוף.
    - ההקצאה עוקבת אחרי ה-equity של התא, כולל עלויות והיפוכים, וחוזרת למזומן כשהתא שטוח.
    - ‏`w = 1/N`, או `τ/(N·σ)` לפי HAR. כניסה בלי מזומן או בלי תחזית מדולגת ונספרת.
    - ‏`held_equally` מחשב את ה-buy-and-hold במשקל שווה.
  - **‏`app/api/watchlist_runs.py`:** ‏`/watchlist/run` מחזיר שורה לכל סימבול (מדדים, ‏buy-and-hold, ניסיונות ו-DSR) ושני תיקים בתשובה אחת. ‏`/watchlist/screen` עובד על הבר הסגור האחרון (`last_closed`): ארבעת הסיגנלים, הכניסה האחרונה, ‏`regime`, ‏`hv_percentile`, ו-P(up) של מודל C כשמבקשים.
  - **‏`api.backtest.run_on`:** ריצה על סימבול אחד, משותפת לשורות ה-watchlist של C2.
- **‏Frontend:**
  - **‏`StrategyWatchlist`:** ה-watchlist הפתוחה, תנודתיות יעד, Run on watchlist, ו-Screen עם או בלי P(up).
  - **לשוניות:** ‏Symbols (טבלה ממוינת לפי כל עמודה), ‏Portfolio (מעבר בין משקל שווה ל-risk parity, גרף ומדדים) ו-Screener (סינון לפי משטר, טווח תנודתיות, P(up) מינימלי וסיגנלים בלבד). לחיצה על סימבול פותחת את הגרף עם הסיגנלים.
  - **‏`usePosted`:** ‏hook אחד שמריץ את בקשות ה-Evaluate וה-Watchlist פעם אחת לכל שאילתה.
- **בדיקות:**
  - **‏golden:** תיק עם סימבול אחד במשקל מלא זהה בדיוק לריצה שלו, על שלושה random walks (`rtol=1e-12`).
  - **ידניות:** שני סימבולים על הון אחד, דילוג כשאין מזומן, היפוך ששומר את ההקצאה, גודל לפי הסגירה הקודמת, ו-buy-and-hold שמחזיק מזומן לפני שהסימבול מתחיל.
  - **מוטציות:** ארבע נתפסו: גודל לפי ההון ההתחלתי, מינוף, שחרור מוקדם וכניסה באמצע אפיזודה.
  - **‏API:** כל שורה ותיק של סימבול אחד זהים ל-`/api/backtest`. ה-screener נבדק מול `/strategies/signals`, וכלל הבר הסגור נבדק בוקטורים ידניים.
  - **‏Vitest ו-E2E:** נבדקו החלק, הלשוניות והמיון. ב-E2E: הרצה, תיק, screener ולחיצה לגרף.
- **שימו לב:**
  - עמלה קבועה למילוי או ליחידה מוגדלת או מוקטנת יחד עם ההקצאה. זה מדויק רק לעמלה באחוזים, שהיא ברירת המחדל.
  - בר שבועי או חודשי שמכיל את היום נחשב פתוח עד סוף התקופה.
  - ‏P(up) מכוונן מודל לכל סימבול, וזה לוקח שניות לכל אחד.
- **צינור הניקוי של B5:**
  - **‏ponytail:** לא מצא מה להוריד. המנוע הוא פונקציה טהורה אחת, הריצה לכל סימבול משותפת עם C2 (`run_on`), וה-frontend כבר משתמש ב-hook אחד וברכיבים הקיימים.
  - **‏code-review (high, ‏`76b2859..HEAD`):** שמונה ממצאים, כולם תוקנו:
    - **חשוב:** לחיצה חוזרת על Screen החזירה תוצאה שמורה מהבוקר. עכשיו כל לחיצה מוחקת קודם את התוצאה השמורה ומריצה שוב, גם ב-Run on watchlist.
    - **חשוב:** סגירת הבר היומי התעלמה משעות שישי (‏TASE ב-14:00), מחוזים עתידיים ומ-FX. עכשיו נלקחים `friday_hours`, ‏`cash_hours` ו-`session_start`.
    - **חשוב:** זמן תוך-יומי הוצג כ-epoch. עכשיו הוא מוצג באזור הזמן של התצוגה, ו-`first` נשלח כמו ב-`/api/bars`.
    - **חשוב:** כינוי של אותו מכשיר (`^GSPC` ו-`SPX`) רץ פעמיים, הכפיל את המשקל בתיק והוסיף ניסיונות. עכשיו כל מכשיר רץ פעם אחת.
    - הבר האחרון של סשן תוך-יומי נסגר עכשיו בסוף הסשן.
    - כניסה ויציאה על אותו בר: הסדר תועד. הכניסה נקבעת לפני שהיציאות מחזירות מזומן, כי מחיר היציאה יכול להגיע מאוחר יותר בבר. כך אין lookahead.
    - ל-buy-and-hold של התיק יש עכשיו N עסקאות.
    - המיון מחזיר 0 כששני הערכים ריקים.
  - **מוטציות:** חמש הבדיקות החדשות (שישי, ‏`session_start`, סוף סשן, כינוי, רענון בלחיצה) נכשלות על הקוד הקודם.
  - **‏simplify:** לא רץ. אין כפילות שמצדיקה אותו: הריצה לכל סימבול כבר משותפת, וה-hook משותף ל-B4 ול-B5.

### 2026-11-29 — ‏B6: replay של backtest, תרגול ידני ודפי לימוד (‏ADR 0049)
- **החלטות המשתמש לפני B6 (שלושה סבבי שאלות):**
  - שני דפי הלימוד העיקריים ועוד דף לכל פרופיל, רק עם ה-labs הקיימים.
  - ‏replay של backtest דרך ה-Bar Replay הקיים. הפאנל מציג רק מה שידוע עד הסמן.
  - תרגול: כפתורים בשורת ה-replay, מילוי בפתיחה הבאה, וההון, העלויות וה-sizing של הטאב.
  - הסשנים נשמרים. אפשר long ו-short, פוזיציה אחת, ו-stop לכל הוראה (הרחבה של המנוע ושל ה-golden).
  - האסטרטגיה מוסתרת עד סוף התרגול. ההשוואה היא מתחילת התרגול עד הסמן, ולא נספרת בניסיונות.
- **‏Backend:**
  - **מנוע:** ‏`run(..., stops=)`, ‏stop באחוזים לכל כניסה לפי בר המילוי. ה-golden model מקבל אותו כלל, ושתי מוטציות נתפסו. בלי `stops` אין שום שינוי בתוצאות קיימות.
  - **‏`/api/backtest` עם `cursor`:** הריצה כאילו הנתונים נגמרים בסמן. במילוי יומי היא זהה ל-`until`, ולא נספרת בניסיונות.
  - **‏`app/api/practice.py`:** ההוראות הופכות לסיגנלים: ‏buy הוא כניסת long ויציאה מ-short, ‏sell הוא ההפך, ו-close הוא שתי היציאות. המנוע מטפל בהיפוך לבד. ה-stop של כל הוראה נכנס בבר המילוי.
  - **התוצאה:** ‏buy-and-hold תמיד, והאסטרטגיה רק עם `compare`.
  - **‏`/practice/sessions`:** שמירה, רשימה ומחיקה (`DocumentStore("practice")`).
  - **עזרים:** ‏`Signals.head`, ‏`bar_index` ו-`trades_out` משותפים.
- **‏Frontend:**
  - **פאנל התוצאות:** עוקב אחרי ה-replay של הסימבול שלו (בקשה עם cursor, ‏debounce של 250ms, והתוצאה הקודמת מוצגת בינתיים). עסקה פתוחה מצוירת עד הסמן.
  - **‏`PracticeControls`:** בשורת ה-replay: ‏Practice, ‏Buy, ‏Sell, ‏Close, ‏Stop %, התוצאה הרצה ו-End practice. השורה נשברת לשתי שורות במקום לצאת מהגרף.
  - **בזמן תרגול:** הסיגנלים והעסקאות של האסטרטגיה יורדים מהגרף, ובפאנל נשארת רק לשונית Practice.
  - **‏`PracticeResults`:** במהלך התרגול: ה-equity שלך מול buy-and-hold והעסקאות. בסוף: אתה מול האסטרטגיה ומול buy-and-hold, ורשימת הסשנים עם Show ו-Delete.
  - **רכיבים משותפים:** ‏`MetricsTable` קיבל עמודת You ושם עמודה, ו-`EquityChart` קיבל תווית.
- **דפי לימוד:**
  - ‏`backtesting-honestly`, ‏`position-sizing` ו-`profile-day`, ‏`profile-swing`, ‏`profile-position`, ‏`profile-long-term`.
  - חמישה מונחים חדשים במילון, ועדכון של הערך "Backtest".
  - קישורים מהטאב: מהפרופיל, מה-sizing, מ-Research ומ-Evaluate.
- **בדיקות:**
  - **‏golden:** עם stops אקראיים.
  - **‏API:** הוראות לפתיחה הבאה, היפוך, stop והסמן. ההשוואה מול `/api/backtest` עם start ו-cursor. ‏cursor מול until. שמירה, רשימה ומחיקה של סשנים. 422 כשההתחלה אחרי הסמן.
  - **‏Vitest:** תרגול, השוואה, רשימה ופאנל שעוקב אחרי ה-replay.
  - **‏E2E:** תרגול מלא, ופתיחה של דפי הלימוד מהטאב.
- **שימו לב:**
  - הוראה על הבר האחרון שמוצג עוד לא מתמלאת. היא תתמלא כשיופיע הבר הבא.
  - כל צעד של replay (אחרי ה-debounce) מריץ backtest או תרגול מחדש, כ-0.1 שניות על היסטוריה יומית.
- **צינור הניקוי של B6:**
  - **‏ponytail:** פישוט אחד: הגרף קורא את שאילתת התרגול כמו שהיא, כי היא כבר null כשאין תרגול.
  - **‏code-review (high, ‏`3b09237..HEAD`):** תשעה ממצאים, כולם תוקנו:
    - **חשוב:** אפשר היה לרמות: לקפוץ אחורה ב-replay ולתת הוראה על בר שכבר ראית מה קרה אחריו. עכשיו הקפיצות מוסתרות בזמן תרגול, וה-backend דוחה הוראות שאינן בסדר כרונולוגי (422).
    - **חשוב:** סשן תרגול נשאר אחרי יציאה מה-replay. עכשיו יציאה או התחלה של replay מבטלות אותו (`cancel`), וכפתור ה-Discard כבר לא נחוץ.
    - **חשוב:** תרגול של בר אחד נפל ב-500. עכשיו נדרשים שני ברים, וה-frontend לא שולח בקשה לפני הבר השני.
    - **חשוב:** זמן לא תקין החזיר 500. עכשיו השדות מוקלדים `date | int`, וערך לא תקין מחזיר 422.
    - **חשוב:** ‏Buy בלי Stop %, כשה-sizing הוא risk, לא עשה כלום בלי הודעה. עכשיו מוחזר `unsized` ומוצגת התראה.
    - **חשוב:** ‏replay לפני הבר הראשון של הריצה החליף את הלשוניות בשגיאה. עכשיו מוצגת הודעה "עוד לא נסחר", בלי לחשוף את הריצה המלאה.
    - ‏End practice מושבת, עם הסבר, כשאין שאילתה.
    - ‏Buy מושבת כשהפוזיציה long, ו-Sell כשהיא short.
    - מחיקת סשן שנכשלה מציגה שגיאה ומרעננת את הרשימה.
  - **‏simplify:** לא רץ. אין כפילות שמצדיקה אותו: התרגול עובר דרך `trade()`, ‏`hold()` ו-`trades_out` הקיימים, וה-frontend דרך `MetricsTable`, ‏`EquityChart` ו-`TradesTable`.

### 2026-11-29 — ‏B7a: ה-leaderboard של כל פרופיל והמודלים הסופיים (‏ADR 0050)
- **התשובות של המשתמש לפני B7:** ב-`docs/PHASE4_PLAN.md`. ‏B7 פוצל ל-B7a ול-B7b, והמשתמש ביקש לממש את שניהם ברצף.
- **אינדיקטור חדש, Donchian Channels ‏(`donchian`):** ה-high הגבוה וה-low הנמוך של N הברים האחרונים, כשהבר הנוכחי בחלון (כמו ב-TradingView). כלל פריצה קורא את הערוץ של בר אחד אחורה (`ago: 1`). ה-harness מלא: וקטורי יד, ‏golden על כל בר, ‏TA-Lib MAX ו-MIN, ‏properties ודף לימוד עם ה-edge של ה-lab בתרחישים. סך הכול 37 אינדיקטורים.
- **משפחות (`app/backtest/families.py`):**
  - **‏Position:** חציית ממוצעים עם המגמה השבועית, פריצת ערוץ, ונסיגה בתוך מגמה. כולן עם יעד תנודתיות של 15% ו-stop של 3 ATR.
  - **‏Long-term:** מגמה שבועית, חציית ממוצעים שבועית, פריצה שבועית והממוצע החודשי.
  - כל משפחה רצה פעמיים: long בלבד, ו-long ו-short.
- **ה-walk (`app/backtest/leaderboard.py`):**
  - **‏holdout:** תאריך אחד לכל הסימבולים, ב-70% מהטווח שמתחיל בבר הראשון המוקדם ביותר בסט.
  - **חלונות:** קלנדריים לפי הפרופיל. סימבול מצטרף כשההיסטוריה שלו מכסה את ה-in-sample.
  - **בחירה משותפת:** בכל חלון נבחרת הנקודה עם חציון ה-Sharpe הטוב ביותר על כל הסימבולים, ולכן המודל הוא אסטרטגיה אחת עם סט מספרים אחד.
- **שורות ודירוג (`app/api/leaderboard.py`):**
  - **ניסיונות:** כל ריצת in-sample נרשמת גם במונה הכללים של B4 וגם במונה הפרופיל.
  - **‏DSR:** כל שורה נמדדת מחדש בסוף הריצה מול הספירה הסופית, כדי שסדר המשפחות לא ישנה את התוצאה.
  - **דירוג:** לפי חציון ה-DSR, שוויון נשבר לפי חציון ה-Sharpe, וצריך 30 עסקאות מחוץ למדגם.
  - **‏holdout:** רץ לשורה העליונה, ולכל שורה שנשמרת.
  - **שמירה:** ‏Save שומר את השורה כ-"<Profile> — vN". אם היא לא מנצחת buy-and-hold ברוב הסימבולים, גם מחוץ למדגם וגם ב-holdout, השם מסומן "(does not beat buy-and-hold)".
- **משימת רקע:**
  - ‏Run, ‏Stop, והמשך ריצה כשהבחירות זהות: אותו יום אחרון ואותו holdout, ורק מה שחסר רץ.
  - רק leaderboard אחד רץ בכל רגע.
  - ה-app עוצר את המשימה לפני שהוא סוגר את ה-stores.
- **ממשק:** חלק Leaderboard באזור ה-Research, עם:
  - פרופיל, ושדות לסימבולים, לעלויות ולחלונות.
  - כפתורי Run או Resume, ‏Stop, ופס התקדמות.
  - טבלה צרה שנכנסת לרוחב הטאב.
  - פרטי השורה הנבחרת: מספרים, תוצאות מחוץ למדגם, holdout וסימבולים, עם Save as vN.
  - רשימת המודלים השמורים, שנפתחים בטאב.
- **בדיקות:**
  - **יחידה:** תאריך ה-holdout, החלונות, הצטרפות של סימבול צעיר, בחירה לפי חציון עם `trade` מזויף, השרשור, ה-stop, והדירוג וה-DSR.
  - **‏API על סימבולים סינתטיים:**
    - ‏edge מושתל (תרחיש reversal, ‏40 שנה): ה-DSR של המשפחה המובילה הוא 0.95 ומעלה, והיא מנצחת buy-and-hold בשלושה מתוך שלושה. השמירות נקראות v1 ו-v2.
    - משפחה נגד המגמה מדורגת מתחת למשפחת המגמה.
    - ‏random walk: אף שורה לא מגיעה ל-0.95, ואף שורה לא מנצחת buy-and-hold ברוב הסימבולים. המודל שנשמר מסומן.
    - המשך ריצה מריץ רק את החסר.
    - ‏Stop, ‏409 כשמשהו רץ, סימבולים שלא נטענו, ו-422.
  - **מוטציות שנתפסו:** ממוצע במקום חציון, ‏holdout של 20%, ושרשור בלי הון מצטבר.
  - **‏Vitest:** ריצה והתקדמות, שמירה ופתיחה, המשך, ופרופיל בלי משפחות.
  - **‏E2E:** ריצה על נתוני ה-e2e, שמירה ופתיחה.
- **שימו לב:**
  - ה-DSR קשוח. השונות בין הניסיונות כוללת את כל המשפחות, ולכן משפחה רחוקה מהאחרות מעלה את הסף לכולן. על נתונים אמיתיים צפוי שרוב השורות יהיו מתחת ל-0.95.
  - עם היסטוריה קצרה רוב השורות יסומנו "Not enough trades". זו תשובה כנה, לא תקלה.
  - ריצת Position על עשרה סימבולים לוקחת דקות. ‏Long-term לוקח שניות.
- **צינור הניקוי של B7a:**
  - **‏ponytail:** שלושה פישוטים:
    - ‏`Family.at` בונה את האסטרטגיה של נקודה ישירות. השמירה כבר לא סורקת את כל הרשת, ו-GET סופר את הנקודות לפי הצירים במקום לבנות ולאמת כל אחת, בכל polling.
    - חישוב ה-trials ושם המסמך שלהם במקום אחד.
    - טיפוס הסטטוס הקיים במקום טיפוס עוקף.
  - **‏code-review (high, ‏`3d92616..HEAD`):** תשעה ממצאים, כולם תוקנו:
    - **חשוב:** ריצה שנעצרה או נכשלה דורגה לפי DSR חלקי. עכשיו כל השורות מנורמלות מחדש בכל סיום של המשימה.
    - **חשוב:** המשך ריצה יכול היה לרוץ על סט סימבולים אחר. עכשיו נשמרת רשימת הסימבולים שנטענו, ו-resume ו-save משתמשים בדיוק בה, או נכשלים עם הסבר.
    - **חשוב:** סימבול כפול (SPY ו-spy) נספר פעמיים. עכשיו הוא עובר לאותיות גדולות ונלקח פעם אחת.
    - **חשוב:** כתיבות מקבילות יכלו לדרוס זו את זו. עכשיו כל כותב כותב על ה-revision שקרא, התנגשות מחזירה 409, והכתיבה האחרונה של ה-thread עטופה ונרשמת ללוג.
    - מספר הגרסה בכפתור נגזר מהגרסה הגבוהה ששמורה, לא ממספר השמורים.
    - ‏`windows()` מחזירה 200 חלונות לכל היותר, ולא 201.
    - סימבול שפספס חלון בגלל חור בנתונים נשאר שטוח, והעקומה שלו מכסה את כל הברים.
    - ריצה שנעצרה מדווחת את ההתקדמות האמיתית שלה.
    - קומפוננטה אחת לקובץ: ‏`LeaderboardBoard`, ‏`LeaderboardStatus` ו-`LeaderboardDetail`.
  - **‏simplify:** לא רץ. אין כפילות שמצדיקה אותו: ה-walk משתמש ב-`trade`, ‏`hold` ו-`compute` הקיימים, והטבלאות ב-`f.table` הקיים.

### 2026-11-29 — ‏B7b: משפחות Swing ו-Day, אינדיקטורי opening range ותחזית, ומשפחות מ-Claude (‏ADR 0051)
- **‏`opening_range`:** ה-high וה-low של הברים שמתחילים בדקות הראשונות של הסשן (30 כברירת מחדל). הערך מופיע רק בברים שאחרי הטווח, כי לפני כן הטווח עוד לא נסגר. על נרות יומיים אין סשן, ולכן אין ערך. יש לו harness מלא ודף לימוד.
- **‏`forecast`:** מודל C של Phase 3 כקו על הגרף.
  - **התאמה מחדש:** בבר הראשון של כל סשן, שבוע או חודש, רק על אימונים שהתוצאה שלהם כבר ידועה.
  - **פלטים:** ‏`p_up` (באחוזים) והתשואה הצפויה.
  - **עיגון ללוח השנה:** הערך לא תלוי במקום שבו החישוב מתחיל. לוח זמנים לפי אינדקס שבר את חוזה ה-lookback של הגרף, והבדיקה תפסה את זה.
  - **‏golden:** מול המסלול של Phase 3, נקודה אחרי נקודה.
- **משפחות:**
  - **‏Swing (שעה):** נסיגה במגמה יומית, חזרה לרצועות מחוץ למגמה, ופריצה שעתית.
  - **‏Day (5 דקות):** פריצת טווח הפתיחה, חזרה ל-VWAP, ופרץ מומנטום עם המגמה היומית.
  - **משפחת תחזית לכל פרופיל:** כניסה כש-P(up) והתשואה הצפויה עוברים את הספים. הספים של צד ה-short קבועים.
- **היסטוריות ארוכות:** מעל 20 אלף ברים, המסחר מתחיל 5000 ברים לפני כל חלון. בדיקה מראה שהתוצאה זהה לריצה בלי החיתוך. בלי זה, ריצת Day הייתה לוקחת שעות. נרות יומיים לא נחתכים, ולכן המספרים של B7a לא זזים.
- **משפחות מ-Claude (`POST /leaderboard/{profile}/propose`):**
  - **מה Claude רואה:** את הפרופיל, את המשפחות הקיימות ומטרה אופציונלית. בלי נתונים ובלי תוצאות.
  - **מה Claude מחזיר:** כללים בלבד. הצירים הם שני המספרים הראשונים, ±50%.
  - **אחרי ההצעה:** המשפחות נשמרות לפרופיל, והריצה האחרונה מסומנת להמשך, כך ש-Run מריץ רק אותן.
  - **הסרה:** אפשר להסיר משפחה. השורות שלה יורדות, והניסיונות שלה נשארים בספירה.
- **ממשק:** חלק של Claude ב-leaderboard: מספר משפחות, מודל ו-effort, עלות, ורשימה עם Remove. ב-Day וב-Swing מופיעה הערה על ה-backfill.
- **בדיקות:**
  - ‏harness מלא לשני האינדיקטורים.
  - מומנטום תוך-יומי מושתל: הפריצה מנצחת, וה-reversion מפסידה. בלי מומנטום, לפריצה אין edge.
  - כל משפחה מפיקה סיגנלים על הברים של הפרופיל שלה.
  - החיתוך שומר על התוצאות.
  - ‏API עם Claude מזויף: הצעה, מה נשלח (בלי סימבול ובלי תוצאות), המשך שמריץ רק את החדשות, הסרה, ותשובה שנכשלת פעמיים.
  - ‏Vitest לחלק של Claude ולהערה.
- **שימו לב:**
  - על הסינתטיים, לפריצת טווח הפתיחה ולתחזית אין edge עקבי, ודפי הלימוד אומרים את זה. את הבדיקה האמיתית יעשה ה-leaderboard על נתוני Alpaca אצלך.
  - כדי להריץ Day ו-Swing, צריך קודם `.\scripts\collect-intraday.ps1 -Backfill 2016-01-01` עם הסימבולים.
- **צינור הניקוי של B7b:**
  - **‏ponytail:** פישוט אחד: הפסקתי לשמור את הצירים של משפחת Claude. ה-review ביטל את זה, ראו בהמשך.
  - **‏code-review (high, ‏`b7c5a85..HEAD`):** שישה ממצאים, כולם תוקנו:
    - **חשוב:** משפחה של Claude שמספר הכיוונון שלה בצד ה-short שברה את גרסת ה-long בלבד, ואת כל ה-Run. עכשיו `axes_of` מדלג על צד ה-short, והבדיקה של ההצעה בונה את הנקודות של שני הצדדים.
    - **חשוב:** ה-lookback של התחזית היה קצר מחודש של נרות דקה. עכשיו הוא `WHOLE_HISTORY`.
    - הצעה בזמן Run לא נכנסה לריצה, והצעות מקבילות יכלו לאבד תשובה ששולמה. עכשיו ריצה עם משפחה שלא נבדקה נגמרת כ-stopped, והשמירה עושה merge בהתנגשות.
    - הצירים של משפחת Claude נשמרים שוב, כמו שנבדקו.
    - ‏GET מחזיר איזה פרופיל רץ, והכפתורים בכל הפרופילים מחכים עם הודעה. ההסרה מציגה את פרטי השגיאה.
    - ה-golden של התחזית מוצא את נקודות ההתאמה בלולאה סקלרית עצמאית, ונוסף וקטור יד: צמיחה קבועה r נותנת P(up)=100 ותשואה צפויה ‎100·h·r בדיוק. מוטציה שמזיזה את לוח הזמנים ביום נתפסת.
  - **‏simplify:** לא רץ. אין כפילות שמצדיקה אותו: המשפחות החדשות הן נתונים, והקוד עובר דרך ה-walk וה-API של B7a.

### 2026-11-29 — ‏A2a: ההרצה הראשונה של למידת הכללים, וגרסה 2 של כלי האבחון
- **הפלט של המשתמש:**
  - **בחלונות הלמידה** (פתיחה ואמצע היום, שלושת ה-tapes): כל השדות תואמים בכל הדקות.
  - **בחלונות הבדיקה** (סגירה ויום מקוצר): כמעט כל המחירים תואמים, ובכל חלון יש דקה אחת שהנפח שלה לא תואם. ההשערה: הדקה של 16:00 (‏13:00 ביום המקוצר), עם ה-closing cross ‏(`6`, ‏`M`), שמחוץ לשעות של גרף השניות.
  - **יום מלא של AAPL:** ‏73 דפים, ‏722,167 עסקאות, ‏139 שניות ב-PowerShell.
  - **‏NVDA:** עסקאות עם `adjustment=split` מחזירות 400, ולכן המקדם מחושב מהנפחים, כמו שתוכנן.
- **למה `RULES` עוד לא מולא:**
  - **כללים לא מוכרעים:** כלל שההיפוך שלו לא שינה את הציון נשאר (yes, yes) כברירת מחדל.
  - **‏alias ב-tape B:** הנפח של `O` ושל `Q` ב-SPY נראה זהה. הכלי בחר לפי סדר אלפביתי, הפוך מ-A ומ-C, וזה משפיע על 09:30.
  - **מדגם קטן:** רק 18 דקות למידה ו-12 דקות בדיקה.
- **גרסה 2 של `app.data.trade_rules`:**
  - **למידה:** על חלונות הפתיחה, האמצע והסגירה.
  - **בדיקה בלבד:** היום המלא של AAPL, שעה של SPY ושל BRK.B, וסגירת היום המקוצר. דקות שחלון למידה כבר מכסה לא נספרות שוב.
  - **סימונים בדוח:** כלל לא מוכרע מסומן `?` ומקבל את הערך של UNSEEN. כלל שבדיקה סותרת מסומן `!`. זוגות כללים שקולים מודפסים כ-aliases.
  - **פירוט:** טבלה לפי צירוף תנאים, כל דקה שלא תואמת עם העסקאות שבה, והשמות של Alpaca מ-`meta_conditions_trade_*.json`.
  - **קריטריון שנקבע מראש:** כל דקה בשעות הרגילות בבדיקה תואמת בכל חמשת השדות, ואין alias בין תנאים שנסחרים יחד בשעות הרגילות.
  - **מהירות:** יום סינתטי בגודל של AAPL רץ ב-21 שניות.
- **הסקריפט `record-alpaca.ps1`:** שומר עכשיו את היום המלא של AAPL (בערך 100MB, לא ב-git) ושעה של SPY ושל BRK.B, ומנסה שוב על 429.
- **בעיה אצל המשתמש:** ב-`.env` שלו `DATA_PROVIDERS` היה עדיין הישן (עם `twelvedata` ובלי `alpaca`), ולכן הנרות הגיעו מ-Yahoo. ההנחיה: `DATA_PROVIDERS=alpaca,yahoo,tiingo` והפעלה מחדש.
- **הבא:** המשתמש מריץ update, ‏record ו-`trade_rules` ומדביק את הפלט. אם יש PASS: מילוי `RULES`, ‏ADR, שרשרת הניקוי ודמו של A2a.
- **ההרצה השנייה (גרסה 2):** ‏478 מתוך 504 דקות בדיקה תאמו, והתוצאה FAIL.
  - **‏23 מ-26 הדקות שנכשלו:** מחיר שנקבע מעסקה מסוג שהחלונות הקצרים לא הכריעו, וכולם מסומנים `!`. ב-tape C אלה `W`, ‏`7`/`V`, ‏`P` ו-`C`; ב-tape A זה `B`. דוגמה: עסקת `@W` ב-344.29 כשהשוק עמד על 353.25.
  - **‏3 דקות לא מוסברות:** נפח עודף ב-SPY ב-10:47 (‏17,500), ב-AAPL ב-15:44 (‏398, ועוד שפל מעסקת `@`) וב-AAPL ב-15:42 (‏2). החשוד: השדה `u`, שמופיע על 6 עסקאות והקוד התעלם ממנו.
  - **‏aliases:** אחד אמיתי, `O`/`Q` בנפח של SPY. שניים מדומים: כלל שגוי וכלל נכון שקיזזו זה את זה בסכום.
- **גרסה 3 (הסבב הזה):**
  - **למידה:** על כל ה-24.11. **בדיקה:** על שעה של כל סימול ב-25.11, ועל סגירת היום המקוצר.
  - **השדה `u`:** נכנס לחישוב כתנאי `u=<value>` גם במוצר (`Trades.from_rows`). הדוח מדפיס כל עסקה כזו.
  - **פירוט בדוח:** לכל פער נפח, העסקאות שגודלן שווה לפער, עם הבורסה והמזהה. וגם: מזהי עסקאות שחוזרים בחלון.
  - **‏aliases:** נספרים רק כשכל היפוך לבד מאבד שדות. ‏alias מקבל את הערכים של ה-tape השני באותה תוכנית (A ו-B ב-CTA), ומוצג כחריג בשורת התוצאה.
  - **בשורת התוצאה:** דקות בדיקה עם תנאי שהלמידה לא ראתה נספרות בנפרד.
  - **סקריפט ההקלטה:** מוריד גם נרות ושעת בדיקה של 25.11, ומדלג על חלון שנשמר במלואו (קובץ `.done`).
- **‏`.env` של המשתמש:** עדיין בלי `alpaca`. ביקשתי את הפלט של `Select-String -Path .env -Pattern '^DATA_PROVIDERS'` ושל `$env:DATA_PROVIDERS`.
- **ההרצה השלישית (גרסה 3):**
  - **יום הלמידה (24.11):** כל הדקות תואמות, כולל 390 מתוך 390 ביום המלא של AAPL.
  - **יום הבדיקה (25.11):** ‏181 מתוך 182 דקות תואמות.
  - **השדה `u` הסביר את כל התעלומות:**
    - **‏`u=canceled`:** ‏Alpaca לא סופרת עסקה שבוטלה. זה ההסבר ל-AAPL ב-15:42 וב-15:44.
    - **‏`u=incorrect` ו-`u=corrected`:** אותו מזהה מופיע פעמיים, ו-Alpaca סופרת רק את הגרסה המתוקנת. זה ההסבר ל-17,500 ב-SPY.
  - **מזהים כפולים ב-AAPL:** כולם על `D` (‏FINRA). כמה מערכות דיווח חולקות את הקוד, כל אחת עם מספור משלה. הנפחים תואמים, אז אין ספירה כפולה.
  - **הדקה היחידה שנכשלה:** ‏SPY ב-10:38. ביטול ב-tape B ש-tape B לא פגש בלמידה, בזמן ש-tape C כבר למד שביטול לא נספר.
- **גרסה 4:**
  - **שיתוף של `u` בין ה-tapes:** ‏`u=...` הוא סימון של Alpaca, לא של הבורסה, ולכן מה שהוכרע ב-tape אחד חל על כולם.
  - **כללים לא מוכרעים:** מקבלים את הערך של UNSEEN אחד אחד, וכל אחד רק אם אף נר לא משתנה. דוגמה לזוג שתלוי זה בזה: `O` ו-`Q` באותו מחיר ובאותו זמן.
  - **כל ההחלטות נלקחות מחלונות הלמידה בלבד.**
  - **למידה ובדיקה:** ‏25.11 וסגירת היום המקוצר עוברים ללמידה. הבדיקה העיוורת היא על שעה של כל סימול ב-23.11 (התווית `confirm`).
- **‏`.env`:** בשורה 18 עדיין `DATA_PROVIDERS=yahoo,tiingo,twelvedata`, ו-`$env:DATA_PROVIDERS` ריק. נתתי פקודת החלפה (`-replace`, ‏`Set-Content -Encoding ascii`), כי הקובץ כולו ASCII.
- **ההרצה הרביעית (גרסה 4): ‏PASS.**
  - **הבדיקה העיוורת:** ב-23.11 תאמו 180 מתוך 180 דקות בכל חמשת השדות.
  - **ימי הלמידה:** כל הדקות תואמות.
  - **החריג היחיד:** הנפח של `O`/`Q` ב-SPY, שנקבע לפי tape A.
  - **‏scoreboard של AAPL ‏5m מול Yahoo:** ‏3,143 נרות משותפים. הפרש הסגירה: חציון 0.00 נקודות בסיס, אחוזון 99 ‏1.29, מקסימום 16.14. יחס הנפח 1.003.
  - **‏`.env` תוקן:** עכשיו `alpaca,yahoo,tiingo`.
- **סגירת A2a (‏ADR 0052):**
  - **הכללים:** ‏`RULES` מולא ב-54 הכללים שבשורה האחרונה של ההרצה, ליד כל קוד השם של Alpaca.
  - **המנעול הוסר:** השער שהסתיר את השניות כל עוד `RULES` ריק, יחד עם הבדיקות שלו.
- **בקשת המשתמש: "חשוב מאוד שהפעולה תהיה מהירה, ושהממשק לא ייתקע".**
  - **למה לא יום שלם:** במגבלה של 200 קריאות בדקה, יום מלא של AAPL (‏73 דפים) לא יורד מהר מ-20 שניות.
  - **הטעינה הראשונה:** חצי השעה האחרונה (`SECONDS_WINDOW_S`).
  - **גלילה אחורה:** כל עמוד מוסיף חצי שעה. עמוד עובר על חצאי שעות ריקים, עד סשן אחד.
  - **ה-provider:** מוריד שקפים של 5 דקות, ארבעה במקביל (`SLICE_S`, ‏`PARALLEL`). חצי שעה עמוסה יורדת בשנייה-שתיים.
- **שרשרת הניקוי של A2a:**
  - **‏ponytail:** דוח המזהים הכפולים הוסר, כי ההתאמה המדויקת של הנפח כבר שוללת ספירה כפולה. ב-`misses` התנאים של הדקות מחושבים פעם אחת.
  - **‏code-review ברמת high, ‏4 ממצאים, כולם תוקנו:**
    - **חשוב:** גרף שניות שנפתח שוב אחרי כמה שעות הוריד את כל הפער בבקשה אחת. עכשיו cache מסשן קודם, או כזה שלא רוענן יותר מחצי שעה, מתחיל מחדש מחצי השעה האחרונה.
    - **חשוב:** בסימול שקט, חצי שעה אחרונה בלי עסקאות פתחה גרף ריק שאי אפשר לגלול ממנו אחורה. עכשיו הטעינה הראשונה הולכת אחורה, עד סשן אחד, לחצי השעה שיש בה עסקאות.
    - **‏`record-alpaca.ps1`:** דף שחזר 200 אבל לא JSON סימן חלון כשמור. עכשיו הוא נחשב כישלון.
    - **‏`trade_rules`:** חלון שלא נשמר עד הסוף (בלי `.done`) נשאר בחוץ, והדוח אומר את זה.
  - **בדיקות מוטציה:** כל אחד משני התיקונים החשובים נתפס בבדיקה שלו.
  - **‏simplify:** לא רץ. הקוד החדש משתמש בפונקציות הקיימות (`partial`, ‏`merge`, ‏`_extend_seconds_back`), ואין כפילות.
- **בדיקות:** ‏backend ‏4,071 עוברות (ועוד הכישלון הקיים של `hurst_dfa`), ‏frontend ‏812, ‏E2E ‏65. ‏ruff, ‏pyright, ‏eslint, ‏tsc ו-prettier נקיים.
- **סטטוס:** ‏A2a הושלם ומחכה לדמו ולאישור. הבא ב-Phase A: ‏A2b (‏quotes ו-spread), ‏A3 (מידע חי) ו-A4b.

### 2026-11-29 — תוכנית Review 3
- **הבקשה:** סקירה גדולה ורחבה של כל האפליקציה, שמוצאת בעיות ומתקנת אותן, לפני Phase 5.
- **התוכנית:** ‏`docs/REVIEW3_PLAN.md`. שנים-עשר סבבים, לפי הסדר: ‏V0 (בסיס ומפה), ‏V1a (ליבת ה-backtest), ‏V4 (‏API ואבטחה), ‏V1b (ליבת ה-Planner), ‏V2 (אינדיקטורים), ‏V3 (נתונים), ‏V5a עד V5c (ה-frontend), ‏V6 (‏UX), ‏V7 (בדיקות ו-CI) ו-V8 (תיעוד וסקריפטים).
- **מודלים:** לכל סבב יש אפשרות מומלצת ואפשרות חסכונית. הבחירה המעורבת: ‏Opus 5.5 ב-high ל-V1a, ‏V1b ו-V4, והעמודה החסכונית לשאר, עם code-review ברמת high.
- **החלטות פתוחות, שיישאלו בתחילת V0:** כלי פיתוח חדשים, רמת ה-code-review, הממצאים הקלים, קיצור HANDOFF, ובחירת עמודת המודלים.
- **‏ROADMAP:** נוספו שורה וסעיף עם תיבות סימון לכל סבב.

### 2026-11-29 — ‏Review 3: ‏V0 ו-V1a (סקירה, לפני תיקונים)
- **‏README:** קוצר מ-226 שורות (36K תווים) לכ-150 שורות (8.9K תווים). כל הקישורים נשמרו (נבדק בסקריפט). הפיצ'רים מקובצים: ‏Charting, ‏Learning, ‏Research tools, ‏Backtesting, ‏Planner ו-Data. פסקת הפרטיות של Claude מדויקת.
- **‏V0:** כל ה-gates ירוקים.
  - **בדיקות backend:** ‏4,067 עברו, ‏coverage של 97%.
  - **בדיקות frontend:** ‏coverage של 79.9% בשורות (‏`@vitest/coverage-v8` הותקן בלי שמירה).
  - **פגיעויות:** אין.
  - **‏CI:** הריצות שבוטלו הן concurrency.
  - **‏bundle:** ‏1.5 MB בחתיכה אחת.
  - **זמני ריצה:** ‏backtest של 80 ms, צעד replay של 42 ms, ו-leaderboard של Position על 4 סימבולים ב-26 s.
  - **ממצאים:** ‏V0-1 עד V0-7 ב-`docs/REVIEW3.md`. הבולט: ה-lifespan לא סוגר את ה-stores, ולכן יש 6,282 ‏`ResourceWarning`.
- **‏V1a:** קראתי את ליבת ה-backtest ואת ה-API שלה. שני סוכנים סקרו את ה-leaderboard, ה-families, ה-research, ה-watchlist, ה-practice וה-ideas, ואימתתי את השחזורים שלהם. ‏15 ממצאים, ‏V1a-1 עד V1a-15 ב-`docs/REVIEW3.md`:
  - **‏`HISTORY_LIMIT`:** חותך את 5m ל-20,000 ברים, כשנה אחת.
  - **ה-luck check:** מוטה כש-`start` אינו בר 0 (1.0 במקום 0.28).
  - **‏ruin:** משאיר הון שלילי, וה-metrics וה-DSR מחושבים על סדרות שונות.
  - **‏`MIN_TRADES`:** סופר את סגירות ה-`end`.
  - **‏`har_volatility`:** עלות ריבועית ו-cache שלא עובד מ-9 סימבולים.
- **לא תוקן דבר:** המשתמש ביקש שאלות לפני מימוש. השאלות נשאלו בצ'אט: חמש ההחלטות הפתוחות של התוכנית, וההחלטות של V1a שמשנות מספרים (ADR).
- **‏HANDOFF:** לא קוצר, עד ההחלטה הרביעית.

### 2026-11-29 — ‏A2a אושר
- **אישור:** המשתמש אישר את A2a (נרות שניות, ‏ADR 0052) אחרי הדמו.
- **פתוח ב-Phase A:** ‏A2b (‏quotes ו-spread), ‏A3 (נתונים חיים), ‏A4b (‏corporate actions וקלטים ל-Phase 4). ‏A4a מחכה לאישור מפורש.
- **פתוח אצל המשתמש:** ההחלטה על הסבולת של `hurst_dfa` (הפרש של 2e-12 מול 1e-12).

### 2026-11-29 — ‏A4a אושר; ‏A2b שלב 1: הקלטת quotes וכלי מדידה
- **אישור:** המשתמש אישר את A4a (‏Data quality ו-ETH, ‏ADR 0045).
- **החלטות המשתמש ל-A2b:**
  - **תצוגה:** ה-spread בחלונית נפרדת מתחת לגרף (‏spread ממוצע בזמן לכל נר, בסנטים וב-bps), כבוי כברירת מחדל ונדלק בכפתור.
  - **חלוקה:** ‏A2b מודד ומציג ובונה טבלה לפי שעה ביום; ‏A4b מחבר אותה ל-backtester. ‏A2b לא נוגע ב-`app/backtest`.
  - **סדר:** קודם מדידה, כמו ב-A2a.
- **מה ידוע מה-SDK** (‏alpaca-py 0.45.0, קריאה בלבד): שדות `t, ax, ap, as, bx, bp, bs, c, z`; ‏`sort` ו-`asof` בבקשה; התיאור הוא רק "Level 1 ask/bid pair", בלי NBBO.
- **הקלטה:** ‏`record-alpaca.ps1` קיבל פונקציה אחת `Save-Pages` לעסקאות ול-quotes. בכל חלון של quotes הוא שומר:
  - את 1,000 ה-quotes שלפני החלון (`_prev.json`, ‏`sort=desc&limit=1000`): ההצעה האחרונה של כל בורסה, כדי לבנות את ה-NBBO כבר מתחילת החלון;
  - את גבולות החלון בתוך `.done`;
  - הדפסה של מספר הדפים והשניות, ושורת התקדמות כל 25 דפים.
- **חלונות ה-quotes:** חלונות שלוש הדקות שיש להם עסקאות (‏open, ‏mid ו-close של 24.11 לשלושת הסימולים, ‏halfclose), ועוד שלוש דקות של AAPL ב-2016-01-05 לבדיקת עומק. בנוסף: ‏meta של quote conditions לכל tape. חלונות ארוכים (שעה) יבואו אחרי שנדע כמה quotes יש בדקה.
- **כלי המדידה** `app/data/quote_rules.py`:
  - **שתי קריאות:** "as is" (כל שורה היא NBBO) ו-"rebuilt" (כל שורה היא הצעה של בורסה אחת, וה-NBBO נבנה מההצעה האחרונה של כל בורסה).
  - **הבחירה ביניהן:** לפי חלק השורות שבהן `bx != ax`. מ-5% ומעלה: "as is".
  - **קריטריון, קבוע מראש:** לכל היותר 1% מהזמן crossed, ולפחות 95% מהעסקאות שקובעות מחיר (לפי `RULES`) בטווח של סנט מה-bid וה-ask.
  - **עוד בדוח:** ‏spread ממוצע בזמן, ‏conditions עם שמות, ‏locked ו-one-sided, פרופיל לפי שעה, והערכה של מספר הדפים והשניות לחצי שעה.
  - **זמן ריצה:** כ-2.6 שניות על 600 אלף שורות סינתטיות.
- **בדיקות:** ‏`tests/unit/data/test_quote_rules.py` (8): ‏spread משוקלל בזמן (וקטור ידני), חיתוך אחרי הסגירה, ‏NBBO שנבנה מכמה בורסות ומה-quotes שלפני החלון, ‏PASS ל-"as is" ול-"rebuilt", ‏FAIL ל-crossed, וחלון בלי `.done`.
- **שרשרת הניקוי** (ponytail, ‏code-review, ‏simplify): תרוץ בסגירה של A2b, כמו ב-A2a.
- **הבא:** המשתמש מריץ את `record-alpaca.ps1` ואת `quote_rules`, ומדביק את הפלט ואת שורות 16–17 של `data/alpaca-probe.txt`. אחרי זה: החלטות על ימים, סימולים, עומק ואינטרוולים, ושלב 2 (הבנייה).
- **תוצאות שלב 1** (הקלטה מ-2026-11-24, חלונות של 2–3 דקות; ההקלטות רק במחשב של המשתמש):
  - **מה שורה היא:** ‏NBBO. ב-72% מהשורות `bx != ax` (‏51%–93% לפי חלון), וה-NBBO "שנבנה" מבורסות בודדות crossed כמעט 100% מהזמן, כצפוי מהצעות ישנות שלא עודכנו. לכן קוראים "as is".
  - **הקריטריון:** ‏PASS. ‏crossed ‏0.01% מהזמן, ו-96.91% מ-58,745 העסקאות שקובעות מחיר בטווח סנט מה-bid וה-ask.
  - **spread ממוצע בזמן (סנטים, bps):**

    | חלון | ‏AAPL | ‏SPY | ‏BRK.B |
    |---|---|---|---|
    | ‏open ‏(9:30–9:33) | ‏13.66 (3.94) | ‏5.23 (0.73) | ‏124.08 (21.66) |
    | ‏mid ‏(12:00–12:03) | ‏5.34 (1.52) | ‏3.10 (0.43) | ‏19.84 (3.44) |
    | ‏close ‏(15:58–16:00) | ‏1.74 (0.49) | ‏1.64 (0.23) | ‏14.09 (2.44) |

    ‏AAPL ב-2016-01-05 (10:00–10:03): ‏1.09 c ‏(1.05 bps). ‏AAPL ב-halfclose של 27.11: ‏3.11 c.
  - **פתיחה:** ה-spread רחב בפתיחה ונסגר תוך דקות (‏AAPL ‏15.9 → 11.9 c, ‏BRK.B ‏197 → 78 c בשלוש דקות).
  - **נפח:** שורות בדקה: ‏SPY ‏18–43 אלף, ‏AAPL ‏2–17 אלף, ‏BRK.B ‏100–1,400. חצי שעה של SPY היא 54–129 דפים, לפחות 17–41 שניות במגבלת 190 קריאות בדקה (בפועל כ-3 שניות לדף ב-PowerShell). ‏BRK.B: ‏1–5 דפים.
  - **עומק:** יש quotes ב-2016 (‏3,714 בדקה ל-AAPL, ‏condition `?`). ‏AAPL ב-2026 מצוטט ב-40 מניות ל-round lot (‏bs=80, ‏as=40 ב-probe).
  - **conditions:** כמעט הכול `R` ‏(Regular), ועוד שלוש שורות `O` ‏(Opening Quote) ב-tape A.
- **השאלה על רוחב ה-spread נסגרה** (הרצה שנייה של `quote_rules` על אותן הקלטות, 2026-11-29):
  - **הרוחב אמיתי:** בכל חלון החציון קרוב לממוצע. אין שורות עם כמות אפס ואין שורות שלא לפי סדר הזמן. השורות שתורמות הכי הרבה לממוצע הן הצעות `R` רגילות של 40 מניות ומעלה, כל אחת עד 2.4% מהממוצע. יוצאת דופן אחת היא BRK.B, שבו הצעות שקטות מחזיקות 7–23 שניות. לכן לא מסננים שורות.
  - **סנטים או bps:** ‏AAPL עלה מ-104$ ל-351$, ולכן בסנטים נראה שה-spread גדל. ב-bps ‏AAPL באמצע היום הוא 1.05 ב-2016 מול 1.52 ב-2026, כלומר באותו סדר גודל. הטבלה תשמור bps.
  - **מה שצוטט מול מה ששולם:** הטבלה משווה בין החציון של ה-spread המצוטט (משוקלל בזמן) לבין החציון של `2|p - mid|` בעסקאות שקובעות מחיר, בסנטים:

    | סימול | ‏open | ‏mid | ‏close | עסקאות ב-bid או ב-ask |
    |---|---|---|---|---|
    | ‏SPY | ‏5 / 3 | ‏3 / 2 | ‏1 / 1 | ‏64%–70% |
    | ‏AAPL | ‏13 / 5 | ‏5 / 2 | ‏2 / 1 | ‏42%–60% |
    | ‏BRK.B | ‏105 / 32 | ‏19 / 11 | ‏12 / 5 | ‏23%–30% |

    רוב העסקאות של AAPL ו-BRK.B מתבצעות בין ה-bid וה-ask, ולכן מה ששולם קטן ממה שצוטט. זה חציון לפי עסקה, מעסקאות מעורבות, מחלונות של שלוש דקות ביום אחד. לכן זה עוד לא קובע מה A4b יחייב.
  - **החלונית:** מציגה את ה-spread המצוטט, משוקלל בזמן, כמו שהמשתמש בחר.
  - **פתוח ל-A4b:** הטבלה לפי שעה ביום יכולה לשמור גם את מה ששולם.
  - **בדיקה לפני הטבלה:** ב-BRK.B השורות הרחבות ביותר (184–262 c) הן בין 09:30:08 ל-09:30:41, וב-tape A יש שלוש שורות `O`. צריך לבדוק מתי נרשמת עסקת הפתיחה: אם ההצעות הרחבות קודמות לה, הנקודה של 9:30 מתארת הצעות של לפני הפתיחה ולא את מה שמשלם מילוי ראשון.

### 2026-11-29 — ‏Review 3: תיקוני V1a-1 עד V1a-5 (‏ADR 0053)
- **החלטות המשתמש** (שאלות לפני מימוש, כולן ההמלצה):
  - **‏V1a-1:** היסטוריה מלאה בכל מקום, עם תקרה.
  - **‏V1a-3:** החוב של ruin נשמר.
  - **‏V1a-4:** סופרים רק יציאות אמיתיות.
  - **‏V1a-5:** ‏cache ו-fit אינקרמנטלי, עם סבולת שכתובה ב-ADR.
  - **‏V1a-2:** לא הייתה בו החלטה פתוחה, ומומש לפי ההמלצה.
- **‏V1a-1:** ‏`HISTORY_LIMIT` עלה מ-20,000 ל-250,000 ברים לכל אינטרוול, בכל המסלולים. ‏Day על 5m מ-2016 רץ עכשיו על כל התקופה. החיתוך `LONG`/`WARM` של ה-leaderboard פועל סוף סוף.
  - **הבדיקה:** לפני התיקון נטענו 20,000 ברים, אחריו 31,200.
  - **המחיר:** ‏leaderboard של Day על 10 סימבולים, 8 שנים ו-20 נקודות לוקח 140 s ו-519 MB (במקום 13 s).
- **‏V1a-2:** העותקים של בדיקת המזל מערבבים רק את הימים שנסחרו (`shuffled(..., first)`). ה-warm-up נשאר במקומו.
  - **הבדיקה:** "תמיד long" על drift בשליש האחרון. הפיזור של העותקים היה 0.88 לפני התיקון, ופחות מ-0.05 אחריו.
- **‏V1a-3:** פונקציית החזרים אחת, `metrics.bar_returns`, ל-metrics, ל-PSR, ל-DSR ול-bootstraps.
  - **תיקון לממצא:** הסדרות היו שונות רק כשההון יורד בדיוק ל-0 (לפני התיקון: בלי volatility).
- **‏V1a-4:** ‏`holdout.decided` סופר רק עסקאות שהכללים סגרו, בלי `end`.
  - **איפה:** במינימום של ה-leaderboard (30), באזהרה של ה-walk-forward (שם עסקה פתוחה בבר האחרון נספרת), וב-`trades` החדש של כל סימבול.
  - **הבדיקה:** 12 לפני התיקון, 6 אחריו.
- **‏V1a-5:** ‏`har_volatility` מחושב מסכומים מצטברים של $X^\top X$ ו-$X^\top y$ על עמודות ממורכזות. אם ה-cond של $X^\top X$ הוא 1e4 ומעלה, הוא נופל ל-lstsq על השורות.
  - **הדיוק:** עד ‎1.1e-13 מול הלולאה הישנה, שנשמרה כ-golden model, ב-rtol 1e-12.
  - **המהירות:** פי 15 על 20k ברים; 3.5 s על 157k.
  - **ה-leaderboard:** מריץ סימבולים בחוץ ונקודות בפנים, ולכן התחזית נבנית פעם אחת לכל סימבול וחלון. לפני התיקון: 108 חישובים ל-54 frames.
  - **ה-watchlist:** קורא את `market.vol`.
- **שרשרת הניקוי:**
  - **‏ponytail:** הסיר כפילות של `SymbolInfo` ובדיקה מיותרת.
  - **‏code-review ‏high**, ‏5 ממצאים:
    - **תוקן:** ‏cache של 32 היה מחזיק 32 frames של 250k ברים בזיכרון, ולכן במקומו הלולאה הפוכה וה-cache נשאר 8.
    - **תוקן:** ה-fallback לפי ה-cond, כדי שה-1e-12 יחזיק.
    - **תוקן:** ‏`trades` לכל סימבול, כדי שטבלת הפירוט תסתכם לשורה.
    - **לא שונה:** ה-JSON של backtest על 5m גדל פי 8, וזה המחיר של ההחלטה על היסטוריה מלאה. ה-commit המאוחד לא נכתב מחדש.
  - **‏simplify:** לא רץ, כי אין כפילות או מורכבות ששווה להסיר.
- **מיזוג:** ‏`origin/main` (‏A2b שלב 1 מה-session המקביל) מוזג בלי קונפליקטים.
- **הבא:** דמו ואישור; אחר כך V1a-6 עד V1a-15 (‏V1a-6, ‏V1a-8 ו-V1a-15 מחכים להחלטה).

### 2026-11-29 — ‏Review 3: תיקוני V1a-6 עד V1a-15 (‏ADR 0054)
- **החלטות המשתמש** (שאלות לפני מימוש, כולן ההמלצה):
  - **‏V1a-6:** ה-range מתפרסם על הבר האחרון שלו.
  - **‏V1a-8:** השנים של ה-CAGR על פני N הברים.
  - **‏V1a-13:** להשאיר ולתעד.
  - **‏V1a-15:** להשאיר את מונה הניסיונות השמרני.
  - **שאר הממצאים** (V1a-7, ‏9, ‏10, ‏11, ‏12, ‏14) לא היו בהם החלטות פתוחות.
- **‏V1a-6, ‏`opening_range` גרסה 2:** אורך הבר נלמד סיבתית, כמינימום הצעדים בתוך session עד הבר הנוכחי. הבר שמגיע לסוף ה-range מקבל אותו.
  - **הבדיקה:** ‏breakout בבר הראשון אחרי ה-range לא נכנס לפני התיקון, ונכנס אחריו.
  - **ה-golden model** עודכן לפי החלטת המשתמש (שינוי spec, לא תיקון בשביל בדיקה). טבלת ה-edge בדף הלימוד חושבה מחדש, והיא עדיין בתוך הרעש.
- **‏V1a-7:** הגבולות של חלונות ה-leaderboard וה-holdout עוגלו למטה לחצות UTC, וחלון נגמר איפה שהבא מתחיל.
- **‏V1a-8:** ‏CAGR על פני $Y \cdot N/(N-1)$ שנים. שני hand vectors עודכנו, עם הסבר.
- **‏V1a-9:** ‏research, ‏sweep, ‏walk-forward ו-luck דוחים `cursor` ‏(422), דרך `WholeHistoryRequest`.
- **‏V1a-10:** אם יש עלויות אחרות, הטקסט אומר "even without commission (the other costs kept)".
- **‏V1a-11:** שבוע נספר בשנה ובחודש שבהם הוא נסגר: היום המסחר האחרון שלו, מתוך ה-D1 (`row_days`, ‏`last_days`).
  - **הבדיקה:** ב-219 מתוך 300 חודשים היה הבדל לפני התיקון.
- **‏V1a-12:** ‏sweep שבו לאף נקודה אין את המדד: אין נקודה הכי טובה ואין idea, והפאנל מסביר למה.
- **‏V1a-13, ‏V1a-15:** תיעוד ב-ADR 0036, ב-ADR 0047, בדף הלימוד של Long-term וב-`strategies/README.md`.
- **‏V1a-14:** ‏`golden_pbo` (לולאה סקלרית על כל הפיצולים), ‏`stationary_index` (חולץ, אותם מספרים בדיוק), ובדיקות התפלגות לשני ה-bootstraps.
  - **mutation:** הבדיקות נכשלות על באגים שהוכנסו בכוונה.
- **שרשרת הניקוי:**
  - **‏ponytail:** לא נמצא מה לחתוך.
  - **‏code-review ‏high**, ‏5 ממצאים, כולם תוקנו (‏commit `98516a5`):
    - **ה-CAGR של ה-bootstraps:** עכשיו על אותו $Y_N$ של הריצה (`metrics.span_years`).
    - **futures ו-FX:** ה-session שלהם חוצה את חצות UTC. גבול בתוך session זז לבר הראשון של ה-session הבא (`signals.session_opening`), ב-leaderboard (חלונות ו-holdout) וגם ב-walk-forward, שבו אותו באג היה קיים על ברים תוך-יומיים.
    - **‏opening_range:** המגבלה ב-session הראשון של הנתונים תועדה (גאפ לפני צעד של בר אחד → ה-range נסגר בר אחד מוקדם).
    - **מחקר שמור עם cursor:** עדיין נפתח.
    - **mutation:** שלוש הבדיקות החדשות נכשלות בלי התיקונים.
  - **‏simplify:** לא רץ, כי התיקונים קטנים ואין בהם כפילות.
- **בדיקות:** ‏backend ‏4,136 עברו (259 skipped), ‏frontend ‏813 עברו, כל 9 ה-gates עברו, ‏E2E ‏65 עברו.
- **מיזוג:** ‏`origin/main` (‏A2b שלב 2, חלונית ה-spread, מה-session המקביל) מוזג בלי קונפליקטים. ‏`gen-api` לא שינה כלום, וה-typecheck ובדיקות ה-API וה-data עוברים.
- **הבא:** דמו ואישור של V1a (שני החלקים); אחר כך V1b לפי `docs/REVIEW3_PLAN.md`.

### 2026-11-30 — ‏A2b שלב 2: חלונית ה-spread והטבלה לפי שעה ביום (‏ADR 0055)
- **החלטות המשתמש לשלב 2** (כולן ההמלצה):
  - **חלונית:** רק בנרות של שניות (1s עד 30s). ב-1m ומעלה הכפתור `SPR` כבוי, וה-title שלו מפנה לטאב Data quality.
  - **ימים:** ‏20 הסשנים האחרונים שנסגרו, ועוד סשן אחד ברבעון מ-2016 (הראשון ב-15 בפברואר, במאי, באוגוסט ובנובמבר או אחריו). כיום 63 ימים, מהחדש לישן.
  - **נקודות:** כל 5 דקות בחצי השעה הראשונה ובחצי השעה האחרונה, וכל 30 דקות ביניהן: ‏23 ביום מלא, ‏17 בחצי יום. חצי השעה האחרונה שומרת את המרחק מהסגירה, ולכן 12:55 של חצי יום הוא ה-slot של 15:55.
  - **סימולים:** לפי דרישה. סימול נדגם בפעם הראשונה שמדליקים לו את החלונית (וב-A4b, כשמריצים עליו backtest), והדגימות נשמרות לתמיד.
  - **מה נשמר:** גם ה-spread המצוטט וגם מה ששולם (החציון של `2|p - mid|` בעסקאות שקובעות מחיר לפי `RULES` של A2a).
- **שלב 2a, ‏`app/data/quotes.py`:** סכומים לכל שנייה, `Q`, `R` ו-`D`, מה-NBBO שבתוקף. נר של Δ שניות הוא `100 ΣQ/ΣD` סנט ו-`1e4 ΣR/ΣD` ‏bps. ‏quote נספר כשיש לו שני צדדים והוא לא crossed, בלי קשר ל-condition.
  - **בדיקות:** וקטורים ידניים, ‏golden model סקלרי, ו-property: כל חלוקה של טווח נותנת אותם נרות כשכל חלק מתחיל מה-quote שבתוקף. על ההקלטות של המשתמש המודול נותן את אותם מספרים כמו `quote_rules`.
  - **כלי המדידה:** ‏`quote_rules` מדפיס עכשיו גם את 10 השניות הראשונות של חלון מול הדקה הראשונה שלו, ומתי נרשמת עסקת הפתיחה הרשמית מול ה-quotes הרחבים.
- **שלב 2b, החלונית:**
  - **ה-provider:** ‏`fetch_spread` מוריד את ה-quote שבתוקף ואז פרוסות של 60 שניות במקביל, בתוך ה-token bucket. קריאות רקע מחכות כל עוד גרף נטען (priority gate).
  - **ה-cache:** ‏`SpreadCache` ב-`bars.db`, בחלקים של חמש דקות על רשת השעון ורק בתוך סשן רגיל. חלק שמגיע לחיתוך של 16 הדקות נשמר אבל לא מסומן שלם, ולכן הבקשה הבאה לוקחת אותו שוב.
  - **פיצולים:** הסנטים נשמרים במחירי היום, ומתחלקים ב-split factor רק בקריאה. ה-bps לא צריכים factor. כישלון בקריאת ה-factors הוא 503.
  - **ה-API:** ‏`GET /api/spread`, עד שעה לבקשה; ‏422 לדקות ומעלה או לסימול בלי Alpaca.
  - **ה-frontend:** כפתור `SPR` (נשמר, כבוי כברירת מחדל), קו ב-pane משלו עם legend בסנטים וב-bps. החלקים של הטווח הנראה נטענים אחד אחד, מהחדש לישן, כדי שבקשות של נרות לא יחכו מאחוריהם. חלק נטען שוב 60–75 שניות אחרי כל טעינה, עד שה-backend יכול היה לשמור אותו שלם (כ-23 דקות מתחילתו).
- **שלב 2c, הטבלה לפי שעה ביום** (`app/data/spread_profile.py`):
  - **דגימה:** ‏10 שניות מכל נקודה (`SPAN_S`), שלוש קריאות לדגימה. בערך 4,300 קריאות לסימול, כ-23 דקות ב-190 קריאות בדקה, ברקע.
  - **ה-worker:** thread אחד, סימול אחד בכל פעם, הבקשה האחרונה קודמת. בקשה חדשה באמצע ריצה עוצרת אותה אחרי הדגימה הנוכחית, והסימול שרץ חוזר מיד אחרי החדש. ‏`stop()` נקרא ב-`close_stores`.
  - **פערים ושגיאות:** נקודה בלי quote נשמרת עם spread ריק, ונקודה בלי עסקה עם paid ריק. יום שאין לו quote בנקודת הפתיחה (הסימול עוד לא נסחר) נשמר ריק אחרי קריאה אחת. שגיאת provider לא שומרת כלום, עוצרת את הסימול ונשמרת כדי להציג אותה. דגימה של span אחר נדגמת שוב.
  - **ה-API:** ‏`GET /api/spread/profile` נותן חציונים לפי slot על 20 הסשנים האחרונים, ולפי שנה על כל הדגימות, ואת ההתקדמות ומצב הריצה. ‏`POST` מכניס את הסימול לראש התור. החלונית שולחת POST כשהיא נדלקת.
  - **טאב Data quality:** שתי טבלאות (לפי שעה בניו יורק ולפי שנה), שורת התקדמות, והסבר מה החציונים אומרים.
- **בדיקות:** ‏`test_spread_profile.py` ‏(10: נקודות, ימים, דגימה, ריצה פעם אחת, המשך אחרי כישלון, יום לפני הרישום, עצירה ו-span, הטבלה, סדר ה-worker ושגיאה שלו), ‏`test_spread_service.py` ‏(6), ‏`test_spread.py` ‏(5, כולל POST כש-offline שלא מפעיל thread). ב-frontend: ‏`spread.test.tsx`, ‏`BottomBar.test.tsx`, שתי בדיקות ל-Data quality, ו-E2E ‏`spread.spec.ts`.
- **מה עדיין זמני:**
  - **‏10 השניות:** ה-span זמני עד שהמשתמש מריץ את `quote_rules` ובודק ש-10 השניות מייצגות את הדקה שאחרי הנקודה. אם לא, משנים את `SPAN_S` וכל הדגימות של ה-span הישן נדגמות שוב בבקשה הבאה.
  - **נקודת 09:30:** אולי מתארת quotes של לפני עסקת הפתיחה (‏BRK.B: ה-quotes הרחבים ביותר בין 09:30:08 ל-09:30:41). ‏`quote_rules` מדפיס מתי עסקת הפתיחה נרשמת. עד הבדיקה, ‏A4b לא מחייב את ה-slot של 09:30 כעלות של מילוי ראשון.
  - **פיצול בזמן שהאפליקציה רצה:** ה-provider קורא את ה-factor של כל יום פעם אחת לכל process, ולכן פיצול חדש מגיע לסנטים בחלונית רק אחרי restart.
- **שרשרת הניקוי** (על קבצי A2b בטווח `94258fa~1..HEAD`; ה-commits של Review 3 באותו טווח לא נוגעים בהם):
  - **‏ponytail:** ‏`SpreadSums.concat` שימש רק בבדיקות ועבר אליהן; השדות של `Cell` קיבלו את השמות של ה-API, ולכן `_cell` ירד; בדיקת ה"טרי" ב-`useSpread` במקום אחד. נמצא גם race בבדיקת סדר ה-worker (היא חיכתה ל-"running", שנקבע לפני הקריאה הראשונה); הבדיקה מחכה עכשיו לכניסה ל-`spread_sample`, ועברה 60 פעמים ברצף.
  - **‏code-review ‏high**, ‏6 ממצאים, כולם תוקנו:
    - **חלון ה"טרי":** היה 20 דקות, אבל ה-backend מסמן חלק כשלם רק אחרי 21 דקות, ולכן הזנב של חלק שנטען ליד החיתוך לא נטען שוב. עכשיו החלון כולל גם את הרענון, את ה-tick ומרווח של דקה (כ-23 דקות), ובדיקה עם fake timers מוודאת שחלק שנטען שנייה לפני שהוא שלם נטען שוב (היא נכשלת עם החלון הישן).
    - **הטאב של Data quality:** לא התעדכן אחרי ה-POST של החלונית; ‏`useRequestSpreadProfile` כותב את התשובה ל-query.
    - **רענון:** השעון מתקדם כל 15 שניות, ולכן רענון מגיע אחרי 60–75 שניות במקום עד שתי דקות.
    - **טבלת השנים:** מוצגת גם בלי שורות של הסשנים האחרונים.
    - **‏CLAUDE.md:** ‏component אחד לקובץ (`profileTable` היא פונקציה רגילה).
    - **docstring:** ‏`day_factors` נקרא פעם אחת לכל process.
  - **‏simplify:** לא רץ, כי אחרי ponytail לא נשארה כפילות או מורכבות ששווה להסיר.
  - **בדיקה שנוספה בסוף:** ‏`AlpacaProvider.spread_sample` מול mock transport: שלוש קריאות, רק עסקאות שקובעות מחיר נכנסות ל-paid (odd lot לא), ו-`rows` הוא 0 ביום בלי quotes.
- **בדיקות בסגירה** (אחרי המיזוג עם V1a-6 עד V1a-15 מה-session המקביל): ‏backend ‏4166 עברו (בלי `hurst_dfa`), ‏frontend ‏823, ‏E2E ‏66, ‏ruff, ‏pyright, ‏eslint, ‏tsc ו-prettier נקיים.
- **מיזוג:** ‏`origin/main` (‏Review 3, ‏V1a-6 עד V1a-15, ‏ADR 0054) מוזג; ה-ADR של A2b עבר ל-0055, והקונפליקטים היו רק ב-HANDOFF ובאינדקס של ה-ADR.
- **פתוח:** ההחלטה של המשתמש על הסבולת של `hurst_dfa` (‏`test_regime_indicators_have_no_lookahead`: ‏2e-12 מול 1e-12; נכשלה לפני A2b ונשארה כך).

### 2026-11-30 — ‏Review 3: ‏V4, ה-API, האחסון והאבטחה (‏ADR 0056)
- **הסקירה:** קראתי את `app/main.py`, את כל ה-routers, את `app/storage`, את ההגדרות, את סקריפטי ההפעלה ואת הלקוחות של Alpaca ו-Claude. היו שני fuzzers, בלי רשת ובלי מפתחות:
  - אחד על כל route ב-OpenAPI עם ערכים פגומים.
  - אחד על 386 בקשות תקינות מהבדיקות, עם מוטציה של שדה אחד בכל פעם.
  - הזיכרון נמדד ב-tracemalloc.
- **החלטות המשתמש** (כולן ההמלצה):
  - **מגבלות:** זיכרון בלבד, 2 GB. אושר שוב אחרי שתיקנתי טענה שלי: יש מקסימום במסכים שעובר את 2 GB.
  - **‏trials:** למדוד, לתעד ולהשאיר.
  - **‏HANDOFF:** לקצר עכשיו.
  - **הסרת משפחה בזמן ריצה:** ‏409 עם הודעה.
  - **כל השאר:** לתקן הכול ולהריץ `security-review`.
- **התיקונים** (‏V4-1 עד V4-17 ו-V0-1 ב-`docs/REVIEW3.md`, ולכל אחד בדיקה שנכשלת לפני התיקון):
  - **‏V4-1, ‏DNS rebinding ו-CSRF:**
    - **‏Host:** רק `localhost`, ‏`127.0.0.1` ו-`::1` (‏`CHARTLAB_ALLOWED_HOSTS`).
    - **‏Origin:** ‏Origin זר בבקשת שינוי מקבל 403.
    - **מה זה סגר:** לפני התיקון דף זר יכול היה לשמור קובץ Python ולהריץ אותו.
  - **‏V4-6, מספרים:** ‏middleware דוחה כל מספר ב-body שאינו סופי או שגדול מ-±1e15 (‏422).
    - **מה זה סגר:** ‏38 שגיאות 500 ב-`/planner/run` ועוד.
    - **בנוסף:** ‏`brownian_reference` בלי overflow, ‏step של sweep קטן מדי, ופרמטר int ענק.
  - **‏V4-3, ‏V4-4, ‏V4-8, ‏V4-9:** ‏seed ≥ 0, ‏`LAST_DAY` = ‏2200-12-31, ושגיאת אזור זמן מקבלת 422.
  - **‏V4-5, ‏`ReturnShape` עם memory שלילי חזק:** נדחה. הגדרה שמורה שהכלל החדש פוסל מדולגת בהפעלה ונרשמת ב-log.
  - **‏V4-2 ו-V4-7, תקרת זיכרון של 2 GB:**
    - **‏withdraw simulate:** ‏400 B לעולם-חודש ועוד 50 B לנכס (לפני התיקון: ‏19 GB).
    - **‏sweep:** ‏70 B לנקודה × בר (לפני התיקון: ‏7 GB על 5m).
    - **זמן:** לא מוגבל, לפי בחירת המשתמש.
  - **‏V0-1, ‏lifespan:** בכיבוי עוצרים את ה-jobs, סוגרים את ה-stores ואת לקוח Claude.
  - **מרוצים:**
    - **מחיקת סימול סינתטי:** קוראת שוב watchlist שנשמר באמצע.
    - **‏`SyntheticSymbols.all()`:** רץ תחת lock.
    - **‏`Jobs.idle()` ב-leaderboard:** הבדיקה והכתיבה בצעד אחד. הסרת משפחה בזמן ריצה מקבלת 409.
  - **‏app.db:** ‏WAL ו-busy timeout של 30 s בכל חיבור.
  - **העוזר:**
    - תור משתמש ב-history מוגבל ל-5,000 תווים.
    - שם האסטרטגיה מ-Claude ניתן לשמירה (`/` הופך ל-`-`, עד 60 תווים, כמו ב-ideas).
  - **תרחיש:** קינון עד 64 רמות.
    - **הרגרסיה שנמצאה בדרך:** ‏body מקונן מעבר ל-parser החזיר 500 בגלל ה-middleware החדש. עכשיו הוא שוב 400.
  - **‏V4-17, ‏trials:** לכל כתיבה נמדדו ‏2.5 ms ב-1,000, ‏21.5 ms ב-10,000 ו-281 ms ב-100,000 (‏22 MB). זה תועד, בלי שינוי.
- **‏HANDOFF:** קוצר. היומנים הישנים עברו כמו שהם ל-`docs/history/handoff-log.md`, ו-CLAUDE.md מציין את החריגה מכלל האנגלית.
- **‏security-review:** אין ממצא בביטחון של 8 ומעלה. שתי הערות הקשחה תוקנו (`cb0138f`):
  - ‏Host שלא מצליחים לפרסר נדחה (fail closed).
  - כל סוג JSON נבדק, גם `+json` וגם אותיות גדולות.
- **שרשרת הניקוי:**
  - **‏ponytail ‏(full):** הוסר alias אחד ב-`main.py` (`dba0df6`). השאר כבר היה מינימלי.
  - **‏code-review ‏(high) על `22d4c1d..HEAD`:** תשעה ממצאים, ‏V4-R1 עד V4-R9 ב-`docs/REVIEW3.md`. שמונה תוקנו, ולכל אחד בדיקה שנכשלה לפני התיקון:
    - **‏V4-R1:** סימול סינתטי שדולג בהפעלה חסם את השם שלו. עכשיו יצירה חדשה מחליפה אותו.
    - **‏V4-R2 ו-V4-R8, ‏Origin:**
      - ‏Origin שלא מצליחים לפרסר החזיר 500, ועכשיו מחזיר 403.
      - נבדק גם ה-port: דף מ-localhost עובר רק בפורט של `CHARTLAB_CORS_ORIGINS` (5173, או 5183 ב-E2E), או כשהוא ה-origin של ה-backend עצמו (`/api/docs`).
    - **‏V4-R3, ‏`MIN_LIFT` = 0.5:** ממש מעל הגבול של V4-5 המחירים התפוצצו (בערך 1e281). ‏shape שה-memory שלו לוקח יותר מחצי מהצמיחה השנתית נדחה.
    - **‏V4-R4:** שדות ה-Planner מוגבלים ל-1e15 (`LARGEST`). לפני כן ערך מעל 1e15 שבר את כל הקריאות ואת ה-autosave.
    - **‏V4-R5:** ‏watchlist נקרא בלי סימול שה-universe כבר לא מכיר, כדי ש-race מול מחיקה לא ישאיר רשימה שאי אפשר לשמור.
    - **‏V4-R7:** ‏`saveable_name()` משותף לאסטרטגיות ול-ideas (‏`/`, תווי בקרה ושם של נקודות בלבד).
    - **‏V4-R9:** ‏`NoDecode` ב-`IsolatedSettings`.
    - **‏V4-R6:** לא נדרש שינוי. נבדק בפועל: הרשימה מחזירה 200, ורק ה-scenario העמוק עצמו מחזיר 500 (אפשר למחוק אותו).
  - **‏simplify:** לא רץ. התיקונים קטנים ואין כפילות להסיר, ו-V4-R7 אפילו איחד שני מקומות לאחד.
- **‏fuzz מוטציוני על הקוד המתוקן:** אפס 500. איטיים: ‏`/planner/run` ו-`/planner/study` עם 50 נכסים לקחו 10 עד 29 s (זמן בלבד, לא מוגבל לפי ההחלטה).
- **בדיקות:**
  - **‏backend:** ‏4227 עברו, 260 דולגו (fixtures שחסרים כאן). ‏ruff ו-pyright נקיים.
  - **‏frontend:** ‏824 עברו. ‏lint, ‏typecheck, ‏format ו-build נקיים.
  - **‏E2E:** ‏66 מתוך 66.
  - **‏`hurst_dfa`:** הבדיקה עברה בהרצה הזו, אבל ההחלטה על הסבולת עדיין פתוחה.
- **אושר על ידי המשתמש (2026-11-30):** ‏V4 אושר. ‏`MIN_LIFT` נשאר 0.5. בלשון המשתמש: "הרעיון לא להגזים ולא לשים מספרים מוזרים מדי".
- **הרקע להחלטה:** ‏memory שלילי מטה את הממוצע גם מתחת ל-`MIN_LIFT`. התיקון לממוצע הוא מסדר שני: ב-8% על 400 שנה הצמיחה השנתית הממוצעת יצאה ‏1.085 ב-lift 0.92, ‏1.108 ב-0.81 ו-1.18 ב-0.67. גבול הדוק יותר, או תיקון מדויק, משנים אילו shapes מתקבלים או את המספרים.

### 2026-11-30 — ‏Review 3: ‏V1b, ליבת ה-Planner (‏ADR 0057)
- **מה נסקר:** ‏`app/planner`, ‏`app/macro`, הסימולים הסינתטיים וה-routes שלהם, מול ADR 0018 עד 0035. ‏`code-review` ב-high על כל הנתיבים, וקריאה ידנית של `market`, ‏`home`, ‏`mortgage`, ‏`withdraw`, ‏`inflation`, ‏`xirr` ו-`deposits`.
- **התוצאה:** במסלול הרגיל אף מספר לא היה שגוי. נמצאו 10 ממצאים (‏8 low, ‏2 info), ונרשמו ב-`docs/REVIEW3.md`.
- **החלטות המשתמש** (כולן ההמלצה):
  - **‏V1b-8:** ‏XIRR נשאר על שנה של 365.25 יום. מתועד, ויש hand vector של הדוגמה של Excel.
  - **‏V1b-7:** ריבית בנק ישראל נשארת קבועה עד חודש בחלון היסטוריה. מתועד.
  - **‏V1b-5:** תזוזת המס ברגישות מזיזה כל מדרגה בטבלה.
  - **‏V1b-4:** אופק של N חודשים נגמר N חודשים אחרי היום הראשון.
  - **אחרי סגירת הבורסה** (מה-code-review): הפקדה עם שעה נקנית ב-open של יום המסחר הבא.
- **התיקונים:**
  - **‏V1b-1:** הפקדה עם שעה נקנית לפי התאריך בבורסה של אותו רגע (`buy_days`), ואחרי הסגירה ב-open הבא.
  - **‏V1b-2:** תיק בשקלים בלבד לא טוען שער דולר.
  - **‏V1b-3:** ‏`home.basis()` משותף ל-`run_home` ול-`forced_sale`.
  - **‏V1b-4:** ה-term בחודשים שלמים, ואופק של N חודשים נגמר N חודשים אחרי היום הראשון.
  - **‏V1b-5:** טבלת מדרגות זזה עם המס.
  - **‏V1b-6:** אזהרה על הפקדות ביום הסיום או אחריו.
  - **‏V1b-9:** ה-golden של חשבון השוק מתמחר את המילוי בעצמו (mid או close).
  - **‏V1b-10:** ה-property של המשכנתא מגריל כל גרייס.
- **הוכחת mutation:** כל בדיקה חדשה נכשלת בלי התיקון שלה. ‏mid של 0.51 מפיל 9 מקרים, וגרייס חתוך לחודש אחד מפיל את ה-property.
- **שרשרת הניקוי:**
  - **‏ponytail:** האזהרה של V1b-6 קיבלה ניסוח קבוע, כמו בתרחיש (`ba5e5a3`).
  - **‏code-review ‏high** על `09af5b4..HEAD`, ‏5 ממצאים:
    - **‏V1b-R1, ‏V1b-R2, ‏V1b-R3** תוקנו ב-`0b5525a`. התיקון הראשון של V1b-1 העביר הפקדה בלילה בירושלים ל-close של ניו יורק, מחיר מלפני ההפקדה. עכשיו אחרי הסגירה קונים ב-open הבא (החלטת המשתמש), והחיתוך מתחיל מיום הקנייה המוקדם.
    - **‏V1b-R4, ‏V1b-R5** (‏nits) נשארו ותועדו ב-ADR 0057.
  - **‏simplify:** לא רץ. התיקונים קטנים ואין בהם כפילות.
- **בדיקות:** ‏backend ‏4,231 עברו (260 skipped), ‏frontend ‏824 עברו, כל 9 ה-gates עברו, ‏E2E ‏66 עברו.
- **הבא:** ‏V2. ‏**‏V1b אושר על ידי המשתמש (2026-11-30).**

### 2026-11-30 — ‏Review 3: ‏V2, אינדיקטורים וניתוח (‏ADR 0058)
- **מה נסקר:** ‏`app/indicators` ו-`app/analysis`: עצמאות ה-golden models, ‏lookahead ו-lookback לכל 39 האינדיקטורים, המוסכמות של TradingView (‏§5), נימוק לכל tolerance רופף, המספרים בדפי הלימוד, וסגירת V0-2 (ה-`RuntimeWarning`s).
- **נקי:** ה-golden models עצמאיים. ה-lookback מכסה את ה-warm-up בכל האינדיקטורים (השגיאה הגדולה ביותר 2.3e-12). ברירות המחדל תואמות ל-TradingView. כל tolerance רופף מתרחב עם הקלט.
- **החלטות המשתמש** (כולן ההמלצה):
  - **‏V2-1 ו-V2-7:** לתקן את שניהם.
  - **‏V2-6:** ‏EMA מתחיל מחדש אחרי gap, כמו ב-Pine.
  - **‏V2-8:** ‏opening range על extended hours מתחיל ב-09:30.
  - **‏V2-11:** דפי הלימוד מצטטים את ה-edge כמו ה-lab.
- **התיקונים:**
  - **‏V2-1:** ‏`bars_per_year` סופר מרווחים על פני הטווח שלהם, ולא פתיחות. ה-HV השנתי היה גבוה ב-0.2% (יומי) עד כ-3% (חודשי). ‏HV עלה ל-version 2.
  - **‏V2-2:** ה-lookback של VWAP הוא כל ההיסטוריה.
  - **‏V2-3, ‏V2-4:** ‏`percent_rank` וה-wild bootstrap עובדים בבלוקים (ג'יגה-בייטים על שנה של נרות דקה).
  - **‏V2-5:** ה-filter view לא מריץ אינדיקטור שלא עוקב אחרי המחיר על 50,000 נרות.
  - **‏V2-6:** ‏`ema_recursive` מתחיל מחדש אחרי NaN או inf, וה-signal של MACD חוזר אחרי gap.
  - **‏V2-7:** ה"חודש" במפת המשטר הוא `horizon_bars(N)["month"]` של הגרף.
  - **‏V2-8:** דגל `regular_session`: ‏`opening_range` (‏version 3) רץ בלי נרות ה-pre-market.
  - **‏V2-9 ‏(V0-2):** אין יותר `RuntimeWarning`, ו-pytest נכשל על כל אחד.
  - **‏V2-10:** ‏Hurst DFA נותן אותם ביטים על prefix (סכומים במקום matmul).
  - **‏V2-11:** דפי הלימוד (כ-33 דפים) עודכנו למוסכמה של ה-lab ולמספרים עדכניים.
  - **‏V2-12:** ה-warm-up של התחזית נשאר חסם תחתון (won't fix).
- **שרשרת הניקוי:**
  - **‏ponytail:** ניקוי קטן (`c2f34e1`).
  - **‏code-review ‏high**, ‏5 ממצאים, כולם תוקנו:
    - **‏V2-R1 ‏(important):** ‏`bars_per_year` היה NaN אחרי עצירה של יותר משנה. תוקן.
    - **‏V2-R2:** הקפצת גרסאות.
    - **‏V2-R4:** ‏inf נחשב gap ב-EMA.
    - **‏V2-R5:** מהירות על gaps צפופים.
  - **‏simplify:** לא רץ. התיקונים ממוקדים ואין בהם כפילות.
  - **בהרצת השערים** hypothesis מצאה שתי אזהרות overflow, שעכשיו מפילות את pytest:
    - בתחזית, על מחיר קרוב ל-0. הושתקה ב-`forecast.location_and_scale` (`803c8c7`).
    - ב-VaR bands, אחרי מגמה קבועה (σ של רעש עיגול): הרצועה אינסופית ואין לה ערך בגרף, כמו קודם. הושתקה ב-exp, ונוספה בדיקה מכוונת שנכשלת בלי התיקון.
- **פתוח ל-V8:** ה-false alarms והטבלה לפי משטר בדף market-regime לא שוחזרו גם לפני הסבב.
- **בדיקות:** ‏backend ‏4,242 עברו (260 skipped), ‏frontend ‏824 עברו, כל 9 ה-gates עברו, ‏E2E ‏66 עברו.
- **הבא:** ‏V3. ‏**‏V2 אושר על ידי המשתמש (2026-11-30).**

### 2026-11-30 — ‏A2b: תוצאות `quote_rules` אצל המשתמש; ה-span של 10 שניות נשאר (‏ADR 0055)
- **ההקלטות:** ‏`test_alpaca_recordings.py` ‏9 מתוך 9, כולל `quotes.py` מול כלי המדידה על ה-quotes האמיתיים. ‏`quote_rules` ‏PASS.
- **‏10 שניות מול הדקה שאחרי ה-mark** (יום אחד של הקלטות):
  - **ברוב החלונות:** עד 12% ב-7 מתוך 11. היחס החציוני כ-1.05, ו-8 מתוך 11 מעל 1.
  - **חריגים:** הפתיחה של AAPL ‏(+49%, ה-spread נסגר מהר בדקה הראשונה) ו-BRK.B הדליל (‏±23%).
  - **החלטת המשתמש:** להשאיר `SPAN_S = 10` (ההמלצה). דקה שלמה הייתה עולה פי 1.2 עד 1.5 בקריאות.
- **נקודת 09:30:** עסקת הפתיחה הרשמית נרשמת בתוך חצי שנייה מ-09:30:00, וה-quotes הרחבים של BRK.B באים אחריה. ה-slot של 09:30 הוא השוק מיד אחרי המכרז. ‏A4b יחליט אם מודל ה-Day ממלא במכרז (בלי spread) או בפקודת שוק.
- **‏`Pandas4Warning`:** מגיעה מ-`exchange_calendars` כשהיא בונה את לוח השנה של NYSE, לא מהקוד שלנו. לא משפיעה היום.
- **‏`hurst_dfa`:** נסגר ב-V2-10 (‏ADR 0058). הבדיקה `test_regime_indicators_have_no_lookahead` עוברת עם הסבולת 1e-12.
- **עודכנו:** ‏ADR 0055 (המדידה והמשמעות של 09:30 במקום ההסתייגויות) ו-`docs/ALPACA_PLAN.md`. אין שינוי קוד.
- **‏A2b אושר על ידי המשתמש (2026-11-30).** הבא: ‏A3.

### 2026-11-30 — ‏Review 3: ‏V3, שכבת הנתונים (‏ADR 0059)
- **מה נסקר:** ‏`app/data` ו-`app/models`:
  - ה-providers ‏(Yahoo, ‏Alpaca, ‏Tiingo, ה-fixtures), ה-cache ותכנון הטווחים החסרים;
  - ‏resample, ‏sessions, ‏DST, ימים מקוצרים וחגים;
  - ה-rate limiter, ה-backoff וה-circuit breaker;
  - כלל הבטיחות של Alpaca;
  - נרות השניות (‏A2a), ה-quotes וה-spread (‏A2b), ‏`trade_rules` וה-collector.
- **נקי:**
  - לוח השנה של NYSE: ימים מקוצרים נסגרים ב-18:00 UTC, הפתיחה ב-DST, חגים, והלוח ידוע עד 2027-11-30.
  - נרות שחוצים חצות UTC, ‏`start`/`end`/`until` שכוללים את הקצוות, וה-grid של ETH.
  - ה-token bucket.
  - רק `data.alpaca.markets`, והמפתחות רק ב-headers.
- **החלטות המשתמש** (ההמלצות, חוץ מ-V3-6):
  - **‏V3-1:** נרות 5s–30s מיושרים לשעון.
  - **‏V3-2, ‏V3-3, ‏V3-4 וה-nits:** לתקן את כולם.
  - **‏V3-5:** סריקת הבטיחות על כל מה שרץ.
  - **‏V3-6:** ה-collector לא אוסף ‏`+ext`, רק תיעוד.
- **התיקונים:**
  - **‏V3-1 ‏(נוגע ל-A2b):** נרות 5s–30s התחילו בשנייה הראשונה שב-cache (:13, :18), וחלונית ה-spread הראתה לכל נר spread של חלון אחר. עכשיו הם על ה-grid של 09:30, והזמן של נר הוא תחילת הבלוק שלו.
  - **‏V3-2:** קריאה שנחסמה ב-`_ensure_seconds` נספרה ככשל, וגרף 1s החזיק את ה-breaker של Alpaca פתוח בלי סוף. כל סדרות Alpaca הוגשו stale.
  - **‏V3-3:** פרוסת עסקאות נגמרת ב-`.999999999Z`, ולא ב-`.999Z`.
  - **‏V3-4:** תשובה פגומה (‏HTML, ‏null, שדה חסר) היא `ProviderError` ולא 500 (`providers.base.parses`).
  - **‏V3-5:** סריקת הבטיחות כוללת את `strategies/`, ‏`frontend/e2e`, את קבצי ה-config ואת `.js`/`.mjs`.
  - **‏V3-7:** טאב איכות הנתונים מסמן 1s כ-stale אחרי 60 s.
  - **‏V3-8:** ‏`session_start` דוחה דקות של 60 ומעלה.
  - **‏V3-9:** בחורף, השעה הבודדת של after-hours מהיום הקודם בקצה הישן של ETH נחתכת.
- **שרשרת הניקוי:**
  - **‏ponytail:** דגל במקום `try` מקונן ב-V3-2 (`94c5336`).
  - **‏code-review ‏high**, שני ממצאים, שניהם תוקנו (`943f916`):
    - **‏V3-R1 ‏(important):** ה-cache של 1s התחיל בשנייה כלשהי, והנר הראשון של 5s–30s יצא קצר. עכשיו הוא מתחיל על grid של 30 s.
    - **‏V3-R2:** בדיקת הבטיחות לא דורשת יותר קובץ ב-`strategies/`.
  - **‏simplify:** לא רץ. התיקונים קטנים ואין בהם כפילות.
  - **היסטוריה:** קומיט אחד ב-branch נכשל ב-pyright וב-ruff (טיפוס של `dict.fromkeys`, ‏import שנפל לקומיט הלא נכון). ההיסטוריה המקומית תוקנה ב-rebase לפני ה-push, וכל קומיט נבדק לבד.
- **נשאר אצל המשתמש:** `record-alpaca.ps1` נשאר עם `.999`, כי ההקלטות קיימות.
- **בדיקות:** ‏backend ‏4,251 עברו (260 skipped), ‏frontend ‏824 עברו, כל 9 ה-gates עברו, ‏E2E ‏66 עברו. ‏`tests/property` פעמיים (45 ו-45). כל קומיט של הסבב שנוגע ב-backend עבר לבד ruff, ‏pyright ובדיקות שכבת הנתונים.
- **הבא:** ‏V5a, ‏V5b ו-V5c ב-session אחד. ‏**‏V3 אושר על ידי המשתמש (2026-11-30).**

### 2026-11-30 — ‏A3 שלב 1: החלטות המשתמש וסקריפט הבדיקה של ה-stream
- **החלטות המשתמש ל-A3** (כולן ההמלצה, חוץ מהחלוקה):
  - **הזנב של 15 הדקות:** הדקות הסגורות נשארות מ-Yahoo (נפח מלא), ו-IEX מזיז רק את המחיר של הנר המתהווה.
  - **גרף שניות:** נשאר 15 דקות אחורה, כולו SIP.
  - **‏Watchlist:** ‏stream לעד 30 סימולים (הגרף הפתוח קודם, ואחריו ראש הרשימה), ו-snapshot כל 5 שניות לשאר.
  - **חלוקה:** סבב אחד, בלי A3a ו-A3b.
- **מחוץ לסבב:** ‏spread חי. ה-quotes של IEX הם של בורסה אחת ולא ה-NBBO.
- **‏`scripts/alpaca_stream_probe.py`** (רץ רק אצל המשתמש; ה-stream לא נגיש מהענן). בודק ומקליט:
  - **ספרייה:** ‏`websockets` (כבר מותקנת דרך yfinance) משלימה חיבור אמיתי תחת Smart App Control.
  - **‏`v2/test`:** ההודעות של session שלם, ומה מקבל מפתח שגוי.
  - **‏`iex`:** ‏30 סימולים, מה מקבל ה-31, ‏20 שניות של עסקאות והאיחור שלהן.
  - **חיבור שני:** על `iex` ועל `delayed_sip` בזמן שהראשון פתוח, והאם הראשון שורד.
  - **‏`delayed_sip` לבד** (האם Basic מקבל אותו), ומה `sip` עונה.
  - **‏REST:** ‏snapshot של כל הסימולים בקריאה אחת על `iex` ועל `delayed_sip`, ונרות דקה של `iex` עד עכשיו.
- **מפתחות:** ב-stream הם נשלחים בגוף הודעת ה-auth. ההודעה נשמרת בלי המפתחות, ושום דבר לא נשמר אם מפתח מופיע בפלט.
- **הקלטות:** ‏`data/alpaca-recordings/stream-*.jsonl`, לא נכנסות ל-git.
- **בדיקת הבטיחות:** ‏`test_alpaca_safety.py` נכשלת עכשיו גם על websocket לכל host שאינו `stream.data.alpaca.markets`.
- **נבדק כאן:** הסקריפט רץ מול שרת websocket מקומי שמדמה את הפרוטוקול (auth, ‏405, ‏406, ‏409, עסקאות), והמפתחות לא הופיעו בשום קובץ.
- **הבא:** התוצאות של המשתמש, ואז המימוש (‏thread של ה-stream, ‏SSE, הנר החי, ה-watchlist).

### 2026-11-30 — ‏A3 שלב 2: מחירים חיים מה-stream של IEX (‏ADR 0060)
- **תוצאות ה-probe אצל המשתמש** (‏10:23 ניו יורק, חשבון paper על Basic): הכול עבר.
  - **ספרייה:** ‏`websockets` 17.4 נטענת תחת Smart App Control, כולל המודול ה-native.
  - **מגבלה:** ‏30 סימולים. הסימול ה-31 מקבל 405 והחיבור נשאר.
  - **חיבור שני ל-`iex`:** ‏406, והראשון שורד. ‏`delayed_sip` מתחבר לצידו (חיבור אחד לכל feed).
  - **‏`delayed_sip`:** עובד ב-Basic באיחור של 900 שניות בדיוק. לא בשימוש, כי ההשלמה מ-SIP ב-REST כבר קיימת.
  - **‏snapshot:** ‏31 מתוך 31 סימולים בקריאה אחת.
  - **השעון של המשתמש מקדים בכ-4.5 שניות.** לכן עסקה משויכת לדקה לפי הזמן שלה עצמה.
- **‏backend:**
  - **‏`app/data/providers/alpaca_stream.py`:** הפרוטוקול (‏auth, ‏subscribe, שגיאות), וסינון עסקאות לפי ה-`RULES` של A2a.
  - **‏`app/data/live.py` ‏(`LiveFeed`):** ‏thread אחד ל-websocket (עד 30 סימולים, ‏reconnect מ-1 עד 30 שניות) ו-thread שני ל-snapshot כל 5 שניות בזמן סשן רגיל. החיבור נפתח ב-subscriber הראשון ונשאר 45 שניות אחרי האחרון.
  - **‏`BarService._live_over`:** דקות ה-IEX מונחות על הזנב של Yahoo. הטווח והסגירה של נר עוקבים אחרי העסקאות, ודקה ש-Yahoo עוד לא הביא מתווספת בלי נפח. בלי זנב לא מתווסף כלום.
  - **‏`GET /api/live`:** ‏SSE עם האירועים `status` ו-`ticks` (לכל היותר 4 בשנייה). בלי Alpaca התשובה 204.
  - **אחסון:** שום דבר חי לא נכתב ל-`bars.db`.
- **‏frontend:**
  - **‏`api/live.ts`:** ‏`EventSource` אחד לדף. הגרף מקבל כל batch מיד, וה-store של ה-watchlist פעם בשנייה.
  - **הגרף:** ‏`ChartEngine.setLastPrice` מזיז רק את הנר האחרון. עסקה אחרי הנר האחרון מבקשת את הדף החדש פעם אחת. ה-legend מציג את הנר כפי שצויר.
  - **מתי אין עדכון חי:** נרות שניות, שבוע וחודש, ‏Heikin Ashi ו-replay. נר יומי זז רק אם הוא של היום בניו יורק.
  - **ה-watchlist:** מחיר חי גובר על ה-quote רק אם העסקה בסשן רגיל ולא ישנה מה-poll ביותר מ-15 דקות. השינוי היומי מחושב מול הסגירה הקודמת לפי תאריך.
  - **תג `Live`** בשורה התחתונה: מצב החיבור, וכמה סימולים ב-stream וכמה ב-snapshot.
- **מפתחות:** נשלחים בגוף הודעת ה-auth. ה-logger של הספרייה לא מגיע ל-DEBUG (שם היא מדפיסה כל frame), והמפתחות נמחקים מכל טקסט של שגיאה.
- **כיבוי השרת:** דף פתוח מחזיק את ה-SSE לתמיד, ו-uvicorn מחכה לחיבורים פתוחים. ‏`dev.ps1` ו-`dev.sh` מעבירים `--timeout-graceful-shutdown 3` (נבדק: בלי זה הכיבוי נתקע).
- **נבדק כאן, בלי Alpaca:**
  - **שרת אמיתי:** ‏uvicorn עם feed מדומה. האירועים זורמים, וניתוק הלקוח משחרר את הסימולים.
  - **דפדפן אמיתי** (‏Playwright): התג `Live` מופיע, הנר האחרון וה-legend זזים, והמחירים ב-watchlist מתעדכנים.
- **לא נבדק כאן:** החיבור ל-Alpaca עצמו. זה חלק מהדמו אצל המשתמש.
- **בדיקות הקלטה חדשות** (רצות רק אצל המשתמש): ה-`RULES` מכירים כל condition שה-stream של IEX שלח, זמן העסקה קרוב לזמן ההגעה, הודעת ה-auth השמורה בלי מפתחות, וה-snapshot נקרא נכון.
- **מחוץ לסבב:** ‏spread חי, זנב חי בגרף שניות, וה-stream של `delayed_sip`.
- **שרשרת הניקוי:**
  - **‏ponytail** (פעמיים: מעבר ידני לפני הסקירה, והסקיל עצמו אחריה): קוצץ export אחד שלא היה בשימוש (`WATCHLIST_COMMIT_MS`). לא נמצא קוד מת או הפשטה מיותרת.
  - **‏code-review ‏high** על `fbe6a98..HEAD`, ‏8 ממצאים:
    - **לולאת רענון (חשוב):** רענון שלא הביא נר חדש גרם לגרף לבקש שוב בכל tick. תוקן: מה שכבר התבקש נשמר לפי זמן הנר האחרון.
    - **‏tick ישן דורס נר סופי (חשוב):** דף חדש מקבל קודם את העסקה האחרונה הידועה של כל סימול, והיא יכלה לדרוס את הסגירה של נר יומי אחרי שעות המסחר. תוקן: הגרף מקבל רק עסקה מהדקה האחרונה.
    - **צבע ב-hollow (חשוב):** הנר החי נצבע מול הפתיחה של עצמו ולא מול הסגירה הקודמת. תוקן.
    - **התג `Live`:** נשאר ירוק כשהחיבור ל-backend נפל. תוקן: מציג `Live …` עד שהחיבור חוזר.
    - **מפתחות:** טקסט של סירוב מהשרת לא עבר ניקוי מפתחות. תוקן: כל טקסט מנוקה לפני log או סטטוס.
    - **‏405:** סימול שנדחה בגלל מגבלת התוכנית הוצג כחי בלי הודעה. תוקן: הודעה בסטטוס וב-log.
    - **סקריפט ה-probe:** פתח חיבורים בצורה ש-websockets הוציאה משימוש. תוקן (`legacy=True`).
    - **ה-watchlist אחרי הסגירה:** עד 15 דקות מוצגת העסקה האחרונה של IEX ולא מחיר מכרז הסגירה. לא שונה: גם ה-quote היומי מתרענן כל 15 דקות. נרשם ב-ADR.
  - **‏simplify:** לא רץ כסקיל. הכפילות היחידה הייתה `EventSource` מדומה בשני קובצי בדיקה, והיא אוחדה ביד.
  - **בדיקות מוטציה:** כל אחד משלושת התיקונים החשובים מפיל בדיקה כשמבטלים אותו.
- **נתיב הספרייה של האפליקציה** (`with connect(...)`, ‏login, ‏`recv` עם timeout) נבדק מול שרת websocket אמיתי מקומי: עובד, ובלי אזהרת deprecation.
- **מיזוג:** ‏`origin/main` (‏Review 3, ‏V3, מה-session המקביל) מוזג. ה-ADR של A3 עבר ל-0060, כי 0059 נתפס שם. הקונפליקטים היו רק ב-HANDOFF ובאינדקס של ה-ADR.
- **בדיקות בסגירה, על העץ הממוזג:** ‏backend ‏4,284 עברו (262 דולגו), ‏frontend ‏859, ‏E2E ‏66 מתוך 66. ‏ruff, ‏pyright, ‏eslint, ‏tsc, ‏prettier ובדיקת ה-API נקיים.
- **‏A3 אושר על ידי המשתמש (2026-11-30).** הבא: ‏A4b.

### 2026-11-30 — ‏A4b, חלק ראשון: ה-spread הנמדד ב-backtester ואינדיקטורים על הזנב (‏ADR 0061)
- **‏A3 אושר על ידי המשתמש.** החלטות המשתמש ל-A4b:
  - **איזה spread:** בחירה בהגדרות הריצה (מצוטט כברירת מחדל, או מה שעסקאות שילמו).
  - **הפתיחה:** מילוי בנר הראשון הוא פקודת שוק ומשלם את ה-slot של 09:30.
  - **שנים קודמות:** צורת היום מהסשנים האחרונים, מותאמת לשנת המילוי.
  - **אינדיקטורים:** להמשיך אותם על הנרות הזמניים.
- **אינדיקטורים על הזנב** (`BarService._bars_intraday`): בקשה שמגיעה מעבר לנרות השמורים מקבלת את הזנב הזמני. דף ישן יותר (גלילה אחורה) לא מקבל.
- **העקומה** (`SpreadCurve` ב-`app/data/spread_profile.py`): החציון של 20 הסשנים האחרונים בכל אחד מ-23 הסימונים, לינארי ביניהם, כפול היחס בין החציון של שנת המילוי לחציון של אותם סשנים אחרונים. מוכנה רק כשלכל סימון יש ערך ב-5 סשנים לפחות.
- **ב-engine:** כל מילוי משלם חצי מה-spread של הרגע שלו: פתיחת הנר, סגירתו, או הרחב מבין השניים לרמה שנפגעה בתוך הנר. גם buy-and-hold משלם.
- **ההגדרה** `settings.spread` (‏`off`, ‏`quoted`, ‏`paid`): ברירת המחדל ב-API היא `off`, כדי שריצות שמורות לא ישנו משמעות. הטאב שולח `quoted` לריצה חדשה.
- **מתי לא מחויב:** נרות יומיים ומעלה (מכרזים), וסימול שהטבלה שלו עוד לא מוכנה. במקרה הזה הדגימה מתחילה ברקע והריצה אומרת זאת.
- **עקביות:** העקומה של סימול נקראת פעם אחת לכל בקשה. כל עשר נקודות הקצה שמריצות את ה-engine מקבלות את ההגדרה.
- **התשובה אומרת מה חויב:** העמודה, מספר הסשנים והאחרון שבהם. בריצה על watchlist: לכל סימול.
- **בדיקות:**
  - **‏golden:** המונח נכתב בנפרד ב-golden model, וה-engine שווה לו על 400 מקרים אקראיים. ארבע מוטציות נתפסות.
  - **ידני:** וקטורים לכל סוג מילוי ולעקומה (כולל חצי יום ושנה בלי דגימות).
  - **‏property:** עלות גבוהה יותר, כולל spread רחב יותר, אף פעם לא מעלה את ההון הסופי.
  - **‏API ו-frontend:** מה חויב, מה לא, וההערה לכל מקרה.
- **סקריפט חדש:** ‏`scripts/record-corporate-actions.ps1` מקליט תשובות של `/v1/corporate-actions` ומדפיס את המבנה שלהן. לא הורץ כאן (אין PowerShell בענן).
- **הבא:** הפלט של המשתמש, הקורא של פעולות החברה וההשוואה מול Yahoo, ואז שרשרת הניקוי והסגירה.

### 2026-11-30 — ‏Review 3: ‏V5a, ‏V5b ו-V5c, ה-frontend (‏ADR 0062)
- **בקשת המשתמש:** שלושת הסבבים ב-session אחד, לפי `docs/REVIEW3_PLAN.md`.
- **סקירה:** ‏13 ממצאים ב-`docs/REVIEW3.md`: ‏V5a-1 עד V5a-8, ‏V5b-1 עד V5b-4 ו-V5c-1. רובם מרוצים בין בקשה לבחירה מאוחרת יותר.
- **החלטות המשתמש** (כולן ההמלצה):
  - **‏V5a-1:** הערכים האחרונים של כל instance נשארים בזמן שהבאים נטענים.
  - **‏V5a-4:** ‏1D ו-5D סופרים לפי התאריך בבורסה.
  - **‏V0-3:** ה-Planner והטאב Strategy נטענים לפי דרישה.
  - **‏V0-5:** להוריד את ה-exports שבשימוש רק בקובץ שלהם.
- **התיקונים (‏ADR 0062), כל אחד עם בדיקה שנכשלת לפני:**
  - **קווי אינדיקטור לא מהבהבים:** ברענון הדקה, בדף ישן יותר ובשינוי אורך. לכל instance מפתח משלו, ולכן גם האזהרה `Duplicate Queries` מה-E2E נעלמה. אותו תיקון ב-Combine rules lab (‏V5c-1).
  - **‏1D ו-5D:** לפי הסשן בבורסה, כולל סשן שחוצה חצות (futures, ‏forex, שעות מורחבות), ומחכים לרשימת הסימולים.
  - **שכבות על הגרף:** ‏signals, תחזית ו-gaps רק על הנרות של הסימול שלהן.
  - **ציורים:** נשמרים לסימול שבו נעשו, גם במעבר סימול בזמן שמירה.
  - **רענון דקה בזמן דף ישן:** רץ שוב כשהדף נכנס.
  - **ציר הזמן:** מציג שניות כשכל שני נרות קרובים מדקה.
  - **ריצה שנכשלה רצה שוב** (backtest, ‏sweep, ‏walk-forward, בדיקת מזל).
  - **הסבר של Claude:** נשאר עם המחקר שהוא הסביר.
  - **בחירה מאוחרת גוברת:** על טעינה איטית של אסטרטגיה שמורה, מודל ב-leaderboard או מחקר שמור.
  - **‏End practice ו-Delete:** חסומים בזמן שהבקשה רצה.
  - **טעינה לפי דרישה:** ה-chunk הראשי ירד מ-1,538 ל-1,305 kB (‏471 ל-403 kB ב-gzip).
  - **‏exports:** ‏29 ירדו.
- **ללא שינוי:** חיפוש ה-spread לפי זמן הנר (‏V5a-7), כי ה-floor היה זהות מאז ADR 0059.
- **שרשרת הניקוי:**
  - **‏ponytail ‏(full):** ה-diff רזה. רק הערה אחת חזרה למקומה.
  - **‏code-review ‏high:** שישה ממצאים, כולם תוקנו:
    - **‏error boundary (חשוב):** כשל בטעינת panel לפי דרישה הלבין את כל האפליקציה. עכשיו `LazyBoundary` מציג הודעה במקום ה-panel, גם ב-learn drawer.
    - **‏placeholder:** כפונקציה, בלי סריקה של ה-cache בכל render.
    - **ה-labs:** חולקים שוב את ה-cache.
    - **‏signals:** לא מהבהבים ב-transform.
    - **‏Delete:** חוסם כל session בנפרד.
    - **‏1D/5D:** מחכים לרשימת הסימולים.
  - **‏simplify:** לא רץ. התיקונים קטנים ומקומיים, ואין כפילות.
- **‏UX ונגישות ל-V6:** הסקירה לא רשמה רשימה כזו. ארבעה דברים שראיתי בזמן התיקונים נרשמו בסוף `docs/REVIEW3.md`, ביניהם Delete של session תרגול בלי אישור. ‏V6 עושה את המעבר המלא.
- **מיזוג:** ‏`origin/main` (‏A4b מה-session המקביל) מוזג. ה-ADR של הסבב עבר ל-0062, כי 0061 נתפס ע״י A4b. הקונפליקטים היו רק באינדקס ה-ADR וב-imports של `StrategyBacktest.tsx`.
- **בדיקות בסגירה, על העץ הממוזג:** ‏backend ‏4,293 עברו (262 דולגו), ‏frontend ‏887, ‏E2E ‏66 מתוך 66, בלי האזהרה `Duplicate Queries`. כל 9 ה-gates עברו (‏ruff, ‏pyright, ‏eslint, ‏prettier, בדיקת ה-API, ‏tsc). כל אחד מ-19 ה-commits של ה-frontend בסבב עבר לבד tsc, ‏eslint, ‏prettier והבדיקות שקשורות אליו.
- **‏V5a, ‏V5b ו-V5c אושרו על ידי המשתמש (2026-11-30).** הבא: ‏V6.

### 2026-11-30 — ‏Review 3: ‏V6, ‏UX ונגישות (‏ADR 0063)
- **בקשת המשתמש:** ‏V6 לפי `docs/REVIEW3_PLAN.md`, מהתשובות שנרשמו לפני הסבב. מתחילים מארבעת הדברים שבסוף `docs/REVIEW3.md`, ושואלים לפני מימוש.
- **סקירה:** כל מסך ב-1440 וב-960 (‏31 מסכים, 62 צילומים), סריקת axe-core על כל אחד, מעבר Tab עם טבעת ה-focus, ‏focus trap ב-5 דיאלוגים, וחישוב contrast לכל ערכה × accent. ‏20 ממצאים (‏V6-1 עד V6-20) ב-`docs/REVIEW3.md`.
- **החלטות המשתמש:** כולן ההמלצה. ה-contrast בתור tokens לטקסט. כפתור עם מילה נקרא בשם המילה, וקיצורים נשארים במילים. טקסט קטן עולה ל-12px.
- **התיקונים (‏ADR 0063), לכל ממצא חשוב בדיקה שנכשלת לפני התיקון:**
  - **‏contrast (‏V6-1 עד V6-4):**
    - **tokens חדשים:** ‏`--color-accent-text`, ‏`--color-up-text` ו-`--color-down-text`, ו-muted חזק יותר בכל ערכה.
    - **טבעת ה-focus:** הולכת אחרי accent-text, ולכן עוברת 3:1 על כל משטח.
    - **כפתורים:** ה-hover של הכפתור הראשי מכהה. כפתור ה-danger עבר ל-`--color-danger` (לבן על `#f23645` היה 3.9).
    - **הבדיקה:** ‏`styles/tokens.test.ts` מפרק את `tokens.css` ובודק כל אחת מ-24 הצירופים.
    - **הגרף:** הצבעים שלו לא השתנו.
  - **נוסחאות בדפי הלימוד:** הצבעים של `\textcolor` מעורבבים 45% עם צבע הטקסט, ב-rehype step (`katexColours.ts`). ‏CSS לא עבד, כי Chrome לא פותר `currentColor` בתוך `color-mix` על `color`.
  - **ה-planner (‏V6-5):** ‏`inert` על כל מה שמתחתיו.
  - **מחיקות (‏V6-6, ‏V6-7):** ‏`ConfirmDialog` שמציין את ה-session או את הטבלה.
  - **‏panel שלא נטען (‏V6-8):** כפתור Reload page. ה-drawer מציג את ההודעה במקום שלו.
  - **‏Loading (‏V6-9):** מופיע רק אחרי 300ms.
  - **שמות נגישים (‏V6-11):** כפתור עם מילה נקרא בשם המילה, וה-tooltip נשאר ארוך (`IconButton` קיבל `tooltip`).
  - **‏MarketStatus (‏V6-12):** ‏`role="img"`.
  - **אזורים נגללים (‏V6-13):** רשימת הקיצורים ונוסחאות רחבות מקבלות focus.
  - **שטחי לחיצה (‏V6-15):** גדולים יותר.
  - **טקסט (‏V6-16):** אין טקסט מתחת ל-12px.
  - **‏Data quality (‏V6-17):** סדרה יומית בלי שעה.
  - **הטאב Strategy (‏V6-18):** שדות ברוחב שמתאים לתוכן.
  - **ללא שינוי:** ‏V6-10, ‏V6-19 ו-V6-20. ‏V6-14 היה false positive.
- **בדיקת axe קבועה ב-E2E** (`e2e/a11y.spec.ts`):
  - **כיסוי:** הגרף, כל טאב בצד, הדיאלוגים וטאבי ה-settings, ה-learn drawer, ה-planner, ‏backtest ו-practice.
  - **דרישה:** אפס הפרות.
  - **שני חריגים כתובים בקובץ:** קיצורים, ורשימה שמגיעים אליה מ-combobox.
  - **מה היא מצאה ותוקן:** השם של כפתור ה-Layout (axe מוריד סוגריים), ה-span של תוצאת התרגול (עכשיו `role="status"`) והנוסחאות.
- **שרשרת הניקוי:**
  - **‏ponytail ‏(full):** ה-diff רזה, ולא שונה כלום.
  - **‏code-review ‏high** על `08996f5..HEAD`: חמישה nits, כולם תוקנו ב-`fa65a90`:
    - **‏focus:** אחרי מחיקה מאושרת ה-focus נשאר בעמוד.
    - **revision:** נקרא בזמן האישור.
    - **כפתורי הפרופיל:** נחתכים ב-ellipsis בטקסט גדול.
    - **הערה:** הוכנה מחדש.
    - **בדיקה:** ‏unstub של `location`.
  - **‏simplify:** לא רץ. התיקונים מקומיים.
- **מיזוג:** ‏`origin/main` (סגירת A4b) מוזג. קונפליקט אחד ב-`ChartArea.tsx`: ה-`CorporateActionsBadge` נכנס לתוך העטיפה של `inert`.
- **בדיקות בסגירה, על העץ הממוזג:**
  - **backend:** ‏4,322 עברו (263 דולגו).
  - **frontend:** ‏1,072.
  - **E2E:** ‏70 מתוך 70, כולל סריקת axe.
  - **gates:** ‏ruff, ‏pyright, ‏eslint, ‏tsc, ‏prettier וה-build עברו.
- **רשימת דמו:**
  1. **Settings → Appearance:** לעבור בין הערכות וה-accents. טקסט בצבע ה-accent (‏auto, ‏ADJ, קישורים), מספרי השינוי ב-watchlist, וה-muted צריכים להיות קריאים בכל צירוף. טבעת ה-focus נראית גם ב-amber על Light.
  2. **‏Planner:** לפתוח, ללחוץ Tab. ה-focus לא נעלם מתחת ל-planner.
  3. **Delete:** למחוק session תרגול (בתוצאות) וטבלת מס שמורה (ב-Planner). שניהם שואלים קודם, עם השם. אחרי האישור ה-focus נשאר ברשימה או ב-picker.
  4. **סרגל הכלים:** ריחוף על Indicators, ‏Structure, ‏Replay ו-Planner. ה-tooltip ארוך, והשם הנגיש הוא המילה.
  5. **דף לימוד:** למשל Bollinger Bands. הסימולים הצבעוניים בנוסחה קריאים ושומרים על הגוון. נוסחה רחבה מקבלת focus עם Tab.
  6. **‏Data quality:** סדרה יומית מוצגת בתאריכים, בלי 02:00.
  7. **הטאב Strategy ב-960:** ‏Long-term בשורה אחת, ותאריכי From ו-To מלאים.
  8. **‏E2E:** ‏`npm run e2e -- --trace off`. כולל `a11y.spec.ts`.
- **‏V6 אושר על ידי המשתמש (2026-11-30).** הבא: ‏V7.

### 2026-11-30 — ‏A4b, חלק שני: פעולות חברה מול Yahoo, הערת המקור וסגירת הסבב (‏ADR 0061)
- **הפלט של המשתמש** מ-`record-corporate-actions.ps1` (‏AAPL, ‏NVDA, ‏SPY ו-BRK.B מ-2016) קבע את הקורא:
  - **המבנה:** התשובה היא `{"corporate_actions": {<type>: [...]}}`, וסוג בלי אירועים פשוט חסר.
  - **השדות:** נקרא רק `ex_date`. ‏`process_date` לא עקבי, ולשורות ישנות אין `record_date` ו-`payable_date`.
  - **הדיבידנד:** של Alpaca הוא למניה של אותו יום. של Yahoo כבר מחולק בפיצולים שאחריו, ולכן מחלקים את של Alpaca במכפלת הפיצולים שאחריו, עד הנר האחרון של Yahoo.
  - **‏mergers:** ‏NVDA שקנתה את Mellanox לא נחשבת אירוע של NVDA (‏`acquirer_symbol`).
- **החלטות המשתמש:**
  - **המקור:** ‏Yahoo עם `actions=True`, בקשה יומית אחת נוספת לכל סימול ליום.
  - **מחלוקת:** אזהרה בלבד, בלי תיקון. הסף: סנט או 0.5%, ויום עסקים אחד בתאריך.
  - **מתי:** כשהגרף נפתח, ונשמר ליום.
  - **הערת המקור:** נכנסת לריצה.
  - **היסטוריית Day:** נשארת ידנית, והטווח שלה כתוב בהערה.
- **פעולות חברה** (`app/data/corporate_actions.py`):
  - **הזיווג:** אירועים מאותו סוג במרחק עד 5 ימים, הקרובים קודם.
  - **התוצאה:** ‏`match`, ‏`date`, ‏`amount`, ‏`only_alpaca` או `only_yahoo`. שאר הסוגים רק מוצגים.
  - **‏Yahoo:** הבקשה עוברת דרך ה-breaker וה-backoff שלו.
  - **כשל:** כשל בצד אחד מחזיר 503 ולא נשמר.
- **ה-UI:**
  - **‏API:** ‏`GET /api/data-quality/actions` (‏204 לסימול ש-Alpaca לא מגישה).
  - **‏Data quality:** פרק "Corporate actions", המחלוקות קודם.
  - **ה-legend:** אזהרה ליד מצב השוק, ולחיצה עליה פותחת את הטאב.
- **הערת הריצה:** ‏"Over N bars from X to Y (Alpaca SIP / Yahoo)" (‏`BacktestResponse.source`).
- **‏ponytail ו-code-review (‏high) על ה-commits של A4b:** שלושה ממצאים, וכולם תוקנו עם בדיקה שנכשלה לפני התיקון:
  - **‏1h:** הנר האחרון של הסשן (15:30, או 12:30 בחצי יום) נגמר עכשיו בסגירה. עד עכשיו נגמר שעה אחריה, ולכן מילוי בסגירה לא שילם spread.
  - **הזנב:** באינטרוולים מקובצים (15m, ‏4h) הנר האחרון של האינדיקטורים מקבל עכשיו את הזנב, גם כשהוא מחזיק גם נרות של SIP.
  - **חציון 0:** חציון אחרון של 0 (שולם באמצע) נותן עכשיו יחס 1, ולא NaN.
- **‏simplify:** לא הורץ, כי התיקונים קטנים ו-ponytail כבר עבר.
- **לא נבדק מול ה-API האמיתי:**
  - **התאריכים:** ‏`end` עתידי, ו-`start` לפני 2016.
  - **הסוגים:** המבנה של `reverse_splits` ו-`stock_dividends`.
  - **הניחוש:** הפיצול האמצעי של NVDA בבדיקת ההקלטות.
- **הבדיקה אצל המשתמש (2026-11-30):** בדיקת ההקלטות עברה, כך שהניחוש על NVDA נכון.
  - **מסכימים:** ‏AAPL, ‏NVDA, ‏MSFT ו-TSLA.
  - **‏SPY:** חסרים ב-Alpaca שני דיבידנדים (2016-03-18 ו-2018-06-15). ‏Yahoo צודק.
  - **‏BRK-B:** לא ב-universe של המשתמש.

### 2026-11-30 — ‏E0: יקום הסקטורים, שורת תיאור לכל סימול ות"א בשקלים (‏ADR 0064)
- **תשובות המשתמש:** ‏שורת התיאור באנגלית, ‏מניות ת"א בשקלים, ‏watchlist בשם "Sectors" שנוצר לבד פעם אחת, ‏והסימולים כמו בתוכנית.
- **המודל:** ‏ל-`SymbolInfo` נוספו `sector` (אחד מ-11 הסקטורים של GICS), ‏`industry` ו-`about`. כולם אופציונליים ובאים מ-`universe.toml`.
- **הסימולים:** ‏69 חדשים, 97 בסך הכול (אחרי ש-`^XNDX` יצא):
  - **סקטורים:** ‏11 ה-ETFs ‏(XLK עד XLRE) וחמש מניות מובילות לכל סקטור. העשר הקיימות קיבלו סקטור.
  - **תל אביב:** ‏`TA35.TA` (המדד) ו-12 מניות, בקבוצה "Tel Aviv 35". ‏העיקר הוא נרות יומיים; נרות תוך-יומיים יש רק בחלון הקצר של Yahoo, כמו ל-TA125.
  - **שורה לכל סימול:** ‏גם ל-ETFs, למדדים, לחוזים ולמטבעות הקיימים.
- **שקלים:** ‏ה-provider של Yahoo מחלק ב-100 את המחירים של מניה עם `.TA` (לא של מדד). ‏ה-cache הישן מתרפא לבד דרך בדיקת החפיפה.
- **‏watchlist "Sectors":** ‏נבנה מה-universe ונשמר פעם אחת בהפעלה (מסמך `seeds` ב-`app.db`). ‏אם המשתמש מוחק אותו, הוא לא חוזר. ‏אם עוד לא נשמר שום watchlist, ה-Default נשמר קודם כדי שלא ייעלם.
- **ה-UI:** ‏השורה `industry · sector: about` מתחת ל-OHLC ב-legend, ב-tooltip של שורה ב-watchlist ובחיפוש. ‏מילה בחיפוש מוצאת גם סקטור או תעשייה ("bank").
- **סקריפט:** ‏`scripts/check_universe.py` רץ אצל המשתמש ובודק כל סימול ב-Yahoo וב-Alpaca. ‏סימול שנכשל יוצא מהרשימה.
- **לא נבדק מול הרשת:** ‏שכל 69 הסימולים קיימים ב-Yahoo, ‏ש-`TA35.TA` הוא הטיקר הנכון, ושהמחירים של ת"א בשקלים סבירים. ‏הסקריפט בודק את כל אלה.
- **הבדיקה אצל המשתמש (2026-11-30):** ‏כל 69 הסימולים החדשים קיימים ב-Yahoo, ו-Alpaca מגישה את כל המניות וה-ETFs האמריקאיים. ‏שני ממצאים, ושניהם תוקנו:
  - **‏`nan` בת"א:** ‏ב-Yahoo לשורה של היום בת"א יש open, ‏high, ‏low ו-volume אבל close ריק עד שהיום נסגר. ‏ה-provider משמיט עכשיו שורה בלי מחיר, כי נר NaN הופך כל אינדיקטור אחריו ל-NaN.
  - **‏`^XNDX`:** ‏ל-Yahoo יש לו נר יומי אחד בלבד. ‏הוא יצא מה-universe (היה שם מאז H0), והסקריפט מכשיל עכשיו סדרה קצרה משנה.
- **‏ponytail:** ‏ההמרה לשקלים איבדה את עמודת ה-`session` של `BarFrame`. ‏תוקן עם `dataclasses.replace`.
- **‏code-review (‏high):** ‏חמישה ממצאים, וכולם תוקנו:
  - **מחירים:** ‏ה-watchlist ביקש מחירים לכל ה-universe (69 היסטוריות חדשות בבת אחת מול Yahoo). ‏עכשיו רק הסימול שבגרף וה-watchlist המוצג (`useShownQuotes`).
  - **התקרה:** ‏`/api/quotes` מקבל עכשיו watchlist מלא (200) ועוד סימול הגרף.
  - **‏Default:** ‏לא כולל יותר את קבוצות הסקטורים ות"א, כדי שלא יכפיל את Sectors.
  - **דיבידנדים:** ‏של מניות ת"א נקראים בשקלים, כמו הנרות.
  - **‏Planner:** ‏ticker ad-hoc שמתחיל ב-`^` הוא מדד, ולא מחולק ב-100.
- **‏simplify:** ‏לא הורץ. התיקונים קטנים ו-ponytail כבר עבר.
- **מחיר שנשאר:** ‏הפתיחה הראשונה של Sectors מורידה בבקשה אחת כ-80 היסטוריות (בערך 40 שניות, פעם אחת). ‏ה-collector היומי יאסוף מעכשיו גם את סימולי Sectors. ‏E1 יטפל בשניהם.
- **בדיקות בסגירה:** ‏backend ‏4,325 עוברות, ‏frontend ‏1,076, ‏E2E ‏70. ‏lint ו-types נקיים.
- **כשל ישן שנמצא:** ‏`test_the_engine_equals_its_golden_model` נכשל על דוגמה ש-Hypothesis מצא (‏equity שונה ב-0.5% מנר 12). ‏הכשל קיים גם ב-commit שלפני E0, ואף commit מאז A4b לא נגע במנוע. ‏נפתחה משימה נפרדת, וה-golden model לא שונה. (תוקן אחר כך ב-V7-8: יחידה שלמה אבדה בעיגול, במנוע וב-model.)

### 2026-11-30 — ‏Review 3: ‏V7 (בדיקות ו-CI) ו-V8 (תיעוד וסקריפטים) ב-session אחד (‏ADR 0065)
- **סקירה:** ‏16 ממצאים ב-`docs/REVIEW3.md` (‏V7-1 עד V7-8, ‏V8-1 עד V8-8), ועוד V0-4 ו-V0-6. המשתמש החליט על כל השאלות לפני המימוש.
- **מדידות:** ה-backend רץ 4 פעמים (סדר אקראי, שלושה אזורי זמן): 4,322 עוברים בכל אחת. ‏Vitest רץ 4 פעמים, ו-E2E רץ 3 פעמים ברצף. ‏48 mutations ידניות: כולן נתפסות, 5 מהן רק בבדיקות מקצה לקצה.
- **‏V7:**
  - **‏V7-1:** ה-CI של Windows היה אדום 113 commits. הסיבה: שתי בדיקות שתלויות בפלטפורמה (עומק ה-JSON וגבול הזיכרון). שתיהן תוקנו, ועכשיו סבב נסגר רק על ה-CI של ה-commit שנדחף (CLAUDE.md §9).
  - **‏V7-2:** בדיקה שתלויה בסדר עברה לקובץ משלה (`AppLazy.test.tsx`), ו-Vitest מערבב את הסדר בכל הרצה.
  - **‏V7-3:** חמש בדיקות מכוונות לגבולות שרק בדיקות מקצה לקצה תפסו.
  - **‏V7-4:** בלי deadline של Hypothesis.
  - **‏V7-5:** הצד ה-fresh של נרות 1s.
  - **‏V7-6:** ‏`test.ps1` רץ בלי coverage. ‏xdist לא נוסף (החלטת המשתמש).
  - **‏V7-7:** נוסחה רחבה מסומנת שוב אחרי שהפונטים נטענים.
  - **‏V0-6:** בדיקות ל-`useWatchlistEditor`.
  - **‏V0-4:** נסגר בלי שינוי.
- **‏V7-8, תוקן:** ‏`test_the_engine_equals_its_golden_model` נכשל על `--hypothesis-seed=1`. הסיבה הייתה בשני הצדדים: ב-sizing של יחידות שלמות, ‏`floor(money / price)` איבד יחידה כש-`v·p/p` יצא קצת מתחת ל-`v` (בערך 4.6% מהמחירים). התיקון: יחס שקרוב בטווח 1e-12 למספר שלם נחשב לאותו מספר, במנוע וב-golden model באותו כלל. המשתמש השאיר לי את ההחלטה. גיבוי של מסחר ביחידות שלמות יכול לקנות עכשיו יחידה אחת יותר במחירים כאלה.
- **‏V8:**
  - **מסמכים:** ‏`ARCHITECTURE.md` רוענן מול הקוד, ו-§4 מפנה ל-OpenAPI. ב-ADR index נוספו 0050 ו-0051, ולכל ADR כתוב מי תיקן אותו. ה-README וה-ROADMAP עודכנו.
  - **‏update.ps1 ו-update.sh:** מנסים שוב התקנה שנכשלה, בעזרת חותמת `.chartlab-lock`. ‏CI בודק את זה בשני ה-shells.
  - **ה-log של ה-collector:** ב-UTF-8 ושומר את ה-stderr.
  - **‏lint.ps1:** נכשל כשמשהו לא תוקן.
  - **‏CLAUDE.md:** סוף סבב ברשימה אחת מסודרת עם בדיקת CI, fetch ומיזוג לפני push, וכלל "סבב אחד ב-session" לפי החלטת המשתמש. ה-HANDOFF שומר רק כללים שאין ב-CLAUDE.md.
- **‏pipeline:**
  - ‏ponytail: אין מה לחתוך.
  - ‏code-review ב-high: 7 ממצאים, כולם תוקנו (`e3448eb`). ביניהם צעד CI שהיה נכשל תמיד, חותמת בפורמט אחד לשני ה-shells, ‏`loadingdone` במקום `fonts.ready`, ו-Python במצב UTF-8 ב-collector.
  - ‏simplify לא רץ, כי לא היה צורך.
- **שים לב:** ההפעלה הראשונה אחרי העדכון מתקינה מחדש את הספריות פעם אחת, כי עוד אין חותמת.

### 2026-12-01 — ‏E1: תור backfill ברקע, מחירים מה-cache בלבד וטבלת פעולות חברה (‏ADR 0066)
- **המסגרת:** ‏E1, ‏E2 ו-E3 ב-session אחד, לבקשת המשתמש. כל השאלות נשאלו מראש כשאלות אמריקאיות, והתשובות רשומות ב-`docs/SECTORS_PLAN.md`.
- **תשובות המשתמש ל-E1:**
  - **מחירים:** ‏`/api/quotes` קורא מה-cache בלבד.
  - **הפעלה:** היומי מתחיל לבד בכל הפעלה; ‏1h, ‏5m ו-1m רק אחרי Start, וממשיכים אחרי הפעלה מחדש עד Pause.
  - **ה-collector:** רק מה שלא ניתן לשחזר.
  - **איפה רץ:** באפליקציה, וגם ב-`scripts/backfill.ps1` בלי האפליקציה, עם קובץ נעילה.
  - **שעות מורחבות:** לא בתור, רק בגלילה.
  - **פעולות חברה:** שורה לכל סימול אמריקאי, והתור בודק פעם ביום.
- **התור** (`app/data/backfill.py`):
  - **הסדר:** מה שביקשו עכשיו, אחריו היומי של כל סימול, אחריו בדיקת פעולות החברה, ורק כשהתור רץ: החלון החדש של 1h ו-5m ואז אחורה, תמיד הסדרה הכי רדודה.
  - **‏Resume:** העומק הוא שורת ה-`coverage` ב-`bars.db`. במסמך `backfill` ב-`app.db` נשמרת רק הכוונה: רץ או לא, מי מסומן ל-1m, השגיאה האחרונה וסיכומי פעולות החברה.
  - **נסיגה:** משימה שנכשלה מחכה דקה, שתיים, ארבע, עד שעה. התור כולו מחכה 10 שניות ומכפיל, עד 10 דקות. ‏provider מושהה לא נשאל, ו-provider תקין ממשיך.
  - **הגרף קודם:** הקריאות ל-Alpaca מחכות עד שאין גרף שנטען.
  - **נעילה:** ‏`data/backfill.lock`, טרנזקציה בלעדית של SQLite. היא מוחזקת רק בזמן הורדת נרות תוך-יומיים.
- **מחירים:** סימול בלי נרות יומיים מציג "…" ומתמלא תוך שניות. סדרה שפג תוקפה מוצגת כמו שהיא ומתרעננת ברקע. הפרץ של 80 הורדות, שחזר כל 15 דקות, נעלם.
- **ה-collector** (`app/data/collect.py`): היומי של כל סימול ב-watchlists, והחלונות הקצרים של Yahoo רק לסימולים ש-Alpaca לא מגישה.
- **ה-UI:** בטאב Data quality נוסף פרק "Backfill" (עומק ב-1D, ‏1h, ‏5m ו-1m, מצב, שגיאה אחרונה, ‏Start ו-Pause, סימון ל-1m עם אומדן דיסק) וטבלת פעולות החברה של כל הסימולים.
- **האומדן:** ‏100 בייט לנר, קבוע ולא מדידה של ה-cache (ספירת שורות בטבלה של כמה GB לוקחת שניות). כ-100 MB לסימול ב-1m.
- **‏ponytail:** נחתכו שדות שאף אחד לא מציג (`error_at`, ‏`kind`, ‏`other`), עטיפה אחת, וה-log של `backfill.ps1`.
- **‏code-review (‏high):** עשרה ממצאים, כולם תוקנו עם בדיקה לכל ממצא חשוב:
  - **ה-thread:** שורד כל כשל ב-`step`.
  - **‏breaker:** ‏provider מושהה עוצר רק את המשימות שלו.
  - **שגיאה ישנה:** לא מוצגת לסדרה שכבר לא מבוקשת.
  - **סימון ל-1m:** סימול אחד בכל בקשה, כך ששני סימונים מהירים לא דורסים זה את זה.
  - **רענון:** ‏`pending` גם כשהרענון בתור, כדי שהדף ישאל שוב אחרי 3 שניות.
  - **נעילת הסדרה:** ההמתנה לגרף נעשית פעם אחת, לפני שהנעילה נלקחת.
  - **המתנה אחרי כשל:** בקשת מחירים לא מבטלת אותה.
  - **הנעילה בין התהליכים:** נקבעת לפי המשימה שנבחרה.
  - **טקסטים:** בדיקת פעולות חברה לא מוצגת כהורדה, וההסבר מתחת לטבלה תואם את התאים.
- **‏simplify:** לא הורץ, כי התיקונים קטנים ו-ponytail כבר עבר.
- **בדיקות בסגירה:** ‏backend ‏4,374 עוברות, ‏frontend ‏1,087, ‏E2E ‏71. ‏lint ו-types נקיים.
- **לא נבדק מול הרשת:** ההורדה האמיתית מ-Yahoo ומ-Alpaca, קצב הקריאות בפועל, וגודל הדיסק האמיתי. הבלוק ברשימת הדמו בודק את אלה אצל המשתמש.

### 2026-12-01 — ‏E2: מחקר סקטורים I, תשואות לפי תקופה ועוצמה יחסית (‏ADR 0067)
- **תשובות המשתמש ל-E2:**
  - **מיקום:** תצוגת "Research" במסך מלא, ליד ה-Planner.
  - **תל אביב:** שורה נפרדת מול `TA35.TA`, לפי price return בשני הצדדים.
  - **עוצמה יחסית של מניה מת"א:** מול `TA35.TA` בשקלים, וגם מול SPY בדולרים.
  - **תקופות:** לפי תאריך קלנדרי מהנר האחרון. ברירת המחדל total return, עם מתג ל-price return.
- **הליבה** (`app/analysis/sectors.py`, ‏numpy טהור, הנוסחאות ב-docstring):
  - **תשואה לתקופה:** מהנר האחרון שהתאריך שלו אינו מאוחר מהעוגן. היסטוריה קצרה מדי נותנת NaN ולא מספר.
  - **שני לוחות שנה:** קודם חיתוך הימים המשותפים, ורק אחריו תשואות.
  - **עוצמה יחסית:** היחס בין שתי הסדרות, 100 ביום הראשון.
  - **המגמה:** שיפוע OLS של הלוגריתם על 63 נרות, מוצג כשינוי של הקו על פני החלון. אין צורך ב"נרות לשנה".
- **ה-API** (`app/api/sectors.py`):
  - **‏`/api/sectors/returns`:** ה-heatmap. כל ETF מול SPY, כל חבר מול ה-ETF שלו. הקבוצות נבנות מה-universe.
  - **‏`/api/sectors/strength`:** זוג אחד, נר אחר נר. שני מטבעות מומרים לדולר לפי `ILS=X`.
  - **קריאה מה-cache בלבד:** סימול שעוד יורד מופיע ב-`missing`, וסימול שנכשל ב-`failed`.
- **ה-UI** (`frontend/src/research/`): טאב "Returns" (‏heatmap, פתיחה של סקטור מציגה את החברים) וטאב "Relative strength" (קו, קו בסיס ב-100, קריאה בריחוף, טווח וחלון). לחיצה על שם סימול פותחת אותו בגרף.
- **דפי לימוד:** ‏`sector-returns` ו-`relative-strength`.
- **בדיקות:** וקטורים ידניים, מודל סקלרי golden על כל נר של כל ערכת נתונים, ‏properties (בלי lookahead, אי-תלות ביחידת המחיר), ‏API מול קובצי ה-CSV, ‏Vitest ו-E2E כולל סריקת נגישות.
- **נתוני ה-E2E:** נוספו XLK, ‏XLF, ‏JPM, ‏TA35.TA ו-TEVA.TA (בימי המסחר של ת"א). ‏`ILS=X` לא נוסף: בדיקות ה-Planner צריכות backend בלי השער של Yahoo, וההמרה לדולר נבדקת על universe זמני.
- **‏ponytail:** קובץ קבועים של שורה אחת עבר ל-`api/sectors.ts`, ושדה שלא נקרא ירד.
- **‏code-review (‏high):** עשרה ממצאים, כולם תוקנו:
  - **אותה תקופה בשני הצדדים:** ההפרש מול הייחוס מחושב על הימים המשותפים.
  - **סדרה ישנה:** נקראים 1,200 הנרות האחרונים של כל סימול, מהנר האחרון שלו.
  - **כשל מול המתנה:** סימול שנכשל לא גורם ל-poll כל 3 שניות.
  - **שער שעוד לא ירד:** ‏503 שהדף מנסה שוב, לא שגיאה קבועה.
  - **מחיר פגום ביום הראשון:** הבסיס הוא היום הראשון עם ערך.
  - **קטנים:** טקסטים לפי מה שהשרת חישב, שגיאה שלא נבלעת, ‏tooltips נכונים, ‏token שלא קיים.
- **‏simplify:** לא הורץ, כי התיקונים נקודתיים.
- **בדיקות בסגירה:** ‏backend ‏5,612 עוברות (נוספו סדרות ל-golden), ‏frontend ‏1,100, ‏E2E ‏73. ‏lint, ‏types ו-build נקיים.
- **ה-CI של E1:** היה אדום ב-Windows בגלל בדיקה רגישה לתזמון (ספרה הורדות ולא סימולים). תוקן בסבב הזה.
- **נשאר פתוח:** חמש המניות של כל סקטור נבחרו ב-2026. זה כתוב בדף הלימוד, ו-E3 מוסיף את האזהרה לתצוגה.
### 2026-12-01 — ‏E3: מחקר סקטורים II, מתאם, רוטציה ו-breadth (‏ADR 0068)
- **תשובות המשתמש ל-E3:**
  - **רוטציה:** היחס ל-EMA סביב 100, עם 63 ו-21 ימים ושובל של 8 נקודות שבועיות.
  - **בסיס המחיר:** ‏`adj_close` למתאם ולרוטציה, ‏`close` ל-breadth.
  - **‏breadth:** כל 55 המניות האמריקאיות כברירת מחדל, סקטור או ת"א בבחירה, שנה אחת עם האזהרה.
  - **מתאם:** חלון 63, ה-ETFs ו-SPY, ואפשר להוסיף את `TA35.TA` עם הערה על שעות הסגירה.
- **הליבה** (המשך של `app/analysis/sectors.py`):
  - **מתאם:** תשואות לוג יומיות על הימים שיש לכל הסדרות, ‏Pearson על חלון, מטריצה וזוג לאורך זמן.
  - **רוטציה, הנוסחה שלנו:** ‏$X = 100 \cdot R / \mathrm{EMA}_{63}(R)$ ו-$Y = 100 \cdot X / \mathrm{EMA}_{21}(X)$, עם $R$ המחיר חלקי המדד. ה-EMA הוא זה של ה-registry.
  - **‏breadth:** החלק שמעל ה-SMA של 50 ו-200 מתוך החברים שיש להם ממוצע באותו יום, וקו advance/decline.
- **מה שה-harness מצא, והוגדר במפורש:**
  - **תיקו:** סגירה שיושבת בדיוק על הממוצע (מחירים מעוגלים לסנט) אינה "מעל". ה-golden וה-DUT נחלקו על נר אחד מ-6,500 עד שזה הוגדר.
  - **סדרה שלא זזה:** תשואות זהות נר אחר נר נותנות מתאם של רעש עיגול. ‏Hypothesis מצא 0.60 אקראי. עכשיו אין לה מתאם.
  - **רווח קבוע:** נותן עוצמה מעל 100 ומומנטום של 100 בדיוק. זה כתוב בדף הלימוד.
- **ה-API:** ‏`/api/sectors/correlation`, ‏`/rotation` ו-`/breadth`.
- **ה-UI:** שלושה טאבים חדשים בתצוגת Research. מטריצה עם מספר בכל תא, מפת רוטציה שבה כל סימול כתוב בשמו (ולא מזוהה בצבע) עם טבלה של אותם מספרים, ושני גרפים ל-breadth. רכיב `LineChart` אחד משרת את כל הגרפים הקוויים.
- **‏Survivorship:** אזהרה קבועה בכל תצוגה של חברים (תמיד ב-breadth, ובמתאם וברוטציה כשמוצגים חברים), עם כפתור שמחזיר ל-ETFs. ההסבר המלא בדף `market-breadth`.
- **דפי לימוד:** ‏`correlation`, ‏`sector-rotation` ו-`market-breadth`.
- **‏code-review (‏high):** עשרה ממצאים, כולם תוקנו:
  - **נרות של החבר עצמו:** הממוצע של חבר מחושב על הנרות שלו, כך שיום בלי מסחר עולה לו יום אחד ולא 200.
  - **יום מסחר של קבוצה:** יום שלפחות חצי מהחברים נסחרו בו. הנקודה האחרונה לא נקבעת עוד לפי חבר אחד שהתרענן ראשון.
  - **המכנה המוצג:** הוא המכנה של החישוב.
  - **טווח:** מספר שנים מהיום האחרון של הקבוצה.
  - **קטנים:** מתאם מול מדד לפי price, אורך השובל בהערה, הסבר כשאין מספיק ימים משותפים, תוויות שלא עולות זו על זו.
- **החלטה שלי, לעיון המשתמש:** ההגדרה "ממוצע על הנרות של החבר עצמו" היא עידון של מקרה קצה בנוסחה שאושרה, לא שינוי של מספר קיים. היא מתועדת ב-ADR 0068.
- **‏ponytail:** שדה `group` שחזר בשלוש התשובות ואף אחד לא קרא ירד. גרף הקו אוחד לרכיב אחד כבר בסבב.
- **‏simplify:** לא הורץ, כי לא נשארה כפילות.
- **תיקון ל-E1 שנמצא בסגירה:** עם `yahoo` לפני `alpaca` ב-`DATA_PROVIDERS`, ההורדה הראשונה של סדרה תוך-יומית באה מ-Yahoo והתור סימן אותה כגמורה. עכשיו התור מחליף אותה מיד ל-Alpaca, ואם זה נכשל המשימה נכשלת עם הסבר. ADR 0066 עודכן.
- **בדיקה על ה-universe האמיתי:** ‏11 סקטורים, לכל אחד ETF וחמש מניות בדולרים; ‏Tel Aviv 35 עם `TA35.TA` ו-12 מניות; ‏`SPY` ו-`ILS=X` קיימים.
- **בדיקות בסגירה:** ‏backend ‏5,714 עוברות, ‏frontend ‏1,110, ‏E2E ‏74. ‏lint, ‏types ו-build נקיים.
- **לא נבדק מול נתונים אמיתיים:** כל המספרים נבדקו על הנתונים הסינתטיים של ה-E2E. המפה והמטריצה על 11 הסקטורים האמיתיים ייראו לראשונה אצל המשתמש.

### 2026-12-01 — ‏E4: ‏backtests לפי סקטור (‏ADR 0069)
- **המסגרת:** ‏E4 ואחריו E5 ב-session אחד, לבקשת המשתמש. כל השאלות נשאלו מראש כשאלות אמריקאיות, והתשובות רשומות ב-`docs/SECTORS_PLAN.md`. לפני E4 נכתב ונדחף `scripts/alpaca_crypto_probe.py`, כדי שהמשתמש יריץ אותו בזמן שהסבב נבנה.
- **תשובות המשתמש ל-E4:**
  - **ה-ETF של סקטור:** מדד הייחוס של הסקטור. התיק של הסקטור הוא של המניות בלבד, מול buy-and-hold של ה-ETF. ל-ETF נשארת שורה משלו בטבלת הסימולים.
  - **מה מוצג:** גם הייחוס של התיק האחד לכל סקטור (שמסתכם לשלם), וגם תיק נפרד לכל סקטור על מלוא ההון.
  - **ה-leaderboard:** סינון של השורות הקיימות בלי הרצה חדשה, וכפתור שממלא את רשימת הסימולים במניות של סקטור.
  - **המיקום:** לשונית "Sectors" בתוצאות האסטרטגיה.
- **העיקרון:** ריצה אחת, שתי קריאות. ‏`/watchlist/run` מריץ כל סימול פעם אחת כמו קודם, וכל השאר נבנה מאותה רשימה. לכן שורה של סימול, מונה הניסיונות שלו וה-Deflated Sharpe שלו לא תלויים בסקטור, והתיקים של B5 זהים עד הספרה האחרונה (נבדק מול התשובה שלפני הסבב).
- **הייחוס** (`app/backtest/portfolio.py`): ‏`combine` מחזיר לכל sleeve את מה שההקצאות שלו הוסיפו להון, את מספר ההקצאות ואת הכניסות שדולגו. מתקיים $E_t - C = \sum_i P_{i,t}$ בכל סגירה, ולכן החלקים של הסקטורים מסתכמים לתשואה של התיק לכל חלוקה לקבוצות (נבדק ב-property test).
- **התיק של סקטור:** אותו מנוע על המניות של הסקטור בלבד, על מלוא ההון, במשקל שווה וב-risk parity. הוא שווה להרצת watchlist של אותן מניות (נבדק).
  - **ה-benchmark:** ה-ETF של הסקטור (בת"א: המדד), שנקנה בנר הראשון של התיק עם העלויות של הריצה. אם ה-ETF מתחיל מאוחר מהמניות, מזומן עד הנר הראשון שלו. אם ה-ETF לא רץ, המניות עצמן במשקל שווה.
  - **שיוך:** לפי הקבוצות של ה-universe (`placed` ב-`app/api/sectors.py`). מניית ת"א שייכת לת"א ולא לסקטור ה-GICS שלה, וסימול בלי קבוצה נכנס ל-"No sector".
- **ה-leaderboard:** ‏`GET /leaderboard/{profile}?sector=` מצמצם כל שורה שמורה לסימולי הסקטור ומדרג מחדש. זו פונקציה טהורה על השורות השמורות: שום דבר לא רץ, לא עובר deflate ולא נכתב. ההערה של שורה (למשל "אין מספיק עסקאות") נשארת של הריצה כולה, ו-Save שומר את המודל כפי שרץ על כל הסימולים.
- **ה-UI:** לשונית Sectors (טבלה של חלק כל סקטור בתיק, התיק של הסקטור מול ה-benchmark, ובריצה תוך-יומית על כמה סימולים חויב ה-spread הנמדד), ובחירת המשקול נשמרת בין Portfolio ל-Sectors. ב-leaderboard: בורר "Read the rows on" (רק כשסימולי הריצה נמצאים ביותר מסקטור אחד), ובורר שממלא את רשימת הסימולים. הריצה מתחילה רק בלחיצה על Run.
- **‏ponytail:** ירדו שני שדות מהייחוס (`pnl`, שנגזר מה-share, ו-`weighting`, שחזר על הסדר) וקבוע גובה מיותר.
- **‏code-review (‏high):** תשעה ממצאים, כולם תוקנו:
  - **סינון תקוע:** אחרי ריצה חדשה על סימולים אחרים, ה-leaderboard המשיך לקרוא על סקטור שאין בו סימולים והציג שורות ריקות. עכשיו הבחירה מתאפסת.
  - **דילול עקומות:** דילול כל נקודה k-ית איבד שפל או שיא, והגרף הראה drawdown רדוד מהטבלה שמתחתיו. עכשיו נשמרים השפל והשיא של כל קטע.
  - **עלות הכניסה של ה-benchmark:** הגרסה הראשונה כיילה מחדש עקומה ישנה של ה-ETF, מה שביטל את עלות הכניסה שלו. עכשיו ה-ETF נקנה באמת בנר הראשון של התיק.
  - **קטנים:** הבורר לא מוצג כשיש סקטור אחד, סימון בזמן טעינה, קריאה אחת של השורות השמורות, ‏watchlist שכולו סקטור אחד לא מחושב פעמיים, התווית של כפתור המילוי, וה-ADR.
- **‏simplify:** לא הורץ, כי אחרי ponytail והסקירה לא נשארה כפילות.
- **מחיר:** שלב התיק של הרצת watchlist עולה בערך פי שניים (כל sleeve משולב פעם נוספת, בסקטור שלו): ‏0.07 שניות מתוך 0.43 על תשעה סימולים יומיים. על watchlist תוך-יומי גדול זה מורגש (מתועד ב-ADR 0069).
- **בדיקות בסגירה:** ‏backend ‏5,725 עוברות (739 מדולגות), ‏frontend ‏1,112, ‏E2E ‏74. ‏lint, ‏types ו-build נקיים.
- **לא נבדק מול נתונים אמיתיים:** הפיצול נבדק על הנתונים הסינתטיים של ה-E2E (שלושה סקטורים). על 11 הסקטורים האמיתיים הוא ייראה לראשונה אצל המשתמש.

### 2026-12-01 — סקירת UX/UI ותוכנית Phase G (בלי מימוש)
- **מה נעשה:** האפליקציה הורצה offline על ה-fixtures של ה-E2E, וכל מסך צולם ב-1440×900 (‏Dark ו-Light) וברוחב 1024: הגרף, 11 לשוניות ה-sidebar, הדיאלוגים, ה-learn drawer, ארבע לשוניות ה-Planner, חמש לשוניות ה-Research, ‏backtest ו-replay. הסקריפט הזמני נמחק ולא נכנס ל-commit.
- **הממצאים** (F1 עד F10 ב-`docs/DESIGN_PLAN.md`): לאפליקציה אין זהות; מתג המסכים יושב בין כלי הגרף; ב-rail הימני 15 אייקונים בלי קבוצות; ה-panels הם קירות של טקסט בלי שורה תחתונה; המצבים הריקים הם שורת טקסט; יש 47 `<select>` ו-7 שדות תאריך native; תוצאות ה-backtest בלי פס KPI; ‏Research מנצל חצי מסך ו-Rotation באפור; ה-learn drawer מסתיר את סקאלת המחיר; דיאלוג האינדיקטורים הוא רשימה שטוחה.
- **הסבבים:** ‏G0 עד G9, עם מודל מומלץ ומודל חסכוני לכל סבב. ‏G0 ו-G1 ב-session אחד. ‏`.ux-profile.md` נשאר החוזה, ושום תוצאה מספרית לא משתנה.
- **לא הורץ pipeline:** זו סקירה ותוכנית, בלי מימוש (`CLAUDE.md` §9).

### 2026-12-01 — ‏E6: תנודתיות ממומשת מנרות 5m ותחזית HAR-RV (‏ADR 0071)
- **המסגרת:** ‏E6 ואחריו E10 ב-session אחד, לבקשת המשתמש, בזמן ש-E5 (קריפטו) עוד בעבודה על הענף `ccr-f8c92013-86s23l`. הענף הזה לא מוזג ולא נגעו בו; ‏ADR 0070 שמור ל-E5. כל השאלות נשאלו מראש כשאלות אמריקאיות, והתשובות רשומות ב-`docs/SECTORS_PLAN.md`.
- **תשובות המשתמש ל-E6:**
  - **איפה בוחרים:** בורר לכל כלי (‏Volatility, ‏Risk, ‏Trade plan), ושדה ב-sizing של האסטרטגיה שנשמר איתה. כל ברירת מחדל נשארת.
  - **מה מזין את ה-VaR ואת ה-trade plan:** שתי אפשרויות: ה-RV של החודש האחרון, ותחזית HAR-RV ליום הבא.
  - **כשאי אפשר לחשב:** הודעה ברורה ובלי מספר. שום דבר לא נופל לאומד אחר.
  - **קו על הגרף:** לא בסבב הזה.
- **הליבה** (`app/analysis/realized.py`, הנוסחאות ב-docstring):
  - **ה-RV של יום:** סכום ריבועי התשואות בין סגירות נרות ה-5m של ה-session הרגיל, ועוד ריבוע תשואת הלילה מהסגירה האחרונה של היום הקודם. התשואות מסתכמות לתשואת היום, ולכן היחידה היא שונות של נר יומי אחד, כמו באומדי ה-OHLC.
  - **יום נספר רק כשהוא שלם:** לפחות 90% מהמשבצות לפי לוח NYSE, נר ראשון בשתי המשבצות הראשונות, נר אחרון בשתי האחרונות, ול-session הקודם יש נר סגירה. כל יום אחר הוא NaN.
  - **יום חצי:** סכום על הנרות שלו, בלי scaling.
  - **יום חסר נשאר חור:** הממוצעים והיעדים שמכילים אותו הם NaN, ולכן התחזית שותקת עד 22 ימים אחריו. שום ערך לא ממולא.
  - **‏HAR-RV:** בלוגריתמים, שלושה רגרסורים (יום, שבוע, חודש), על אותו fit, אותה רצועה ואותו walk-forward של מנוע התנודתיות הקיים.
  - **הערך הידוע בנר:** של הנר עצמו, או של הנר הקודם כשה-session עוד נסחר. לשונית Volatility מציגה אז את ה-cone של היום הקודם ואת התאריך שלו.
- **ה-API:** ‏`estimator=realized_5m` ב-`/api/volatility`; ‏`volatility=realized_5m | har_rv` ב-`/api/risk` וב-`/api/trade-plan`; ‏`sizing.forecast = har | har_rv` באסטרטגיה. ה-ids החדשים לא נכנסו ל-`hv.ESTIMATORS`, כך שהאינדיקטור HV, ה-lab וטבלת הציונים הרגילה לא השתנו.
- **כשאין נתון:** ‏422 עם `realized_unavailable` והסיבה (אינטרוול שאינו יומי, סימול שלא בלוח NYSE, אין נרות 5m). ב-backtest הכניסות לא נפתחות, נספרות כ-unsized, ו-`volatility_note` אומר למה.
- **ההוכחה שאף מספר לא זז:** ‏64 תשובות נשמרו לפני השינוי הראשון והושוו אחריו (וגם אחרי ponytail ואחרי תיקוני הסקירה): כל ערך קיים זהה. ההבדל היחיד הוא המפתח החדש `volatility_note` (‏null).
- **מלכודת שנתפסה בזמן:** ‏`structure_key` עושה hash ל-JSON של האסטרטגיה. שדה חדש עם ברירת מחדל היה משנה את כל מפתחות הניסיונות השמורים, וכל הרצה חוזרת הייתה נספרת כניסיון חדש ומזיזה את ה-Deflated Sharpe. ברירת המחדל נשארת מחוץ ל-hash, ובדיקה מקבעת מפתחות שחושבו לפני הסבב.
- **בדיקות כמו ל-DUT:** וקטורים ידניים (כולל כל קצה של כלל השלמות), מודל golden סקלרי של ה-RV, החלון, הערך הידוע והתחזית (הרגרסיה במשוואות נורמליות ממורכזות ובאלימינציית גאוס, דרך אחרת מה-lstsq) על כל יום ב-`rtol=1e-9`, ‏properties (בלי lookahead, אי-תלות ביחידת המחיר, חסם תחתון לפי Cauchy-Schwarz), ‏QLIKE של התחזית מול ה-RV שהתממש, ו-API על universe משלו.
- **מה ש-Hypothesis מצא:** שונות קבועה לגמרי משאירה את הרגרסיה בלי דרגה. ההתנהגות הוגדרה (פתרון least squares בנורמה מינימלית) ונכתבה ב-docstring.
- **‏ponytail:** שורת ה-cone אוחדה לפונקציה אחת לשני האומדים, ירדה בדיקת טיפוס מיותרת.
- **‏code-review (‏high):** שבעה ממצאים, כולם תוקנו:
  - **‏research קרא מהרשת:** ה-watchlist של research אמור לקרוא רק מה-cache, אבל עם `har_rv` הוא הוריד נרות 5m. עכשיו גם הם נקראים מה-cache בלבד.
  - **בדיקת המזל:** העותקים המעורבבים שומרים תאריכים ומערבבים ימים, כך ש-RV לפי תאריך לא שייך ליום. עם `har_rv` הבדיקה לא רצה, וה-research אומר זאת.
  - **‏leaderboard:** משפחה ש-Claude מציע עם `har_rv` הייתה רצה עם אפס עסקאות בשקט. עכשיו היא נדחית בבדיקות האפליקציה, וההנחיה ל-Claude מסבירה את השדה.
  - **הודעה מטעה אחרי יום חסר:** במקום "2,400 sessions הם מעט מדי", ההודעה נוקבת ביום החסר.
  - **מחקרים סביב ריצה** (‏sweep, ‏walk-forward, ‏luck, ‏research, ‏practice): מסרבים עם הסיבה במקום להחזיר אפס עסקאות בלי הסבר. רעיון של Claude נשמר עם הסיבה כשגיאה.
  - **הודעת ה-watchlist:** מציגה את הסיבה של כל סימול, לא רק של הראשון.
  - **ההערה לפי סימול:** נמחקת כש-frame אחר של אותו סימול כן מקבל תחזית.
- **‏simplify:** לא הורץ, כי הכפילות היחידה (שורת ה-cone) כבר אוחדה ב-ponytail, ותיקוני הסקירה נקודתיים.
- **החלטות שלי, לעיון המשתמש:**
  - **‏HAR-RV בלוגריתמים** עם שלושה רגרסורים בדיוק, כמו ה-HAR של ADR 0011.
  - **‏risk parity ו-terciles של research** קוראים את התחזית שהריצה השתמשה בה, כמו קודם; עם `har_rv` זו תחזית ה-HAR-RV.
  - **מחקרים מסרבים** במקום לרוץ ריקים (נולד מהסקירה).
  - **ה-leaderboard** לא קורא נרות 5m: המשפחות שלו נשארות על `har`.
  - **אינטרוול יומי בלבד:** אסטרטגיית Day או Swing לא יכולה להשתמש ב-`har_rv` בסבב הזה.
- **בדיקות בסגירה:** ‏backend ‏5,809 עוברות (739 מדולגות), ‏frontend ‏1,118, ‏E2E ‏76. ‏lint, ‏types ו-build נקיים.
- **לא נבדק מול נתונים אמיתיים:** כל המספרים חושבו על נרות 5m סינתטיים על לוח NYSE האמיתי. ההרצה הראשונה על נרות SIP היא אצל המשתמש (רשימת הדמו).

### 2026-12-01 — ‏G0 ו-G1: היסודות והמעטפת של Phase G (‏ADR 0073)
- **המסגרת:** ‏G0 ואחריו G1 ב-session אחד, לבקשת המשתמש, לפי `docs/DESIGN_PLAN.md`. כל השאלות נשאלו מראש כשאלות אמריקאיות. לפני הקוד הוצגו mockups עם שתי אפשרויות לכל אלמנט חדש. כל התשובות רשומות בטבלה בתוכנית.
- **תשובות המשתמש:**
  - **‏Q1:** הגרף נשאר כמו שהוא, והשאר מתחדש. **‏Q2:** ‏Markets כמסך רביעי. **‏Q5:** שתי אפשרויות לכל אלמנט. **‏Q6:** ‏16 ו-20px במשקל 600.
  - **‏mockups:** ‏1A + 2A (סימן ושם, מתג segmented, קווים בין קבוצות ה-rail). ‏A לכותרת (‏16px). ‏A לפקדים (‏filled, היחידה מימין). ‏5A + 6A (מצב ריק ממורכז עם skeleton של שורות, ונקודה ליד שם סקטור).
  - **עוד:** מפרידי אלפים בשני הרכיבים המשותפים. בלי קיצורי מקשים: פקודות ב-palette. ה-learn drawer נשאר מעל הגרף מתחת ל-1100. פלטת הסקטורים רק איפה שסקטור כבר מצויר. ‏Markets מוצג מושבת. ‏Alerts ו-Calendar בקבוצה אחרונה משלהם. ה-top bar מחוץ לגרף בלי כלי הגרף.
- **‏G0, היסודות** (בלי שינוי בלוגיקה; כל צבע מ-`tokens.css`):
  - **שכבת כותרת:** ‏`--font-size-xl` (‏16px) ו-`--font-size-2xl` (‏20px), במשקל 600. כותרות של panels, דיאלוגים ודפים ב-16px, והמספרים המרכזיים בסיכום של ה-Planner ב-20px. ‏`.ux-profile.md` עודכן (אושר עם Q6).
  - **הפקדים ה-native מעוצבים פעם אחת** ב-`styles/global.css`: ‏select, מספר, תאריך וטקסט. הם ממולאים (‏`--color-field`), בגובה 28px, מסגרת רק ב-hover וב-focus, ו-chevron של Lucide ב-select. הם נשארים native, ולכן המקלדת, קוראי המסך ו-`selectOption` של הבדיקות ממשיכים לעבוד.
  - **שדות מספר:** מפרידי אלפים כשהשדה לא בעריכה, בשכבה `aria-hidden` מעל ה-input. ה-input שומר על role של spinbutton ועל הערך הגולמי. כשהמספר המקובץ לא נכנס בשדה, מוצג המספר הרגיל. תווית שנגמרת ביחידה ("Price ₪") מציגה את היחידה בתוך השדה, והשם הנגיש נשאר התווית כולה.
  - **פלטת סקטורים:** ‏`--color-sector-1..12` בכל ערכה. ‏`tokens.test.ts` בודק ניגודיות של 3:1 על כל משטח, ומרחק OKLab בין שכנים: לפחות 15 בראייה רגילה ולפחות 8 בסימולציה של protan ו-deutan. בשימוש בתשואות לפי סקטור ובמפת הרוטציה.
  - **‏`EmptyState` ו-`Skeleton`:** ב-Statistics וב-Trade plan יש כפתור שבוחר את הכלי. ב-Forecast יש skeleton שמופיע רק אחרי 300ms.
- **‏G1, המעטפת:**
  - **זהות:** סימן מקורי של ChartLab (שלושה נרות בקו עולה, בסגנון Lucide), השם, ו-favicon באותו סימן. שום דבר מ-TradingView.
  - **מתג מסכים** בתחילת ה-top bar: ‏Chart, ‏Markets (מושבת עד G5), ‏Research ו-Planner, עם `aria-current="page"`. ב-palette נוספו "Go to research" ו-"Go to planner".
  - **ה-bar לפי המסך:** מחוץ לגרף נשארים רק theme, קיצורים, הגדרות ומסך מלא. השם של ה-bar עכשיו "App toolbar".
  - **קיפול בשלבים שנמדדו:** ה-bar המלא של הגרף צריך 1606px. לכן: המילים של כפתורי הגרף נעלמות מתחת ל-1680, המילים של המתג מתחת ל-1440 (בתוכנית נכתב 1280), השם מתחת ל-1280, והסימן והכפתורים של סבבים עתידיים מתחת ל-1100. נמדד: אין גלישה מ-960 עד 1920 בשום מסך.
  - **ה-rail בקבוצות:** ‏Market, ‏Analysis, ‏Strategy, ‏Data, ‏Learn, ובסוף Alerts ו-Calendar. כל קבוצה היא `role="group"` עם שם, יש קו בין קבוצות (יורד בחלון נמוך מ-700px), ושם הקבוצה מופיע ב-tooltip.
  - **ה-learn drawer מצר את הגרף** ברוחב 1100 ומעלה, על מסך הגרף: עמודה בקצה הימני של ה-grid, כך שהגרף וסקאלת המחיר נגמרים איפה שה-drawer מתחיל. העמודה עוקבת אחרי אנימציית היציאה. מתחת ל-1100, וב-Research וב-Planner, ה-drawer נשאר מעל.
- **‏ux-audit:** ב-1280 וב-960. אין גלישה ב-8 מסכים, כפתורי המתג 28×28, ו-tooltips שמתחילים בפועל. צילומים ב-1440×900, ב-Dark וב-Light, נבדקו לפני הדמו.
- **תקלה שנמצאה ב-E2E:** ‏`structure.spec` (‏U3) נכשל בעקביות. הסיבה: אחרי הלחיצה על התפריט (‏Structure זז ב-G1) הסמן נשאר מעל המניפה. התיקון: הסמן זז מחוץ לגרף לפני הסריקה.
- **‏ponytail:** ‏`EmptyState` תמיד עם פעולה (ירדו האייקון של הפעולה והפעולה האופציונלית), ו-`Skeleton` בלי prop של מספר שורות, שהיה לו קורא אחד.
- **‏code-review (‏high, ‏cb5adac..HEAD):** שבעה ממצאים (שניים חשובים וחמישה קטנים), כולם תוקנו:
  - **שדה מושבת נראה פעיל (חשוב):** השכבה המקובצת והיחידה לא עומעמו, כך ש-"250,000 ₪" הוצג בעוצמה מלאה. עכשיו הן מעומעמות עם השדה.
  - **מספר מקובץ נחתך (חשוב):** הפסיקים מרחיבים את הטקסט, ושדה צר הציג "1,000,0", או עם יחידה "00,000 ₪". עכשיו, כשהמספר המקובץ לא נכנס, מוצג המספר הרגיל.
  - **הגרף קפץ בסגירת learn page:** העמודה ירדה מיד, וה-drawer ביציאה התרחב מעל הגרף. עכשיו העמודה עוקבת אחרי היציאה (‏`usePresence`).
  - **ה-rail נחתך בחלון נמוך:** הקווים בין הקבוצות הוסיפו בערך 45px, ובגובה של כ-620px הכפתור Calendar נחתך. עכשיו הקווים יורדים מתחת ל-700px.
  - **‏checkbox מושבת עומעם פעמיים:** הכלל הגלובלי וכלל ה-label יחד נתנו 25%. עכשיו הכלל הגלובלי לא נוגע ב-checkbox, ‏radio, ‏range, ‏color ו-file.
  - **הסתרת Markets ו-Alert תלתה בסדר קבצי ה-CSS:** אותה specificity כמו `.button` של IconButton. עכשיו `.bar .placeholder`.
  - **השם של ה-bar:** קורא מסך אמר "Chart toolbar" גם ב-Planner. עכשיו "App toolbar".
- **‏simplify:** לא הורץ. ‏ponytail כבר חתך, הסקירה לא מצאה כפילות, ורוב ה-diff שנשאר הוא CSS ובדיקות.
- **החלטות שלי, לעיון המשתמש:**
  - **‏`--color-field`** במקום `--color-surface-raised` לפקדים (ראו "החלטות פתוחות"): שינוי ניסוח בפרופיל שממתין לאישור.
  - **נקודות השבירה של ה-bar** נקבעו לפי מדידה, ולא לפי שלוש הנקודות של הפרופיל.
  - **ה-palette נפתח רק על הגרף**, כמו קודם. פקודות המסכים נמצאות בו, אבל מ-Research ומה-Planner חוזרים דרך המתג.
- **ידוע ולא שונה:** ב-960 ה-side panel הצף יכול להצטייר מעל learn drawer פתוח. שניהם overlays שם, כמו לפני G1.
- **בדיקות בסגירה:** ‏frontend ‏1,193, ‏E2E ‏78, ‏backend ‏5,809 עוברות (739 מדולגות). ‏lint, ‏types ו-build נקיים. אף קובץ backend ואף golden model לא השתנה.

### 2026-12-01 — ‏E10: זרימת פקודות, נפח קנייה מול נפח מכירה (‏ADR 0072)
- **המסגרת:** הסבב השני באותו session, אחרי ש-E6 נסגר עם CI ירוק בשלושת ה-jobs. אין endpoint חדש של Alpaca: אותם trades ו-quotes של A2a ו-A2b, ובדיקת ה-safety לא השתנתה.
- **תשובות המשתמש ל-E10:**
  - **עומק:** ‏20 ה-sessions האחרונים של סימול מסומן, וכל session חדש אחריהם.
  - **אחסון:** סכומים לכל דקה (האינדיקטור על נרות של דקה ומעלה). רק סכומים, אף פעם לא העסקאות.
  - **עסקה בלי quote תקף:** לפי ה-tick test.
  - **פלטים:** נפח קנייה, נפח מכירה ו-imbalance באחוזים; החלק הלא מסווג ב-legend.
- **הכלל** (`app/data/order_flow.py`, הנוסחאות ב-docstring וב-ADR):
  - **אילו עסקאות ו-quotes נספרים:** הכללים של A2a ו-A2b בלבד. מסווגת רק עסקה שקובעת מחיר לפי `RULES`, ו-quote נספר לפי `Quotes.valid`. אין קבוצת כללים שנייה.
  - **‏Lee-Ready בלי ה-lag של 5 שניות:** מעל נקודת האמצע קנייה, מתחתיה מכירה, בדיוק עליה ה-tick test (הסימן של שינוי המחיר האחרון ב-session). בלי שינוי מחיר עדיין, העסקה לא מסווגת.
  - **בלי lookahead:** עסקה קוראת רק quotes ועסקאות שזמנם קטן או שווה לזמנה.
  - **הסכומים:** ‏$B + S$ הוא הנפח המסווג, ו-$B + S + U$ הנפח. ‏odd lots, הדפסות מכרז ודיווחים מאוחרים נכנסים ל-$U$ ולא מקבלים צד.
- **ההורדה** (`app/data/flow_service.py`): ‏chunks של 5 דקות לפי הסדר בתוך session, ה-session החדש קודם, משימה אחת של התור של E1 לכל chunk, אחרי כל משימות הנרות ותחת אותה נעילה. מצב ה-tick test עובר מ-chunk ל-chunk ומתאפס בפתיחת כל session.
- **איך נר קורא את זה:** עמודה אופציונלית אחת, `BarFrame.flow`, ש-`BarService` מצרף לנרות תוך-יומיים של סימול שיש לו נתון שמור. כך הגרף, ה-backtest (כולל אינטרוולי ההקשר), ה-replay ואסטרטגיות Python קוראים אותו מספר, והאינדיקטור נשאר פונקציה טהורה.
- **‏NaN ולא מספר מומצא:** נר שאחד ה-chunks שלו לא שמור במלואו, סימול שלא סומן, נר מחוץ לשעות הרגילות ונר יומי הם ריקים. דקה שירדה ואין בה עסקה היא אפס אמיתי.
- **האינדיקטור** (`order_flow`, רשומה ב-registry): שני עמודי נפח בסולם הנפח, קו imbalance וקו של החלק הלא מסווג בסולם האחוזים. ה-frontend מצייר אותו בלי שום שינוי (נבדק בדפדפן עם cache זרוע).
- **ה-UI:** עמודת "Order flow" בטבלת Backfill, עם חלון אישור שמציג לפני הסימון את הדיסק (כ-0.5 MB ל-20 sessions) ואומר שהכבד הוא זמן ההורדה. גם `scripts/backfill.ps1 -Flow AAPL`.
- **בדיקות:** וקטורים ידניים (ב-bid, ב-ask, בתוך ה-spread, בנקודת האמצע, quote חסר, crossed וחד-צדדי), מודל golden סקלרי עסקה אחר עסקה, ‏properties (הסכומים שווים לנפח, בלי lookahead, כל חלוקה נותנת אותם סכומים), השירות והתור על fakes, ‏API עם cache שהבדיקה ממלאת, ו-E2E.
- **אף מספר קיים לא זז:** ‏64 התשובות השמורות זהות. ל-registry נוספה רשומה אחת, ולסטטוס של ה-backfill נוספו השדות החדשים.
- **‏ponytail:** לא נמצא קוד מיותר לחיתוך.
- **‏code-review (‏high):** עשרה ממצאים, כולם תוקנו:
  - **שגיאה שנשארת:** שגיאת order flow נשארה על השורה גם אחרי ביטול הסימון. עכשיו היא יורדת עם הסימון.
  - **לולאה צמודה:** סימול מסומן שכבר לא מוגש היה גורם לתור להסתובב בלי המתנה. עכשיו אין לו משימה, ומשימה שלא הורידה כלום היא כשל עם המתנה.
  - **רווח בנתיב ב-Windows:** זריעת ה-E2E העבירה נתיבים כארגומנטים דרך ה-shell. עכשיו הנתיב עובר במשתנה סביבה.
  - **‏split אחרי ההורדה:** הנפחים השמורים נשארו בסקאלה הישנה. עכשיו מקדם הפיצול נשמר עם כל chunk, ופעם בריצה ימים שהמקדם שלהם השתנה מותאמים במקום.
  - **הסקריפט:** לא מדפיס עוד "back to 2016" על chunk של order flow.
  - **גודל קטן:** ‏"0.0 MB" הפך ל-"25 kB".
  - **אפס שלילי:** נר בלי מכירות מציג 0 ולא ‎-0.
  - **מצב השורה:** סימול מסומן הוא "queued" עד שה-order flow שלו ירד, ולא "done".
  - **‏session חדש:** התור מתעורר כשה-session הבא נסגר, ולא מחכה שמישהו יבקש משהו.
  - **ביטול סימון:** אפשר לבטל סימון גם לסימול שכבר לא מוגש.
- **‏simplify:** לא הורץ. הכפילות היחידה היא מנהל החיבור של SQLite, שחוזר בשלושת ה-caches (נרות, ‏spread, ‏flow); איחודו נוגע בקוד שמחוץ לסבב.
- **החלטות שלי, לעיון המשתמש:**
  - **רק עסקאות שקובעות מחיר מסווגות.** ‏odd lots והדפסות מכרז נשארים "לא מסווג". זה נובע מ"בלי קבוצת כללים שנייה", ומשאיר חלק מהנפח בלי צד.
  - **‏sessions סגורים בלבד:** ה-order flow של היום מופיע רק אחרי הסגירה ועוד 16 דקות.
  - **אחרי הנרות:** משימות ה-order flow רצות אחרי כל משימות הנרות של התור.
  - **סימול שבוטל:** שומר את מה שירד ולא מקבל חדש.
  - **נתוני E2E:** ה-cache של ה-backend ב-E2E נזרע בזרימת פקודות סינתטית (`e2e/data/seed_flow.py`), כדי שה-pane ייבדק בדפדפן.
- **בדיקות בסגירה:** ‏backend ‏5,935 עוברות (740 מדולגות), ‏frontend ‏1,123, ‏E2E ‏79. ‏lint, ‏types ו-build נקיים. אחרי המיזוג עם G0 ו-G1 (שנדחפו ל-`main` במקביל): ‏frontend ‏1,198, ‏E2E ‏81, הכול עובר.
- **לא נבדק מול נתונים אמיתיים:**
  - **זמן ההורדה:** ‏2 עד 10 דקות ל-session הוא הערכה מהמדידות של ADR 0055, לא מדידה.
  - **החלק הלא מסווג:** לא ידוע. בדיקת ההקלטות מדפיסה אותו לכל חלון מוקלט אצל המשתמש.
  - **ה-payloads האמיתיים:** הסיווג רץ כאן רק על payloads ידניים בצורה של Alpaca.

### 2026-12-01 — ‏G2, ‏G3, סבב התאריך ו-G7 ב-session אחד: כרטיסי verdict, תוצאות ה-backtest, תאריכים כ-DD/MM/YYYY ודיאלוג האינדיקטורים (‏ADR 0074 עד 0076, ‏0079)
- **המסגרת:** שלושה סבבים ב-session אחד, לבקשת המשתמש, כל סבב נסגר במלואו לפני הבא. כל השאלות נשאלו מראש עם mockups. התשובות והיקף כל סבב רשומים ב-`docs/DESIGN_PLAN.md` (commit `e4deaf0`). ‏G3 התחיל בצילום baseline של ה-API ושל ה-panel לפני כל שינוי.
- **‏G2, כרטיסי verdict** (‏ADR 0074, לפי התשובות: תג ומספר מפתח, פס אופקי לדרגה, ה-details סגורים וכל panel זוכר, הכללים כמו שנכתבו):
  - **‏Regime, ‏Forecast, ‏Risk, ‏Volatility ו-Trade plan** נפתחים על כרטיס: תג שאומר את ה-verdict במילים, מספר מפתח אחד ב-20px, שורה עם הרווח, המבחן או "not tested", וכמה מספרים משניים. כל מה שהוצג לפני G2 נמצא מתחת ל-"Details" (‏`<details>` native), סגור בהתחלה ונשמר לכל panel (‏`chartlab.folds`). שום דבר לא הוסר.
  - **הכללים** הם פונקציות טהורות ב-`components/verdicts.ts`, וכל ענף נבדק. ‏"Random" אומר "No evidence of memory", אף פעם לא "no memory". ‏Risk אומר "not rejected", אף פעם לא "passes", והבדיקות הן של הנר הבא בלבד. ב-Forecast תמיד "not tested", כי אין מבחן מובהקות בתשובה.
  - **אותם formatters לכרטיס ולטבלאות** (‏`formatStats.ts`), ובדיקה שמוצאת את מספר המפתח של כל כרטיס בטבלה שמתחתיו.
  - **‏Risk:** ה-selects של Side, ‏Horizon ו-Confidence עברו לשורת ההגדרות, מעל הכרטיס, כדי שהכרטיס והטבלאות יקראו אותה בחירה. ה-widget בדף הלימוד שומר selects משלו.
  - **‏Volatility:** הפס מראה את הדרגה בשנה האחרונה עם אזור ה-squeeze כשיש, ואחרת את הדרגה בהיסטוריה. התג אומר איזו ("· last year" או "· history").
  - **מה שהמשתמש ביקש להשוות לא מקופל:** תחזית מנר עבר מציגה "Forecast vs actual" מעל ה-details, ותכנית שצוירה בעבר מציגה "What happened" מתחת לכרטיס.
  - **‏Replay:** הכרטיס מחושב מהתשובה, שכבר עוברת דרך `keepsPrevious`. צעד אחורה מציג skeleton ולא verdict מאוחר יותר, ויש על זה בדיקה.
  - **‏`.ux-profile.md`:** נוספה שורה (אושרה מראש): תג סטטוס אחד בראש כרטיס verdict, מסגרת 1px, בלי מילוי, צבע down רק לדחייה.
  - **נגישות:** מכלי הגלילה של הטבלאות ב-details מקבלים focus מהמקלדת (‏axe מצא את זה ב-Forecast). ‏axe מכסה את חמשת הכרטיסים ואת ה-details הפתוחים.
- **‏G2, ‏ponytail:** ה-formatter של כסף וה-p-values הכפולים אוחדו.
- **‏G2, ‏code-review (‏high, ‏e4deaf0..HEAD):** תשעה ממצאים, כולם תוקנו:
  - **שתי בדיקות E2E שבורות (חשוב):** ‏"forecast vs actual" ו-U3 חיפשו תוכן שעבר ל-fold. תוקן יחד עם הממצא הבא.
  - **תוצאה שהמשתמש ביקש הוסתרה (חשוב):** ‏"Forecast from this bar" ו-"What happened" היו מקופלים. עכשיו הם מעל ה-fold.
  - **ה-selects של Risk נעלמו בזמן טעינה:** עכשיו הם תמיד שם.
  - **‏p-values בשתי ספרות ליד תג של 5 %:** ‏0.046 הוצג "0.05" ליד "rejected". בכרטיס עכשיו שלוש ספרות.
  - **שתי דרגות בלי שם ב-Volatility:** התג אומר עכשיו "last year" או "history".
  - **ה-fold איפס state בסגירה:** עכשיו ה-details נשארים mounted.
  - **‏`pct1` וניסוח ה-evidence כפולים:** אוחדו (‏`formatStats.pct1`, ‏`expansionEvidence`).
  - **מספר ה-paths:** בכרטיס הוצג עם פסיק ובטבלה בלי. עכשיו בלי פסיק בשניהם.
- **‏G2, ‏simplify:** לא הורץ. הכפילויות כבר אוחדו בתיקוני ה-review.
- **‏G2, ‏ux-audit:** ב-1280 וב-960, ובסרגל הצר ביותר (260px). אין גלישה, ואין פקד או summary מתחת ל-28px. צילומים ב-1440×900, ב-Dark וב-Light, נבדקו.
- **‏G2, בדיקות בסגירה:** ‏frontend ‏1,224, ‏E2E ‏82, ‏backend ‏6,675 נאספות (שום קובץ backend לא השתנה ב-G2, וה-CI מריץ אותן). ‏lint, ‏types ו-build נקיים.

- **‏G3, תוצאות ה-backtest** (‏ADR 0075, לפי התשובות: רצועה אחת (B), גרף equity אחד עם log לפי כלל ובורר (A), רצועת drawdown דקה (A), לוח ימים עד שנתיים (A), הטבלה בלשונית Strategy נשארת):
  - **רצועת "Key numbers"** מעל כל לשונית ריצה: ‏Net profit ב-20px, ו-Net annual return, ‏Sharpe, ‏Max drawdown ו-Trades ב-16px, ומתחת לכל אחד buy-and-hold. השורות וה-formatters הם של `MetricsTable` (‏`metricRows.ts`), ובדיקה משווה את המחרוזות לטבלת Performance. הגובה נמדד (‏`useBoxHeight`).
  - **‏equity:** בורר "Scale" עם Auto (ברירת מחדל), ‏Linear ו-Log. ‏Auto בוחר log כששתי העקומות חיוביות ועל ציר לינארי האסטרטגיה הייתה ממלאת פחות מרבע מהגובה (‏`autoLog`), והשורה ליד הבורר אומרת איזה כלל חל. ציר log מסומן 1-2-5 לעשור (‏`logTicks`).
  - **‏drawdown:** רצועה של 18% מהגובה, של האסטרטגיה מלאה בעדינות ושל buy-and-hold כקו, ורק ה-tick העמוק מסומן.
  - **‏Monthly נהיה Calendar:** טבלת החודשים כמו קודם, ולריצות של עד 504 sessions על נרות יומיים או intraday גם לוח ימים, שורת שבועות לכל שנה. מעבר ל-504 מופיעה הערה. התשואה היומית לפי הכלל של `_by_period`, והימים מגיעים מה-backend (‏`BacktestResponse.days`, לפי `row_days`). בדיקה מחברת את הימים של ריצת 1h אמיתית לחודשים שלה, ב-12 ספרות.
  - **‏Replay:** התוצאה הקודמת נשארת על המסך רק כשנטען חיתוך מוקדם יותר של אותו backtest (‏`earlierCut`, השוואה ב-`hashKey`).
  - **הוכחה שאף מספר לא השתנה:** התשובות של ה-API והטקסט של ה-panel בכל לשונית צולמו לפני השינוי והושוו אחריו. ההבדל היחיד הוא הרשימה `days`.
- **‏G3, ‏ponytail:** הדירוג של ימי הלוח מחושב פעם אחת, ואורך היום משותף.
- **‏G3, ‏code-review (‏high, ‏80d09e9..HEAD):** שבעה ממצאים, כולם תוקנו:
  - **רצועת ה-KPI קיבלה גובה קבוע,** והמינימום של ה-panel התעלם ממנה. עכשיו הגובה נמדד והמינימום כולל אותה.
  - **הפונקציה `weekday` החזירה מספר שלילי לפני 1970.** תוקן, ויש בדיקה.
  - **הפונקציה `dayReturns` רצה בכל render.** עכשיו memoized.
  - **הלוח נעלם בשקט מעל 504 sessions.** עכשיו הערה אומרת למה.
  - **מצב Auto דחס את השורה בפאנל צר.** הסיבה נחתכת עם "…" ו-title.
  - **ה-ADR צוטט ולא היה קיים.** ‏ADR 0075 נכתב.
  - **הפונקציה `earlierCut` השוותה לפי reference.** עכשיו לפי `hashKey`.
- **‏G3, ‏axe:** ‏axe מצא ניגודיות חלשה בתאי החודשים ב-Dark (טקסט על צבע של 70%). זה היה קיים לפני G3, ונחשף כי axe סורק עכשיו את Calendar. הגוון נעצר ב-55%.
- **‏G3, ‏simplify:** לא הורץ. ה-ponytail וה-review כבר הסירו את הכפילויות.
- **‏G3, ‏ux-audit:** ב-1280 וב-960, בלי גלישה. ה-KPI ב-20px, וה-select של Scale בגובה 28px. צילומים ב-1440×900, ב-Dark וב-Light, נבדקו.
- **‏G3, בדיקות בסגירה:** ‏frontend ‏1,235, ‏E2E ‏82, ‏backend ‏5,935 עברו ו-740 דולגו (‏fixtures שנוצרים במחשב של המשתמש). ‏lint, ‏types, ‏pyright ו-format נקיים.

- **סבב התאריך** (‏ADR 0079, בקשת המשתמש באמצע ה-session, לפני G7; התשובות: עכשיו, הקלדה ועוד כפתור לוח, בורר חודש ובורר שנה, ימי מסחר בשדות של נתונים ותאריכים מוצגים בטקסט):
  - **כל תאריך מוצג כ-DD/MM/YYYY.** הערכים נשארים ISO: ה-stores, ההשוואות וכל בקשה ל-API לא השתנו. התאריכים שבטקסט עוברים דרך `datesIn` במקום שבו הם מוצגים: המשפטים של ה-frontend, הכותרות, ה-tooltips, הטבלאות והגרפים, המשפטים שמגיעים מה-backend, ושגיאות ה-backend (ב-`ApiError`). תאריך במילים ("Mon 24 Dec 2001") נשאר כמו שהוא, וכך גם פקודה שהמשתמש מעתיק (`-Backfill 2016-01-01`).
  - **שדה אחד, `DateField`,** לכל קלט תאריך: ה-From וה-To של Strategy, הטווח של העותק המעורבב, התאריך הראשון של סימול סינתטי וכל תאריך ב-Planner. אפשר להקליד בו (הלוכסנים נוספים לבד) או לפתוח לוח עם בורר חודש ובורר שנה. הלוח מציע רק ימים אפשריים: ימי המסחר של הסימול בשדות של נתונים, ימי חול בסימול הסינתטי, וכל יום בין המינימום למקסימום ב-Planner.
  - **תאריך שגוי לא נלקח:** השדה מסומן ואומר למה. ‏Escape מבטל את ההקלדה, ו-Enter לוקח את התאריך ושולח את הטופס כמו ב-input הנייטיב. טופס לא נשלח כשתאריך בו נדחה.
  - **חריגה מ-G0** ("פקדים נייטיב מעוצבים, לא מוחלפים"), בהחלטת המשתמש: ה-input הנייטיב לא יודע להציג DD/MM/YYYY.
- **סבב התאריך, ‏ponytail:** לא היה מה לחתוך. השדה משתמש ב-`DatePicker` הקיים.
- **סבב התאריך, ‏code-review (‏high, ‏78dec43..fd108ea):** עשרה ממצאים, כולם תוקנו:
  - **ב-Compare אי אפשר היה לרוקן את First start ו-Last start (חשוב).** עכשיו הם `optional`.
  - **הקלדה עם לוכסנים יצרה `12//` (חשוב).** לוכסן שמוקלד אחרי לוכסן שהשדה הוסיף נזרק.
  - **הלוח התעלם מ-min ו-max כשיש ימי מסחר (חשוב).** הימים מסוננים עכשיו לטווח.
  - **טופס נשלח עם התאריך הקודם כשהתאריך המוקלד נדחה (חשוב).** השדה עוצר את ה-submit ומחזיר אליו את ה-focus.
  - **Enter הפסיק לשלוח את הטופס (חשוב).** עכשיו Enter לוקח את התאריך ושולח (`flushSync`, כדי שה-onSubmit יראה את התאריך החדש).
  - **כל שדה ב-Planner בנה רשימה של כ-55,000 ימים (חשוב).** עכשיו יש רשימה אחת לכל השדות, והלוח בונה את ה-Set ואת רשימת השנים רק כשהוא פתוח.
  - **שדה ריק נפתח על דצמבר 2100 (חשוב).** עכשיו הוא נפתח על היום.
  - **ימי המסחר לא התרעננו ב-session פתוח.** עכשיו הם נטענים מחדש אחרי שעה.
  - **"Later starts cannot run" נשאר ב-ISO.** תוקן בשני המקומות.
  - **ה-ADR לא היה ב-commit.** נוסף.
  - **בדיקת דפדפן:** ספק ה-Withdraw מקליד תאריך שגוי ולוחץ Run. ה-form לא נשלח, וה-focus נשאר בשדה. אחר כך Enter על תאריך תקין מריץ את ה-form.
- **סבב התאריך, הסריקה:** כל ה-E2E רץ עם hook שרושם כל `YYYY-MM-DD` שמוצג (טקסט, ‏`title` ו-`aria-label`). הסבב הראשון מצא תאריכים בתרגול, ב-screener, בגרפי המחקר, ב-Planner ובהערת הציור. כולם תוקנו, ובסבב השני לא נמצא אף אחד. בחיפוש בקוד נמצאו עוד כמה שה-E2E לא מגיע אליהם: ‏corporate actions, ה-preview של העותק המעורבב ושורות ה-"Until". גם הם תוקנו.
- **סבב התאריך, ‏CSS:** הכלל `.section button` של ה-Planner נתן margin לכפתורי הלוח, והשורות יצאו גבוהות. הכלל לא חל עכשיו על הלוח, ומשקלו נשאר כשהיה (`:not(:where(...))`).
- **סבב התאריך, ‏simplify:** לא הורץ. אין כפילות שכדאי להסיר, וכל קריאה ל-`datesIn` היא שורה אחת במקום שבו התאריך מוצג.
- **סבב התאריך, ‏ux-audit:** ב-1280 וב-960 (‏Strategy ו-Planner), בלי גלישה. החלון הקופץ נשאר בתוך המסך, וכפתור הלוח 28×28. ‏axe מכסה את הלוח הפתוח ואת השגיאה. צילומים ב-1440×900, ב-Dark וב-Light, נבדקו.
- **סבב התאריך, בדיקות בסגירה:** ‏frontend ‏1,268, ‏E2E ‏82. שום קובץ backend לא השתנה. ‏lint, ‏types ו-format נקיים.
- **‏G7, דיאלוג האינדיקטורים** (‏ADR 0076, לפי התשובות: שלוש עמודות (A), גרף חי קטן על 120 הנרות האחרונים (A), ושני השינויים ב-registry):
  - **שלוש עמודות:** בצד שמאל הקבוצות (All, ‏Favourites, ‏Recently used והקטגוריות, כל אחת עם מספר). באמצע הרשימה: שם, שם קצר, תיאור בשורה אחת, תג "Intraday only" וכוכב. בצד ימין התצוגה המקדימה: תיאור, גרף, ערכי ברירת המחדל, ‏Add to chart, ‏Learn ו-Favourite.
  - **הגרף בתצוגה המקדימה** מחושב ב-backend (`POST /indicators/compute`) על 120 הנרות האחרונים של הגרף, עם ערכי ברירת מחדל, ומצויר ב-`MiniChart` של דפי הלימוד. רק האינדיקטור שההדגשה נעצרת עליו מחושב (200ms). כשאין גרף, הדיאלוג אומר למה: אין גרף פתוח, אינדיקטור intraday על גרף יומי, או שגיאה. מתחת ל-760px אין תצוגה מקדימה.
  - **המקלדת כמו קודם:** "/" פותח, הקלדה מסננת, החצים זזים ו-Enter מוסיף. ברשימה עצמה F מסמן מועדף (גם בעזרת הקיצורים).
  - **מועדפים ושישה אחרונים** נשמרים בין ביקורים (`chartlab.indicatorPicks`). כל פתיחה מתחילה ב-All.
  - **ה-registry נותן את שם הקטגוריה** (`category_label`, ‏`CATEGORY_LABELS`). הרשימה ב-frontend הוסרה. ‏`opening_range` סומן `intraday_only` (מטא-דאטה בלבד, בלי שינוי במספרים), ולכן הווידג'ט בדף הלימוד שלו מצייר אותו על 1h סינתטי (נבדק: 399 ערכים מתוך 400).
- **‏G7, ‏ponytail:** פונקציה כפולה של תווית לערך enum הוחלפה ב-`optionLabel` הקיים.
- **‏G7, ‏code-review (‏high, ‏d7ec4e5..HEAD):** שישה ממצאים, כולם תוקנו:
  - **חשוב: קבוצה שנבחרה נשארה אחרי סגירה,** והקלדה בפתיחה הבאה לא מצאה כלום. עכשיו כל פתיחה מתחילה ב-All, וחיפוש ריק בקבוצה אומר באיזו קבוצה חיפש.
  - **בקשת חישוב לכל אינדיקטור שהעכבר עבר עליו,** וגם במסך צר שבו התצוגה מוסתרת. עכשיו יש debounce, הגרף מצויר רק מנתונים של האינדיקטור המודגש, ובמסך צר אין תצוגה מקדימה.
  - **ה-parser קיבל כל קטגוריה בלי שם.** עכשיו `category_label` חובה.
  - **ההדגשה קפצה לראש הרשימה** כשהפריט המודגש יצא ממנה (מועדף שהוסר). עכשיו מודגש הפריט שנכנס למקומו.
  - **שני רכיבים בקובץ אחד:** הגרף עבר ל-`IndicatorPreviewChart.tsx`.
  - **ADR 0076 חסר:** נכתב.
- **‏G7, אחרי ה-review (בדיקה נוספת):** ההדגשה לא מרנדרת מחדש בכל תזוזת עכבר, ויש בדיקה שלחיצות חצים מהירות שולחות חישוב אחד. נבדק שבזמן Bar Replay התצוגה המקדימה לא מבקשת נר אחרי הסמן: ה-`bars` שה-chart מפרסם כבר חתוכים בסמן.
- **‏G7, ‏simplify:** לא הורץ. אחרי ה-review לא נשארה כפילות שכדאי להסיר.
- **‏G7, ‏ux-audit:** ב-1280 וב-960, בלי גלישה (הדיאלוג 980px וב-960 ‏928px). תוקנו שלושה דברים: לכוכב יש שטח לחיצה של 28px, טבעת הפוקוס של הרשימה נראית מכל הצדדים, והתג "Intraday only" בתצוגה המקדימה ברוחב שלו. ב-375 הדף רחב יותר מהמסך גם בלי הדיאלוג (955px, ‏`body` עם `overflow: hidden`), וזה היה קיים לפני G7. צילומים ב-1440×900, ב-Dark וב-Light.
- **‏G7, בדיקות בסגירה:** ‏frontend ‏1,280, ‏E2E ‏83, ‏backend ‏6,095 עברו ו-740 דולגו. ‏ruff, ‏pyright, ‏lint, ‏types ו-format נקיים.

### 2026-12-01 — ‏E7 ו-E8: מכרזי פתיחה וסגירה, ועצירות מסחר (‏ADR 0077, ‏0078)
- **המסגרת:** ‏session אחד, לבקשת המשתמש, ואחרי שהוא ענה על כל השאלות. הסדר: תיקון הבדיקה המהבהבת של E6 (אפשרות א), סקריפט probe, ‏E7, ‏E8. אין host חדש של Alpaca, ו-`test_alpaca_safety.py` לא השתנה.
- **ה-probe** (`scripts/alpaca_auctions_probe.py`, נדחף ראשון): המשתמש מריץ אותו ומדביק את הפלט. הוא בודק את קודי התנאים של המכרזים, ארבעה כללים מול הפתיחה והסגירה של Yahoo ו-Alpaca, העומק והדפדוף, ובשעות המסחר גם את קודי הסטטוס של העצירות. הקבועים ב-`app/data/auctions.py` וב-`app/data/halts.py` משתנים לפי הפלט אם הוא לא מסכים.
- **‏E7, המכרזים (‏ADR 0077):**
  - **המחיר הרשמי:** של בורסת הרישום: המחיר הרשמי (`Q` בפתיחה, `M` בסגירה), ואם אין, הדפסת המכרז (`O`, `6`). הדפסה של בורסה אחרת אף פעם לא נחשבת.
  - **ההורדה:** כל מניה ו-ETF בארה"ב מ-2016, משימה של תור ה-backfill לכל שנה (השנה החדשה קודם), ועמודת Auctions בטבלה.
  - **‏`BarFrame.auction`:** עמודה אופציונלית שכל נר מקבל, בכל אינטרוול. מותאמת לפיצולים, ובנרות שמותאמים לדיבידנדים גם לדיבידנד.
  - **‏Auction fills:** הגדרת עלות, כבויה כברירת מחדל, ולכן שום ריצה קיימת לא זזה. מילוי בפתיחה או בסגירה של session הוא במחיר הרשמי, בלי חצי spread. ‏session בלי מכרז שמור ממולא במחיר הנר ונספר ב-`auction_note` עם הסיבה (לא מניה של ארה"ב, לפני 2016, או עוד לא ירד).
  - **האינדיקטור `auction_volume`:** החלק של מכרז הפתיחה ושל מכרז הסגירה בנפח היום, באחוזים, על נרות יומיים, עם כל ה-harness.
- **‏E8, העצירות (‏ADR 0078):**
  - **ההקלטה:** חיבור משלו ל-statuses של ה-delayed SIP (באיחור של 15 דקות בתוכנית החינמית), לכל הסימולים של ארה"ב ב-universe. אם התוכנית דוחה רשימה כזאת (405), מבקשים `*`. כל עצירה וכל חידוש נשמרים בזמן של ה-SIP. ‏16 דקות אחרי סוף העצירה מתבקשים המחיר האחרון לפניה והראשון אחריה.
  - **הכלל במנוע (תמיד פעיל):** נר שכולו בתוך עצירה לא סוחר. סגירה שנופלת בעצירה עוברת לפתיחה הבאה. ‏stop או target שעצירה דילגה מעליו מתמלא במחיר הראשון אחריה. כל מילוי שזז נספר ב-`halt_note` (‏backtest, ‏watchlist ותרגול).
  - **התג:** `GET /api/halts`, שה-frontend בודק כל 15 שניות. "Halted", ‏"LULD pause" או "Resumed" בשורת ה-watchlist וב-legend של הגרף, עם הסיבה, השעה והאיחור.
- **ה-pipeline:**
  - **‏ponytail (‏full):** שלושה קיצורים קטנים: תנאי כפול בטבלת ה-backfill, שורת חיווט ב-`main`, ופונקציית עזר שנמחקה ב-`halts.py`.
  - **‏code-review (‏high) על `97ddfd7..HEAD`:** שבעה ממצאים, וכולם תוקנו:
    1. מחירי המכרזים והמחירים סביב עצירה לא היו מותאמים לדיבידנדים כמו הנרות. עכשיו כל אחד מוכפל במקדם הדיבידנד של היום שלו. בדיקת ה-API שציפתה למחיר הגולמי עודכנה, כי היא קיבעה את הבאג.
    2. עצירה פתוחה ישנה, שהחידוש שלה לא נרשם, בלעה את העצירה הבאה של אותו סימול.
    3. פקודה שהוחלטה בסגירה שנפלה בעצירה פתחה פוזיציה על גבי הפוזיציה שהמילוי שזז פתח, והראשונה נעלמה עם הכסף שלה.
    4. ה-docstring אמר שהאותות של נר קפוא מחכים. בפועל הם לא נקראים, כי הנר לא מביא מחיר חדש. ה-docstring תוקן.
    5. `Decisions.halted` ספר גם פקודות רגילות שהוחלטו בסגירה בעצירה.
    6. `auction_note` ספר כניסה שלא נפתחה (בלי גודל).
    7. ‏ADR 0078 ו-ARCHITECTURE: נכתבו בסגירה.
  - **‏simplify:** לא הורץ. נשארו רק שלוש שורות searchsorted דומות ב-`halts.spans` וב-`auctions.ends`, ותבנית ה-`_connect` שכל cache חוזר עליה, וזו מוסכמה קיימת.
- **בדיקות:** ‏backend ‏6094 עברו (ruff, ‏format ו-pyright נקיים), ‏frontend ‏1213 (‏eslint, ‏tsc ו-prettier נקיים), ‏E2E ‏81. אחרי המיזוג עם G2 (שנדחף ל-`main` במקביל): ‏frontend ‏1,239 ו-E2E ‏82, הכול עובר. ה-ADRs מוספרו מחדש ל-0077 ול-0078, כי G3 ו-G7 שריינו את 0075 ואת 0076 בתוכנית.
- **תיקון אחרי המיזוג עם G3:** ב-CI של `3db8396` (‏`main`) נכשלה בדיקת ה-E2E של E6 (‏`realized.spec.ts`), פעמיים. הסיבה מרוץ ב-`Fold` של G2: מצב ה-Details נשמר רק באירוע ה-`toggle` של הדפדפן, שמגיע אחרי הלחיצה. כשה-panel עובר ל-skeleton מיד אחרי הלחיצה (כמו בהחלפת estimator), ה-`<details>` יורד מה-DOM לפני האירוע, ומצב הפתיחה הולך לאיבוד. עכשיו המצב נשמר כבר בלחיצה על ה-summary, ויש בדיקת יחידה שנכשלת על הקוד הישן. ‏frontend ‏1,251, ‏E2E ‏82.
- **קיצורי דרך ידועים (ב-ADR 0078 וב-0077):**
  - אין היסטוריה של עצירות: יש רק מה שנרשם מאז שהאפליקציה רצה עם המפתחות.
  - עצירה שהחידוש שלה הגיע כשהאפליקציה הייתה סגורה נגמרת עם ה-session שלה.
  - פער אחד לכל נר: יום עם כמה עצירות LULD שומר את המחירים של הראשונה.
  - המחירים סביב עצירה מותאמים לפיצול לפי המקדם שהמכרזים שמרו לאותו יום.
  - לתרגול אין `auction_note`, אף שהגדרת Auction fills חלה גם עליו.

### 2026-12-01 — ‏E9: חדשות, ספירה לכל נר, סימונים על הגרף ומחקר אירוע (‏ADR 0080); ‏E11 הוצא מהתוכנית
- **המסגרת:** ‏session אחד, אחרי שהמשתמש ענה על כל השאלות (כל ההמלצות). הסדר: סקריפט probe (נדחף ראשון), אחסון והורדה, האינדיקטור, מחקר האירוע וה-API, ה-UI. אין host חדש של Alpaca: החדשות ב-`/v1beta1/news` של `data.alpaca.markets`, ו-`test_alpaca_safety.py` לא השתנה.
- **‏E11 הוצא מהתוכנית (החלטת המשתמש, 2026-12-01):** תנודתיות גלומה מאופציות עברה ל-"Out of scope (for now)" ב-`docs/SECTORS_PLAN.md`, ונמחקה מה-ROADMAP, מה-README ומכאן. ‏Phase E הוא עכשיו E0 עד E10.
- **תשובות המשתמש ל-E9:**
  - **‏probe קודם:** `scripts/alpaca_news_probe.py` בודק את העומק לפי שנה, כותרות ליום ודפדוף.
  - **היסטוריה:** כל המניות וה-ETF של ארה"ב מ-2015, דרך תור ה-backfill (שנה לכל משימה, השנה החדשה קודם), ועמודת News בטבלת Backfill.
  - **עדכון:** בדיקה כל 5 דקות, בקשה אחת לכל הסימולים.
  - **מה נשמר:** הכותרת, הזמן, המקור, הקישור והסימולים.
  - **סימונים:** רק על נרות עם חדשות חריגות: נקודה קטנה מתחת לנר עם המספר. כבוי כברירת מחדל, ומתג ב-legend.
  - **"חריג":** יחסית לרגיל של הסימול: לפחות 3 כותרות ופי 3 לפחות מהחציון של 60 הנרות הקודמים. נרות עבר בלבד, וניתן לכוונון.
  - **‏panel חדש ב-rail** (קבוצת Analysis): הכותרות מקובצות לפי נר, החדש קודם. לחיצה על נר מציגה את הכותרות שלו, לחיצה על כותרת פותחת אותה בדפדפן, וב-replay רק מה שיצא עד הסמן.
  - **מחקר אירוע:** כרטיס verdict בסגנון G2 בתוך ה-panel: ‎−5 עד ‎+10 ימים, עם סימן ובערך מוחלט, רצועה של 95%, ‏golden model, ותשואה עודפת מעל SPY.
  - **"חדשות היום" בעורך הכללים:** דרך הפלטים של האינדיקטור (count, ‏ratio), בלי UI חדש.
- **לאיזה נר כותרת שייכת** (`app/data/news.py`): לכל נר זמן סגירה $e_i$ (סגירת ה-session, כולל יום מקוצר). כותרת בזמן $h$ נספרת בנר שבו $e_{i-1} < h \le e_i$. כותרת אחרי הסגירה או בסוף שבוע נספרת בנר של ה-session הבא. הספירה `NaN` אם החלון שלה לא ירד במלואו (אף פעם לא אפס מומצא). נר פתוח סופר כל עוד ה-span טרי.
- **אחסון:** שלוש טבלאות בקובץ של ה-cache (`news`, ‏`news_symbols`, ‏`news_spans`), ועמודה אופציונלית `BarFrame.news` לכל נר. האינדיקטור, עורך הכללים, ה-backtester והאסטרטגיות קוראים את אותם מספרים.
- **האינדיקטור `news`:** פלטים count, ‏unusual ו-ratio. פרמטרים length 60, ‏factor 3.0, ‏min_count 3. ‏pane משלו, עם כל ה-harness: וקטורים ידניים, ‏golden model וה-properties כולל no lookahead. דף לימוד ב-`docs/indicators/news.md`.
- **מחקר האירוע** (`app/analysis/news_study.py`, ‏`GET /api/news/study`): על נרות יומיים. התשואה העודפת היא תשואת ה-log של הסימול פחות זו של SPY. אירוע שמגיע עד 10 ימים אחרי אירוע קודם מדולג (אותו סיפור). הממוצע ± ‏$1.96\,s/\sqrt n$, מול שאר הימים. ה-verdict קורא את היום שאחרי (+1), כי היום החריג ידוע רק בסגירה שלו.
- **ה-UI:**
  - **טאב News ב-rail** (קבוצת Analysis, הכפתור "Show news"): כרטיס ה-verdict, מתחתיו טבלת הימים בקיפול, ואחריה הכותרות לפי נר. רק קישורי http(s) הופכים לקישור.
  - **מתג "News marks" ב-legend:** רק למניות ו-ETF של ארה"ב, ולא באינטרוולים של שניות.
  - **לחיצה על הגרף:** מתחת לנר מסומן, או על כל נר כשהטאב פתוח, מציגה את הכותרות של אותו נר.
  - **עמודת News בטבלת Backfill.**
- **‏ponytail (‏full):** שני קיצורים קטנים: ה-docstring של `NEWS_PAGE` עבר למקום הנכון, ושם השגיאה של משימה בתור נגזר מה-kind. ניסיון להכניס את `pending` לתוך הקוד שבר בדיקות, ובוטל.
- **‏code-review (‏high) על `c7a3ca4..HEAD`:** עשרה ממצאים, כולם תוקנו (`62bbd9e`):
  1. **שעות מורחבות:** ה-API של החדשות התעלם מה-extended hours של הגרף, והכותרות נספרו על נרות אחרים. עכשיו `extended` עובר מה-frontend עד ה-backend.
  2. **חלון צר:** לחיצה על הגרף במסך צר יכלה לפתוח שוב panel שנסגר. עכשיו הבדיקה מכירה את המצב הצר.
  3. **‏`since`:** נקרא דרך `depths()`, סריקת GROUP BY על כל הטבלה. עכשיו `NewsService.since`.
  4. **קריאה של כל ההיסטוריה בכל בקשה:** עכשיו `HISTORY = 100_000` נרות, עם `before`, ועם הערת shortcut.
  5. **אינטרוולים של שניות:** שלחו בקשות שנכשלו. עכשיו לא נשלחות, והמתג מוסתר.
  6. **‏`news_symbols`:** קישר גם סימולים שלא ביקשו. עכשיו רק את מי שביקש.
  7. **ה-poll בלי ה-lock:** תועד למה זה בסדר (הכתיבות מתמזגות).
  8. **‏`bar_of`:** נר בלי session (סגירה ‎−1) יכול היה לקבל כותרת. עכשיו `maximum.accumulate`.
  9. **כיתוב שגוי:** כשאין ימים אחרים להשוואה. עכשיו "No other day to compare with."
  10. **‏ADR 0080:** נכתב בסגירה.
- **‏simplify:** לא הורץ. אין כפילות או סיבוכיות שכדאי להסיר. חוזרת רק בדיקה של ביטוי אחד (האם ה-side panel פתוח) בכמה מקומות.
- **תיקון בסגירה, `database is locked`:** בהרצה המלאה (במקביל ל-vitest) נכשלה `test_start_mark_and_pause`. שוחזר תחת עומס: 1 מ-25, וגם בקוד שלפני E9 (1 מ-30), כלומר באג קיים. הסיבה: `BarCache.store` קרא את שורת ה-coverage לפני שכתב אותה. ב-WAL קריאה לפני הכתיבה הראשונה בטרנזקציה מקבעת snapshot, ואם חיבור אחר עושה commit בינתיים, הכתיבה נכשלת מיד, בלי לחכות ל-timeout. ‏E9 מגדיל את הסיכוי, כי ה-poll וה-jobs של החדשות כותבים לאותו קובץ. התיקון: upsert אחד עם MIN/MAX, כמו ב-`news_spans` וב-`auction_spans`, ובדיקת רגרסיה שנכשלת על הקוד הישן. אחרי התיקון: 0 מ-30 תחת עומס (`f709f72`).
- **נתוני E2E:** `e2e/data/seed_news.py` זורע כותרות סינתטיות ל-AAPL (פתק כל יום חול, שלושה פרצים של 8, וכותרת אחרי הסגירה). `e2e/news.spec.ts` בודק את המתג, הכרטיס, הטבלה והכותרות.
- **בדיקות בסגירה** (אחרי המיזוג עם G7, שנדחף ל-`main` במקביל): ‏backend ‏6,167 עברו ו-740 דולגו, ‏frontend ‏1,301, ‏E2E ‏84. ‏ruff, ‏format, ‏pyright, ‏eslint, ‏tsc ו-prettier נקיים. במיזוג: בדיקת ה-E2E של דיאלוג האינדיקטורים (G7) ספרה 41, ועם News יש 42; עודכנה.
- **לא נבדק מול נתונים אמיתיים** (הענן לא מגיע ל-Alpaca): גודל העמוד (`NEWS_PAGE` = 50), העומק מ-2015 וכמה כותרות ליום יש לסימול. ה-probe בודק אותם אצל המשתמש, והקבועים משתנים לפי הפלט.
- **קיצורי דרך ידועים (ב-ADR 0080):**
  - כותרת שמופיעה יותר מ-10 דקות אחרי הזמן שלה מפוספסת ב-poll.
  - כותרת מעודכנת שומרת את הסימולים שקושרו אליה בפעם הראשונה.
  - הרצועה של המחקר מתעלמת מהשגיאה של שאר הימים ומחפיפה בין אירועים.
  - בגרף 1m שגולל יותר משנה אחורה, הסימונים נעצרים (100,000 הנרות).

### 2026-12-01 — ‏G6: מדריך לפני הרצה, שגיאה מתחת לשדה עם תיקון בלחיצה, ותוצאות בכותרת ושלוש קבוצות (‏ADR 0081); ‏G4: ‏Research ברוחב מלא (‏ADR 0083)
- **המסגרת:** המשתמש ביקש את G6 ואת G4 ב-session אחד, עם שאלות לפני מימוש (בעברית). התשובות רשומות בטבלה "The user's answers (2026-12-01, before G6 and G4)" ב-`docs/DESIGN_PLAN.md`. הסדר: G6 נסגר במלואו, ואחריו G4.
- **תשובות המשתמש ל-G6:**
  - **לפני הרצה:** מדריך קצר: מה הטאב עונה, שלושה צעדים וכפתור הרצה.
  - **שגיאה:** מתחת לשדה שלה, עם כפתור התיקון לידה. בצד התוצאות נשארת שורה קצרה עם קישור לשדה.
  - **‏Market ו-Apartment:** כותרת אחת (השווי נטו ביום המכירה) ושלושה מספרים לידה, ואחריה שלוש קבוצות. ‏Compare נשאר עובדתי.
  - **כפתור תיקון:** רק לשגיאת תאריך עם תשובה אחת. הוא מזיז את התאריך ולא מריץ.
- **השרת:**
  - `PlanError(message, field, fix)`, ו-`InvalidPlanError.at_field` מעביר את השדות ל-problem+json (‏`ChartLabError.extra()`).
  - רק `/planner/market` ו-`/planner/withdraw` שולחים אותם.
  - השדות: `deposits`, ‏`sell`, ‏`withdraw_start` ו-`withdraw_years`.
- **איך נמצא תאריך התיקון:**
  - **התחלה:** הנר הראשון המאוחר מבין נכסי התיק, ועוד ההקדמה הארוכה של הפקדה מתוזמנת (טוקיו נקנית ביום שלפני).
  - **מכירה:** הנר האחרון המוקדם מבין הנכסים, ורק אם הוא עדיין אחרי ההפקדה האחרונה.
  - **‏Withdraw:** ההתחלה מקבלת תיקון. ל-Years יש שדה בלי תיקון.
- **ה-frontend:**
  - **השדה:** `ApiError` שומר את `field` ואת `fix`. השדה מקבל `aria-invalid` ו-`aria-describedby` להודעה שמתחתיו, עם כפתור "Start on DD/MM/YYYY" או "Sell on DD/MM/YYYY".
  - **תיקון ההפקדות:** כל הפקדה חד-פעמית וכל התחלה של סדרה שלפני התיקון זזות אליו. סדרה שזזה מאבדת את התשלומים שלפני התיקון, כך שהיא מסתיימת כמו קודם.
  - **צד התוצאות:** "One input stops the run" וכפתור "Go to the field". השגיאה שמורה יחד עם הקלט שהיא שייכת לו, ולכן עריכה, ‏Reset או מעבר אופציה מנקים אותה.
  - **רכיבים חדשים:** `PlannerGuide`, ‏`PlannerHeadline`, ‏`PlannerError` ו-`plannerProblem.tsx`. ‏`DateField` קיבל `describedBy` ו-`id`, וכפתור הלוח עטוף כך שלא יורד שורה.
- **אין שינוי במספרים:** התשובות של ארבעת ה-endpoints של ה-planner זהות ל-baseline שנלקח לפני הסבב. בטקסט נוספו רק תאריכי הכותרת.
- **‏ponytail (‏full):** קיצוץ אחד. כותרת הדירה מפרטת את השורות במקומן, בלי חיפוש לפי תווית ובלי cast (`d38af5e`).
- **‏code-review (‏high) על `883d465..HEAD`:** שבעה ממצאים:
  1. **‏E2E (חשוב):** הכפתורים החדשים במדריך ("Run with these inputs", ‏"Compare these options") גרמו ל-strict mode violation. הלוקטורים עברו ל-`exact: true`.
  2. **תיקון ההתחלה (חשוב):** לא השאיר מקום להפקדה מתוזמנת שאינה הראשונה. עכשיו ההקדמה הארוכה מכל ההפקדות, ונוספה בדיקה שנכשלת על הקוד הישן.
  3. **תיקון המכירה (חשוב):** יכול היה ליפול על הפקדה או לפניה, ואז ההפקדה הייתה נשמטת. עכשיו מוצע רק אם הוא אחרי ההפקדה האחרונה, ונוספה בדיקה.
  4. **סדרה שזזה:** שמרה את מספר התשלומים, ולכן נמשכה אחרי המכירה. תוקן: התשלומים שלפני התיקון יורדים.
  5. **המדריך ליד שגיאה:** לא תוקן, בכוונה. המדריך מוצג עד שיש תוצאה, וכך גם אחרי שגיאה בלי שדה.
  6. **‏Withdraw מתוך התוכנית:** השגיאה לא התנקתה אחרי עריכה בטאב Market. עכשיו היא שמורה גם עם הטופס של Market, ונוספה בדיקה.
  7. **‏ADR 0081 ו-ARCHITECTURE §9:** נכתבו בסגירה.
- **‏simplify:** לא הורץ. אחרי ה-ponytail אין כפילות שכדאי להסיר.
- **‏ux-audit** (‏1280 ו-960, ‏axe על ה-Planner):
  - **בלי גלישה אופקית**, וכפתור התיקון בגובה 28px.
  - **שלושה תיקונים:** כל טבלת תוצאות שגוללת היא region שמגיעים אליו מהמקלדת (‏WCAG 2.1.1, היה גם לפני G6). כותרות הקבוצות הן h2 (‏heading-order). הקבוצות כבר לא landmark, כדי שלא יחזרו על שם של טבלה (‏landmark-unique).
  - **נשארו שני ממצאים ישנים:** `empty-table-header` על עמודת ההסרה בטבלאות הטופס (‏best-practice), ו-label-content-name-mismatch על כפתור של תו אחד (מותר בבדיקת ה-E2E).
  - **‏375:** מחוץ לתחום לפי הפרופיל.
- **מה נשאר בצד התוצאות:** שגיאות שאינן תאריך (משקלות, סכומים, שער חליפין חסר, נר חסר בין הפקדה לסוף).
- **גודל הכותרת:** הכותרת בגודל 20px לפי הפרופיל, קטנה מה-mock-up.
- **‏G4, תשובות המשתמש:**
  - **‏Rotation:** הגרף גדול משמאל, הטבלה מימין והנגן מתחת לגרף. לחיצה על שורה או על נקודה עוקבת אחרי סימול אחד.
  - **‏Correlation:** המטריצה המלאה בתאים גדולים, סקאלה מתפצלת עם מקרא, והזוג לאורך זמן לצידה.
  - **‏Map:** טאב חדש ב-Research ברוחב מלא. האריחים שווים בגודלם, והצבע הוא התשואה.
  - **‏G7:** התג "Intraday only" הוא טקסט מושתק בלי מסגרת.
- **‏G4, מה נבנה:**
  - **‏Rotation:** ארבעה גוונים לרביעים (`--color-quadrant-*`, 7%; ‏`tokens.test.ts` בודק ניגודיות). נגן Play/Pause וסליידר על ימי המסלולים. הנגן שומר תאריך ISO, נעצר בנר האחרון ולא חוזר על עצמו. הראשים זזים ב-`transform` והצעדים מופיעים ב-`opacity`, רק בזמן ניגון, ובלי אנימציה תחת reduced motion. כפתור Follow בכל שורה.
  - **‏Correlation:** תאים של 68×44, צבע מתפצל (‏`diverging(rho, 1, 0)`: ‏up לחיובי, ‏down לשלילי, מהרקע ב-0 עד 45% ב-|ρ|=1), מקרא, והזוג לצד המטריצה (מתחתיה מתחת ל-1100px).
  - **‏Map:** ‏`SectorMap.tsx` עם treemap מסוג squarified שנכתב כאן (`components/treemap.ts`, עם בדיקות, בלי תלות חדשה). הנתונים מ-`/api/sectors/returns` כמו שהם. אזהרת ה-survivorship תמיד מוצגת, ולחיצה על אריח פותחת את הגרף שלו.
  - **‏`heat` ו-`diverging`** עברו ל-`research/format.ts` (כלל react-refresh).
- **‏G4, אין שינוי במספרים:** התשובות של Research זהות ל-baseline. בטקסט נוספו רק ±1 במקרא ותאריך הנגן.
- **‏G4, ponytail (‏full):** הוסר ה-CSS המת `.table.narrow` (`47214ff`).
- **‏G4, code-review (‏high) על `0f26e85..HEAD`:** שבעה ממצאים, וכולם תוקנו (`390a97e`):
  1. **הנגן (חשוב):** שמר אינדקס ולא חזר למנוחה בסוף, ולכן refetch יכול היה להפעיל אותו מחדש או להזיז אותו ליום אחר. עכשיו הוא שומר תאריך ISO וחוזר למנוחה.
  2. **סימול בלי מסלול:** הוצג "not there yet" אחרי הזזת הסליידר. עכשיו תמיד "not enough bars".
  3. **צעדים מוסתרים:** עדיין קיבלו אירועי עכבר. עכשיו `pointer-events: none`.
  4. **סימול במעקב:** דהה כשהעכבר עבר על סימול אחר. עכשיו שניהם מודגשים.
  5. **הצעד האחרון:** קפץ בלי גלישה. ה-class של הניגון נשאר צעד אחד נוסף.
  6. **אריחים בגודל 0:** נשארו בסדר ה-Tab. עכשיו לא מוצגים.
  7. **רצפת הצבע בקורלציה:** גם ρ קטן קיבל 8%. עכשיו הרצפה היא 0, כמו במקרא.
- **‏G4, simplify:** לא הורץ. אחרי תיקוני ה-review אין כפילות שכדאי להסיר.
- **‏G4, ux-audit** (‏1280 ו-960, כהה ובהיר, ‏axe על Map, ‏Correlation ו-Rotation): נקי, בלי גלישה אופקית. ‏375 מחוץ לתחום לפי הפרופיל.

### 2026-12-01 — ‏G8: התראות על מחיר ועל אינדיקטורים, נבדקות בשרת (‏ADR 0082)
- **אישורי דמו בתחילת ה-session (המשתמש, 2026-12-01):** ‏E4, ‏E6, ‏E7, ‏E8, ‏E9, ‏E10, ‏G0, ‏G1, ‏G2 ו-G3 אושרו. ממתינים לדמו: סבב התאריך, ‏G6, ‏G7 ו-G8.
- **המסגרת:** המשתמש ביקש לממש את G8 בלבד, ולבחור את האפשרות המומלצת בכל שאלה פתוחה. התשובות שנבחרו רשומות בטבלה ב-`docs/DESIGN_PLAN.md` (סעיף G8).
- **מה יש:**
  - **התראת מחיר:** חצייה של רמה (Crossing, ‏Crossing up, ‏Crossing down). ההתראה זוכרת באיזה צד של הרמה היה המחיר האחרון.
  - **התראת אינדיקטור:** תנאי אחד של עורך הכללים (`crosses_above`, ‏`crosses_below`, ‏`gt`, ‏`lt`) על עד שני אינדיקטורים מהגרף, מול ערך, ה-close או output אחר. נבדק **על נרות סגורים בלבד** (`last_closed`, שעבר מ-`watchlist_runs` ל-`app.backtest.market`), על האינטרוול ועל הסדרה של הגרף (adjusted, ‏transform, ‏extended). כל נר נבדק פעם אחת.
  - **Trigger:** ‏Only once (נעצרת אחרי שירתה) או Every time (התראת מחיר לכל היותר פעם בדקה).
  - **היסטוריה לא יורה:** התראה חדשה או שחודשה קודם לוקחת מצב (צד, נר אחרון). נרות שנסגרו כשהאפליקציה הייתה סגורה נבדקים בהפעלה הבאה, ויורים פעם אחת עם מספר הנרות שלפניהם (`earlier`).
- **מקור המחיר:** מניה או ETF אמריקאיים שה-live feed מזרים: רק העסקאות החיות של ה-session הרגיל. עד העסקה הראשונה, או מחוץ לשעות, ההתראה מחכה בלי חימוש. כל השאר (בלי מפתחות Alpaca, ת"א, סימול סינתטי): סגירת נר ה-1m האחרון, נקראת כל `POLL_S` (15 שניות), ואם אין, הסגירה היומית.
- **‏Thread אחד** (`AlertService` ב-`app/data/alerts.py`): מתעורר על כל עסקה חיה של סימול שמנוי (לכל היותר פעם בשנייה), או כל 15 שניות. התראות אינדיקטור נבדקות פעם בדקה. הכל נשמר כמסמך אחד ב-`app.db`: ההתראות, המצב שלהן, 200 הירי האחרונים ו-`seq`. עד 100 התראות.
- **‏API:** `GET/POST /api/alerts`, ‏`PUT /api/alerts/{id}` (‏`{active}`; ‏PUT כי ה-CORS לא מתיר PATCH), ‏`DELETE /api/alerts/{id}`, ‏`DELETE /api/alerts/log`.
- **‏UI:**
  - **‏Create alert:** מכפתור Alert ב-top bar, מ-Alt+A ומה-command palette. מולא מראש בסגירה האחרונה או בערך האחרון של ה-output. ולידציה ב-blur וב-submit. בגרף של שניות: מחיר בלבד, עם הסבר.
  - **טאב Alerts** בקבוצת Market של ה-rail: לחיצה על התראה מציגה את הסימול. ‏Pause / Resume. ‏Delete מיידי עם Undo, שמחזיר את ההתראה מושהית או פעילה כמו שהייתה. הלוג, ו-Clear log מאחורי אישור.
  - **ירי:** הדף שואל את `/api/alerts` כל 5 שניות (בלי SSE). כל `seq` חדש מציג toast. כשהדף מוסתר והדפדפן מתיר: התראת דפדפן לכל ירי, עם tag לפי `seq`, כך שכמה טאבים מציגים אותה פעם אחת. הרשאת הדפדפן נשאלת מכפתור בטאב, לא בטעינה.
- **‏ponytail (‏full):** הוסרו parser לתשובה שלא נקרא, ו-unsubscribe כפול בסוף ה-thread (`1f468a4`).
- **‏code-review (‏high) על `34490ad..HEAD`:** עשרה ממצאים, כולם תוקנו (`69afb08`):
  1. **שגיאה בהתראה אחת עצרה את הבדיקה של כל השאר** (וב-POST החזירה 500 אחרי שמירה). עכשיו לכל התראה יש `except` משלה, עם לוג.
  2. **התראה על שניות, או על נרות שאין לסימול** (דקות של סימול סינתטי, extended על יומי), התקבלה ולא נבדקה אף פעם. עכשיו 422 ביצירה.
  3. **ירי מיד אחרי היצירה:** חימוש מסגירת 1m מושהית ובדיקה מול עסקה חיה נספרו כחצייה. עכשיו סימול מוזרם משתמש רק בעסקאות חיות.
  4. **התראה שמורה שכבר לא תקפה הייתה מונעת מה-backend לעלות.** עכשיו היא נזרקת עם אזהרה.
  5. **השרת חישב על נרות אחרים מהגרף** (‏Heikin Ashi, לא מותאם, extended). עכשיו הכלל שומר את הסדרה.
  6. **‏CPU:** קריאה של `get_bars(1m)` בכל התעוררות. עכשיו כל `POLL_S`.
  7. **‏Undo החזיר התראה מושהית כפעילה.** עכשיו `active` נמצא ב-`AlertIn`.
  8. **התראות יכלו לדחוק את הסימולים של הדפים מה-stream** (תקרה של 30). עכשיו `LiveFeed.subscribe(background=True)`, והדפים קודם.
  9. **רעש float במחיר בלוג.** עכשיו `maximumSignificantDigits: 10`.
  10. **‏ADR 0082:** נכתב בסגירה.
- **‏simplify:** לא הורץ. ‏ponytail כבר חתך, והתיקונים קטנים ומקומיים, בלי כפילות או מורכבות שכדאי להסיר.
- **קיצורי דרך ידועים (ב-ADR 0082):**
  - מחיר שחוצה וחוזר בין שתי דגימות מפוספס, וכך גם חצייה כשהאפליקציה סגורה (מחיר בצד השני בהפעלה יורה פעם אחת).
  - המחירים החיים הם של IEX, לא של ה-tape המאוחד.
  - נר שבועי או חודשי נחשב פתוח עד סוף התקופה.
  - תיקון מאוחר של נר שכבר נבדק (‏SIP במקום IEX, פעולת חברה) לא נבדק מחדש.
  - ההתראות עובדות רק כש-ChartLab רץ: אין מייל, טלפון או צליל.

### 2026-12-01 — ‏G5: סקירת השוק, תצוגה רביעית (‏ADR 0084)
- **המסגרת:** המשתמש ביקש את G5, עם שאלות לפני מימוש. התשובות (‏G5-1 עד G5-12) רשומות בטבלה "The user's answers (2026-12-01, before G5)" ב-`docs/DESIGN_PLAN.md`.
- **מה יש:** תצוגה רביעית, Markets, ב-view switch וב-command palette (`go-markets`):
  - **אריחי מדדים:** ‏SPX, ‏NDX, ‏DJI, ‏VIX, ‏TA35, ‏TA125, כל אחד עם הסגירה, השינוי ו-sparkline של 20 סגירות. מתחת למדד אמריקאי, שורה של ה-ETF שלו (SPY, ‏QQQ, ‏DIA) במחיר חי. מדד שאינו ב-universe לא מוצג.
  - **מפת הסקטורים:** ה-treemap של G4, שעבר לרכיב משותף (`research/SectorTreemap.tsx`), עם בורר Period אחד (‏1D כברירת מחדל, ואחריו 1W עד 3Y) שגם ה-Movers הולכים אחריו. ב-1D הצבע מלא ב-±3%. כותרת של סקטור פותחת את Research.
  - **‏Movers:** עולות, יורדות ונפח חריג (הנפח האחרון מול הממוצע של 20 הימים שלפניו), 5 בכל רשימה, שוק אחד בכל פעם (‏US או Tel Aviv).
  - **‏Breadth:** עלו וירדו ביום של כל שוק, והאחוז מעל הממוצעים של 50 ו-200 יום (הפונקציה של `/sectors/breadth`).
  - **‏News:** הכותרות של היום של המניות האמריקאיות, לפי הכלל של אינדיקטור News (‏60, ‏3, ‏3). שורה פותחת את המניה עם טאב News.
  - **‏Israel:** הריבית של בנק ישראל (לפי ההחלטות: התאריך של ההחלטה והריבית שלפניה), האינפלציה השנתית והשער היציג, כל אחד עם התאריך והשינוי מהערך הקודם.
- **‏API:** `GET /api/markets/overview` (מה-cache בלבד, דרך ה-reader וה-functions של `/sectors`) ו-`GET /api/markets/macro` (בנפרד, כי `MacroService` עשוי לפנות לרשת). התשואות הן total בלבד, וה-1D הוא שינוי מחיר.
- **החלטות שאינן בתשובות (ב-ADR 0084):**
  - **היום של שוק הוא היום שרוב המניות שלו הגיעו אליו.** מניה אחת עם נר מקדים לא מזיזה את היום. ב-backend: היום האחרון בלוח של `breadth_of`. ב-frontend: `marketDay`, בנפרד לנרות (`barDay`) ולמחירים החיים (`session`).
  - **התאריך של הנר והיום של העסקה הם שני שדות.** המחיר החי (הכלל של ה-watchlist, `liveTick`) מזיז את המחיר, השינוי ו-`session`; התאריך, התשואות והנפח נשארים של הנר.
  - **"so far" בנפח** לפי שעות המסחר של השוק (`isMarketOpen`), לא לפי עסקאות חיות.
  - רענון כל דקה (כל 3 שניות כשיש נרות בהורדה).
- **‏ponytail (‏full):** הוסרו בחירת ה-basis ומונה החברים שהדף לא משתמש בו (`2ea63eb`).
- **‏code-review (‏high) על `0274ae2..HEAD`:** שמונה ממצאים, כולם תוקנו (`69eb6e7`), חוץ מה-ADR שנכתב בסגירה:
  - ה-breadth של יום לא נכון, ומניה אחת מקדימה שמכווצת את הרשימות: היום נקבע לפי הרוב.
  - אריחים של יום קודם במפה ב-1D: נשארים בלי צבע, וה-tooltip אומר למה.
  - תאריכים שבורים ב-Movers כשאין נרות: שורה "עוד בהורדה".
  - `offered` של החדשות על כל המניות האמריקאיות, ו-`news.attach` על זנב קצר.
  - "so far" לפי שעות המסחר.
  - אחרי ה-review נמצא עוד אחד: שורת ה-Volume הציגה את היום של העסקאות החיות, כשהיא מדרגת את הנפח של הנרות (של יום קודם). עכשיו היא מציינת את תאריך הנרות, ויש לזה בדיקה.
- **‏simplify:** לא רץ. התיקונים היו קטנים, ואין כפילות ששווה pass נוסף אחרי ה-ponytail.
- **בדיקות:** הסוויטה המלאה וה-E2E המלא רצו מקומית (השינוי נוגע ב-shell וב-`schema.ts`), ותפסו שתי שבירות שתוקנו: בדיקה של E2 שייבאה את `_row` בשמו הישן (`3a341b5`), וגלישה של ‏25px בסרגל העליון ב-960, כי Markets כבר לא מוסתר שם. מתחת ל-1100, בתצוגת הגרף בלבד, כפתור ה-fullscreen יוצא מהסרגל (נשאר F11), כמו Alert. ‏ux-audit ב-1280 וב-960, בשתי הערכות: axe נקי ואין גלילה אופקית. מסך Research זהה לצילום שלפני הסבב.
- **קיצורי דרך ידועים:**
  - היום של שוק בלי זרם חי (ת"א) הוא של הנר האחרון, עד הרענון הבא של הנרות היומיים (15 דקות).
  - `isMarketOpen` לא מכיר חגים, כך שביום חג "so far" לא יופיע ממילא (אין נר של היום).
  - החברים הם המובילים של היום בכל סקטור, ולכן בתקופות עבר הם נראים טוב יותר מהסקטור (אזהרת survivorship בכל תקופה חוץ מהיום).

### 2026-12-02 — ‏G9: כמה גרפים בבת אחת, עם crosshair וטווח זמן מסונכרנים (‏ADR 0085)
- **המסגרת:** המשתמש ביקש את G9 בלבד, עם שאלות לפני מימוש ו-mock-ups ב-1440 × 900. כל השאלות נענו באפשרות המומלצת, ושתיים שלא נענו קיבלו אותה לפי ההוראה של המשתמש. התשובות רשומות בטבלה "The user's answers (2026-12-02, before G9)" ב-`docs/DESIGN_PLAN.md`.
- **מה יש:**
  - **כפתור Chart grid ב-top bar** (ליד Layout): גרף אחד, שניים זה לצד זה, שניים זה מעל זה, או ארבעה (2 × 2). באותו תפריט: ‏Sync symbol, ‏Sync interval, ‏Sync crosshair ו-Sync time range (שני האחרונים דולקים כברירת מחדל). הכול גם ב-Ctrl+K.
  - **הגרף הפעיל:** מסגרת accent של 1px. נבחר בלחיצה, בפוקוס או ב-Alt+1 עד Alt+4. ה-toolbar, הפאנלים, ה-hotkeys, ‏undo/redo, ‏Create alert וה-replay פועלים עליו.
  - **לכל גרף משלו:** סימול, אינטרוול, סוג גרף, סקאלה, ‏ADJ/ETH/SPR, ‏Compare, אינדיקטורים, גובה ה-panes והטווח הנראה. ציורים לפי סימול על כל גרף (בגרף שאינו פעיל: לקריאה בלבד). ‏gaps וחדשות על כל גרף; ‏forecast, ‏signals ו-trades רק על הפעיל.
  - **‏crosshair לפי זמן:** הגרף שמתחת לעכבר מוביל. האחרים מסמנים את הנר הראשון שחופף לזמן של הנר שמתחת לעכבר (נר יומי → השעה הראשונה של היום), וכשהשוק שלהם היה סגור, את הנר האחרון שלפניו. רק הקו האנכי, והמקרא שלהם מראה את הנר.
  - **טווח זמן:** אותו טווח בכל הגרפים, גם באינטרוולים שונים. הגרף הפעיל מוביל (מקשים, כפתורי טווח, צעדי replay). גרף אחר מוביל רק בזמן גלגלת או גרירה עליו.
  - **‏replay:** סמן אחד לכולם. הפעיל מריץ, והאחרים מראים רק נרות שנסגרו עד סוף הנר של הסמן. ה-grid והגרף הפעיל נעולים בזמן replay.
  - **מעבר grid:** גרפים שהוסתרו נשמרים, וחוזרים כמו שהיו (כולל הטווח). גרף שנפתח בפעם הראשונה מעתיק את הסימול, האינטרוול וסוג הגרף של הפעיל, בלי אינדיקטורים.
  - **ה-live feed:** הסימול של הגרף הפעיל ראשון, אחריו הגרפים האחרים, ואחריהם ה-watchlist.
  - **‏layouts:** ‏schema v2 (‏`grid`, ‏`active`, ‏`sync`, ‏`charts` עד ארבעה). ה-backend קורא קובץ v1 כגרף אחד, ומקבל גוף v1 ב-PUT. דיאלוג Open layout מציין "· N charts".
- **החלטות שאינן בתשובות (ב-ADR 0085):**
  - **הגרף הפעיל נשאר ב-`chartStore` וב-`indicatorStore`**, כך שכל מה שפועל על "הגרף" לא השתנה. ‏`workspaceStore` (נשמר ב-localStorage) מחזיק את ה-grid, הסנכרון ושאר הגרפים, ולחיצה מחליפה גרף פנימה (עם ה-undo history שלו).
  - **גרף יחיד זהה לקודם:** אותו DOM, בלי `role="group"`, בלי מסגרת.
  - **הזמן על שעון אחד** (`chart/syncTime.ts`): נר מכסה [start, end), נר יומי מחצות של הבורסה שלו. החדר מימין לנר האחרון נשמר בנרות, לא בזמן.
  - **גרף משתף טווח רק אחרי שהנרות החדשים שלו קיבלו את הטווח המשותף** (נמצא בצילום ב-1440: החלפת אינטרוול בגרף אחד הקפיצה את כולם לטווח ישן).
  - **מתחת ל-1120px** כפתור Shortcuts יוצא מה-top bar בתצוגת הגרף (`?` וה-palette נשארים). נמדד: בלי זה, הכפתור החדש גולש בין 960 ל-1112px. בתשובות נכתב 1000px.
- **‏ponytail (‏full):** שלושה קיצוצים קטנים (`59014e1`): ‏`useShallow` במקום join/split של הסימולים ב-`useLivePrices`, תוויות סנכרון בלי `slice(5)`, ושתי הערות ארוכות.
- **‏code-review (‏high) על `5388a34..HEAD`:** תשעה ממצאים, כולם תוקנו (`64cbf21`, ‏`804f577`, ‏`edea807`), חוץ מה-ADR שנכתב בסגירה:
  1. פתיחת layout עם פחות גרפים: הגרפים שהוסתרו דרסו את ה-view של ה-layout החדש. עכשיו נשמר view רק כשאין pending והגרף באותו מקום הוא אותו גרף.
  2. גרף מוסתר עם סימול שנמחק (סינתטי) גרם ל-422 בכל שמירה. עכשיו ה-backend משמיט אותו, וגרף מוצג עם סימול לא מוכר עדיין 422.
  3. ‏uid של אינדיקטור יכול היה לחזור על uid של גרף אחר אחרי פתיחת layout. עכשיו ה-seq עולה מעל ה-uids של כל הגרפים.
  4. ‏look-ahead ב-replay: הסוף של נר הסמן חושב מהנרות החתוכים (‏1M = ‏31 יום). עכשיו מכל הנרות, כלומר מתחילת הנר הבא.
  5. קו אנכי נתקע כשמכבים את Sync crosshair. עכשיו האחרים משתחררים תמיד.
  6. שינוי מקלדת בגרף הפעיל (Alt+R, כפתורי טווח) לא סונכרן כשהעכבר נח על גרף אחר. עכשיו הפעיל מוביל, ואחר רק בזמן גלגלת או גרירה.
  7. ‏workspace פגום ב-localStorage יכול היה להשאיר גרף שאי אפשר להפעיל. עכשיו חוזרים לגרף אחד.
  8. ‏(היה לפני הסבב) view שמור שלא מתאים לגרף שלו לא נמחק אף פעם. עכשיו נמחק כשהסימול או האינטרוול שונים.
  9. ‏ADR 0085 ו-ARCHITECTURE: נכתבו בסגירה.
- **‏simplify:** לא רץ. ה-ponytail כבר קיצץ, ואין כפילות או מורכבות שכדאי להסיר.
- **‏CI אדום, תוקן:** ב-E2E של `multichart` (‏crosshair מסונכרן) הקו האנכי והמקרא של הגרף השני נשארו על הנר המסונכרן אחרי שהעכבר יצא מהגרפים. זה קרה בריצה אחת מתוך שתיים של אותו commit. הסיבה: גרף שמסמן נר של גרף אחר יכול להחזיר את הסימון כ-crosshair שלו, פריים אחד אחרי השחרור. עכשיו, כשיש כמה גרפים, רק הגרף שמתחת לעכבר מדווח על ה-crosshair שלו (`ownsCrosshair`), וכל כניסה או יציאה של העכבר מאפסת את כל הגרפים. נבדק מקומית גם תחת עומס CPU.
- **בדיקות:** הסוויטה המלאה של ה-frontend (‏1419) ובדיקות ה-layouts ב-backend (‏40), עם lint, format ו-types בשני הצדדים. ה-E2E של המסכים שהשתנו: ‏multichart (חדש, 4 בדיקות: שניים וארבעה גרפים ו-Alt+1, ‏crosshair וסימול מסונכרנים, טווח מסונכרן, ‏layout שנשמר ונטען), ‏smoke, ‏replay, ‏workspace ו-drawings, ‏25 מתוך 25. בדיקת ה-replay ב-App.test מזיזה עכשיו את ה-crosshair דרך המנוע (`liveEngine().hover`), כי ה-hover הוא עכשיו state של כל גרף.
- **קיצורי דרך ידועים:**
  - הנר האחרון של session בגרף intraday בלי extended hours נגמר נר אחד אחרי תחילתו (אין לנרות שעות session), כך שב-replay הגרפים האחרים יכולים להראות עד נר אחד אחרי הסגירה.
  - ארבעה גרפים הם ארבעה מנועים וארבע שאילתות נרות, כל אחד live.

### 2026-12-02 — תכנון Phase 5: הסוכן על נייר (`docs/PHASE5_PLAN.md`)
- **המסגרת:** המשתמש ביקש מחקר מעמיק של Phase 5, חלוקה לסבבים, והסבר של מטרת השלב, של כל סבב ושל התוצאה הסופית. לא מומש קוד, ולכן ה-pipeline של אחרי מימוש לא רץ.
- **מה נקרא:** ה-ROADMAP (שלוש שורות על Phase 5), `ARCHITECTURE.md` §11, `PHASE4_PLAN.md`, ה-ADRs 0039, 0049, 0050, 0060 ו-0082, והקוד של `backtest/engine.py`, `portfolio.py`, `market.py` ו-`data/alerts.py`.
- **שתי השורות התחתונות של המשתמש** (באותה שיחה): המלצות על השקעות עתידיות לכל סגנון סוחר, וסוכן שרץ בזמן אמת עם סכום התחלתי ומראה רווח והפסד לאורך הזמן. התוכנית הראשונה (בדיקת המודלים קדימה) לא כללה לוח המלצות, ולכן הסבבים סודרו מחדש: ההמלצה היא המוצר, ומסחר הנייר הוא הדרך למדוד אותה.
- **הסבבים:** AG0 המסגרת (סוכן נעול ב-hash, חשבון נייר, יומן append-only, runner על ה-engine); AG1a סוגי פקודות ב-engine; AG1b המלצות לכל פרופיל ככרטיס פקודה, ומסך Agents; AG2 חשבונות נייר חיים; AG3 reconciliation וריאליזם של ביצוע; AG4 תיק מומלץ ומנהל סיכונים; AG5 הערכה כנה (רצועת ציפייה, MinTRL, כיול); AG6 meta-labeling; AG7 Claude כעוזר מחקר; AG8 דפי לימוד וסגירה.
- **עקרונות שנקבעו בתוכנית:** הסוכן הוא פונקציה דטרמיניסטית של ההגדרה והנרות שנסגרו (אותו engine, בלי חשבונאות שנייה); הגדרה שהתחילה לרוץ לא משתנה (שינוי פותח סוכן וחשבון חדשים); חלון replay לפני היום האחרון של נתוני המודל מסומן in-sample ואינו ראיה; "אין edge" היא המלצה לגיטימית; ממליצים רק על סימולים שהמודל נבדק עליהם.
- **אזהרת זמן:** לפי MinTRL, אסטרטגיה עם Sharpe שנתי 1 צריכה בערך 2.7 שנים קדימה כדי להיות מובהקת ב-95%. לכן החשבונות החיים עולים מוקדם (AG2), ושאר הסבבים נבנים בזמן שהם רצים.
- **מסמכים:** `docs/PHASE5_PLAN.md` (חדש), ה-ROADMAP (שורה בטבלה וסעיף Phase 5 עם checkboxes), ה-README ו-`ARCHITECTURE.md` §11.
- **תוספת באותה שיחה, סוגי פקודות:** המשתמש ביקש שההמלצה תהיה החלטה מעשית (market, limit, stop, stop loss וכו'), לא רק "קנייה" או "מכירה". היום ה-engine מכיר פקודות יציאה (stop, target, trailing, time stop), אבל כל כניסה היא market ב-open הבא. לכן AG1 פוצל: AG1a מוסיף ל-engine ולמודל האסטרטגיה כניסות limit, stop ו-stop-limit עם תוקף (ברירת המחדל נשארת market, וכל תוצאה קודמת לא משתנה), ו-AG1b מציג כל המלצה ככרטיס פקודה מלא. נוספו שאלות 12 עד 14.
- **קטלוג הפקודות:** לבקשת המשתמש נסקרו סוגי הפקודות והפרמטרים של כל אחד, ולכל סוג נרשם אם הוא קיים, נכנס ב-AG1a או מחוץ לתוכנית (טבלה ב-AG1a בתוכנית), יחד עם מה שהסוכן רשאי להחליט בכל נר שנסגר. נוספו שאלות 15 ו-16.
- **שאלות אמריקאיות:** המשתמש ביקש שאלות להבהרת התכנון וענה על כולן (חמישה סבבי שאלות). התשובות, 18 במספר, בטבלה "The user's answers (2026-12-02)" בתוכנית, והטקסט של הסבבים עודכן לפיהן. שלוש בחירות שאינן ההמלצה: חשבונות בשקלים (לא בדולרים), 100,000 ש"ח לחשבון, ובלי ניסוי "Claude כסוחר".
- **אישורי דמו (המשתמש, 2026-12-02):** ‏G5 ו-G9 אושרו. סבב התאריך עדיין ממתין לדמו.
- **הבא:** AG0 ב-session הבא. אין שאלות פתוחות לפניו.

### 2026-12-02 — ‏E5: קריפטו, ‏BTC, ‏ETH ו-SOL על ימי UTC (‏ADR 0070)
- **מה נבנה:**
  - ‏Universe: קבוצת Crypto אחרי Forex (`BTC-USD`, `ETH-USD`, `SOL-USD`, ‏`type = "crypto"`, אזור הזמן UTC).
  - ‏Alpaca: ה-endpoints של crypto ב-`data.alpaca.markets` וזרם `/v1beta3/crypto/us` ב-`stream.data.alpaca.markets` בלבד, בלי SDK. ‏`test_alpaca_safety.py` לא השתנה.
  - נרות: יומיים מ-Yahoo (נפח בדולרים), תוך-יומיים מ-Alpaca מ-2021 (נפח במטבע), ‏1h כפי שמוגש, דקה מאחור. ה-legend וה-Data window כותבים את היחידה.
  - שניות (1s עד 30s): מאמצע ה-quote, הנפח מה-trades.
  - מחיר חי: ‏`LiveFeed` שני על זרם ה-crypto (אמצע ה-quote), ‏`LiveFeeds` מנתב בין IEX ל-crypto. לכל tick יש `day` (התאריך בניו יורק, או התאריך ב-UTC למטבע).
  - ה-spread לפי שעה ביום UTC (‏20 הימים האחרונים ויום ברבעון מ-2021), ‏backfill כמו מניה (1,440 נרות ליום), ‏Day profile שטוח בחצות UTC, עמלה 0.25% לצד, ‏E6 על ימי UTC.
  - ‏Markets: שלושה אריחים חיים ראשונים; לא במפה, ב-Movers או ב-Breadth.
- **‏ponytail:** עוזר אחד לשם המטבע (`crypto_symbol`) ל-REST ולזרם, ו-`_parts` פשוט יותר.
- **‏code-review (high, ‏`283c15c..HEAD`):** ממצא חשוב אחד תוקן: הנר הנוכחי של מטבע ב-1h/4h נבנה רק מ-20 הדקות החיות האחרונות. עכשיו הוא בא מנרות הדקה של Alpaca, מקובצים על שעון UTC, והדקות החיות מעליהם. ‏3 ממצאים קטנים תוקנו (רצפת 2021 לשניות, הערה, ‏`shortcut` למטבע מעבר ל-30). ‏simplify לא רץ: לא נשארה כפילות.
- **בדיקות:** כל ה-backend; ‏vitest; כל ה-E2E עבר חוץ מ-`synthetic.spec.ts` (גלישה של 12px בטבלת ה-watchlist). הוא נכשל כאן גם עם ה-frontend וה-universe של הקומיט הירוק, ועובר ב-CI: תלוי בגופנים של הסביבה המקומית, לא ב-E5.
- **‏AAPL:** ‏119 תשובות זהות ל-`5388a34`. שונים רק אריחי Markets (‏BTC ראשון) ו-Default חדש (יש לו section של Crypto).
- **‏ux-audit:** ‏1280 ו-960 עברו; סימן ה-live של אריח מטבע לא מוכח ב-E2E (בלי זרם) ונבדק ב-unit test.
- **פתוח:** ‏ETH ו-SOL אינם בנתוני ה-E2E; ה-Default השמור של המשתמש לא נגעו בו (כלל E0).

### 2026-12-02 — ‏AG0: המסגרת של הסוכן על נייר (‏backend, ‏ADR 0086)
- **המסגרת:** המשתמש ביקש את AG0 בלבד, בלי UI, עם שאלות לפני מימוש. התשובות: ה-engine מקבל תוספות; ה-agent ננעל בריצה הראשונה (טיוטה נערכת ב-PUT); בלוק model ליד האסטרטגיה; אסטרטגיה של המשתמש היא in-sample עד היום שבו נשמרה; מחיקה מוחקת גם את היומן; forward היא ריצה ידנית עד הנר האחרון שנסגר; כמה פרופילים ב-agent אחד (כל sleeve לפי הפרופיל של האסטרטגיה שלו, הפרופיל של ה-agent הוא תווית); ה-equity ב-cursor הוא ערך המימוש, והפוזיציות הפתוחות מוצגות לצדו.
- **מה נבנה:**
  - **הגדרה** (`app/agent/definition.py`, ‏`DocumentStore("agents")`): פרופיל, עד 50 sleeves (אסטרטגיה שמורה על סימולים, אינטרוול אופציונלי), ‏USD, ‏settings של backtest, התחלה, ‏`replay` (עם `end`) או `forward`. ריצה ראשונה מעתיקה כל אסטרטגיה (עם `data_until` ו-SHA-256 של קובץ Python), ומחשבת hash ‏(SHA-256 של JSON קנוני, בלי השם). ה-hash נשמר במסמך ובשורה הראשונה של היומן, ונבדק בכל ריצה (409 `agent_started`).
  - **יומן** (`app/agent/journal.py`): טבלה `agent_journal` ב-`app.db`, שורות `start`, ‏`order`, ‏`fill` ו-`run`. ‏triggers ב-SQLite חוסמים UPDATE, וחוסמים DELETE כל עוד ה-agent קיים. מחיקת ה-agent מוחקת את השורות שלו. ריצה כותבת רק אחרי השורות שקראה (409 `journal_changed`).
  - **‏cursor = רגע** (UTC). יום ב-replay הוא חצות UTC שאחריו, ו-forward הוא עכשיו. כל sleeve טוען עד ה-session של הרגע, ושומר רק נרות שנסגרו עד אליו: `close_times` ב-`market.py` (ו-`last_closed` קורא אותו עכשיו). ה-signals מחושבים רק על הנרות האלה.
  - **‏engine:** ‏`Run.orders`, ‏`Run.executions`, ‏`Run.marked` ו-`decide_last` (גם הסגירה האחרונה מחליטה). ה-golden model רושם אותו דבר ומושווה על כל נר. אף תוצאה מספרית לא השתנתה.
  - **החשבון = `portfolio.combine`** במשקל 1/N על כל ה-sleeves, על רשת רגעי הסגירה. תוספות: `opens` (‏`open_times`: נר יומי נפתח בתחילת ה-session שלו, חוזה CME בערב שלפני) ו-`sold` (מכירה בסוף). ‏`Combined.scale` נותן את ה-units של כל fill בחשבון.
  - **מודל שמור** (`SavedModel`): שמירה מה-leaderboard כותבת `model: {data_until, symbols, holdout_from}`. מודל ישן נקרא מהתיאור ("Data to ...").
  - **‏API:** ‏`POST/GET /agents`, ‏`GET/PUT/DELETE /agents/{id}`, ‏`GET /agents/{id}/journal`, ‏`POST /agents/{id}/run` (‏`AgentRunResponse`).
- **בדיקות:** ‏`tests/api/test_agents.py`: ‏19 בדיקות. בין השאר שוויון ל-`/backtest` ול-portfolio של watchlist ‏(rtol 1e-12), ‏no-lookahead ב-hypothesis (נרות יום ושעה ומטבע), דטרמיניזם, ‏hash, ‏in-sample, ‏late ו-gone, ‏forward עם שעון קבוע, וכשל בכתיבה הראשונה. ‏`close_times` ו-`open_times` נבדקו מול מודל סקלרי ב-`zoneinfo`. יש property ל-`decide_last` ובדיקות ל-`combine` וליומן. סה"כ באזור: ‏5808 עברו.
- **‏ponytail (‏full):** הוסרו `file_sha256` ו-`window_end` (שורה אחת, קריאה אחת), ‏defaults שאף אחד לא משתמש בהם ב-`Run`, ו-try/except ברשימת ה-agents (`f216fd6`).
- **‏code-review (‏high) על `1243f8f..HEAD`:** שישה ממצאים, כולם תוקנו (`ddf6d82`):
  1. ב-forward, אירועים של נר שהגיע אחרי הריצה (פיגור של ה-provider) לא נכתבו אף פעם, ו-`diverged` נשאר `True` לתמיד. עכשיו הם נכתבים (late), ושורות שכבר לא מחושבות נרשמות לפי seq ב-`gone`, פעם אחת.
  2. שתי ריצות במקביל כתבו כל אירוע פעמיים. עכשיו `append` נדחה אם היומן השתנה.
  3. כשל בכתיבה אחרי ההקפאה היה נועל את ה-agent לתמיד. עכשיו ריצה שמוצאת יומן ריק כותבת את שורת ה-`start`.
  4. ‏sizing של נר יומי לפי חצות UTC (‏lookahead קטן ב-CME). עכשיו לפי `open_times`.
  5. ‏`friday_hours=""` נפל לשעות של ארה"ב. עכשיו חוזר ל-`cash_hours`.
  6. ‏`wall` לא השתמש ב-`clock`.
  - נוסף, באותו commit: השם `RunResponse` התנגש עם זה של ה-planner ב-OpenAPI ושבר את ה-typecheck של ה-frontend. השם עכשיו `AgentRunResponse`.
- **‏simplify:** לא רץ. ה-ponytail כבר קיצץ, ותיקוני ה-review מקומיים.
- **קיצורי דרך ידועים (ב-ADR):** נר שבועי או חודשי נסגר בסוף התקופה; יציאה בתוך נר ארוך יכולה לממן את הכניסה שלו (סדר ההזמנה בסגירה); ההתאמה לדיבידנד לפי ה-`adj_close` של היום, כך שבריפליי המחירים לפני דיבידנד מאוחר מוכפלים בפקטור (ההחלטות של כללים בלי סקאלה וה-equity לא משתנים).
- **דמו (‏backend בלבד, דרך `/docs` או PowerShell):**
  1. לשמור אסטרטגיה, ליצור agent מסוג replay על AAPL ו-SPY ‏(2020–2021), להריץ עד 2020-12-31 ואז עד הסוף. ה-equity שווה להרצת watchlist על אותן מניות.
  2. ‏`GET /api/agents/{id}/journal`: שורת start, ‏orders ו-fills לפי סדר הסגירה, ושורת run לכל ריצה.
  3. ‏PUT אחרי ההתחלה מחזיר 409. ריצה אחורה (cursor מוקדם) לא כותבת כלום.
  4. ‏agent מסוג forward רץ עד הנר האחרון שנסגר.

### 2026-12-02 — ‏Phase PU: מדריך המשתמש, ‏UG0 (המסגרת) ו-UG1 (פרק הגרף) (‏ADR 0087)
- **המסגרת:** המשתמש ביקש מסמך שמסביר את כל האתר. התשובות שלו: באנגלית, בתוך האפליקציה, במקביל ל-Phase 5, כל כפתור עם צילומי מסך והסבר מושגי. שם ה-phase: ‏PU. ‏"תממש את UG0 ואת UG1 ללא שאלות נוספות", ולכן כל החלטה פתוחה קיבלה את ההמלצה (רשומה ב-`docs/GUIDE_PLAN.md`).
- **מה נבנה:**
  - פרקי המדריך ב-`docs/guide/<chapter>.md` מוגשים כדפי לימוד (`guide-<chapter>` ב-`/api/learn`), והתמונות ב-`/api/learn/guide/img/{name}` (שם מוגבל ל-`[a-z0-9-]+.png`). ב-Learn pages יש קבוצה Guide ראשונה, וה-drawer כותב "Guide".
  - כפתור `?` בכותרת של ארבעה טאבים ב-sidebar (Watchlist, ‏Data window, ‏Object tree, ‏Alerts) ושל שישה דיאלוגים (חיפוש סימול ו-Compare, הגדרות, קיצורים, התראה, ‏Open layout, ‏Learn pages). הוא סוגר את הדיאלוג ופותח את הסעיף שלו ב-drawer. הפוקוס הראשון בדיאלוג נשאר על Close.
  - שני פרקים: Getting started (התקנה, הפעלה, עדכון, מפתחות, ‏offline, ארבע התצוגות, עזרה באפליקציה) ו-The chart (כל פקד של הגרף), עם 7 צילומים.
  - בדיקת כיסוי: `e2e/guide-coverage.spec.ts` עובר על כל הפקדים של האפליקציה (‏aria snapshot, ‏630 מפתחות) ונכשל על פקד בלי שורה ב-`docs/guide/controls.json`, על שורה ישנה ועל pattern שלא בשימוש. פקדים של פרקים שעוד לא נכתבו מסומנים `"todo"` (‏313).
  - ‏`scripts/guide-shots.ps1` ו-`.sh` מצלמים מחדש (‏`GUIDE_SHOTS=1`, ‏1280 × 800, ‏deviceScaleFactor 2).
  - כלל חדש ב-CLAUDE.md §9 וב-§11: סבב שמשנה פקד מעדכן את המדריך, את `controls.json` ואת הצילומים.
- **‏ponytail (‏full, ‏`d5590dc`):** הפרקים ראשונים כבר בתשובת ה-index (בלי מיון מחדש בדיאלוג), וה-spec של הצילומים בוחר `menuitemradio` בלבד.
- **‏code-review (‏high, ‏`ac04f97..HEAD`), שישה ממצאים, כולם תוקנו (`b2c11c0`):**
  1. ‏`settled` במעבר על האפליקציה ספר גם "Loading" מוסתר ולא נכשל כשמשטח לא התייצב. עכשיו רק טקסט גלוי, ושגיאה אחרי 15 שניות.
  2. לא הייתה בדיקה שהסעיף שכפתור `?` פותח קיים. עכשיו `test_guide.py` סורק את ה-frontend ובודק כל עוגן מול הכותרות.
  3. ‏`ARCHITECTURE.md` לא הזכיר את המדריך: עודכן.
  4. ‏`guide-shots` לא היה ב-CLAUDE.md §3 ו-§4: נוסף.
  5. התיאור של `alpaca-keys.ps1` ב-Getting started היה שגוי: תוקן.
  6. לא היה test לשכתוב `img/x.png` ל-route של ה-API: נוסף ב-`LearnPage.test.tsx`.
- **‏simplify:** לא רץ. אחרי ה-ponytail וה-review לא נשארה כפילות.
- **בדיקות:** כל ה-backend וכל ה-frontend (‏config ו-`schema.ts` השתנו), עם lint, format, types ו-`check:api`. ה-E2E של המסכים שהשתנו, כולל guide-coverage.
- **הבא ב-PU:** ‏UG2 ואילך לפי `docs/GUIDE_PLAN.md` (‏Markets, ‏Research, ‏Planner, ה-sidebar של הניתוח והאסטרטגיה), במקביל ל-Phase 5.

### 2026-12-02 — ‏Phase PU: ‏UG2 (אינדיקטורים וניתוח) ו-UG3 (נתונים)
- **המסגרת:** המשתמש ביקש את UG2 ואת UG3 ב-session אחד, עם שאלות אמריקאיות לפני המימוש. התשובות: להרחיב את ה-walk (לצייר טווח Statistics ו-Trade plan), ‏patterns לשורות של כל סימול בטבלאות Backfill ו-Corporate actions, צילומים של Statistics, ‏Trade plan ו-Risk (וגם של דיאלוג האינדיקטורים, ‏Data quality ו-Backfill), ומשפחות כפסקה ורשימה לכל קטגוריה ב-registry. ההחלטות רשומות ב-`docs/GUIDE_PLAN.md`.
- **מה נבנה:**
  - פרק `docs/guide/indicators-and-analysis.md`: דיאלוג האינדיקטורים, ה-legend, ‏panes, ‏levels וההגדרות; שש משפחות עם קישורי `learn:` לכל 42 דפי הלימוד; כל טאב ניתוח (Statistics, ‏Forecast, ‏Volatility, ‏Regime, ‏Risk, ‏Trade plan, ‏News) עם "למה", כל פקד בשורה, "How to use it" ו-"What it does not tell you". כל טענה סטטיסטית נבדקה מול `backend/app/analysis` וה-docstrings.
  - פרק `docs/guide/data.md`: המקורות והעיכובים (‏Yahoo, ‏Alpaca, ‏IEX מול SIP, נרות זמניים), מה נשמר, ‏offline, ‏Data quality, ה-backfill, פעולות חברה ו-ADJ, ‏Gaps, מחירים חיים, שניות ו-SPR, ‏ETH, קריפטו, מכרזים ועצירות, זרימת פקודות והסקריפטים.
  - כפתור `?` בשבעת טאבי הניתוח, ב-Data quality וב-Gaps, בדיאלוג האינדיקטורים ובפאנל ההגדרות של אינדיקטור (סוגר את הפאנל ופותח את הסעיף).
  - ‏`controls.json`: כל פקד של הטאבים והדיאלוגים האלה ממופה לסעיף שלו. נשארו 271 "todo" (‏Strategy, ‏Markets, ‏Research, ‏Planner).
  - תיקונים בפרקי UG1: ‏Alpaca צריך `alpaca` ב-`DATA_PROVIDERS`, ‏offline בלי נרות עד `make-fixtures.ps1`, תג פעולות החברה מסמן מחלוקת, ו-`alpaca-probe.ps1` בודק REST בלבד.
  - שישה צילומים חדשים ב-`docs/guide/img`.
- **‏ponytail (‏full, ‏`a4fc77c`):** קוד הציור של ה-walk ושל הצילומים אוחד לעזרים `measure` ו-`undo` ב-`guideWalk.ts`.
- **‏code-review (‏high, ‏`3adb3f9..HEAD`), חמישה ממצאים, כולם תוקנו (`788afad`):**
  1. לכותרת המשפחה ולכותרת הטאב היה אותו עוגן `#volatility`, ולכן ה-`?` של טאב Volatility פתח את המשפחה. הכותרת של המשפחה עכשיו Volatility indicators, ו-`test_guide.py` נכשל על שתי כותרות עם אותו עוגן.
  2. ה-walk לא פתח את ה-Details של טאבי הניתוח (השמות ב-FOLDED באות גדולה, וב-rail באות קטנה). עכשיו הוא פותח אותם, ונמצא פקד שחסר: ‏Bars ahead של ה-Validation. הוא תועד.
  3. ניקוי הציורים בתחילת ה-walk לא בדק את תשובת ה-PUT. עכשיו `clearDrawings` ב-`fixtures.ts` נכשל בקול, וגם `drawings.spec.ts` משתמש בו.
  4. ‏`unfold` שכפל את `openDetails` שכבר קיים: נמחק.
  5. רשימת ה-levels נקראה כמלאה: נוסף "among others".
- **‏simplify:** לא רץ. אחרי ה-ponytail וה-review לא נשארה כפילות.
- **סתירות בטקסט של ה-UI שנשארו (המדריך הולך לפי הקוד), רשומות ב-`docs/GUIDE_PLAN.md`:** ‏tooltip הנר הזמני אומר 15 דקות (הקוד חותך ב-16), ה-tooltip של SPR לא מזכיר מטבעות, ההערה ב-Backfill אומרת "+1m", מפתחות ב-`.env.example` בלי provider, התיאור של `backfill.ps1` בלי מכרזים וחדשות, וב-README כתוב 97 סימולים (יש 100).
- **בדיקות:** ‏`test_guide`, ‏`test_learn_pages` ו-`test_learn`; ‏vitest של הקומפוננטות שהשתנו; ‏lint, ‏format ו-types; ה-E2E של guide-coverage, ‏drawings, ‏a11y, ‏indicators, ‏backfill, ‏news, ‏realized ו-shell.
- **הבא ב-PU:** ‏UG4 (אסטרטגיות) או UG5 (‏Markets, ‏Research, ‏Planner), במקביל ל-Phase 5.

### 2026-12-02 — ‏Phase PU: ‏UG4 (אסטרטגיות) ו-UG5 (‏Markets, ‏Research ו-Planner)
- **המסגרת:** המשתמש ביקש את UG4 ואת UG5 ב-session אחד, עם שאלות אמריקאיות לפני המימוש. התשובות: שלושה פרקים ל-UG5, ‏Claude מדומה (mock) ב-walk, צילומים של Strategy (‏backtest ו-Evaluate), ה-Leaderboard, ‏Markets, ‏Research וה-Planner, וסתירות בטקסט של ה-UI נרשמות בלבד, בלי תיקון. ההחלטות רשומות ב-`docs/GUIDE_PLAN.md`.
- **מה נבנה:**
  - פרק `docs/guide/strategies.md`: הפרופילים; שלוש דרכים לבנות אסטרטגיה (עורך הכללים, ‏Claude, קובץ Python); ה-backtest (איך פקודות מתמלאות, סגירות, גודל פוזיציה, עלויות, פאנל התוצאות); ‏Evaluate (‏sweep, ‏walk-forward, מזל מול מיומנות, מונה הניסיונות ו-Deflated Sharpe); ההרצה על ה-watchlist, התיק, לפי סקטור וה-screener; ‏Ideas, ה-leaderboard, ‏replay ותרגול, ומה ש-backtest לא אומר.
  - פרקים `docs/guide/markets.md`, ‏`docs/guide/research.md` ו-`docs/guide/planner.md`. ב-Research הנוסחאות כ-LaTeX (רוטציה, עוצמה יחסית) ופרק survivorship. ב-Planner: ארבעת הצדדים, משיכות, סימולים סינתטיים ומקור מספרי המס. מדרגות מס הרכישה, הוראת הדירה הנוספת ותקרת השבח מצוטטות מהוראת רשות המסים 1/2026 כפי שהיא בקוד; סדר FIFO כתוב במפורש כמגיע ממקורות משניים. כל עובדה נלקחה מהקוד, לא מה-tooltips.
  - כפתור `?` בטאב Strategy, ב-Markets, וב-Research וב-Planner לפי הטאב הפתוח (`.head` ב-`Planner.module.css`).
  - ה-walk מריץ עכשיו backtest ואת טאבי התוצאות, ‏Research והסבר במילים, ‏sweep, ‏walk-forward, בדיקת מזל, הרצה על ה-watchlist עם Portfolio ו-Sectors, ‏screener, תרגול ב-replay, קובץ Python, ‏leaderboard קטן על Position, את דיאלוג הסימול הסינתטי לפי סוג, ואת כל הריצות של ה-Planner על נתוני ה-E2E. ‏Claude מדומה (`claudeOn` ב-`fixtures.ts`, וגם `strategy.spec.ts` משתמש בו). ה-walk לא שומר אסטרטגיה, ובסוף (גם אחרי כישלון) מסתיר את ה-ideas ומוחק את סשן התרגול שהריצות שלו שמרו. לוקח כארבע דקות.
  - ‏`controls.json`: אין יותר "todo" (648 פקדים, ‏42 patterns, ‏64 manual). שורות חוזרות (שורות העורך, עסקאות, משפחות ה-leaderboard, ‏ideas, שורות לפי סימול, אריחים) מכוסות ב-patterns.
  - שבעה צילומים חדשים ב-`docs/guide/img`, כולל הרצה על ה-watchlist לפי סקטור. טבלת התצוגות ב-`getting-started.md` מקשרת עכשיו לפרקים החדשים, במקום "to come".
- **‏ponytail (‏full):** לא נמצא מה לקצץ. ה-walk משתמש בעזרים הקיימים, שלושת ה-mocks של Claude אוחדו ל-`claudeOn`, והכפתורים הם `GuideButton` הקיים. מפות ה-`GUIDE` נשארו כמחרוזות מלאות, כי `test_guide.py` בודק רק literals שלמים.
- **‏code-review (‏high, ‏`30e5c3d..HEAD`), ארבעה ממצאים, כולם תוקנו (`bb1050e`):**
  1. ניקוי ה-ideas של ה-walk לא רץ אם ה-walk נכשל באמצע, ולא בדק את תשובת ה-DELETE: retry היה משאיר כרטיס ", swept" שני ומפיל את B4 ב-`strategy.spec.ts`. עכשיו הניקוי ב-`finally` ונכשל על DELETE שלא הצליח.
  2. התיעוד אמר שה-walk "לא שומר כלום". בפועל idea נמחקת רק בהסתרה (נספרת כ-tried), מוני הניסיונות גדלים וריצת ה-leaderboard של Position נשמרת. הניסוח תוקן ב-`guideWalk.ts`, ב-ADR 0087 וב-`GUIDE_PLAN.md`.
  3. מצב Pause של ה-replay (בזמן ניגון) לא היה רשום: נוסף כ-manual.
  4. לבדיקת הצילום של Markets ו-Research לא היה timeout משלה: נוסף.
- **‏simplify:** לא רץ. הכפילות היחידה היא כמה שורות הכנה של ה-Planner בין `guide-shots.spec.ts` ל-walk, בשני קבצים נפרדים.
- **סתירות בטקסט של ה-UI שנשארו (המדריך הולך לפי הקוד), כ-25, רשומות ב-`docs/GUIDE_PLAN.md`:** למשל "the results Claude saw" בכרטיס ה-idea (‏Claude לא רואה תוצאות), "seen only by the chosen model" ב-leaderboard (שורות שמורות רצות גם על ה-holdout), "all the stocks" ב-Breadth (רק 55 המניות של ארה"ב), וב-Planner "the withdrawals alone never empty the account" בכלל האחוז.
- **בדיקות:** ‏`test_guide`, ‏`test_learn_pages` ו-`test_learn` (321); ‏ruff ו-pyright ל-`learn.py`; ‏lint, ‏typecheck ו-format של ה-frontend; ה-E2E של guide-coverage, ‏planner, ‏sectors, ‏strategy, ‏markets, ‏a11y ו-shell (38 עברו), ושוב guide-coverage ו-strategy אחרי תיקוני ה-review (13 עברו).
- **‏AG1a נכנס באמצע (מ-session מקביל, ‏ADR 0088):** אחרי המיזוג של `origin/main` עודכן הפרק: פקודות כניסה (limit, ‏stop, ‏stop-limit ו-limit למכרז), ‏break-even ויציאה בשני יעדים, המשפחות "by a limit" ו-"by a stop" של ה-leaderboard, והקריאה הפסימית של נר. ‏guide-coverage ו-strategy עברו שוב על הקוד הממוזג, וצילום ה-leaderboard צולם מחדש (משפחות "by a limit" ו-"by a stop"). כל טענה בפסקאות האלה נבדקה מול `engine.py`, ‏`runs.entry_of` ו-`leaderboard._model`, ולא מול ה-ADR. ל-AG1a אין פקדים חדשים ב-UI.
- **הבא ב-PU:** ‏UG6 (הסוכן), אחרי סבבי AG.

### 2026-12-02 — ‏AG1a (סוגי פקודות כניסה, ‏ADR 0088) ו-AG1b (המלצות ככרטיסי פקודה ומסך Agents, ‏ADR 0089)
- **המסגרת:** המשתמש ביקש את AG1a ואחריו את AG1b ב-session אחד, ברצף ולא כמקשה אחת: כל סבב עם ה-pipeline, ה-push וה-CI שלו. נייר בלבד: בלי broker adapter ובלי endpoint של מסחר, ו-`test_alpaca_safety.py` ירוק. התשובות לשאלות שלפני הסבבים רשומות ב-`docs/PHASE5_PLAN.md` ("The user's answers before AG1a and AG1b").
- **‏AG1a, מה נבנה (‏backend, נדחף ב-`1d88168`, ‏CI ירוק):**
  - ‏`EntryOrder` באסטרטגיה: market, ‏limit, ‏stop, ‏stop-limit, ‏limit-on-open ו-limit-on-close, בסיס לכל צד (אינדיקטור או שדה מחיר), ‏offset ב-% או ב-ATR, ו-time in force (‏day, ‏N נרות, ‏gtc).
  - מילוי שמרני בתוך נר: limit רק כשהנר עובר דרך המחיר (נגיעה לא ממלאת), stop במחיר הגרוע מבין הרמה והפתיחה, ובנר של המילוי ה-stop קודם ל-target. ‏limit משלם עמלה בלבד.
  - כל פקודה שלא התמלאה נרשמת (cancel או expire) ונספרת; ‏`Run.waiting` היא הפקודה שממתינה אחרי הנר האחרון.
  - יציאות: break-even ו-scale-out בשני יעדים.
  - ‏leaderboard: משפחת limit (המרחק הוא ציר, 0 הוא market) ומשפחת breakout עם stop. סוג הפקודה נספר בניסיונות.
  - ברירת המחדל היא market בפתיחה הבאה: אף תוצאה קודמת לא זזה (327 תשובות שמורות הושוו). ה-golden model למד את אותם כללים ומושווה על כל נר.
  - ‏code-review (‏high): עורך הכללים שמר את פקודת הכניסה, פקודת day אחרי עצירה, ומילוי שהתקרה דוחה נרשם (`36b0d57`); בסיס המחיר של אסטרטגיית Python הגיע ל-engine (`74afb49`).
- **‏AG1b, מה נבנה:**
  - **‏backend:** ‏`engine.position_at` (פתיחת פוזיציה כפונקציה: גודל, תקרת VaR, ‏stop, ‏target, ‏trailing, ‏scale-out, ‏break-even), שה-engine והכרטיס קוראים לה; ‏`Run.held`; ‏MinTRL (‏`evaluation.min_track_record`); ‏`SavedModel.evidence` נשמר בשמירה מה-leaderboard; ‏`app/agent/recommend.py`; ‏`GET /api/recommendations/{profile}?model=&capital=&as_of=`; ‏`GET /api/agents/{id}/run` (קריאה בלבד). אף תוצאה לא זזה.
  - **כרטיס:** ריצה של sleeve כמו של agent מהנר הראשון של הסימול, על חמישית מההון. הפעולה: buy, ‏sell short, ‏reverse, ‏close, ‏hold. ‏EV אחרי עלויות = s·E + 100·k·ln(1−c). הסדר: מה שדורש פעולה, ואז EV, ואז ה-holdout מעל buy-and-hold. חמישה ראשונים, והשאר נספרים.
  - **‏frontend:** תצוגה חמישית Agents עם שני טאבים: Recommendations (פרופיל, מודל, הון, "As of", רשימה וכרטיס מלא, "No edge found: hold the index", הסתייגות "not financial advice") ו-Paper agents (רשימה, פאנל של agent חדש, ‏KPIs, ‏equity מול buy-and-hold, פוזיציות, פקודות ממתינות, יומן, "Run to the last closed bar", העסקאות על הגרף, מחיקה עם אישור בשם). בטאב Strategy: שורת "Enters with …" ו-"Then …", ו-backtest סופר פקודות שפקעו ובוטלו.
  - **מדריך:** ‏Agents בשורת ה-Views ב-`chart.md`; שאר הפקדים "todo" ב-`controls.json`; הצילומים צולמו מחדש.
  - **‏E2E:** ‏`agents.spec.ts` יוצר שלושה סימולים סינתטיים עם מגמה (SYN:E2EREV1..3), מריץ את ה-leaderboard של Long-term, בודק את הלוח, יום עבר, ‏agent של replay, ‏axe, ומוחק הכול בסוף.
- **‏ponytail (‏full, ‏`e6fa14a`):** הוסרו exports שאף אחד לא משתמש בהם ועוזר של שימוש אחד.
- **‏code-review (‏high, ‏`1d88168..HEAD`), עשרה ממצאים; תשעה תוקנו (`22e985b`), אחד לא נדרש:**
  1. ‏reverse כשאין פוזיציה פתוחה: עכשיו buy או sell short.
  2. שם של מודל שנשמר מעליו אסטרטגיה אחרת החזיר 500: עכשיו הוא לא מודל של הלוח.
  3. שגיאה ב-`ticket_of` הפילה את כל הלוח: עכשיו הסימול ב-skipped עם הסיבה.
  4. ‏MinTRL שלא נמדד הוצג כ"אין אורך שמספיק": עכשיו "its need not measured" כש-DSR מעל 0.5.
  5. ‏race בבחירת מודל בפאנל של agent חדש: נשמר ה-ref של הבחירה.
  6. ‏Create שלא עשה כלום בשקט: עכשיו הודעה על כל שדה חסר.
  7. לוח של פרופיל אחר הוצג בזמן טעינה: עכשיו רק של הפרופיל הנבחר.
  8. עסקאות על הגרף מכמה אינטרוולים: רק אינטרוול אחד.
  9. ‏`AgentDetail` בקובץ משלו.
  10. ‏Capital 0: לא נדרש, ה-`min` של NumberField לא כולל.
- **‏simplify:** לא רץ: לא נשארה כפילות ששווה להסיר.
- **בדיקות:** ‏backend מלא (קוד משותף: engine, ‏leaderboard, ‏strategies); ‏vitest מלא; ‏lint, ‏format ו-types; ה-E2E של agents, ‏guide-coverage, ‏strategy ו-a11y.

### 2026-12-03 — ‏AG2: חשבונות נייר חיים בשקלים על השעון האמיתי (‏ADR 0090)
- **המסגרת:** המשתמש ביקש את AG2 כמקשה אחת. נייר בלבד: בלי broker adapter ובלי endpoint של מסחר, ו-`test_alpaca_safety.py` ירוק. מפתחות רק ב-`.env`. אסור להחליט על נר פתוח (חוץ מ-Day ו-Swing על הנרות הזמניים), אסור שאתחול יחליט פעמיים, וה-equity של החשבון שווה לזה של ה-engine על אותם נרות. כל אלה נבדקים על שעון מזויף שהנרות מגיעים בו אחד אחד. אף מספר קיים לא זז. התשובות 34 עד 52 רשומות ב-`docs/PHASE5_PLAN.md` ("The user's answers before AG2").
- **מה נבנה:**
  - **‏leaderboard (`e92cdd7`):** צד שלישי, short only, כשמסמנים "Short only too" (ברירת המחדל כבויה, אז ריצה עם אותן בחירות נותנת אותם מספרים). שם של מודל שמור כולל את הצד: "<Profile> — vN · long only | long+short | short only".
  - **‏backend (`1f3d8bc`):** חשבון הוא agent של AG0 עם בלוק `account` (`Shekels`: הון בשקלים, ‏X₀ והיום שלו). ‏agent בלי הבלוק שומר את ה-hash שלו. שקלים כ-dollar sleeve: E₀ = C/X₀, ההון בשקלים E_t·X_t, מסחר (E_t − E₀)·X_t ודולר E₀·(X_t − X₀). ביומן נוספו השורות `pause`, ‏`resume` ו-`retire`. ‏pause ממסך את ה-signals ומבטל פקודת כניסה שממתינה. ‏bars a year קבוע (השנה שלפני ההתחלה). ‏`AgentService` רץ כל 30 שניות וגם מ-Update now, ומריץ כל חשבון והלוח של כל פרופיל כשנסגר נר החלטה. ‏Day ו-Swing מחליטים מיד, ‏Position ו-Long-term אחרי 16 דקות. הערות: הזמנות ו-fills, שינוי של הלוח, וסיכום אחד אחרי היעדרות. ‏`/api/accounts`. בתצוגה יש שכבה זמנית בזמן מסחר.
  - **‏frontend (`5b00d7f`):** טאב Accounts שלישי ב-Agents: ארבעה כרטיסים, החשבון הנבחר (Equity, ‏Since start, ‏Today, ‏Trading, ‏The dollar, ‏₪ per $, עקומה מול buy-and-hold, ‏Positions, ‏Orders waiting, ‏Closed trades, ‏Journal עם תג late, ‏Pause, ‏Resume, ‏Retire ו-Reset עם אישור), חשבונות קודמים, ‏Start an account (צד, מודל של הצד, סכום) ו-Update now. ההערות מוצגות כ-toast ובדפדפן. ה-Recommendations מראה את הלוח השמור עם הזמן שלו.
  - **סקריפטים (`a4c3548`):** ‏`install-agents.ps1` (משימה "ChartLab agents", בימי חול מ-15:00 למשך 9 שעות, כל 15 דקות, ו-`-Remove` מוחק) ו-`agents-background.ps1` (מעלה backend מוסתר אם אין חלון בחזית, אין backend ברקע ואין תשובה ב-`/api/health`). ‏`dev.ps1` לוקח פיקוד: עוצר את ה-backend של הרקע וכותב קובץ PID משלו.
  - **מדריך:** הפקדים החדשים ב-`controls.json` (חלקם "todo" עד UG6). ב-`strategies.md` נוספו הצדדים.
- **‏ponytail (‏full, ‏`dc16ac8`):** חשבון נקרא פעם אחת, השער נמצא בחיפוש אחד, ו-`Test-Url` משותף.
- **‏code-review (‏high, ‏`d437651..HEAD`), שבעה ממצאים, כולם תוקנו:**
  1. שם של מודל Long-term בלי edge, כמו "Long-term — v10 · long and short (does not beat buy-and-hold)", עובר את 60 התווים של שם מסמך, והשמירה נכשלה. עכשיו כתוב "long+short" ("/" אסור בשם מסמך), ובדיקה מוודאת שכל שם נכנס ב-60 תווים.
  2. ה-cache שומר נרות 1h ו-1D עד 15 דקות, אז Swing היה מחליט על נרות שנשמרו לפני הסגירה ו-Position על נר יומי לא סופי. עכשיו בכל סגירה השירות מוריד מחדש את הנרות של כל הסימולים של המודל, אלא אם הם נשלפו אחרי שהנר כבר היה סופי (`BarService.history(fresh_after=...)`).
  3. ‏`readSeen` דחה 0, ולכן ביקור שלא ראה הערות שכח אותן והערות מהזמן שהדף היה סגור לא הוצגו. תוקן, ונוספה בדיקה.
  4. חשבון שפרש הציג פוזיציות והזמנות שנמכרו בפרישה. עכשיו הן ריקות, וכל העסקאות סגורות.
  5. שתי פתיחות בבת אחת יכלו ליצור שני חשבונות לאותו פרופיל. עכשיו lock אחד משמש גם את הפתיחה וגם את הצעד, ובדיקה מוכיחה שבלעדיו נוצרים שניים.
  6. כשאין שער של בנק ישראל לפני ההתחלה, ‏`ValueError` החזיר 500. עכשיו מוחזר 503 עם הודעה.
  7. ‏Windows ממחזר PID, וקובץ PID ישן יכול להצביע על תהליך זר: המשימה הייתה חושבת שהחלון פתוח, או מריצה `taskkill /T /F` על תהליך אחר. עכשיו הקובץ שומר גם את זמן ההתחלה של התהליך.
- **‏simplify:** לא רץ. אחרי ה-ponytail והתיקונים לא נשארה כפילות ששווה להסיר.
- **בדיקות:** ‏`tests/api` ו-`tests/unit/data` (קוד משותף: ‏`BarService`, ‏1693 עברו), ‏`test_leaderboard`, ‏`test_agent_journal` ו-`test_alpaca_safety`; ‏ruff, ‏format ו-pyright; כל ה-vitest (‏`schema.ts` השתנה, ‏1444 עברו); ‏lint, ‏typecheck ו-format; ה-E2E של agents, ‏smoke ו-multichart (ה-top bar בלי גלישה מ-960px) ו-guide-coverage. ‏guide-coverage ו-multichart נכשלו פעם אחת כשרצו במקביל ל-vitest (timeout בטעינה), ועברו בהרצה לבד. ‏`.ps1` נבדקים ב-CI תחת PowerShell 5.1.

### 2026-12-03 — ‏Phase PU: ‏UG6 (הסוכן על נייר) ו-UG7 (סגירה)
- **המסגרת:** המשתמש ביקש את UG6 ואת UG7 ב-session אחד, עם שאלות אמריקאיות לפני המימוש. התשובות: שני פרקים ל-UG7 (`troubleshooting.md` עם ה-FAQ, ‏`reference.md` עם המילון והקיצורים); ‏walk מלא של Agents; ארבעה צילומים; פסקה במדריך שסותרת את הקוד מתוקנת לפי הקוד, וטקסט ב-UI רק נרשם; טבלת קיצורים מהקוד עם בדיקה; FAQ מההחלטות ב-HANDOFF וב-ADRs. כל עובדה על הסוכן נבדקה מול `app/agent` וה-API.
- **מה נבנה:**
  - פרק `docs/guide/agents.md`: פתיחת המסך, מה "paper only" אומר, המלצות וקריאת כרטיס (פקודה, מחירים, ‏stop ויעדים, תוקף, ‏evidence, עם קישור ל-how-orders-fill), חשבונות (פתיחה, רווח והפסד בשקלים מפורק למסחר ולדולר, ‏Pause, ‏Retire ו-Reset, היומן וההתראות, מתי מחליטים, ה-backend המוסתר), סוכני נייר, ומה הסוכן לא אומר.
  - כפתור `?` ב-Agents שהולך לפי הטאב.
  - ‏`e2e/agentModel.ts`: המודל המשותף ל-agents.spec, ל-walk ולצילומים, ו-`removeModel` שמוחק את כל הסוכנים והחשבונות, את המודל ואת הסימולים, ונכשל כשמחיקה נכשלת.
  - ה-walk מריץ עכשיו לוח המלצות ויום עבר, ‏replay של סוכן נייר, וחשבון מהפתיחה ועד הפרישה (‏Update now, ‏Pause ו-Resume, השאלות של Reset ו-Retire, ‏Earlier accounts). הניקוי ב-`finally`. לבדיקת הכיסוי 15 דקות (רצה בכ-4).
  - ‏`controls.json`: כל 19 ה-"todo" וכל ה-manual של Agents מופו; הכרטיסים, סוכני הנייר וכרטיסי הפרופיל כ-patterns. ‏`test_guide.py` דוחה "todo" ובודק גם קישורי `(#anchor)` בתוך פרק.
  - ארבעה צילומים: לוח עם כרטיס (‏As of 2005), חשבון עם עקומה (חשבון שנוצר ב-`POST /api/agents` עם התחלה ב-2005, כי חשבון רגיל שטוח עד הסשן הבא, אחרי נתוני ה-E2E), סוכן נייר, ופאנל Start an account.
  - פרקי UG7: ‏`troubleshooting.md` (‏Alpaca, ‏Smart App Control, פורט תפוס, גרף ריק, סדרה ישנה, ‏OFFLINE, עדכון שנכשל, חשבונות שלא זזים, התראות) ו-FAQ של 12 שאלות; ‏`reference.md` (מילון של כ-80 מונחים, כולל כל מונח עם כמה משמעויות, וטבלת הקיצורים). ‏`components/shortcuts.ts` הוא ה-registry, ו-`shortcuts.test.ts` משווה אליו את הטבלה שורה-שורה. הטבלה ב-`chart.md` הוחלפה בקישור.
  - קריאה של כל המדריך (‏subagent): עובדות שהתיישנו אחרי AG1a עד AG2, סתירות ומונחים כפולים תוקנו, ואין קישורים שבורים. הפירוט ב-`docs/GUIDE_PLAN.md`.
- **‏ponytail (‏full):** רק `Shortcut` יצא מהייצוא. העזרים והמבנה כבר מינימליים.
- **‏code-review (‏high, ‏`d7d624c..HEAD`), חמישה ממצאים:**
  1. ‏agents.spec ניקה רק בהצלחה; כישלון היה משאיר את הסימולים ומפיל את ה-walk ואת הצילומים. עכשיו `afterEach`. תוקן.
  2. ‏Reference נקרא כאילו `Ctrl+Shift+Z` רק ב-Mac. תוקן.
  3. שגיאה של הניקוי ב-`finally` מסתירה את השגיאה המקורית. לא שונה: מחיקה שנכשלת צריכה להכשיל את הבדיקה.
  4. בדיקת הקיצורים הייתה תלויה בתיקיית ההרצה (ו-`src` בלי טיפוסי Node). עכשיו `?raw`. תוקן.
  5. בכיתוב של תמונת החשבון לא היה ברור למה Today גדול. תוקן.
- **‏simplify:** לא רץ. אין כפילות ששווה להסיר.
- **טקסט ב-UI שסותר את הקוד (נרשם ב-GUIDE_PLAN, לא תוקן):** הדיאלוג לא מזכיר `Ctrl+Shift+Z` ו-`Cmd` ב-Mac; "No size" בכרטיס מזכיר רק VaR; השדה Amount ₪ בפאנל צר מדי ו-100,000 נחתך.
- **בדיקות:** ‏`test_guide`, ‏`test_learn_pages` ו-`test_learn` (306); ‏ruff, ‏format ו-pyright; ה-vitest של `src/components` ו-`src/agents`; ‏lint, ‏typecheck ו-format; ה-E2E של agents, ‏a11y, ‏shell ו-guide-coverage.
- **הבא:** ‏AG3 עד AG7, בכל סדר, ואחריהם AG8. אחרי הסבב האחרון: כל רשימות הדמו יחד.

### 2026-12-03 — ‏Phase M: ‏M0 (גיבויים) ו-M1 (‏E2E על Windows), ‏ADR 0091
- **המסגרת:** המשתמש ביקש את M0 ואת M1 ב-session אחד, עם שאלות אמריקאיות לפני המימוש. התשובות: ה-backend מגבה פעם ביום; שמירה במדרגות 7+4+12; תיקייה שנייה מ-`BACKUP_DIR` ב-`.env`; גם `bars.db`, פעם בשבוע; שורה ב-Settings ואזהרה; שחזור מרשימה ממוספרת עם אישור; ‏E2E על Windows: חלק בכל push והכול בלילה, וחוסם כמו כל job.
- **מה נבנה:**
  - ‏`app/storage/backup.py`: גיבוי online של SQLite לקובץ part, בדיקת `integrity_check`, ‏rename לשם עם חותמת UTC, שמירה במדרגות, עותק לתיקייה השנייה, ‏thread שבודק אחרי דקה ואז כל שעה (מתי מגבים נקבע מהקבצים), ו-CLI (`now`, ‏`list`, ‏`restore`).
  - ‏`GET`/`POST /api/backups`, לשונית Data ב-Settings (מצב, ‏Back up now, אזהרה), ‏toast אחד בפתיחה כשיש אזהרה.
  - ‏`scripts/backup` ו-`scripts/restore` (‏`.ps1` + `.sh`); ‏restore מסרב כשהאפליקציה רצה ועוצר את ה-backend המוסתר.
  - ‏CI: ‏E2E כ-matrix של ubuntu ו-Windows, תת-קבוצה על Windows בכל push, הכול בלילה (01:17 UTC) וב-`workflow_dispatch`, ושלב שמריץ את backup.ps1 ו-restore.ps1 ב-PowerShell 5.1.
  - המדריך: סעיף Backups ב-`data.md`, ‏troubleshooting, ‏`controls.json`, וצילום `chart-settings.png` מחדש.
- **ריצה מלאה ראשונה על Windows (‏47170913087, ‏dispatch):** כל ה-specs עברו על Windows. על ubuntu נכשל רק flake ב-`shell.spec` (הקצה של ה-drawer נמדד באמצע האנימציה, 1440.70 מול 1440); תוקן עם `expect.poll`.
- **‏ponytail (‏full):** הקוד כבר מינימלי; קוצצו כמה עזרים.
- **‏code-review (‏high, ‏`c31ab05..HEAD`), שמונה ממצאים, כולם תוקנו:**
  1. ‏OSError במחיקת גיבוי ישן (קובץ שנעול ב-OneDrive) הרג את ה-thread. עכשיו כל סבב בתוך `try`.
  2. שחזור שנכשל באמצע הזזת `-wal` השאיר את app.db מוזז. עכשיו מחזיר הכול.
  3. אזהרת "גיבוי ישן" קפצה בכל פתיחה לפני הבדיקה הראשונה של ה-thread.
  4. ה-URI של הסיכום לא היה מקודד (`#` בנתיב).
  5. קבצי part בתיקייה השנייה לא נוקו.
  6. ‏`size` נקרא אחרי הרשימה ויכל לרוץ במקביל למחיקה.
  7. נעילה אחת לכל הסוגים: Back up now חיכה לגיבוי של `bars.db`. עכשיו נעילה לכל סוג.
  8. צילום ה-Settings לא צולם מחדש.
- **‏simplify:** לא רץ. אין כפילות ששווה להסיר.
- **בדיקות:** כל ה-backend (6691); ‏ruff, ‏format ו-pyright; ה-vitest של `src/components` ו-`src/api`; ‏lint, ‏typecheck ו-format; ה-E2E של shell ו-guide-coverage.
- **הבא:** ‏M2 ואילך לפי `docs/PHASE_M_PLAN.md`. בתחילת כל סבב: לבדוק את ריצת הלילה על Windows (הפקודה בהערות הסביבה).

### 2026-12-03 — ‏AG3: השוואת היומן מול הנתונים הסופיים, וריאליזם של הביצוע (‏ADR 0092)
- **המסגרת:** נייר בלבד: בלי broker adapter ובלי endpoint של מסחר, ו-`test_alpaca_safety.py` ירוק. מפתחות רק ב-`.env`. היומן append-only: ההשוואה כותבת לידו ולא בתוכו. לכל הבדל סיבה אחת מרשימה סגורה, או "unexplained". הכיול הוא הצעה בלבד. אף תוצאה מספרית קיימת לא זזה. תשובות המשתמש 53 עד 61 נמצאות ב-PHASE5_PLAN (‏`149f1a0`).
- **מה נבנה:**
  - **‏backend (`4a67d4b`):** כל ריצה חיה של agent מסוג forward כותבת ל-`agent_seen` (append-only, נמחקת רק עם ה-agent) את הנרות שקראה ושעוד לא היו סופיים, ושורת ה-run שומרת את הטווח שנקרא (`detail.seen`). ההשוואה מריצה את ה-agent מחדש על הנתונים הסופיים עד R = min(הסמן של הריצה האחרונה, now − 16 דקות). כל החלטה מותאמת לפי זהות (סוג, sleeve, נר, פעולה), והתוצאה היא same, ‏changed, ‏journal only, ‏final only או late. סדר הסיבות: corporate action, ‏halt, ‏missing bar, ‏revised, ‏late. הבדל בלי ראיה משלו יורש את הסיבה של ההבדל הקודם ב-sleeve שלו (או בחשבון, כשרק הגודל או המחיר זזו), ומסומן "follows #N". כשאין הבדל קודם, הוא unexplained. לכל fill של הריצה הסופית: quote של SIP (שנייה אחרי הפתיחה, שנייה לפני הסגירה, או השנייה שבה ה-tape הגיע לרמה), ‏implementation shortfall ב-bps, ומול מחיר המכרז. לכל פקודת limit: בדיקת tape (through, ‏touched, ‏not reached, ‏not checked אחרי 20 עמודים לנר). ‏Costs: הנחה מול מדידה, והצעה מ-20 fills, שלא משנה שום הגדרה. השירות משווה כל חשבון פעם ביום אחרי שהנרות סופיים. ‏`POST`/`GET /api/agents/{id}/reconcile`.
  - **‏frontend (`f41c374`):** ‏`ReconciliationTab`, הטאב החמישי בחשבון (וב-agent מסוג forward): ‏Reconcile now, שורת סיכום, כרטיס Costs, טבלת ההבדלים, ‏Fill realism וה-limit orders על ה-tape. התווית סופרת את ה-unexplained. במדריך: ערכים חדשים ב-`controls.json` ("todo" עד UG6).
  - **תיעוד (`745a255`):** ‏ADR 0092, ‏ARCHITECTURE, ‏ROADMAP, ‏README ו-PHASE5_PLAN.
  - **שלושה טקסטים ב-UI שהמדריך מצא שגויים (נוספו ל-AG3 ב-origin/main):** ‏Redo בדיאלוג הקיצורים גם עם `Ctrl+Shift+Z`, והערה ש-`Cmd` ב-Mac הוא `Ctrl`; ‏"No size" בכרטיס מונה את כל הסיבות של `_units` (קבוע `NO_SIZE` ב-`ticketText.ts`); השדה Amount ₪ ברוחב 120px. המדריך (`reference.md`, ‏`agents.md` עם סעיף Reconciliation חדש, ‏`controls.json`) ו-GUIDE_PLAN עודכנו.
  - **‏merge:** ‏origin/main לקח את ADR 0091 (גיבויים), אז ה-ADR של AG3 הוא 0092.
- **‏ponytail (‏full, ‏`91c59d4`):** הוסרו `primary` (ספירה לפי סיבה) ו-`units` של בדיקת ה-tape. שניהם לא הוצגו בשום מקום.
- **‏code-review (‏high, ‏`d7d624c..HEAD`), שישה ממצאים, כולם תוקנו (`52a2e92`):**
  1. כש-Alpaca לא מכיר סימול (למשל סינתטי), או כשיש שגיאה אחת ב-quote, הדוח כולו נכשל. עכשיו ה-tape לא שואל על סימול שהוא לא משרת, ושגיאה נרשמת על ה-fill עצמו ("Not checked: …"). ה-fill הזה לא נשמר ב-cache, אז הדוח הבא שואל עליו שוב.
  2. ‏Update now הריץ את ההשוואה היומית בתוך הבקשה, וזה יכול לקחת דקות, ובמקביל ל-thread. עכשיו רק ה-thread של השירות משווה (`reconcile_due`).
  3. שורת הסיכום ספרה את ה-unexplained כ-"with a cause of their own". תוקן.
  4. כל step קרא את כל היומן של כל חשבון. עכשיו ה-cache נבדק קודם.
  5. הבדל ב-sleeve אחר ירש סיבה גם כשהצד או הפעולה השתנו, ששינוי ב-equity לא יכול להסביר. עכשיו ירושה בין sleeves קורית רק כשהגודל או המחיר זזו.
  6. "20 fills" היה כתוב קשיח ב-UI. עכשיו הסף מגיע מה-backend (`needs`).
- **‏simplify:** לא רץ. אחרי ה-ponytail והתיקונים לא נשארה כפילות ששווה להסיר.
- **בדיקות:** ‏`test_reconcile` (‏16: הבדלים שתולים עם הסיבה הנכונה, ‏shortfall ביד, ‏tape, השירות), ‏`test_accounts`, ‏`test_alpaca` ו-`test_alpaca_safety`; כל ה-backend וכל ה-vitest (‏API models ו-`schema.ts` השתנו); ‏ruff, ‏format, ‏pyright, ‏lint, ‏typecheck ו-prettier; ‏E2E של `agents`, ‏`smoke` ו-`multichart` (‏17 עברו, ה-top bar בלי גלישה).
- **הבא:** ‏AG4 עד AG7, בכל סדר.

### 2026-12-03 — ‏Phase M: ‏M2 (ריבית ואינפלציה לאורך זמן) ו-M3 (תרחיש ריבית ואינפלציה ב-Planner), ‏ADR 0093
- **המסגרת:** המשתמש ביקש את M2 ואת M3 ב-session אחד. ריצת הלילה של Windows נבדקה בהתחלה והייתה ירוקה. התשובות: ‏M2 בגרפים קטנים בלבד (לא סימולים בגרף); ריבית ריאלית היא הפרש פשוט מול המדד הידוע; מדד ידוע מה-16 בחודש הבא; רק הסדרות הקיימות. ‏M3 בשתי צורות (צעדים ותקופה מוזזת); התרחיש נשמר בטופס, ו-Compare מציג גם "בלי"; חל מההתחלה והלאה, והעבר נשאר על ההיסטוריה; מחליף גם את בחירת המדד וגם את הריבית של הדירה; תקופה שומרת את רמות הריבית כפי שהיו; צעד הוא רמה מחודש N; חלונות ועולמות עם מסלול קבוע; הציטוטים זזים בכל ריצה; תקופה קצרה נדחית.
- **‏M2, מה נבנה:** ‏`app/macro/derived.py` (מדד ידוע מה-16, אינפלציה ל-12 חודשים, שינוי חודשי, ריבית ריאלית; בדיקת property שאין lookahead), ‏`GET /api/markets/macro/history?years=`, וב-Markets → Israel החלק "Israel over time" עם שבעה גרפי SVG קטנים (`MacroChart`, ‏`MacroHistoryCard`).
- **‏M3, מה נבנה:**
  - **התפר:** ‏`cpi_path` ב-`app/planner/data.py` הוא המקום היחיד שכל קורא של המדד ושל ריבית בנק ישראל שואל. עם תרחיש הוא מחזיר את המסלול של `app/planner/rates_path.py`, ו-`CpiPath` נושא עכשיו גם `rate`. ‏`home_series`, העולמות (`WorldSpec.path`), החלונות, ‏Withdraw ו-Simulate קוראים ממנו.
  - **הוכחה:** ‏baseline של כל תשובות ה-Planner נרשם לפני M3 (`1c98040`), ובלי תרחיש שום מספר לא זז. בדיקה מבדילה: היסטוריה עם התרחיש השטוח {0.25%, 0%} שווה למודל המונח 0% ו-0.25%, בכל מקרי ה-baseline. בדיקה מבנית מונה כל פונקציה שמותר לה לקרוא את המדד או את הריבית ישירות. ‏mutations נבדקו, וכולן נתפסו חוץ מהחזרת המדד ל-panel של עולם (לא משנה תוצאה).
  - **הציטוטים זזים:** מסלול קבוע או משתנה שאינו צמוד מקבל את הריבית של התרחיש ביום הקנייה פחות הריבית של היום: בטאב Apartment, ב-Compare, ובחלונות ובעולמות שלו, אלא אם מורידים ב-Compare את הסימון של "follow the rates" (כמו בלי תרחיש). ההלוואה של Withdraw כבר קיימת ולא זזה.
  - **‏Withdraw עם תוכנית מ-Market:** ההרצה הבודדת ו-Simulate ממשיכים את התרחיש מהיום הראשון של התוכנית, ו-Study מתחיל אותו מחדש בכל חלון, כמו כל חלון. להחלטת המשתמש: אם צריך גם ב-Study להמשיך.
  - **‏API:** ‏`InflationIn.scenario` (צעדים או period), ו-`POST /api/planner/rates-path` לגרפים.
  - **‏frontend:** תיבת סימון "Use a rate and inflation scenario" ב-Inflation (ולא אפשרות שלישית בבורר Index, כי התרחיש מחליף גם את הריבית), טבלת צעדים, ‏Period from, ‏"From the scenario" ב-Apartment, ו-"With and without the rate and inflation scenario" ב-Compare עם טבלה ושני גרפים.
  - **מדריך:** סעיף חדש ב-`planner.md`, שלוש שורות ב-`controls.json` ושתי תמונות.
- **‏ponytail (‏full, ‏`6e10232`):** בדיקה כפולה ב-`_period` ו-fallback לצעד שתמיד קיים. הכפילות בין `MacroChart` ל-`PlannerRatesChart` נשארה: הגרפים שונים מספיק.
- **‏code-review (‏high, ‏`787cb9b..HEAD`), שמונה ממצאים, כולם תוקנו (`39917c9`):**
  1. ‏Withdraw → Simulate עם תוכנית מ-Market התחיל את התרחיש מחדש, וההרצה הבודדת המשיכה אותו: עכשיו שניהם מהיום הראשון של התוכנית.
  2. כשההרצה "בלי התרחיש" נכשלה (למשל היסטוריה לפני 1994), ‏Compare זרק גם את התוצאה שהצליחה. עכשיו התוצאה נשארת עם הסיבה.
  3. תרחיש צעדים קרא את סדרת הריבית גם כשאין מסלול שזז. עכשיו לא, ו-rates-path מצייר בלי היסטוריה כשאי אפשר לקרוא אותה.
  4. הגרף נעצר עד חודש לפני הסוף: עכשיו היום האחרון הוא נקודה.
  5. שורה ארוכה ב-`generate.py`.
  6. האזהרות דיברו על "הערך האחרון שפורסם" כשנגמרת התקופה של התרחיש.
  7. ההערה "Without the scenario" לא אמרה שהמדד מוגרל.
  8. צעד ראשון שמור שאינו בחודש 0: עכשיו נקרא כחודש 0.
- **‏simplify:** לא רץ. הכפילות היחידה (שני גרפי ה-SVG) לא שווה הפשטה.
- **אחרי הסקירה, לפי ה-advisor:** בדיקת שקילות שה-follow זהה ב-`/run`, ‏`/study` ו-`/simulate`; ה-ADR וה-docstring עודכנו לתיקונים.
- **מחוץ לסבב:** בדיקת ה-property של Auction Volume נכשלה בהרצה המלאה על גודל תת-נורמלי (`5e-324` כפול 0.1 הופך ל-0). ה-strategy לא מייצרת עוד גדלים כאלה; ה-golden model לא השתנה.
- **בדיקות:** ‏backend מלא על הקוד הסופי (6753 עברו; ‏`schema.ts` השתנה); ‏ruff, ‏format ו-pyright; ‏vitest של planner, ‏store, ‏markets ו-api; ‏lint, ‏typecheck ו-format; ה-E2E של planner, ‏markets ו-guide-coverage; צילומי המדריך של ה-planner.
- **הבא:** ‏M4→M5→M6 ואז M7 (`docs/PHASE_M_PLAN.md`), או AG4 עד AG7.

### 2026-12-03 — ‏AG4: תיקים, משקלים, מגבלות ו-kill switch (‏ADR 0094)
- **המסגרת:** נייר בלבד, ו-`test_alpaca_safety.py` ירוק. התשובות 62 עד 76 של המשתמש נרשמו ב-PHASE5_PLAN לפני המימוש. מה שקבע את העבודה: בלי מגבלות, כל תוצאה זהה לגמרי (ה-hash של הגדרה מלפני AG4 נעוץ בבדיקה, `d83c1f4f…` ו-`2cafd580…` כמו ב-`787cb9b`), והיומן נשאר append-only.
- **מה נבנה:**
  - **‏`portfolio.admit` ו-`combine` (`ecce59e`):** השערים של הכניסות בנר, לפי הסדר: מספר הפוזיציות (סימול חדש מעבר ל-m נחסם), חלק של סימול (קיצוץ ל-p·E), וחשיפה (המקום `cash − (1−x)·E` מתחלק פרו-רטה). ‏daily loss stop חוסם את שאר הכניסות של ה-session. בלי מגבלות, ה-loop המקורי רץ בדיוק כמו קודם. יש golden model סקלרי ו-properties.
  - **הסוכן (`abbda88`):** ‏`weighting` (‏equal, ‏fixed, ‏risk parity τ/(Nσ)), ‏`weight` לכל אסטרטגיה, ו-`limits` בהגדרה. כל שדה בברירת המחדל לא נכנס ל-hash. ה-kill switch: הסגירה הראשונה שבה ה-equity ‏D מתחת לשיא, על נרות סופיים בלבד, נרשמת כשורת `kill`. ממנה כל sleeve שטוח לתמיד, ובריצה הבאה ה-kill חוזר מהיומן (`killed`). שורות `block` ו-`stop` ביומן, ו-`risk` בתשובת הריצה.
  - **חשבונות ותיקים (`d23400e`):** ‏`accounts.LIMITS` לפי פרופיל, ו-`strictest` לתיק. ‏`POST /accounts/portfolio`: כמה תיקים, כל אחד עם שם. העלויות של הפרופיל היקר, והשעון של המהיר. ‏`/accounts/limits` ו-`BoardOut.portfolios` (‏equal ו-risk parity תחת המגבלות של הפרופיל). ‏toast על kill ועל daily loss stop. סטטוס `stopped`.
  - **‏frontend (`704ab1d`):** ‏`LimitsFields`, ‏`WeightingFields`, ‏`RiskCard`, ‏`BoardPortfolio`, ‏`StartPortfolioPanel`, הכרטיס החמישי Portfolio, וב-`NewAgentPanel` כמה מודלים ו-Use limits. במדריך: שלושה סעיפים חדשים ב-`agents.md`, ‏`controls.json`, ‏`guideWalk` (פאנל התיק), ו-`agents.spec.ts` (תיק מההתחלה עד Retire).
  - **ה-reconciliation** משווה רק שורות `order` ו-`fill`: שורות המגבלות באות אחריהן.
- **‏ponytail (‏full, ‏`174b20c`):** שורת ה-kill מחושבת דרך `drawdown`, ופחות פרמטרים.
- **‏code-review (‏high, ‏`787cb9b..HEAD`), תשעה ממצאים: שמונה תוקנו (`a43fd7e`), ואחד לא נדרש:**
  1. שגיאת ולידציה בפתיחת תיק (למשל משקלים קבועים שמסתכמים ביותר מ-100 %) החזירה 500. עכשיו 422 עם ההודעה.
  2. ‏`_marks` היה לפי סימול בלבד, ושני מודלים על אותו סימול דרסו זה את זה. עכשיו המפתח הוא (strategy, symbol).
  3. ה-kill switch יכול היה לפעול על נר זמני, ואז לתמיד. עכשיו הוא נבדק רק על נרות סופיים.
  4. המפתח של שורה ב-Closed trades התנגש בתיק. עכשיו הוא כולל את ה-strategy.
  5. כל מגבלה, גם kill switch לבד, העבירה את חלוקת המזומן לפרו-רטה. עכשיו בלי מגבלת חשיפה המזומן הולך לפי סדר הגעה, כמו בלי מגבלות. ‏`Limits` שכולן כבויות הופכות ל-None.
  6. ‏0 בשדות המגבלה: לא נדרש תיקון, ה-`min` של NumberField לא כולל, כמו ב-backend.
  7. ‏Fixed נשאר אחרי שהוסרו מודלים עד שנשאר אחד. עכשיו עם מודל אחד המשקל הוא equal.
  8. מגבלות שנערכו לא עקבו אחרי המודלים שנבחרו. עכשיו כל שינוי במודלים מחזיר את ברירות המחדל.
  9. ‏kill מאוחר הופיע ב-cursor מוקדם יותר. עכשיו `killed` שאחרי ה-cursor לא נלקח בחשבון.
- **‏simplify:** לא רץ. אחרי ה-ponytail והתיקונים לא נשארה כפילות ששווה להסיר.
- **בדיקות:** ‏`test_risk_limits` (וקטורי יד, golden ו-properties), ‏`test_agent_limits` (‏hash נעוץ, kill, ‏block, ‏daily loss, משקלים), ‏`test_accounts`, ‏`test_agents`, ‏`test_recommendations`, וכל ה-unit (2853). ‏ruff, ‏pyright, ‏vitest (‏src/agents ו-src/api), ‏lint, ‏typecheck, ‏format. ‏E2E: ‏`agents.spec.ts` ו-`guide-coverage.spec.ts`. התמונות של המדריך צולמו מחדש.
- **הבא:** ‏AG5 עד AG7, בכל סדר.

### 2026-12-04 — ‏AG5: הערכה כנה, רשומה קדימה מול הרצועה של המודלים (‏ADR 0095)
- **המסגרת:** נייר בלבד. ‏AG5 רק קורא ומודד: שום מספר של ה-engine, אינדיקטור, ‏golden model, מודל או hash של סוכן לא זז, והיומן append-only. התשובות 77 עד 88 של המשתמש נרשמו ב-PHASE5_PLAN לפני המימוש (בכולן ההמלצה, חוץ מ-Sharpe מתגלגל של 63 יום).
- **מה נבנה:**
  - **הסטטיסטיקה (`14a5e95`, ‏`backtest/evaluation.py`):** ‏stationary block bootstrap (בלוק ממוצע 21, ‏1,000 הגרלות, ‏seed 0), נקודות 5/50/95, ורצועה סימולטנית תחתונה לפי עומק (α 5 %: לכל היותר 5 % מהמסלולים חוצים אותה). ‏reliability ו-Brier מול שיעור הבסיס (משותף עם trade plan), ו-sign test בלי תיקו. ‏golden models סקלריים ו-properties.
  - **הרשומה של מודל (`8a7a30e`, ‏`agent/record.py`):** המשפחה נבדקת שוב באותם סימולים, חלונות ועלויות של ה-leaderboard, והמודל רץ על ה-holdout; תשואה יומית בסוף כל session. מחושב פעם אחת ברקע (`Records`) ונשמר ב-`model_records`; כישלון נוסה שוב אחרי שעה. מודל שנשמר מ-AG5 שומר את `walk` שלו.
  - **ההערכה (`f2a14f1`, ‏`agent/evaluate.py`, ‏`api/evaluation.py`):** ‏`GET /api/agents/{id}/evaluation[?compare=]` (חשבון בשקלים, סוכן forward בדולרים, ‏replay מחזיר 422) ו-`GET /api/recommendations/{profile}/calibration`. ‏`AgentService` בודק את הרצועה כשה-reconciliation מגיע, ושומר את המצב האחרון (`agent_notes` "bands").
  - **‏frontend (`429767a`):** הרצועה ב-`EquityChart`, הטאב Evaluation, ‏`CalibrationCard`, ‏`RollingSharpe`, השורה Forward record בכרטיס, ושורת הכיול מתחת ללוח. במדריך: סעיף Evaluation ב-`agents.md`, ‏`controls.json` ו-`guideWalk`; ‏`agents.spec.ts` בודק את הטאב.
- **‏ponytail (‏full, ‏`9d33c85`):** שדות שלא נקראו (`time`, ‏`rolling_time`) ועטיפה לזוג יצאו.
- **‏code-review (‏high, ‏`edd2ecf..HEAD`), עשרה ממצאים, כולם תוקנו (`374d44c`):**
  1. השינוי של `listings_of` שבר את `test_leaderboard`.
  2. השוואה שנכשלה הסתירה את כל הטאב. עכשיו היא מראה את הסיבה.
  3. כישלון של רשומה נשמר לתמיד. עכשיו נוסה שוב אחרי שעה (`RETRY_S`).
  4. ‏StopIteration כשהמשפחה של המודל כבר לא קיימת. עכשיו שגיאה שאומרת את זה.
  5. "back in its band" נאמר גם כשהעקומה עלתה מעל. עכשיו "above its band".
  6. ‏Forward record ערבב מודלים. עכשיו רק המודל של הלוח.
  7. ‏polling כל 30 שניות הריץ הערכה מלאה. עכשיו רק בזמן חישוב (5 שניות).
  8. תיקו נספר ב-sign test. עכשיו לא.
  9. שני רכיבים בקובץ אחד. פוצלו.
  10. התמונות של המדריך לא צולמו מחדש. צולמו (`agents-account`, ‏`agents-recommendations`).
- **תקלה שנמצאה בצילומים (`0036417`):** חשבון שה-equity שלו ירד לאפס או מתחתיו (short) נתן שורש מרוכב בתשואה השנתית, וההערכה נפלה ב-500. עכשיו זה ‏-100 % בשנה (`annual`, עם בדיקה).
- **‏CI (`1979911`):** הריצה המלאה מצאה שתי בדיקות שלא היו בבדיקות האזור: ה-store ‏`model_records` נשאר פתוח כשה-app נסגר (על Windows ‏`WinError 32` הפיל את `test_openapi_export`), ו-`walk` חסר בערך הצפוי של `test_strategies`. נוסף `Records.stop()`, ש-`close_stores` קורא לו.
- **‏simplify:** לא רץ כ-skill. הכפילות היחידה ששווה הסרה (ההרצה מחדש עד הריצה האחרונה, ב-`GET /agents/{id}/run` וב-evaluation) אוחדה ל-`last_run` ביד (`0036417`).
- **בדיקות:** ‏`test_evaluate` (רצועה שתולה נשארת בפנים; יתרון שנעלם באמצע נתפס ב-15 לפחות מתוך 20), ‏`test_band` ו-`test_band_properties`, ‏`test_model_record`, ‏`test_evaluation` (‏API וה-toast), ‏`test_leaderboard`, ‏`test_accounts`, ‏`test_reconcile`, ‏`test_agents`, ‏`test_agent_limits`, ‏`test_recommendations`. ‏ruff, ‏format, ‏pyright; ‏vitest, ‏lint, ‏typecheck, ‏format. ‏E2E: ‏`agents.spec.ts` ו-`guide-coverage.spec.ts`.
- **תוכנית AG6 עודכנה (התשובות 89 עד 91):** שני מודלים ב-numpy, לוגיסטית ליניארית בייסיאנית (‏rank features, ‏prior ‏L2, ‏Laplace) ו-GAM לוגיסטי עם P-splines (‏λ לפי ה-marginal likelihood על חלון האימון). כלל קבוע בוחר ביניהם בכל refit, מחלון האימון בלבד: פחות מ-50 אירועים במחלקה הקטנה, אין מסנן; ‏EPV מתחת ל-10 הליניארי, 10 ומעלה ה-GAM, עם hysteresis (‏12 למעלה, 8 למטה). בלי רשת נוירונים. הסף: תוחלת נטו חיובית. ה-null: אלף מסננים אקראיים עם אותו שיעור קבלה.
- **הבא:** ‏AG6 ו-AG7, בכל סדר, ואחריהם AG8. אחרי הסבב האחרון: כל רשימות הדמו יחד.

### 2026-12-04 — ‏Phase M: ‏M4 (מס לאורך השנים) ו-M5 (שלושת כלי החיסכון זה מול זה), ‏ADR 0096
- **המסגרת:** המשתמש ביקש את M4 ואת M5 ב-session אחד, קודם M4. לפני המימוש נשאלו 16 שאלות אמריקאיות באנגלית, והתשובות נרשמו ב-`docs/PHASE_M_PLAN.md`. ה-CI שהיה אדום תוקן קודם (`184172f`: תשובת baseline יכולה להוסיף מפתחות, אבל כל מפתח שנרשם חייב להישאר ולהתאים). המקורות נקראו ב-gov.il (2026-12-03), וכל כלל או מספר נשמר עם המקור והתאריך בשלושה מקומות: ה-docstring, טבלה (`RULES` או `FACTS`) ודף הלימוד. בלי בחירה חדשה שום מספר קיים לא זז (ה-baselines). ה-ADR הוא 0096: ‏0094 הוא של AG4, ו-0095 של AG5 שרץ במקביל (שניהם מוזגו מ-`origin/main`).
- **‏M4, מה נבנה:**
  - **‏`app/planner/capital_gains`:** סדר החוק לכל חלק שנמכר: רווח ריאלי שהמדד לא הופך להפסד; הפסד נומינלי; הפסד נטו של שנה מקוזז קודם מול הדיבידנדים של אותה שנה שמוסו עד 25 % (סעיף 92(א)(4), והמס שלהם חוזר), ואחר כך עובר לשנים הבאות בלי הצמדה, רק מול רווחי הון. הדוגמאות של חוזר 10/2025 הן וקטורי יד.
  - **‏`app/planner/tax_years.run_yearly`:** ‏lots לפי FIFO לכל נכס. המכירות של כל שנה (מכירות דמי הניהול, ‏rebalance והמכירה לתשלום המס) ממוסות בסוף החודש האחרון שלה. מכירת המס מוכרת אותו חלק מכל נכס, והחלק נמצא ב-regula falsi (‏Illinois). יש golden model סקלרי של שנה ו-properties.
  - **בחירות חדשות:** ‏`TaxesIn.timing` (‏`end` כברירת מחדל, או `yearly`), ‏`TaxBase.LAW` (נכס שקלי צמוד למדד ונכס דולרי לשער, לפי פסק דין מוזס), ‏`withheld_abroad_pct` לכל נכס (זיכוי עד גובה המס בישראל), ‏rebalance שנתי (רק עם מס שנתי, אחרת 422), ותיבת tax shield (בקשת המשתמש: מס = שיעור × רווח, גם כשהרווח שלילי, ונאמר על המסך שזה לא החוק).
  - **‏Compare ו-Withdraw:** ‏Compare (run, ‏windows, ‏worlds) רץ עם מס שנתי. ‏Withdraw מקבל את ה-lots אחרי המס של השנה האחרונה ואת ההפסד שנצבר (`Plan.carried`), בלי מס כפול.
  - **‏frontend:** ‏Tax timing, הבסיס "By the law", שתי תיבות סימון, עמודת Withheld %, טבלת "Tax by year" עם CSV, ודף הלימוד `tax-years`. טופס שנשמר לפני הסבב נטען עם מס בסוף.
- **‏M5, מה נבנה:**
  - **‏`app/planner/vehicles.py`:** קרן השתלמות של שכיר וקופת גמל להשקעה, על אותן הפקדות, אותו תמהיל ואותם מחירי קנייה כמו בחשבון. כל חלק רץ ב-`run_market` עם ה-fills והימים של החשבון. התקרה של כל שנה היא של 2026 כפול המדד של התוכנית, וההפקדות של שנה ממלאות אותה לפי סדר ההגעה (הפקדה שחוצה את התקרה מתפצלת ביומה). בתוך קופה אין מס בדרך. בסוף: קרן השתלמות ממוסה רק על החלק שמעל התקרה (על הרווח הנומינלי), קופת גמל בסכום חד-פעמי על הרווח הריאלי, וכקצבה בלי מס. הכסף שמעל התקרה של הגמל נשאר בחשבון, עם העמלות והמסים שלו.
  - **‏API ו-frontend:** ‏`MarketRequest.vehicles`, ‏`VehicleOut` והערות על המסך. ‏fieldset "Savings vehicles" (תקרות, דמי ניהול, דמי הפקדה ומס, כולם ניתנים לעריכה), וטבלה עם CSV. ברירות המחדל בטופס נבדקות מול ברירות המחדל של ה-backend במסמך ה-OpenAPI. דף הלימוד `savings-vehicles`, שורות במדריך וב-`controls.json`, ו-E2E.
  - **שינוי מהתוכנית:** אין גרף. העמודה "Against the account" בטבלה אומרת כמה כל כלי מוסיף או מוריד.
- **אחרי המימוש, לפי ה-advisor (`84708ea`):** בשורה של קופת הגמל, Deposited הוא כל ההפקדות של התוכנית, כולל מה שמעל התקרה. המס של החשבון בטבלה הוא המס בישראל, בלי המס שנוכה בחו"ל (שמוריד מכל השורות באותה מידה). הגיל של הקצבה, התקרה של השנה הראשונה, ותרחיש לפני 2026 נאמרים על המסך ובדף הלימוד.
- **‏ponytail (‏full, ‏`062179e`):** השדה `deposits` של `_Part` נמחק, כי אף אחד לא קרא אותו. השאר כבר היה מינימלי.
- **‏code-review (‏high, ‏`e329feb..HEAD`), חמישה ממצאים, כולם תוקנו (`73deae3`). לכל אחד מהשלושה הראשונים יש בדיקה שנכשלת לפני התיקון:**
  1. במס שנתי, השורות לפי הפקדה לא הסתכמו לחשבון (14,615 מול שווי החשבון), כי מכירת מס או rebalance מערבבות את ה-lots. עכשיו כל הפקדה קונה יחידות של החשבון בשווי שלו ביום שבו היא נכנסת.
  2. ‏tax shield: המס השלילי של השנה האחרונה לא נכנס למס של התוכנית (0 במקום ‎−500).
  3. התשואה השנתית הגולמית (`xirr_gross`) לא ספרה את המס של השנים ככסף שיצא (6.887 % במקום 6.920 %).
  4. מכירת המס: ה-root finder בדק את תנאי העצירה מול הערך שה-Illinois מקטין, ולא מול העודף האמיתי של הקצה שנמכר, ולכן יכול היה לעצור מוקדם מדי. העודף של המכירה (והחזר מס) נשאר במזומן. עכשיו העצירה לפי העודף האמיתי, והעודף נקנה בחזרה לפי המשקלים. אין בדיקה ייעודית; ה-golden model מכסה את המספרים.
  5. ההודעה של מגבלת ה-handover דיברה על "deposits", אבל במס שנתי יש גם קנייה של כל שנה. עכשיו "lots an asset".
- **‏simplify:** לא רץ. אחרי ה-ponytail והתיקונים לא נשארה כפילות ששווה להסיר.
- **מהירות:** תוכנית עם מס שנתי רצה בערך פי 2 לאט יותר ב-Compare simulate (‏200 עולמות: 4.8 שניות מול 2.4).
- **בדיקות:** כל ה-backend על הקוד הסופי לפני המיזוג (6841 עברו; `schema.ts` השתנה), ‏ruff, ‏format ו-pyright; אחרי מיזוג AG5: ‏`tests/api`, ‏`tests/unit/planner` ודפי הלימוד והמדריך. נכשלו שלוש בדיקות של AG5: שתיים תוקנו במיזוג של `1979911` (מה-session המקבילה), והשלישית היא הבאג שלמטה. כל vitest (1478), ‏lint, ‏typecheck ו-format. ‏E2E: ‏`planner.spec.ts` ו-`guide-coverage.spec.ts` (14 עברו). התמונות של המדריך לא צולמו מחדש: אף תמונה לא מראה את החלקים שהשתנו (הטופס של Inflation, ‏Compare והאפקט של התרחיש).
- **מחוץ לסבב (לא תוקן, נרשם בבעיות ידועות):** ‏hypothesis מצא ב-`test_an_agent_at_a_cursor_is_the_agent_to_the_end_cut_there` ‏cursor (‏2026-11-11 01:00 UTC) שבו ל-sleeve יש נר אחד מה-start, ו-`backtest/runs.hold` קורא `spread[-2]` (‏IndexError, ‏500). ‏M4 ו-M5 נוגעים רק ב-planner, והבאג מופיע גם בלי AG5 (נבדק ב-worktree על `062179e`). סריקה של כל הטווח ברבעי שעה: החלון הוא שעה אחת מתוך 48 ימים, ולכן ב-12 הדוגמאות של ה-CI הסיכוי הוא בערך 1 % לריצה.
- **הבא:** ‏M6, ואז M7 (`docs/PHASE_M_PLAN.md`), או AG6 ו-AG7.

### 2026-12-04 — ‏AG6: מסנן meta-label על ההמלצות, מוצג בלבד (‏ADR 0097)
- **המסגרת:** נייר בלבד. המסנן רק מוסיף: שום מספר של ה-engine, אינדיקטור, ‏golden model, מודל שמור, יומן או hash של סוכן לא זז, וסוכן שנפתח לפני AG6 רץ כמו קודם. בלי תלות חדשה (numpy בלבד), ובלי boosting. לפני המימוש נענו שתי סדרות של שאלות אמריקאיות, והתשובות 92 עד 99 נרשמו ב-PHASE5_PLAN (`076bd13`; בכולן ההמלצה).
- **מה נבנה:**
  - **הרשומה המשותפת (`4c13044`):** ‏`record.walk_model` ו-`record_of` (ה-walk של AG5 כ-`ModelWalk`, והרשומה ממנו, עם אפשרות לשטח עסקאות), ו-`Background` (ה-thread וה-store של `Records`, משותף עם המסנן). ה-walk שומר עכשיו את העסקאות של כל ריצה (`SymbolRun.trades`, ‏`Held.trades`); שום מספר שחושב קודם לא השתנה.
  - **המודלים (`59084b3`, ‏`analysis/meta_models.py`):** רגרסיה לוגיסטית בייסיאנית על דרגות (‏rank) עם prior ‏L2, ו-GAM לוגיסטי עם 10 ‏B-splines מעוקבים, אילוץ sum-to-zero וקנס הפרשים שניים, ‏λ לכל feature. ‏IRLS (‏Newton עם חציית צעד), ‏Laplace ופלט מתון (‏MacKay). ה-λ בנקודת השבת של Fellner–Schall (ה-REML של PQL). הכלל: פחות מ-50 אירועים של המחלקה הקטנה → אין מסנן; ‏EPV מתחת ל-10 ליניארי, מ-10 ‏GAM, עם היסטרזיס (12 למעלה, מתחת ל-8 למטה); ‏feature שידוע בפחות מ-30 % נשאר בחוץ.
  - **המסנן (`30c6f34`, ‏`agent/meta_filter.py`):** ה-features בסגירה שלפני הכניסה, ה-label (תשואה נטו מעל 0), משקלי uniqueness, ‏refit בתחילת כל חלון וה-holdout על עסקאות שה-label שלהן ידוע H ברים לפני (‏purge ו-embargo), ‏take כש-$pW-(1-p)L>0$, עם ובלי, ה-null של 1,000 מסננים אקראיים (‏seed 0), ‏trials ב-`meta:<profile>` ל-Deflated Sharpe, ‏`Filters` ו-`meta_filters`, ‏`GET /api/recommendations/{profile}/filter`, ושורת `filter` בכרטיס.
  - **‏frontend (`abc68eb`):** ‏`FilterCard`, ‏`FeatureCurve`, השורה בכרטיס, ‏`heldLabel` ב-`EquityChart`, ‏`useBoardFilter`. במדריך: הסעיף "The meta-label filter" ב-`agents.md` עם תמונה חדשה (`agents-filter`), ‏`controls.json`, ‏`guideWalk`, ‏`guide-shots`; ‏`agents.spec.ts` בודק את הכרטיס ואת השורה. שאר התמונות של Agents צולמו שוב ויצאו זהות.
  - **תיקון (`4f2ed07`):** אין שורת filter בלוח של יום בעבר: ה-refit הנוכחי למד מעסקאות שנסגרו אחריו.
- **‏ponytail (‏full, ‏`8465498`):** ‏property ופרמטרים שלא היו בשימוש יצאו.
- **‏code-review (‏high, ‏`3fa9b45..HEAD`), חמישה ממצאים, כולם תוקנו (`0391fbc`):**
  1. מודל שנמחק ונשמר אחר באותו שם קיבל את המסנן (ואת הרשומה של AG5) של הקודם. עכשיו כל מסמך שומר טביעת אצבע של המודל השמור, ומסמך של מודל אחר מחושב מחדש. רשומת AG5 שנשמרה לפני כן נשארת כמו שהיא, כדי ששום מספר קיים לא יזוז.
  2. סימול בלי רשומה נרשם כ-trial עם Sharpe 0, וזה הזיז את ה-Deflated Sharpe. עכשיו הוא לא נרשם.
  3. השורה בכרטיס קראה את כל מסמך המסנן בכל כרטיס. עכשיו רק כשאין במטמון.
  4. ‏feature שרובו ערך אחד (headlines: 0) קיבל עקומה ריקה. עכשיו העקומה על הערכים השונים שלו.
  5. הלוח השמור של השירות קיבל `"filter": null` בכל כרטיס. עכשיו השדה לא נשמר, והמסמכים כמו לפני AG6.
  לכל אחד מ-1, 4 ו-5 יש בדיקה שנכשלת בלי התיקון.
- **‏simplify:** לא רץ. הכפילות היחידה היא שתי פונקציות עיצוב של שורה אחת (`fixed`, ‏`share`) שחוזרות ב-`EvaluationTab`, וזה לא שווה סבב.
- **בדיקות:** ‏`test_meta_models` (‏golden סקלרי ל-IRLS, ל-V ולצעד Fellner–Schall ב-`rtol=1e-9, atol=1e-12`; נקודת השבת; קו שתול נמצא; ‏U נמצא ב-GAM ולא בליניארי; הכלל עם היסטרזיס; ‏none→linear→gam על מדגמים גדלים; ‏hypothesis), ‏`test_meta_filter` (‏uniqueness ו-flat ביד; אין דליפה בין חלונות; עסקאות החלון לא מזיזות את הבחירה ואת λ; יתרון שתול עובר את ה-null ורעש לא; ‏`check_no_lookahead` על ה-features, ו-feature מהעתיד נתפס), ‏`test_recommendations`, ‏`test_leaderboard`, ‏`test_model_record`, ‏`test_accounts`. כל ה-backend (6845) עבר לפני ה-review, והאזורים שהשתנו אחריו; ‏vitest של `src/agents`; ‏lint, ‏typecheck ו-format; ‏E2E של `agents.spec.ts` ו-`guide-coverage.spec.ts`.
- **הבא:** ‏AG7 (‏Claude: הסבר לכל המלצה, וסקירה תקופתית שההשערות שלה הופכות ל-Ideas), ואחריו AG8. אחרי הסבב האחרון: כל רשימות הדמו יחד.

### 2026-12-04 — ‏AG7: ‏Claude כעוזר מחקר — Why לכל כרטיס וסקירה תקופתית (‏ADR 0098)
- **המסגרת:** נייר בלבד. ‏Claude רק מסביר וסוקר: הוא לא משנה סוכן רץ, חשבון, מודל שמור או כרטיס. הוא לא רואה את ה-holdout (‏ADR 0043), מפתח או `.env`. שום מספר קיים לא זז. בלי `ANTHROPIC_API_KEY` הכול עובד כמו קודם, ומופיעה הודעה ברורה. בלי תלות חדשה: המודל וה-effort עוברים דרך הבחירה הקיימת ב-`claude.py`. לפני המימוש נענו שאלות אמריקאיות, והתשובות 100 עד 117 נרשמו ב-PHASE5_PLAN.
- **מה נבנה:**
  - **‏backend (`bf1413a`):**
    - **ה-guard:** `claude.guard` רץ בכל קריאה ל-Claude, ולכן גם ב-C1 עד C3 וב-B7b. הוא בודק את כל מה שנשלח. מפתח (כל `SecretStr` של `Settings` או כל `sk-ant-…`) או הנתיב של ה-`.env` של האפליקציה עוצרים את הקריאה. בקריאות של AG7 עוצרים אותה גם כל נתיב `.env` וכל מפתח JSON שמזכיר את ה-holdout. התוצאה היא 500 `claude_guard`, ושום דבר לא נשלח.
    - **ה-placeholders:** ‏Claude כותב כל מספר כשם של עובדה בסוגריים מסולסלים (`{p_up}`). ספרה או שם לא מוכר נשלחים לתיקון פעם אחת, ואז נדחים (422).
    - **‏Why:** `POST`/`GET /api/recommendations/{profile}/why` (`app/api/why.py`). ‏Claude מקבל רק את העובדות של הכרטיס ואת שורת הכיול. הוא לא מקבל סימול, שם, תאריך, holdout או את שורת המסנן.
    - **סקירה:** `POST /api/reviews/{profile}` ו-`GET /api/reviews` (`app/api/reviews.py`). העובדות נשלחות לפי אותיות (`rec_a_…`, ‏`sym_b_…`): הרשומות קדימה של הפרופיל, מה ש-AG5 מדד, הדוח של AG3, הלוח והכיול שלו, וההשערות הקודמות.
    - **השערות:** כל השערה נבדקת כמשפחה (`family_of`), נשמרת כ-Idea (`source="review"`) ומתווספת למשפחות של הפרופיל (`add_families`). ה-run האחרון ממשיך מיד, או מחכה בתור של `Jobs` עד שה-run הנוכחי נגמר.
  - **‏frontend (`142ea1e`):**
    - הסעיף Why בכל כרטיס (`TicketWhy`).
    - הטאב הרביעי Reviews (`Reviews`, ‏`ReviewCard`, ‏`reviewText`).
    - `factText`/`filledText`: ממלאים את ה-placeholders בעיצוב של הכרטיס.
    - השורה של השערה ב-`IdeaCard`.
    - במדריך: ‏Why ו-Reviews ב-`agents.md` ו-`controls.json`. התמונות של Agents צולמו מחדש (`4bbed2a`).
- **‏ponytail (‏full, ‏`fe3b2db`):**
  - ה-guard הוא לולאה אחת.
  - `ReviewOut.facts` ו-`HypothesisOut.strategy` יצאו, כי ה-UI לא קרא אותם.
  - תוקן באג: ה-hit rate הוא שבר, ועכשיו הוא נשלח כאחוז.
  - ה-Reviews עושה polling גם כשהשערה מחכה בתור.
- **‏code-review (‏high, ‏`518df19..HEAD`): שמונה ממצאים, כולם תוקנו (`8f96be4`):**
  1. **השערה יכולה להיתקע בתור לנצח.** זה קורה כשה-run נגמר בין בדיקת "עסוק" להכנסה לתור. עכשיו `walk` בודק שוב אחרי ההכנסה. run מהתור שנכשל נרשם בלוג ומדלגים עליו, במקום שה-thread ימות.
  2. **‏Stop לא עצר.** ה-run הבא מהתור התחיל מיד, ואולי זה היה אותו פרופיל. עכשיו Stop מוריד גם את התור, ו-Run מריץ אותו אחר כך.
  3. **הסבר שמור הראה מספרים שלא תואמים לכרטיס.**
     - הסבר של נר זמני כבר לא נשמר.
     - הסבר שהעובדות שלו השתנו נבנה מחדש.
     - כששתי בקשות מגיעות יחד, נשמרת הראשונה. קודם השנייה נכשלה ב-409.
     - Explain מחכה לשורת הכיול.
     - הסבר מוצג עם היום שבו נעשה.
  4. **דוח AG3 שמור בצורה ישנה הפיל את כל הסקירה ב-500.** עכשיו הסקירה ממשיכה בלעדיו.
  5. **שגיאה או "explaining…" של כרטיס אחד הופיעו בכרטיס אחר.** עכשיו יש `key` לכל כרטיס.
  6. **ה-guard חסם כל אזכור של `.env`**, גם באסטרטגיה של המשתמש ("read from .env"). עכשיו כל קריאה חוסמת רק את הנתיב האמיתי של ה-`.env`. כל אזכור של `.env` נחסם רק ב-AG7, שם העובדות נבנות באפליקציה.
  7. **השערה שחיכתה בתור אחרי ה-run של הפרופיל שלה הוצגה כ-"Walking".** עכשיו היא מוצגת כ-"Waiting".
  8. **`Reviews.tsx` הכיל שני רכיבים**, בניגוד לכלל של קומפוננטה אחת לקובץ. `ReviewCard` עבר לקובץ משלו.
  לממצאים 1 עד 4, 6 ו-7 נוספו בדיקות.
- **‏simplify:** לא רץ. הכפילות היחידה היא תבנית קצרה של pending ו-error, שחוזרת ב-`TicketWhy` וב-`Reviews`. היא לא שווה הפשטה.
- **‏CI:** ה-Quality gates נכשלו בפעם הראשונה. הסיבה: ה-stores החדשים `explanations` ו-`reviews` לא היו ברשימה של `close_stores`. על Windows הקובץ `app.db` נשאר פתוח, ולכן `test_openapi_export` נכשל. תוקן, ו-`explanations` ו-`reviews` נסגרים עכשיו כמו כל store.
- **בדיקות:**
  - `test_why`: נשלחות רק העובדות, ההסבר נשמר, תיקון ודחייה, refusal ו-`max_tokens`, ‏Claude כבוי, ה-guard, ונר זמני או עובדות שהשתנו.
  - `test_reviews`: אותיות ו-Idea ומשפחה, סקירה שנייה ו-`since`, דוח ישן, ספרות, refusal, ‏Claude כבוי, השערה שרצה ונספרת כ-trials, התור, הפער ו-Stop.
  - בדיקות האזור (assistant, ‏ideas, ‏research, ‏leaderboard, ‏evaluation, ‏alpaca_safety, ‏guide), ‏ruff, ‏format ו-pyright.
  - ‏vitest של `src/agents`, ‏lint, ‏typecheck ו-prettier.
  - ‏E2E של `agents.spec.ts` ו-`guide-coverage.spec.ts`.
- **הבא:** ‏AG8, ואחריו כל רשימות הדמו יחד.
### 2026-12-04 — ‏Phase M: ‏M6, פרישה בשני שלבים (‏ADR 0099)
- **המסגרת:** לפני המימוש נשאלו 20 שאלות בעברית (7 עד 26), והתשובות נרשמו ב-`docs/PHASE_M_PLAN.md`. הכללים של המשיכות נקראו ב-gov.il ב-2026-12-04, וכל אחד נשמר עם המקור והתאריך ב-`vehicles.FACTS`. מה שלא אושר מסומן `verified=False`, מופיע על המסך, וברשימה ב"החלטות ובדיקות פתוחות". בלי לסמן את התיבה החדשה, שום מספר קיים לא זז (ה-baselines של ה-planner).
- **מה נבנה:**
  - **‏`withdraw.py`:** ה-lots נקראים מסכומים מצטברים (`Lots`), ולכן batch של מימושים רץ כמערכים. ‏`run_parts` מושך מכמה חלקים, כל חלק עם ה-lots, העמלות והמס לפי חודש שלו, ומכל חלק נמכר אותו שבר.
  - **‏`paths.py`:** ה-splice הוא תחילת החודש האחרון שכל הסדרות מכסות. מימוש הוא היסטוריה, היסטוריה ואחריה הגרלה, או הגרלה מלאה. ההגרלה היא block bootstrap, או מודל עם μ ו-σ שנאמדו או הוקלדו. אי-הוודאות של הממוצע היא בחירה: הזזה משותפת במרחב log, על stream משלה.
  - **‏`retire.py`:** השלב הראשון הוא `run_market` במחיר הסגירה, וכל כלי חיסכון לצידו. ביום המעבר כל חלופה נמסרת כחלקים עם ה-lots שלהם, ולכן אף רווח לא ממוסה פעמיים. ההון הוא ה-lot הוותיק של החשבון. קרן השתלמות משלמת את השיעור שהוקלד עד הנזילות, וקופת גמל את המס על הרווח הריאלי עד גיל 60.
  - **‏API:** ‏`/planner/withdraw/retire/study` ו-`/simulate` (‏`withdraw_retire.py`). כל מימוש מחזיר `drawn` ואת `drawn_share` ו-`source`, גם בקבצים. לכל כלי יש `sustainable` (כפתור נפרד). ההערות כוללות את מה שלא אומת. בקשה מעל מגבלת הזיכרון נדחית לפני ההגרלה.
  - **‏frontend:** ‏`PlannerWithdrawRetire` (הלידה, הגיל, ההון והשיעור לפני הנזילות), התוצאות "in shekels of the switch day", טבלת "Each vehicle alone, from the same deposits", קו מקווקו ועקומה שמתבהרת לפי החלק המוגרל, הערה על ריצה איטית, ותיבת אי-הוודאות.
  - **מדריך ולימוד:** דף "Retirement in two phases" (נוסחה, דוגמה מחושבת שנבדקת, מקורות ומגבלות), שורות ב-`planner.md` וב-`controls.json`, תמונה (`planner-retirement.png`) ו-E2E.
- **מהירות (נמדדה כאן):** ‏500 עולמות של 20 שנות הפקדה ו-20 שנות משיכה עם שלוש חלופות לוקחים בערך 36 שניות (49 עם הסכום הבר-קיימא של הכלים). ‏Study של תוכנית בת 40 שנה לוקח בערך 21 שניות. צוואר הבקבוק הוא `run_market` של השלב הראשון.
- **בקשת המשתמש באמצע הסבב: הערות קצרות יותר.** קודם ההערות של שני השלבים (`fbcfafd`). אחר כך, לבקשתו, נעשתה סקירה של כל הפרויקט בשלושה סוכנים: Research, ‏Agents ו-Markets (`34aa5d4`), ‏components (`a904838`), ‏Planner וה-`VEHICLE_NOTES` (`0e18153`). כל ניסוח שהבדיקות מצטטות נשאר כמו שהיה. בסקירה שלי החזרתי ארבעה משפטים שאיבדו מידע: "Play runs it from its first", ‏"Open a sector for its members.", ‏"a row not ranked on all of them", וההסבר של הגבולות 0 % ו-100 %.
- **‏ponytail (‏full):** ב-backend נמחקה העטיפה `retire()`, שרק בדיקה קראה לה (`b75afdb`). ב-frontend נמחקה פונקציית עזר עם שימוש אחד (`f682b83`). השאר כבר היה מינימלי.
- **‏code-review (‏high, ‏`7236c06^..HEAD`): שישה ממצאים, כולם תוקנו:**
  1. כלי החיסכון של טאב Market לא נשלחו עם שני השלבים, ולכן הטבלה של הכלים לא הופיעה (`8893f02`).
  2. תיבת אי-הוודאות נשלחה מסומנת גם כשהייתה מוסתרת (ממוצע מוקלד), וה-backend דחה את הבקשה (`0cc5b0a`).
  3. דירה עם שני השלבים: ה-backend דוחה אותה, אבל החלק של הדירה נשאר על המסך וגרם לשגיאה. עכשיו הוא מוסתר, ואף ריצה (‏Run, ‏Run history, ‏Simulate) לא שולחת אותו (`577b0db`). הוא מוסתר בלי להיות מוסר מה-DOM, ולכן ה-fold שלו שומר על מצבו כשמבטלים את התיבה (`8efd187`; ‏guide-coverage תפס את זה).
  4. שיעור של 100 % לפני הנזילות הגיע למנוע. עכשיו הוא חייב להיות מתחת ל-100 ב-API, בטופס וב-store (`0cc5b0a`).
  5. "Find each vehicle’s sustainable amount" בנה את הבקשה מהקלטים של עכשיו, ולא מאלה שהתוצאות רצו איתם. עכשיו הכפתור מופיע רק כל עוד הקלטים לא השתנו (`577b0db`).
  6. חסר ADR: נכתב ADR 0099 (`ba959fa`).
  לממצאים 3 ו-5 יש בדיקה שנכשלת לפני התיקון.
- **‏simplify:** לא רץ. אחרי ה-ponytail והתיקונים לא נשארה כפילות ששווה להסיר.
- **ריצת הלילה של E2E על Windows (‏`54d998c`, ‏2026-12-04): אדומה, ולא בגלל M6.** ‏`guide-coverage` נכשל בהליכה: בניסיון הראשון "Long-term account" לא הופיע תוך 20 שניות (התחלת החשבון איטית על Windows). ב-retry, ‏`getByLabel('Symbols')` מצא גם טבלה שנשארה מהניסיון הראשון ("Symbols of …"). תוקן ב-`guideWalk.ts`: ‏60 שניות, ו-`exact`. גם `workspace.spec.ts` היה flaky (ציור רביעי ב-NVDA), ועבר ב-retry.
- **‏`main` היה אדום מ-AG8 (‏`3727f9c`, ה-session המקבילה):** שני דברים. ה-OpenAPI לא נוצר מחדש, ובו גם ה-`exclusiveMaximum` של `early_pct` שלי. בנוסף, ‏`DELETE /api/agents` דוחה עכשיו חשבון חי (409), וה-`removeModel` של ה-E2E נכשל. בגלל זה המודל לא נמחק, ונכשלו ‏agents.spec, ‏guide-coverage ו-strategy.spec (שקיבל v2 במקום v1). תוקן ב-`e9dc679` (‏gen-api, ובדיקת ה-seam מתירה את ה-`_setup` של שני השלבים, כמו את `_simulate`) וב-`ed96544` (‏`removeModel` מדלג על חשבון שנשמר).
- **בדיקות:**
  - **backend מלא:** ‏6992 עברו ו-7 נכשלו:
    - ה-flaky הידוע של `test_agents`.
    - שתי בדיקות שתוקנו ב-`e9dc679`.
    - ארבע שנבעו מהמיזוג שנכנס באמצע הריצה, ועברו בהרצה חוזרת.
  - **כלים:** ‏pyright, ‏ruff ו-format נקיים.
  - **frontend:** כל vitest ‏(1496), ‏lint, ‏typecheck ו-format.
  - **E2E:** ‏planner.spec ‏(14), ‏guide-coverage, ‏agents.spec ו-strategy.spec.
  - **תמונות המדריך:** צולמו מחדש. נשמרו 12 שהשתנו באמת; השאר היו רעש של שעון ורינדור, ולא נשמרו.
- **הבא:** ‏M7 (`docs/PHASE_M_PLAN.md`), או AG8.
### 2026-12-04 — ‏Phase M: ‏M7, סקירה של Phase M ודף הריבית הריאלית
- **הבקשה:** לממש את M7 בלי שאלות; בכל החלטה נבחרה האפשרות המומלצת.
- **מה נעשה:**
  - **דף לימוד חדש:** `docs/indicators/real-rate.md` (‏"The real rate, and what was known when"). הדוגמה נעולה ב-`test_learn_examples.py::test_real_rate_example` מול `app.macro.derived.real_rate`. יש קישור מ-Israel over time, מהמדריך (‏markets) ומה-glossary.
  - **הסקירה:** `docs/PHASE_M_REVIEW.md` כוללת טבלה של כל עיקרון, הבדיקה שאוכפת אותו ואיפה הוא יכול להישבר. בנוסף: מה תוקן, ושש החלטות פתוחות למשתמש.
  - **תיקון numpy:** ב-`published()` מתווסף עכשיו `np.timedelta64(1, "M")` במקום `1`, שיהפוך לשגיאה בגרסה הבאה של numpy. אף ערך לא זז.
  - **ביקורת המסמכים מול הקוד:** בדפי הלימוד ובמדריך של Phase M נבדקו כל המספרים, ברירות המחדל, הכללים ושמות הכפתורים. תוקנו:
    - ‏Newton במקום חציה ב-`cost-basis.md`.
    - הקריאה של הכלכלן הראשי ב-`savings-vehicles.md`.
    - חוזר 22/2002 מסומן כלא מאומת, גם על המסך.
    - ההצעה של ₪200,000 נאמרת כמחוץ ל-`FACTS`.
    - ארבעה שמות כפתורים יושרו לשמות ב-UI.
- **‏Pipeline:**
  - **‏ponytail:** הקוד של הסבב מינימלי (שורה ב-frontend, דף, טסט), ולכן אין מה לקצץ.
  - **‏code-review (‏high) על `73f4145..HEAD`:** שישה ממצאים, וכולם תוקנו:
    - השורה בכרטיס טענה שכל ערך משתמש רק במה שפורסם, אבל גרפי המדד מתוארכים לפי החודש. השורה צומצמה לריבית הריאלית, ומוצגת רק כשיש נתונים.
    - הדף טען שה-Planner עוקב אחרי ההיסטוריה באותו כלל. הוא מתארך לפי החודש, וכך זה כתוב עכשיו.
    - הפער מ-Fisher מגיע ל-0.196 נקודה ב-2022, ולכן "פחות מ-0.1" שונה ל-"פחות מ-0.2".
    - טווח האינפלציה מאז 1994 שונה מ-"−1 עד 15" ל-"−3 עד 15".
    - "By the law" נכתב בשם המלא שלו.
    - צילום הכרטיס צולם מחדש.
  - **‏simplify:** לא הורץ, כי אין כפילות או מורכבות שכדאי להסיר.
- **בדיקות:**
  - ‏backend: ‏learn, ‏guide, ‏macro ו-seam: ‏319 עברו.
  - ‏frontend: ‏vitest של markets ו-planner, ‏lint, ‏typecheck ו-format: נקי.
  - ‏guide-shots: כל 9 התרחישים עברו.
- **הבא:** ‏Phase M גמור. נשארו ההחלטות הפתוחות של הסקירה, והדמו של כל הסבבים בבת אחת.

### 2026-12-04 — ‏AG8: דפי לימוד, קריאת המדריך וסקירה של Phase 5 (‏ADR 0100), וסקירת UX
- **המסגרת:** לפני המימוש נשאלו 12 שאלות (118 עד 129), והתשובות נרשמו ב-`docs/PHASE5_PLAN.md`.
- **מה נעשה:**
  - **חמישה דפי מושגים** ב-`docs/indicators/`: ‏paper-trading, ‏reading-a-recommendation, ‏backtest-vs-live, ‏risk-limits, ‏meta-labeling. הם רשומים ב-`CONCEPT_PAGES`, ומקושרים מהמדריך, מאינדקס ה-Learn ומ-Ctrl+K. ‏`test_learn_pages.py` מקבל עכשיו גם קישורי `learn:guide-<chapter>`.
  - **המדריך:** סעיף "Running the live accounts" ב-`agents.md`, שאלות חדשות ב-FAQ, מונחי Phase 5 בשני ה-glossaries, ורשומת הקריאה ב-`docs/GUIDE_PLAN.md`.
  - **הסקירה** (`docs/PHASE5_REVIEW.md`): טבלה של כל עיקרון, הבדיקות שאוכפות אותו ואיפה הוא יכול להישבר. תשעה תיקונים, כל אחד עם בדיקה:
    - רשומת forward מתחילה אחרי הנתונים של המודלים (`evaluate.forward_from`).
    - עקומות ה-spread נקפאות ב-hash (`FrozenSpread`). ה-hash של agent ישן לא השתנה.
    - ‏`DELETE /api/agents/{id}` מסרב (409) לחשבון שלא הוצא לגמלאות (retired).
    - נוספה בדיקה ל-`meta_filter.rows_of`.
    - ה-pin של ה-hash מכסה עכשיו גם אסטרטגיית Python.
    - הסימון In-sample מוצג בכותרת של ה-agent.
    - הכפתור Explain נשאר גם אחרי שנשמר הסבר.
    - הטאב Reconciliation מנוסח לפי סוג ה-agent.
    - מסמכים שלא תאמו את הקוד.
  - **‏ADR 0100.** ‏ROADMAP: ‏Phase 5 גמור. ‏README עודכן.
- **‏Pipeline:**
  - **‏ponytail:** אין מה לקצץ.
  - **‏code-review (‏high):** שישה ממצאים, וכולם תוקנו:
    - ה-view של חשבון חי רץ על טבלת ה-spread של היום.
    - סימבול בלי טבלה לא שילם spread לעולם (Open 10).
    - עסקאות ותחזיות של sleeve נחתכו לפי האסטרטגיה האחרונה ולא לפי שלו.
    - ‏DELETE בדק את כל ההגדרה ולא רק את החשבון.
    - בדיקה שבדקה לפני שמצב Claude היה ידוע.
    - הערה שציינה commit שגוי.
  - **‏simplify:** לא הורץ, כי אין כפילות.
- **‏CI:**
  - ‏`openapi.json` לא היה עדכני: נוצר מחדש.
  - ה-cleanup של ה-E2E קיבל 409 על מחיקת חשבון: עכשיו הוא מוציא את החשבון לגמלאות לפני המחיקה (`removeModel`).
  - מוזג עם M6 ו-M7 מ-session מקביל (ADR 0099 נלקח שם, ולכן של AG8 הוא 0100).
- **דמו:** רשימה אחת מאוחדת לכל הסבבים (‏AG0 עד AG8, ‏M0 עד M7, ‏UG6 ו-UG7), לפי סדר המסכים, ו-122 צעדים מסומנים לפי הסבב.
- **סקירת UX:**
  - נבדקה ב-5 רוחבים ובשתי ערכות.
  - הממצאים, ההמלצות והסבבים UX0 עד UX13 (עם מודל מומלץ לכל סבב) ב-`docs/UX_PLAN.md`, ו-Phase UX ב-ROADMAP.
  - הלוגו של TradingView: הרישיון מאפשר `attributionLogo: false` אם הייחוס והקישור מוצגים במקום אחר (Settings › About). זה דורש החלטה של המשתמש, שינוי של CLAUDE.md §7 ו-ADR שמחליף את ADR 0002.
- **הבא:** תשובות המשתמש לשש השאלות של `docs/UX_PLAN.md`, ואז UX0 ו-UX1. הדמו של כל הסבבים בבת אחת.

### 2026-12-04 — ‏UX0 (תיקונים מהירים והלוגו, ‏ADR 0101) ו-UX1 (מספרים שלמים בשדות)
- **המסגרת:** לבקשת המשתמש, שני סבבים ב-session אחד. לפני המימוש נשאלו ארבע שאלות (הלוגו, המטבע של שדות הכסף, פסיקים בזמן ההקלדה, Calendar), והתשובות נרשמו ב-`docs/UX_PLAN.md` ("Answers").
- **‏UX0:**
  - ה-legend של pane:
    - ב-`ChartEngine` ה-ResizeObserver מסתכל גם על ה-container, כך ש-pane שזז בלי לשנות גודל מעדכן את ה-legend שלו;
    - ה-legends נחתכים בתוך שכבה עם `overflow: hidden`;
    - בדיקה: "moves a pane legend when the chart shrinks".
  - תמונות ה-Learn ברוחב ה-drawer.
  - הריווח של Reviews.
  - ‏Planner מתחת ל-900px: התוצאות מתחת לטופס.
  - ה-Toast:
    - עבר למעטפת של App (`position: fixed`, ‏z-index 70), ולכן מופיע מעל כל מסך;
    - הוא קורא ל-`shown` כשהוא באמת על המסך, ובלשונית מוסתרת הוא מחכה ל-`visibilitychange`;
    - הערת חשבון נרשמת כנקראה (`writeSeen`) רק אז, או כשנשלחה התראת דפדפן.
  - ‏Calendar נשאר מעומעם ויוצא מסדר ה-Tab. ה-"Coming in…" שלו הוא `aria-description`.
  - ה-sparklines בצבע ניטרלי.
- **הלוגו (‏ADR 0101, מחליף את השורה של ADR 0002):**
  - `attributionLogo: false`.
  - ההודעה והקישור נמצאים בשלושה מקומות:
    - ‏Settings › About (`AboutSettings.tsx`, ‏`attribution.ts`);
    - הקישור "Charts by TradingView" בשורה התחתונה (מוסתר כשהשורה צרה מ-960px);
    - קובץ `NOTICE` בשורש.
  - ‏`CLAUDE.md` §7, ‏README, ‏`.ux-profile.md` ופרק הגרף במדריך עודכנו.
- **‏UX1:**
  - ל-`NumberInput` יש `kind` (‏money, ‏price, ‏percent, ‏count):
    - הוא קובע `--number-width` לפי הערך הרחב ביותר של הסוג (`kindWidth`);
    - כל מספר מיושר לימין ובלי spinner;
    - ערך רחב מהשדה מוצג מקובץ, עם הספרות המובילות ו-ellipsis, והערך המלא ב-title. אין יותר נפילה שקטה לספרות בלי פסיקים;
    - המדידה חוזרת ב-ResizeObserver.
  - ‏`kind="money"` הוגדר על כל שדה כסף: ה-sidebar, ה-Planner וה-Agents.
  - נמחקו ה-72px של ForecastPanel וה-120px של Agents. גם ה-`f.input` הישנים של שדות הטקסט הוסרו.
  - בטבלאות ה-Planner (`table-layout: fixed`) השדה לוקח את רוחב העמודה, כדי שלא ייכנס לעמודה הבאה.
  - מחיר הציור מעוגל ל-tick, והמחיר השמור לא משתנה.
  - לתאריכים של Agents יש תוויות גלויות. ‏DateField ממלא את העמודה.
  - ‏E2E חדש, `number-fields.spec.ts`: ב-1280 וב-1440, הערך 10,000,000 שלם בכל שדה כסף (26 שדות), בלי title ובלי חפיפה לעמודה הבאה.
- **ניקוי:**
  - ‏ponytail קיצץ שלושה דברים:
    - העטיפה `priceField`;
    - ברירת מחדל כפולה של `kind`;
    - קריאה כפולה ל-`shown`.
  - ‏code-review ‏high מצא שבעה ממצאים. חמישה תוקנו:
    - ספרות חתוכות שנראו כמספר אחר;
    - `f.input` מיותם;
    - מדידה שלא מתעדכנת ב-resize;
    - toast בלשונית מוסתרת;
    - ה-Calendar לקורא מסך.
  - בבדיקה של ממצא ה-min-width נמצאו גם החפיפה בטבלאות ה-Planner והגלילה לרוחב שהקישור בשורה התחתונה יצר ב-850px, ושתיהן תוקנו. שני ממצאים נשארו בכוונה ("בעיות ידועות").
  - ‏simplify לא רץ: אחרי ponytail לא נשארה כפילות או מורכבות שכדאי להוריד.
- **בדיקות:**
  - ‏vitest של components, ‏api, ‏planner ו-agents: 967 עברו;
  - ‏eslint, ‏typecheck ו-prettier נקיים;
  - ‏`test_guide.py`;
  - ‏E2E של המסכים שהשתנו;
  - צילומי המדריך צולמו מחדש.
- **הבא:** ‏UX2.

### 2026-12-04 — ‏Phase M: ‏M8, ההחלטות של המשתמש וריצות ארוכות ברקע (‏ADR 0102)
- **מה:** המשתמש החליט על 14 שאלות פתוחות מ-M4 עד M7 (הרשימה ב"החלטות ובדיקות פתוחות"), וביקש פס התקדמות עם אחוזים לפעולות ארוכות.
- **‏backend:**
  - ‏`retire.py`: ‏`Terms.annuity` ו-`retirement_age` (כלל 3 השנים).
  - ‏`withdraw_retire.py`: ‏`provident` ו-`retirement_age` בבקשה.
  - ‏`planner.py` ו-`withdraw_retire.py`: המדד של התקרות הוא המדד של התוכנית, מוארך אחורה ל-1 בינואר.
  - ‏`derived.py`: ‏Fisher.
  - ‏`app/api/jobs.py` חדש: ג'וב אחד לכל סוג (Withdraw, ‏Compare), ‏`tick` עם משקלים שנמדדו, זמן שנותר מ-3 %, ‏`DELETE` לעצירה ו-409 `job_cancelled`.
- **‏frontend:** ‏`api/jobs.ts` (‏`runJob`, ‏poll כל 400 ms) ו-`PlannerProgress.tsx`. השדות החדשים ב-Withdraw.
- **‏CI:** ה-job ‏`nightly-issue` פותח issue כשריצת הלילה נכשלת.
- **מהירות:** פרופיילינג הראה שה-search איננו צוואר הבקבוק אלא `run_market` של כל עולם (שני שלבים: 5 עד 17 שניות; ‏Compare ב-1000 עולמות: כ-6 שניות). לכן לא נכתב מחדש, והאפשרויות נרשמו בהחלטה 11.
- **‏pipeline:**
  - **‏ponytail:** הוסרו השדה `seconds` ו-`POLL_MS` הפרטי.
  - **‏code-review (‏high):** שבעה ממצאים, וכולם תוקנו:
    - התקרות במסלול אינפלציה אקראי השתמשו בהגרלה שנייה. עכשיו הן משתמשות במסלול של התוכנית.
    - ‏Compare ו-Withdraw חלקו ג'וב אחד והרגו זה את זה. עכשיו יש ג'וב לכל סוג.
    - כשל של Compare השאיר את הג'וב רץ. עכשיו הוא מבוטל.
    - ‏Cancel לפני שה-POST ענה, או כשהסטטוס האחרון מגיע, לא נקלט. בנוסף היו listeners שלא נוקו.
    - ‏`stop_all` חיכה רק לג'וב האחרון. עכשיו הוא מחכה לכל ה-threads.
    - ריצה שנעצרה החזירה שגיאה כללית. עכשיו יש קוד `job_cancelled`.
    - שני צילומי מסך צולמו מחדש.
  - **‏simplify:** לא הורץ, כי אין כפילות ששווה להסיר.
- **בנוסף:** תוקן הבאג של `backtest/runs.hold` עם נר אחד (‏`spread[-2]`), שהיה קיים מלפני הסבב ונמצא ב-hypothesis. נוסף `@example`.
- **‏CI אדום על `a74c6ad`, תוקן:** ‏`test_reviews` נכשל פעם אחת מתוך שתי ריצות. שתי ביקורות באותה שנייה מוינו לפי הסיומת האקראית של השם (‏AG7, מלפני הסבב). עכשיו הן ממוינות לפי `since` כשהזמן שווה, ויש טסט שנכשל בלי התיקון.
- **בדיקות:** הסטטוס בסוף הסבב נמצא בסיכום ה-session ובריצת ה-CI.
- **הבא:** ‏Phase M גמור. ‏UX2 בתור של Phase UX.

### 2026-12-04 — ‏UX2 (יחידות, ולידציה ותוויות) ו-UX3 (רכיבים משותפים ופרופיל אחד), ‏ADR 0103
- **המסגרת:** שני סבבים ב-session אחד, לבקשת המשתמש. לפני המימוש נשאלו ארבע שאלות, והתשובות נרשמו ב-`docs/UX_PLAN.md` ("Answers"):
  - ‏Q4: התוויות מעל השדה;
  - פרופיל אחד משותף לארבעת הבוררים, וטאב Strategy מזין אותו;
  - רצועה היא radiogroup עם חיצים;
  - ‏danger מלא רק בחלון אישור.
- **‏UX2:**
  - ל-`NumberField`, ל-`PlannerNumber` ול-`NumberInput` יש `unit` מפורש בתוך השדה:
    - בכל שדות ה-Planner ושדות ה-bps;
    - שדות הכסף של הגרף במטבע של הסימול (`useChartCurrency`): ‏Backtest Capital, ‏Risk Position, ‏Trade plan Account;
    - ‏$ ב-Capital של Recommendations וב-New paper agent, ו-₪ ב-Amount.
  - אין יותר קריאה של היחידה מהתווית.
  - ולידציה אחת, כמו ב-DateField:
    - ערך שנדחה נשאר כפי שהוקלד, עם `aria-invalid` והשגיאה מתחת לשדה (`aria-describedby`) עד שמתקנים;
    - ‏Escape מחזיר את הערך הקודם.
  - `min` כולל, ו-`above` הוא הגבול הלא-כולל. ה-`min={-1e-9}` הוסרו, והגבולות עצמם לא השתנו.
  - תוויות מעל השדות (‏inline רק בשורת כלים).
  - השדות של Agents בעיצוב השדה.
  - ‏12 שדות `type="number"` גולמיים הפכו ל-`NumberInput` עם `kind`.
  - ‏Time ו-Month הם `PatternField` (‏HH:MM ו-MM/YYYY, ‏24 שעות).
- **‏UX3:**
  - ב-`components/` נוספו `Button`, ‏`SegmentedControl`, ‏`Badge`, ‏`Kpi`, ‏`Notice`, ‏`ClaudeOff` ו-`EmptyState`. לכל אחד יש בדיקות יחידה ו-axe בשתי הערכות (`primitives.test.tsx`, `test/axe.ts`).
  - כל המסכים עברו לרכיבים האלה:
    - כפתור ראשי מלא אחד לכל מסך, ו-danger עם מסגרת;
    - כל רצועת בחירה היא radiogroup (Movers, ‏Returns, ‏Range, ‏Weights, ‏Weighting, ‏Source, ‏Interval);
    - תגים ו-KPI אחידים.
  - פרופיל אחד משותף (`store/profileStore.ts`, ‏`chartlab.profile`): ‏`ProfilePicker` בסדר Day → Long-term בטאב Strategy, ב-Leaderboard, ב-Recommendations וב-Reviews.
  - ‏Claude כבוי: `ClaudeOff` אחד לכל פאנל, עם קישור לסעיף המפתחות במדריך.
  - מסכים ריקים ב-Agents עם כפתור שעושה את הפעולה:
    - "Start an account" ו-"Start a portfolio";
    - "Open the leaderboard";
    - "Review the … profile".
- **ניקוי:**
  - ‏ponytail הוריד מ-`SegmentedControl` את `size`, `name` ו-`disabled`, את ה-tone ‏`accent` מ-`Badge`, ואת `tone` ו-`role` מ-`Notice`.
  - ‏code-review ‏high על `f0c64f2..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
    1. פעולות מחוץ לטופס רצו על הערך הישן כשהשדה הראה ערך שנדחה. עכשיו `data-refused` ו-`heldBy`.
    2. טקסט שנדחה נשאר כשהערך השתנה מבחוץ. עכשיו הוא מתאפס ב-NumberField, ב-PatternField, ב-DateField וב-PlannerNumber.
    3. החיצים בבורר הפרופיל החליפו מיד ומחקו טיוטה. עכשיו `manual`.
    4. ריקון של שדה אופציונלי לא ניקה את השגיאה.
    5. ה-mask הוסיף "/" או ":" גם אחרי חודש או שעה לא תקינים.
    6. בלי ערך נבחר, החיצים קפצו לא נכון.
    7. JSDoc במקום הלא נכון.
    8. `aria-describedby` דרס את זה של הקורא.
    9. לשדה הערך ב-OperandPicker לא היה שם.
  - ב-E2E תוקנו גם `aria-label` על div ריק ב-LeaderboardClaude ושני specs.
  - ‏simplify לא רץ: אחרי ponytail נשארה רק תבנית האיפוס הקצרה (חמש שורות) בשלושה שדות, ו-PlannerNumber שונה ממנה. אין כפילות ששווה hook משותף.
- **בדיקות:**
  - ‏vitest של components, ‏planner ו-agents: 904 עברו;
  - ‏eslint, ‏typecheck ו-prettier נקיים;
  - ‏E2E של המסכים שהשתנו (‏a11y, ‏agents, ‏markets, ‏sectors, ‏guide-coverage, ‏number-fields, ‏strategy, ‏planner, ‏smoke);
  - צילומי המדריך צולמו מחדש.
- **הבא:** ‏UX4 (פורמט מספרים, תאריכים וצבעי P&L).

### 2026-12-05 — ‏Phase ES: ‏ES0, כללי המס של הטבות העובדים ממקורות משניים (‏ADR 0104)
- **המסגרת:** לפני המימוש נשאלו תשע שאלות בשלוש קבוצות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, ES0)"):
  - ‏15 כללים;
  - כלל שנשען על כלל רשמי מ-M4 או M5 מפנה אליו ב-`see`, ולא מועתק;
  - ‏dataclass חדש ורזה, ו-`verified` הוא שדה חובה;
  - קבועים קטנים בלבד, והטבלאות עוברות ל-ES1;
  - מחזיק של 10 % ומעלה מחוץ לתחום;
  - במכירה מוקדמת כל הרווח הוא הכנסת עבודה;
  - חלק העבודה מתורגם לפי שער יום המכירה;
  - מקור משויך לכלל רק כשהכותרת שלו תומכת בו;
  - דפי הלימוד כקבצים בלבד, ורק backend.
- **מה נבנה:**
  - `backend/app/planner/equity_rules.py`: ‏`EquityRule` (‏`id`, ‏`rule`, ‏`sources`, ‏`verified` בלי ברירת מחדל, ‏`choice`, ‏`see`, ‏`read`) ו-`Source`.
  - ‏15 הכללים (‏`RULES`), כולם `verified=False`.
  - הקבועים `CAPITAL_RATE`, ‏`TOP_RATE`, ‏`HOLDING_MONTHS`, ‏`REFERENCE_DAYS` וקבועי מס היסף.
  - הבדיקה `tests/unit/planner/test_equity_rules.py`. היא נכשלת על כלל בלי `verified` או בלי מקור, על `see` שלא מצביע על כלל רשמי מאומת, ועל קבוע שלא תואם לטקסט של הכלל שלו או לכלל הרשמי.
  - שלדי דפי הלימוד `espp`, ‏`rsu` ו-`section-102` ב-`docs/indicators` (לא רשומים ב-`CONCEPT_PAGES`).
  - ‏ADR 0104.
- **ניקוי:**
  - ‏ponytail מחק את חמשת קבועי §423 ואת `SUBSTANTIAL_HOLDER_RATE`, כי אף סבב לא צריך אותם עדיין. המספרים נשארו בטקסט של הכללים.
  - ‏code-review ‏high על `bad7fd7..HEAD` מצא עשרה ממצאים (שלושה חשובים), וכולם תוקנו:
    1. חלק העבודה יכול היה לצאת שלילי. עכשיו $\max(W_0 - E, 0)$.
    2. הפסד במכירה מוקדמת נספר כהכנסת עבודה. עכשיו הוא הפסד הון.
    3. הקיזוז של `capital_loss` לא תאם את `capital_gains.set_off`. עכשיו הוא כולל דיבידנדים וריבית של אותה שנה, עד 25 %.
    4. בדיקת הקבועים לא תפסה ערך שגוי. עכשיו היא בודקת ביטויים שלמים, וגם מול הכלל הרשמי.
    5. הניסוח של מס היסף: ה-2 % חלים רק על החלק ההוני.
    6. בדף section-102 חסרו `us_423` וסימוני בחירה, והיה בו ערך ייחוס סותר ל-ESPP.
    7. ל-$L$ בדף espp לא הייתה שורה בטבלת הסמלים.
    8. ‏`us_423` מצוטט מה-U.S. Code, מקור ראשי שלא נפתח, ועכשיו זה כתוב במסמכים.
    9. כתובת URL עם עברית בקוד קודדה ל-ASCII.
    10. ה-docstring וה-ADR אמרו "לא מועתק", אף שמספרים כן חוזרים. עכשיו הם נבדקים מול הכלל הרשמי.
  - ‏simplify לא רץ: הסבב הוא בעיקר נתונים, ואין כפילות או מורכבות להסיר.
- **בדיקות:**
  - ‏`tests/unit/planner`, ‏`test_learn_pages` ו-`tests/api/test_learn.py`: ‏800 עברו;
  - ‏ruff, ‏format ו-pyright נקיים על כל ה-backend.
- **הבא:** ‏ES1 (מנוע מס הכנסה: מדרגות לפי שנים, נקודות זיכוי, מס יסף, ביטוח לאומי ובריאות). שאלה פתוחה ל-ES1: איך מצמידים את המדרגות אחרי ההקפאה (2028 ואילך).

### 2026-12-05 — ‏UX4 (מספרים, תאריכים וצבע) ו-UX5 (דפים ומעטפת), ‏ADR 0105
- **המסגרת:** שני סבבים ב-session אחד, לבקשת המשתמש. לפני המימוש נשאלו כל השאלות, והתשובות נרשמו ב-`docs/UX_PLAN.md`:
  - בדיוק 2 ספרות לכל סוג עשרוני, וכסף תמיד 2;
  - מחיר לפי ה-tick, גם על הציר;
  - ‏bps עם 2, ‏stat ו-fx עם 3, וחריג כמות רק לקריפטו;
  - ירוק/אדום תמיד עם סימן, ואפס בצבע הטקסט;
  - הטקסט של ה-backend מתוקן במקור;
  - דפים נשארים mounted ומוסתרים;
  - מינוס אמיתי "−";
  - ‏Alt+Shift+1–5;
  - ‏Research נקרא Sectors.
  הכלל הקבוע נרשם ב-CLAUDE.md §5, ב-UX_PLAN §3, ב-DEF_PLAN וב-ADR 0105.
- **‏UX4:**
  - `format(value, kind)` אחד (`components/formatNumber.ts`, טבלת `DIGITS`). כ-195 קריאות `toFixed` ו-20 helpers מקומיים עברו אליו.
  - ‏ESLint נכשל על `toFixed`, ‏`toLocaleString`, ‏`Intl.NumberFormat` ו-fraction digits מחוץ למודול. ‏`e2e/digits.spec.ts` נכשל על ערך עם יותר מ-2 ספרות מחוץ ל-`[data-digits]`.
  - ב-backend: `app.display.fmt` עם אותה טבלה.
  - `formatDay` בכל מקום.
  - צבעי P&L ב-Kpi (`tone`) ובתאי טבלה (`data-dir`).
  - מתאם בכחול/כתום.
  - ה-heatmap עם גוון של 10% עד 40%, ולא נחתך ב-1280×800.
  - ערכי ה-legend בצבע הטקסט, עם swatch.
- **‏UX5:**
  - `PageHeader` בכל תצוגה, ושמות ב-View switch.
  - דפים מוסתרים ב-`<Activity>`: הם שומרים state, ה-polling נעצר, ומה שישן נטען מחדש כשחוזרים (`activityPolling.test.tsx`).
  - רוחב מלא.
  - ה-palette ו-`?` בכל תצוגה, ו-Alt+Shift+1–5.
  - כפתור Settings, ותצוגה מקדימה לנושאים.
  - נקודת ה-API בסרגל העליון.
  - `RootErrorBoundary` עם Try again.
  - המדריך, `controls.json` והצילומים עודכנו.
- **מה מוצג עכשיו עם פחות ספרות** (החלטת המשתמש; הערך המלא נשמר בחישוב, ביצוא וב-golden):
  - דיבידנד 0.2375 מוצג 0.24;
  - יחס 0.618 מוצג 0.62;
  - "Independent terms, about 2.46" (היה 2.5);
  - דרגות ואחוזונים 0–100 הם count.
- **ניקוי:**
  - ‏ponytail (`91ffdd9`):
    - הוסרו האייקונים של ה-View switch וה-props שלהם;
    - `pct0` אוחד עם `pct2`;
    - `formatStats.whole` נקרא `money`.
  - ‏code-review ‏high על `bad7fd7..HEAD` מצא תשעה ממצאים, וכולם תוקנו:
    1. `fmt` נפל על ערך גדול (1e30, ‏InvalidOperation). עכשיו הוא רץ ב-context רחב, ויש בדיקה.
    2. יחידות קריפטו עברו ל-2 ספרות. עכשיו `quantity` עם 4 ספרות משמעותיות: ב-`unitsText`, וב-`fmt` של ה-backend (`describe` של הסוכן). מניות מעוגלות ליחידות שלמות ב-engine, כך שרק קריפטו שברי.
    3. ‏rescale ב-reconcile הוצג "1.00". עכשיו הוא מוצג כשינוי באחוזים, או "less than 0.01%".
    4. ‏close provisional ו-final יצאו זהים ב-2 ספרות. עכשיו מוצגות כמה ספרות שצריך כדי להבדיל ביניהם.
    5. ה-pane של אינדיקטור ביחידות מחיר (MACD, ‏ATR) קיבל 2 ספרות על סימול עם tick עדין. עכשיו `paneDecimals`: אוסילטור חסום מקבל 2, ויחידות מחיר מקבלות max(2, tick), גם ב-legend.
    6. פקודות גרף ב-palette מתצוגה אחרת פעלו על גרף מוסתר. עכשיו הן עוברות קודם לגרף.
    7. ‏break-even זעיר ב-Research הוצג "0.00%". עכשיו "less than 0.01%".
    8. ‏Brier בסקירות של Claude הוצג עם 2 ספרות. עכשיו `stat`, כלומר 3.
    9. רווח לפני `%` ("80 %", "95 %") בטקסטים. הוסר בכל המסכים וב-backend, וה-`schema.ts` נוצר מחדש. דפי ה-learn ב-`docs/` לא שונו.
  - ‏simplify לא רץ. אחרי ponytail ה-diff הוא בעיקר מעבר מכני ל-`format`, ואין כפילות ששווה הפשטה (שתי שורות "less than 0.01%" ב-backend בשני מודולים).
- **תיקונים שעלו ב-E2E:**
  - הסרגל העליון חרג ב-1000px: השמות ב-View switch ונקודת ה-API לוקחים מקום. מתחת ל-1120 ה-View switch צפוף יותר ושם ה-layout מתקצר. תפריט Chart grid נפתח שמאלה.
  - ה-walk של guide-coverage השאיר את Agents על Reviews, והטאב נשמר עכשיו. ה-walk בוחר Recommendations.
  - ציפיות ישנות ב-specs עודכנו לפורמט החדש: ‏planner, ‏indicators, ‏news, ‏markets ו-synthetic.
- **בדיקות:**
  - ה-backend המלא;
  - ‏vitest מלא (1580);
  - ‏eslint, ‏typecheck ו-prettier נקיים;
  - ‏E2E: הריצה המלאה ואחריה ה-specs שתוקנו, כולל ‏digits, ‏number-fields (1280 ו-1440) ו-guide-coverage;
  - ‏CI: ראו את ה-commit האחרון.
- **הבא:** ‏UX6.

### 2026-12-05 — ‏Phase ES: ‏ES1, מנוע מס הכנסה לפי שנים (‏ADR 0106)
- **המסגרת:** לפני המימוש נשאלו עשר שאלות בשלוש קבוצות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, before ES1)"):
  - כל שנה וכל כלל נשארים `verified=False`, גם כשהמקור רשמי. ‏ES7 יבדוק את ההעתקה;
  - ‏`www.btl.gov.il` נוסף לסביבה (באישור המשתמש), ודפי הביטוח הלאומי נקראו;
  - השנים 2022–2026 נלקחות מהטבלאות, ו-2027 כמו 2026. מ-2028 מצמידים למדד מ-1 בינואר 2027, בלי השלמה. בלי מסלול מדד מניחים 2% בשנה. לפני 2022 משתמשים בטבלה של 2022;
  - הכנסה חייבת, בלי פנסיה. נקודות זיכוי הן שדה, וברירת המחדל 2.25;
  - ה-2% על הון: ההון הוא הפרוסה העליונה של השנה;
  - ביטוח לאומי ובריאות על סכום חד-פעמי מחושבים לפי חודש התשלום;
  - רק backend, ודף לימוד מלא שלא נרשם.
- **מה נבנה:**
  - `backend/app/planner/income_tax.py` כולל:
    - ‏`TaxYear`, עם `verified` כשדה חובה.
    - ‏`YEARS` לשנים 2022–2026, מחוברות המדריך החודשיות של רשות המסים (‏×12) ומדפי הביטוח הלאומי.
    - ‏`tax_year`: חוקי השנים וההצמדה.
    - ‏`insurance_month`.
    - ‏`year_tax` שמחזיר `Tax(income, capital, surtax, insurance)`.
    - ‏`added_tax`: מה שסכום נוסף מוסיף, לפי רכיב.
    - חמישה כללי מידול (‏`RULES`) כ-`EquityRule` של ES0.
  - הבדיקה `tests/unit/planner/test_income_tax.py` כוללת:
    - ווקטורים שחושבו ביד ל-2022 ול-2026 (בחוברות אין דוגמאות פתורות).
    - ‏golden model סקלרי מעותק נפרד של הטבלאות, ב-`rtol=1e-9, atol=1e-12`.
    - בדיקה שכל סכום שנתי שווה פי 12 מהסכום החודשי בחוברת.
    - תכונות hypothesis.
    - חוקי השנים.
    - בדיקה שהקבועים של ES0 שווים לטבלת 2026.
  - ‏`docs/indicators/income-tax.md` ו-ADR 0106.
- **ניקוי:**
  - ‏ponytail הסיר מ-`_brackets` פרמטר `top` שלא היה בשימוש.
  - ‏code-review ‏high על `1933df4..HEAD` מצא שישה ממצאים (אחד חשוב), וכולם תוקנו:
    1. בתכונה של המס השולי חסר ה-2% על ההון. הוא חל על הכנסת עבודה כשההון הוא הפרוסה העליונה, ובלעדיו הבדיקה הייתה נכשלת באקראי ב-CI.
    2. דף הלימוד לא הזכיר את ה-2% האלה במס השולי.
    3. ה-golden model לקח את נקודות הזיכוי ואת נתוני הביטוח הלאומי מהמנוע עצמו. עכשיו יש לו עותק משלו.
    4. שנה לפני 2022 קיבלה את המספר 2022. עכשיו היא שומרת את המספר שלה.
    5. סכומים שליליים לא נדחו. עכשיו הם מעוררים `ValueError`.
    6. הטולרנס של ה-golden היה `abs=1e-6`, בלי נימוק. עכשיו הוא `1e-12`.
  - ‏simplify לא רץ: מודול קטן, בלי כפילות או מורכבות להסיר.
- **בדיקות:**
  - ‏`tests/unit/planner`, ‏`test_learn_pages` ו-`tests/api/test_learn.py`: ‏826 עברו;
  - ‏ruff, ‏format ו-pyright נקיים על כל ה-backend.
- **הבא:** ‏ES2 (המניה של המעסיק וטאב Equity ב-Planner) או ES3a (‏`espp_price` ו-Equity compare, עם "From my salary" דרך `added_tax`).

### 2026-12-05 — ‏Phase ES: ‏ES2, המניה של המעסיק וטאב Equity (‏ADR 0107)
- **המסגרת:** הסבב התחיל בזמן שה-CI של ES1 רץ ברקע (לבקשת המשתמש). לפני המימוש נשאלו שמונה שאלות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, before ES2)"):
  - store נפרד ב-localStorage (`chartlab.equity`) עד Phase DEF;
  - שדות: משכורת ברוטו לחודש, צמיחה בשנה ונקודות זיכוי;
  - שורת מס קצרה עם השיעור השולי על 1,000 ₪ נוספים בחודש אחד;
  - הבחירה בטאב וגם בתפריט של שורה ברשימת המעקב;
  - תג אחד "ESPP·RSU" כשזו אותה מניה, בשורה, בכרטיס הסימול ובמקרא של הגרף;
  - בורר שנה, וברירת המחדל היא השנה הנוכחית.
- **מה נבנה:**
  - ‏`POST /api/planner/income-tax` (`backend/app/api/income_tax.py`) דרך `year_tax` ו-`added_tax` של ES1: מס הכנסה, מס יסף, ביטוח לאומי ובריאות, נטו, השיעור השולי, `assumed` ו-`verified`. שנה מ-2022 בלבד.
  - ‏`frontend/src/store/equityStore.ts` (‏`readEquity` שומר רק ערכים בגבולות השדות, ‏`equityLabel`, ‏`yearSalary`).
  - הטאב `PlannerEquity` עם `PlannerEquityStock` (סימול שהאפליקציה מכירה בלבד, ב-Enter או ביציאה מהשדה), ו-`EquityBadge` ב-Watchlist, ‏SymbolCard ו-ChartArea.
  - הפריטים Set as / Clear the ESPP ו-RSU stock בתפריט השורה.
  - המדריך (`docs/guide/planner.md` §Equity, ‏`controls.json`, צילום חדש `planner-equity.png`), ‏README, ‏ROADMAP ו-ADR 0107.
- **ניקוי:**
  - ‏ponytail הסיר את `table_year` מהתשובה ואת `partialize` מה-store.
  - ‏code-review ‏high מצא שמונה ממצאים (אחד חשוב), וכולם תוקנו:
    1. ערך שמור או משכורת גבוהה יכלו לעבור את הגבולות של ה-backend ולקבל 422. עכשיו ה-backend מקבל עד `1e12`, ו-`readEquity` שומר רק ערכים בגבולות השדות.
    2. ההודעה "Not verified" הוצגה תמיד. עכשיו רק כש-`verified` שקרי.
    3. "1,000 ₪" נכתב ביד. עכשיו דרך `format`.
    4. ההסבר על המדד היה שגוי. עכשיו: ביטוח לאומי מ-2027 ומדרגות המס מ-2028 (גם במדריך).
    5. שנה לפני 2022 חושבה בשקט עם טבלת 2022. עכשיו ה-endpoint דורש שנה מ-2022.
    6. בקשה בכל הקשה. עכשיו `useDebounced` של 300ms.
    7. כש-`/api/symbols` נכשל, סימול שלא נבדק נשמר. עכשיו הוא נדחה עם הודעה.
    8. התפריט של רשימת המעקב קרא את ה-store בלי להירשם. עכשיו דרך selectors.
  - ‏simplify לא רץ: הקוד קטן, בלי כפילות או מורכבות להסיר.
- **בדיקות:**
  - ‏vitest על components, ‏planner, ‏store ו-api: ‏1078 עברו; ‏typecheck, ‏lint ו-format נקיים;
  - ‏backend: ‏541 עברו (`tests/api/test_planner_income_tax.py`, ‏`tests/unit/planner`, ‏`test_guide`); ‏ruff ו-pyright נקיים;
  - ‏E2E: הבדיקה של ES2 ב-`planner.spec.ts` ו-`guide-coverage.spec.ts` עוברות.
- **הבא:** ‏ES3a (‏`espp_price` ו-Equity compare).

### 2026-12-05 — ‏UX6 (מילים וזרימות) ו-UX7 (ה-Planner), ‏ADR 0108
- **המסגרת:** שני סבבים ב-session אחד, לבקשת המשתמש. לפני המימוש נשאלו כל השאלות, בעברית ועם המלצה, והתשובות נרשמו ב-`docs/UX_PLAN.md` ("Answers (before UX6 and UX7)").
- **‏UX6:**
  - **מילה אחת לכל דבר:** ‏Models ו-My strategies, ‏Recommendations, ‏Track record, ‏Capital split, ‏All symbols together, ‏Rate path. המדריך, הכותרות וה-anchors עודכנו.
  - **אחרי Save ב-leaderboard:** ‏See its recommendations, ‏Start an account (מושבת עם הסיבה) ו-Open in the tab. הפירוט של שורה נפתח מתחתיה.
  - **intents ב-`uiStore`:** ‏`agentsGo`, ‏`pageGo`, ‏`settingsTab` ו-`sectorFocus`, עם `seq` ממונה אחד (`goSeq`).
  - ‏Agents נפתח על הפרופיל של המודל החדש ביותר. במסכים ריקים יש כפתור שעושה את הפעולה. פעולה חסומה מושבתת, עם הסיבה כשורה וכ-tooltip.
  - ‏`useEscape` בפאנלים הצדדיים.
  - קישור לסקטור פותח את השורה שלו ב-Sectors.
  - **ריצות ארוכות:** ‏`jobStore` ו-`RunStatus` מציגים chip בסרגל העליון, והודעה עם Show כשהריצה נגמרת במסך אחר. ריצת Planner לא נעצרת כשהדף מוסתר. ‏`StrategySummary.model` חדש ב-API (‏`schema.ts` נוצר מחדש).
- **‏UX7:**
  - `Card` במקום fieldset, וכל מסלול משכנתא הוא group עם `h3`.
  - **שגיאות שמובילות לשדה:**
    - ב-backend: ‏`home_start`, ‏`home_end`, ‏`home_equity`, ‏`home_tracks` ו-`contents`, ושל אפשרות B עם `b.`. ‏`compare_error` מעביר הלאה רק את אלה.
    - ב-frontend: ‏`PROBLEM_FIELDS` עם הטאב, ו-`goToField` מעביר טאב ואפשרות, גולל ונותן פוקוס.
  - Undo ל-Reset inputs ול-Load scenario (`plannerSnapshot`, ‏`undoable`).
  - ‏`PlannerCompareSummary` (שורה לכל אפשרות, ו-"N inputs differ" עם טבלה), ו-Load as option B (`applyAsOptionB`).
  - הערות קצרות.
- **ניקוי:**
  - ‏ponytail הסיר ענף שלא מגיעים אליו ב-`shownValue`.
  - ‏code-review ‏high על `1933df4..HEAD` מצא שמונה ממצאים, וכולם תוקנו:
    1. ‏Esc סגר גם פאנל של Agents כשהדף מוסתר.
    2. הפאנל Start an account נשאר עם המודל הקודם. עכשיו יש לו key לפי פרופיל ומודל.
    3. ה-chip של ה-leaderboard נתקע על הפרופיל הראשון כשריצה התחילה בפרופיל אחר.
    4. ‏Withdraw מתוכנית קיבל שדות `home_*` שהוא לא מכיר.
    5. ב-Agents, הבחירה האוטומטית של הפרופיל דרסה intent שהגיע.
    6. ‏"Compare done" הופיע לפני שכל הריצה נגמרה. עכשיו `useJob.finish(ok)`.
    7. ה-backfill נבדק כל 5 שניות גם כשלא רץ כלום. עכשיו כל 30 שניות, ו-5 רק כשיש ריצה.
    8. ספירות ב-`compare.ts` לא עברו דרך `format`.
  - ‏simplify לא רץ: הכפילות היחידה היא תבנית של 4 שורות שלוקחת intent, ובכל מקום היא מפעילה פעולה אחרת.
- **תיקונים שעלו ב-E2E ובצילומים:** ב-guide-coverage, תשעה פקדים ששמם השתנה עודכנו ב-`controls.json`. ב-guide-shots, שני אזורים נקראו "With and without the rate path", ולכן הטבלה נקראת עכשיו "Results with and without the rate path", ובחיפוש יש `exact: true`. נשמרו רק צילומים עם שינוי אמיתי, בלי צילומים שרק השעון זז בהם. ב-E2E המלא, שלושה specs עודכנו להתנהגות החדשה: ‏number-fields (‏Start an account מושבת עם הסיבה כשאין מודל עם edge), ‏planner (הבוחר "Saved scenario" נמצא לפי ה-role, כי גם הכרטיס "Saved scenarios" מתאים לשם) ו-strategy (הפירוט הוא שורה בטבלה). ‏`workspace.spec:59` נכשל פעם אחת ועבר בהרצה חוזרת (flake ידוע).
- **בדיקות:** ה-backend המלא, ‏vitest מלא, ‏eslint, ‏typecheck ו-prettier. ב-E2E: ‏agents, ‏strategy, ‏markets, ‏sectors, ‏planner, ‏guide-coverage, ‏a11y, ‏digits ו-multichart (הסרגל העליון ב-960, ‏1000, ‏1100 ו-1280, עם ה-chip). ‏CI: ראו את ה-commit האחרון.
- **הבא:** ‏UX8.

### 2026-12-05 — ‏Phase ES: ‏ES3a, האינדיקטור `espp_price` ופאנל Equity compare על הגרף (‏ADR 0109)
- **המסגרת:** לפני המימוש נשאלו חמש שאלות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, before ES3a implementation)"): כל ההיסטוריה של הגרף; ‏"From my salary" לפי השנה הנוכחית; מצב הפאנל נשמר ב-layout של הגרף; הכול בסשן אחד; לפאנל שדות משלו (לא של האינדיקטור).
- **מה נבנה:**
  - **האינדיקטור (`0fba5e5`):** ‏`espp_price` ב-`backend/app/indicators/espp_price.py`: ‏$P_t=(1-d)\min(S_{t-L},S_t)$, ‏$L$ חודשים קלנדריים לפי `datetime64[M]`, ארבעה sources, רצועה צבועה, ‏`effective` ב-legend בלבד, וקו RSU אופציונלי (ממוצע 30 הימים שלפני היום). ערוץ יומי חדש ב-registry: ‏`with_daily`, ‏`run(frame, params, daily)` ו-`needs_daily(params)`. סגנונות פלט גנריים: `line_style`, ‏`display` ו-`format: 'fraction'`. ‏golden סקלרי, ‏properties כולל `check_no_lookahead`, ודף לימוד.
  - **החישוב (`d4db6e8`):** ‏`backend/app/planner/equity_compare.py`, פונקציה טהורה: Regular, ‏ESPP ו-RSU מנר $t_0$, ברוטו ונטו לפי סעיף 102 (‏`verified=False` עד ES7), למניה או לאותו סכום, אחוז שנתי, ו-break-even. ‏`POST /api/planner/equity-compare` מריץ את `espp_price` על הנרות האמיתיים של הגרף (ADJ ו-extended hours, לעולם לא Heikin Ashi).
  - **המצב (`43c8371`):** ‏`LayoutChart.equity_compare` ב-`chartStore`, נשמר עם ה-layout, בלי שינוי סכמה.
  - **הגרף והפאנל (`95169b9`):** ‏`chart/equityLayer.ts` (series primitive: ‏Buy, ‏Vest, ‏Capital track, חלון ה-lookback, טבעת המינימום והרמות), ‏pane הרווח מ-`IndicatorLine` בקבוצה `equity` עם `EquityLegend`, ‏`EquityComparePanel` (‏Pick on chart, ‏Esc, ‏DateField, המתגים, ‏From my salary, ‏Add to chart והכרטיס), ו-`useEquityCompareChart`.
  - **המדריך (`fd3e13f`):** הסעיף Equity compare ב-`docs/guide/indicators-and-analysis.md`, שורת ESPP Price, ‏`controls.json`, והצילום `equity-compare.png`. ‏ADR 0109 (`5a285e8`).
- **ניקוי:**
  - ‏ponytail (‏full, ‏`4680384`): חישוב source אחד, helper אחד למספרי הימים, והשדה `effective_discount` שלא היה בשימוש יצא מהתשובה.
  - ‏code-review (‏high, ‏`0a04e4d..HEAD`) מצא שמונה ממצאים, וכולם תוקנו (`9e1f6c0`):
    1. על נר לפני $t_0$ הכרטיס קפץ לנר האחרון. עכשיו הוא מציג את יום הקנייה.
    2. ב-replay הכרטיס הציג נרות עתידיים. עכשיו הוא קורא את הנר האחרון שמוצג בגרף.
    3. טבעת המינימום צוירה על `bars[0]` כשהנר לא נמצא. עכשיו היא לא מצוירת.
    4. האינדיקטור טען נרות יומיים גם בלי `rsu_line`. עכשיו `needs_daily` מונע את זה (עם בדיקה).
    5. ה-extended hours של הגרף לא הועברו ל-endpoint. עכשיו כן.
    6. ב-Heikin Ashi טבעת המינימום צוירה על מחיר של נר HA. עכשיו התשובה מחזירה `min_price` (המחיר האמיתי), והטבעת עליו; המדריך מסביר.
    7. בלי נרות יומיים (בדיקות, ‏backtester, התראות) האינדיקטור מקבץ לפי יום, ועל נרות שבועיים זה נר אחר נר. זה מתועד עכשיו ב-docstring וב-ADR.
    8. הערת תיעוד ב-`ChartEngine.ts` שזזה ממקומה הוחזרה.
  - ‏simplify לא רץ: אחרי ponytail והתיקונים לא נשארה כפילות או מורכבות להסיר.
- **בדיקות:**
  - ‏frontend, אחרי המיזוג: כל vitest (‏217 קבצים, ‏1616 בדיקות); ‏lint, ‏typecheck ו-format נקיים;
  - ‏backend: האזורים שהשתנו (‏indicators, ‏planner, ‏api, ‏golden, ‏property) עוברים (‏1279 בדיקות); ‏ruff ו-pyright נקיים אחרי המיזוג; הסוויטה המלאה (ה-registry משותף) רצה ב-CI;
  - ‏E2E: ‏`equity-compare.spec.ts`, ‏`guide-coverage.spec.ts` וצעד ה-guideWalk עוברים.
- **מיזוג:** ‏`origin/main` (‏UX6 ו-UX7) מוזג לפני ה-push. הקונפליקט ב-`uiStore.ts` נפתר (שני הצדדים נשמרו). ‏UX6/UX7 לקחו את ADR 0108 ואת צעדי הדמו 190 עד 202, ולכן ה-ADR של ES3a הוא **0109** (הנושא של הקומיט `5a285e8` עדיין אומר 0108), וצעדי הדמו שלו הם 203 עד 215. ‏AG7, הסשן הישן ביותר, עבר ל-`docs/history/handoff-log.md`.
- **‏CI:** הריצה הראשונה של ה-E2E על ubuntu נכשלה בשני מקומות. ‏`indicators.spec.ts` ציפה ל-42 אינדיקטורים, ועכשיו יש 43. ב-`a11y.spec.ts` הכפתורים של הפאנל היו `<button>` רגיל עם ניגודיות חלשה, ועכשיו הם הרכיב `Button` של UX3. הצילום `equity-compare.png` צולם מחדש.
- **הבא:** ‏ES3c (ה-sweep). ‏ES3b בוטל בהחלטת המשתמש אחרי הסבב, והמנוע של ה-sweep על יום הקנייה עבר ל-ES3c (‏`docs/ES_PLAN.md`, ‏"Answers (2026-12-05, after ES3a)").

### 2026-12-05 — ‏UX8: הטאב Strategy בחלקים, מה שנשמר ברענון ופחות הסתייגויות (‏ADR 0110)
- **המסגרת:** לפני המימוש נשאלו כל השאלות, בעברית ועם המלצה, והמשתמש בחר בכל ההמלצות. התשובות נרשמו ב-`docs/UX_PLAN.md` ("Answers (2026-12-05, before UX8)"). שאלה 6: ‏UX11 בפנים, ‏UX12 בחוץ (ROADMAP עודכן).
- **מה נבנה:**
  - **חמישה חלקים:** ‏Build · ‏Backtest · ‏Evaluate · ‏Leaderboard · ‏Ideas, כל אחד `section` עם `h2` וכפתור קיפול (`StrategySection`). מעליהם תפריט עוגנים דבוק (`SectionMenu`): עוגן פותח את החלק, גולל אליו ונותן פוקוס לכותרת, והעוגן של החלק שבמסך מסומן ב-`aria-current`. בהתחלה רק Build ו-Backtest פתוחים, והקיפולים נשמרים.
  - **המספרים פעם אחת:** ‏`StrategyBacktest` מציג רק "Done: its numbers are in the results under the chart" עם Open the results ו-Show trades. ההערות עברו ל-`BacktestNotes`, בטאב Performance של פאנל התוצאות.
  - **מה נשמר ברענון:** ‏`strategyStore` עם `persist` (`chartlab.strategy`): הפרופיל, האסטרטגיה עם השינויים שלא נשמרו (`pristine` לעומת `strategy`), ‏Capital והעלויות, ה-query של ה-backtest האחרון (מחושב שוב, בלי trial נוסף, כי ה-trials לפי תצורה), הטאב של פאנל התוצאות והקיפולים. ‏`uiStore` שומר רק את הטאב של הסרגל ואם הוא פתוח. כל שדה נבדק בטעינה (`sanitizeStrategyState`). תג **Unsaved changes**, והודעה **Draft restored** עם **Discard**.
  - **מאחורי "i" ו-"?":** ‏`InfoPopover`, דיאלוג קטן ולא מודאלי: ‏Esc או קליק בחוץ סוגרים אותו, והפוקוס חוזר לכפתור. העובדות של הפרופיל נמצאות מאחורי "i", ושיטת ה-leaderboard מאחורי "?" (`LeaderboardMethod`).
  - **פחות הסתייגויות:** שורת "Claude is off" אחת מתחת לעוגנים. "Paper research only" מופיע פעם אחת, בתחתית. ההערה של Ideas מקוצרת, עם קישור למדריך, והבחירה בה נקראת "Number of ideas". במקום פקודת סקריפט יש קישור ל-backfill במדריך.
- **המדריך:** ‏`docs/guide/strategies.md` נכתב מחדש לחמשת החלקים, ו-`controls.json` מופה לפי החלקים (58 מפתחות, ועוד העוגנים, הקיפולים, ה-"i" וה-"?"). ‏`guideWalk` פותח את החלקים המקופלים. ‏guide-coverage עובר.
- **ניקוי:**
  - ‏ponytail: הקוד החדש רזה. הקיצוץ היחיד היה להעביר את `RUN_TABS` מעל השימוש בו.
  - ‏code-review ‏high על `cb44506..HEAD` מצא שמונה ממצאים, וכולם תוקנו (`c5fd1d2`):
    1. ‏Esc ב-"i" סגר גם את הסרגל הצף. עכשיו המאזין רץ ב-capture.
    2. התג Unsaved changes נשאר אחרי שינוי שבוטל, כי העורך בונה את הכללים מחדש. עכשיו ההשוואה נעשית בצורה שהעורך כותב, עם מפתחות ממוינים.
    3. הטעינה סמכה על שדות בלי לבדוק אותם. עכשיו נבדקים source, ‏revision, ‏pristine, ‏range והסוג של כל עלות.
    4. ‏Discard יכול היה לדרוס אסטרטגיה אחרת עם אותו שם. עכשיו נבדק גם ה-source.
    5. העוגן המסומן קפץ לחלק הקודם כשהחלק האחרון קצר. עכשיו נשמעים רק ה-scroll של מה שמכיל את התפריט, והעוגן שנלחץ נשאר מסומן בסוף הגלילה.
    6. (היה קיים קודם) שינוי שנעשה בזמן Save נמחק. עכשיו הוא נשאר, כשינוי שלא נשמר.
    7. ספירות ב-`BacktestNotes` לא עברו דרך `format`.
    8. כמה רכיבים היו באותו קובץ. עכשיו `SectionMenu`, ‏`StrategySection` ו-`LeaderboardMethod` בקבצים משלהם.
  - ‏simplify לא רץ: אין כפילות שכדאי להסיר. הקוד החדש הוא רכיבים קטנים ו-store אחד.
- **המיזוג עם main:** נכנס ES3a (‏ADR 0109). המספר שלנו, 0110, היה פנוי. הקונפליקטים ב-HANDOFF וב-README של ה-ADR נפתרו כך ששני הצדדים נשארו. ב-`uiStore`, הטאב `equity` ו-`equityPick` של ES3a נוספו למבנה החדש (`SIDEBAR_TABS` ו-`persist`).
- **בדיקות:**
  - ‏vitest מלא (1625), ‏eslint, ‏typecheck ו-prettier. ‏`tests/unit/test_guide.py` ב-backend.
  - ‏E2E מלא, כי ה-store של המעטפת השתנה: ‏107 עברו, ואחד נכשל. ‏`structure.spec:89` לחץ על "Show volatility" אחרי רענון, והטאב כבר היה פתוח כי עכשיו הוא נשמר. ה-spec תוקן.
  - אחרי המיזוג: ‏strategy, ‏structure, ‏a11y, ‏guide-coverage, ‏digits, ‏multichart, ‏agents ו-equity-compare.
  - ‏`workspace.spec:59` לא נכשל הפעם. ה-flake של `test_reviews.py` לא חזר (ה-backend לא השתנה בסבב).
  - ‏CI: ראו את ה-commit האחרון.
- **הבא:** ‏UX9.

### 2026-12-05 — ‏Phase ES: ‏ES3c, טאב Sweep של Equity compare (‏ADR 0111)
- **המסגרת:** לפני המימוש נשאלו שמונה שאלות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, before ES3c)"): הכול בסשן אחד; התוצאות בשורת הבקטסט מתחת לגרף; ספירת המקרים עם שורת חפיפה; תמיד נרות יומיים; ברירת מחדל: יום הקנייה ב-5 השנים האחרונות, כל 5 ימי מסחר, H=24, היתרון הנטו של ESPP; ‏H מ-1 עד 48; ההגדרות נשמרות ב-layout; כפתור Run עם job ברקע, התקדמות ו-Cancel, ותוצאה שמסומנת כישנה כששדה משתנה.
- **מה נבנה:**
  - **מנוע על מערכים** (`backend/app/planner/equity_sweep.py`): ‏`espp_price` רץ פעם אחת על הנרות היומיים, וכל מקרה נקרא לפי אינדקס עם `espp_net`, ‏`rsu_net` ו-`annual` של `equity_compare`. עד שני צירים מתוך t0, ‏holding, ‏sale, ‏marginal ו-vesting. ‏11 מדדים, סטטיסטיקה, היסטוגרמה של 40 תאים, וספירת התקופות שלא חופפות. עד 20,000 מקרים.
  - **API:** ‏`POST /api/planner/equity-sweep`, ה-job שלו (`/planner/equity-sweep/job`), ובסיס משותף `EquityTermsRequest` עם equity-compare. ב-layout נוספו `sweep` ו-`sale_time`.
  - **Frontend:** הלשוניות Compare ו-Sweep, ‏`equitySweepStore` (job עם צ'יפ בסרגל העליון), ופאנל התוצאות בשורת הבקטסט: היסטוגרמה ב-SVG, קו לפרמטר אחד, ‏heatmap על canvas לשניים, מקלדת ו-Enter, ולחיצה על מקרה שמעבירה אותו ל-Compare עם קו Sale. פאנל הבקטסט ופאנל ה-sweep סוגרים זה את זה.
  - **"ישן":** המפתח הוא גוף הבקשה, ובו מונח ערך קבוע במקום מונח שפרמטר סרוק מחליף (בלי `time` כש-t0 נסרק, ובלי `sale` כש-holding או sale נסרקים). כך הצגת מקרה לא מסמנת את התוצאות שלו כישנות.
- **בדיקות:**
  - **Backend:** ‏34 בדיקות יחידה למנוע (scoreboard מול לולאה על `equity_compare` לכל מדד, ‏`rtol=1e-9`, ו-hypothesis) ו-7 בדיקות API (מקרה שווה ל-net_pct של equity-compare בבר המכירה). כל `tests/api` ו-`tests/unit/planner`: ‏1,602 עברו.
  - **Frontend:** ‏vitest של הפאנל, הטאב, ה-store והבקשה (14), ושל הכרטיס בבר המכירה. ‏E2E: ‏`equity-sweep.spec.ts` (2), ‏`equity-compare.spec.ts`, ‏`guide-coverage.spec.ts`.
- **ניקוי:** ‏ponytail ‏(full) קיצר את הקוד. ‏code-review ‏(high, ‏`81598cf..HEAD`) מצא 10 ממצאים, וכולם תוקנו: המנוע מסרב לטווח שעובר את מגבלת המקרים לפני שהוא בונה אותו (גם בימים קלנדריים ובחודשים); חודשי holding ו-vesting עגולים ובגבולות הפאנל (1 עד 120, 0 עד 48), גם ב-UI וגם בהצגת מקרה; ספירת החפיפה רק על מקרים שחושבו; מקרה לא מוצג בזמן replay שנועל סמל אחר או interval אחר; התיאור של מקרה מראה את הציר שאינו תאריך גם כשהציר השני תאריך, ומקרה שדולג נקרא "skipped"; ה-p וה-q של ה-break-even ו-holding שלא נקרא לא משנים את הבקשה; הבוחר Stock נשאר כשהמניה שנבחרה כבר לא של המעסיק; ו-11 רשומות `manual` ב-`controls.json`. ‏simplify לא רץ: אחרי ponytail והתיקונים לא נשארה כפילות ששווה הסרה.
- **תיקון אגב:** ‏Windows CI של ES3a נפל על `datetime.fromtimestamp` לפני 1970 במודל ה-golden (`tests/golden/equity_models.py`); עכשיו חשבון מ-`EPOCH`.
- **תיקון אגב 2:** ה-E2E של Windows נפל על `workspace.spec.ts` (גם לפני הסבב: כישלון אחד מכל ארבע ריצות). הסיבה בבדיקה: אחרי הרענון היא ציירה קו לפני שהציורים של NVDA נטענו, והגרף מתעלם מלחיצת ציור עד אז (`drawings/manager.ts`). עכשיו היא מחכה ל-"Remove 3 drawings…" בתפריט Remove objects.
- **הבא:** ‏ES3 (ESPP: הצעות, מנות ומס).

### 2026-12-05 — ‏UX9 (כתובות, Back והמקלדת) ו-UX10 (טקסט, טבלאות וגרפים), ‏ADR 0112
- **המסגרת:** לפני המימוש נשאלו שלוש סדרות שאלות. בכולן נבחרה האפשרות המומלצת, והתשובות נרשמו ב-`docs/UX_PLAN.md` ("Answers (2026-12-05, before UX9 and UX10)"). ‏ADR 0111 כבר היה תפוס ב-main (ES3c), ולכן ה-ADR שלנו הוא 0112.
- **‏UX9:**
  - **כתובות** (`frontend/src/routes.ts`): ‏`#/<view>[/<tab>[/<profile>]]`. ה-slug הוא השם על המסך (‏Research הוא `#/sectors`, ו-`#/research` שם נרדף). הפרופיל נכנס לכתובת רק בשלושת הטאבים של Agents שמציגים אותו. תצוגה או טאב מוסיפים צעד להיסטוריה; פרופיל מחליף את הצעד הנוכחי. בטעינה הכתובת גוברת על מה שנשמר, ו-Agents שומר את הפרופיל מהכתובת. הטאב של כל דף עבר ל-`uiStore.pageTabs`.
  - **‏Back סוגר שכבה:** חלון (`ModalShell`) ופאנל צד של Agents (`useEscape`) נרשמים דרך `useBackCloses`. כל צעד בהיסטוריה שומר את רשימת השכבות הפתוחות בו, ו-Back סוגר את מה שלא ברשימה ונשאר במקום. סגירה ב-Esc או ב-× מחזירה את הצעד עם `history.back()`.
  - **‏`Tabs` אחד** עם ←/→, ‏Home/End ו-Tab stop אחד: שלושת הדפים, ‏Settings, פרטי חשבון וסוכן, דף הלימוד ופאנל התוצאות.
  - **מקלדת:** שני Skip links, ו-roving tabindex בסרגל הציור וברצועה של הסרגל הימני.
- **‏UX10:**
  - שבעה תפקידי טקסט (11/12/13/14/16/20/24 כפול `--text-scale`) ושלושה משקלים. `typeRoles.test.ts` נכשל על כל גודל או משקל אחר.
  - כותרות דביקות לכל טבלה, בכלל אחד (`--table-head-bg`).
  - ה-drawdown ברצועה משלו, עם תאריכים.
  - יחידות בכותרות העמודות.
  - שלד לתצוגה המקדימה של אינדיקטור, Data quality בשורה אחת, ‏Relative strength בלי מספרים כפולים, ואייקון 1x1 כמלבן.
- **אחרי המיזוג עם main (ES3c):** ה-CSS של ה-Sweep עבר לתפקידי הטקסט. ה-Sweep הוא `SegmentedControl`, לא לשוניות, ולכן נשאר כמו שהוא.
- **ניקוי:**
  - **‏ponytail ‏(full):** טבלת מקשים ב-`Tabs`.
  - **‏code-review ‏(high, ‏`81598cf..HEAD`) מצא 7 ממצאים, וכולם תוקנו:**
    1. שכבה שעוד נסגרת (הפלטה) גרמה ל-Settings שאחריה לדרוש שני Back. הפתרון: מפתחות במקום עומק.
    2. פרופיל שנבחר מתחת לשכבה חזר אחורה אחרי Back. עכשיו הכתובת נכתבת מה-stores.
    3. ‏→ על כפתור בלי קבוצה פתח תפריט של קבוצה אחרת.
    4. רענון מעל צעד של שכבה השאיר עומק ישן. עכשיו נוצר צעד חדש, עם מפתחות מהשעון.
    5. ‏popstate מאוחר אחרי ה-fallback נחשב ל-Back של המשתמש.
    6. תאריכים כפולים בעקומה תוך-יומית.
    7. ה-ADR היה חסר. זה ADR 0112.
  - **‏simplify לא הורץ:** ה-`Tabs` המשותף כבר החליף שישה עותקים, ולא נשארה כפילות שכדאי להסיר.
- **בדיקות:**
  - **vitest:** כל ה-vitest ‏(1,658).
  - **backend:** כל ה-backend ‏(7,343).
  - **כלים:** ‏lint, ‏typecheck ו-format נקיים.
  - **E2E מלא:** ‏110 עברו ו-12 דולגו. ‏a11y:30 נפל פעם אחת על forecast שלא הספיק להיטען תוך 30 שניות בזמן ש-pytest ו-vitest רצו במקביל. בהרצה חוזרת עברו a11y, ‏digits, ‏multichart ו-guide-coverage ‏(15).
  - **צילומים:** 28 שהשתנו באמת נשמרו (גם אייקון הגריד בסרגל העליון). ‏bottom-bar (רק השעון) הוחזר.
- **תיקוני specs:** ‏E2E תיקן שלושה specs: ‏planner (הטאב נשמר ברענון; תווית ציר של 11px) ו-a11y (לשוניות התוצאות נשארו בלי עיצוב, ועברו ל-`Tabs`). ‏synthetic נפל על race: ‏reload מיד אחרי סגירת חלון מבוטל בזמן ה-`history.back()`. בגלל זה ל-fixtures נוסף `reload(page)`, שמחכה שהצעד של השכבה יחזור, וכל ה-specs משתמשים בו.
- **הבא:** ‏UX11 (מסכים קטנים וגריד הגרפים).

### 2026-12-05 — ‏Phase ES: ‏ES3, מנוע מנות אחד ו-ESPP על ההיסטוריה (‏ADR 0113)
- **המסגרת:** המשתמש ביקש לבנות את ES3 ואת ES4 ב-session אחד, בדרך B: מנוע מנות אחד, ש-ES3 בונה לו את מקור ה-ESPP ו-ES4 מוסיף את מקור ה-RSU, ומס הכנסה מחושב לכל שנה על כל המנות יחד. לפני המימוש נשאלו שש סבבים של שאלות, והתשובות נרשמו ב-`docs/ES_PLAN.md` ("Answers (2026-12-05, before ES3 and ES4)"). שתי תשובות שינו את התוכנית: הכול בדולרים ומומר ביום המכירה (במקום ההצמדה של M4), וביטוח לאומי לפי התקרות של כל השנה.
- **מה נבנה:**
  - **המנוע** (`backend/app/planner/equity_lots.py`): מנות כמערכים; ‏`espp_lots` (הצעות רצופות, מחיר lookback, הפקדה מהמשכורת שגדלה לפי השנה, מגבלת $25,000 במחיר תחילת ההצעה, ושלוש אפשרויות לשארית); ‏`sale_bars` (ארבעה כללי מכירה); ‏`settle` (פיצול 102 או 3(i), המס של כל שנה על כל המנות עם מנוע ES1, וחלוקה יחסית לכל מנה לפי סוג המס; הפסד הון מקוזז במנה עצמה ב-25%; מנות שלא נמכרו הן שכבה על השנה של הנר האחרון); ‏`index_net` ו-`curve`.
  - **API:** ‏`POST /api/planner/equity-plan`: נרות יומיים מתואמים לפיצולים בלבד (בלי דיבידנדים, וכתוב את זה על המסך); נרות שלפני תחילת שער הדולר של בנק ישראל לא נכללים. הכלל `foreign_share` רושם את הבחירה החדשה של המשתמש.
  - **Frontend:** הכרטיסים ESPP plan ו-ESPP results בטאב Equity, ההגדרות ב-`chartlab.equity`, בקשה 300ms אחרי שמפסיקים להקליד, בלי job. שדה הסימול (`PlannerEquityStock`) הוכלל כדי לשמש גם לבחירת המדד. הלשוניות ESPP / RSU / Together ייכנסו ב-ES4, כשיהיו שלוש.
- **בדיקות:** ‏16 וקטורים ידניים, מודל golden סקלרי (`tests/golden/equity_lots_model.py`, ‏33 השוואות ב-`rtol=1e-9`), ‏hypothesis (בלי lookahead, שימור השקלים, המגבלה, סכום המס) ו-13 בדיקות API. ‏vitest ל-store ולטאב, ‏E2E ב-`planner.spec.ts`, ‏`guide-coverage.spec.ts`, ושני צילומים חדשים למדריך.
- **ניקוי:** ‏ponytail ‏(full) הסיר ענף מת אחד (סדרת נרות ריקה ב-`curve`); שאר הקוד כבר היה רזה. ‏code-review ‏(high, ‏`1e3ba56..HEAD`) מצא 7 ממצאים, ו-6 תוקנו: (1) כשה-24 חודשים נספרים מתחילת ההצעה, הם נספרו מנר הקנייה פחות אורך ההצעה, וקנייה בסוף שבוע סיימה אותם עד שלושה ימים מוקדם. עכשיו הם נספרים מתאריך ההתחלה עצמו, ואותו תיקון נעשה במודל ה-golden, שבו הייתה אותה טעות; (2) אזהרות ה-cache של שער בנק ישראל עוברות הלאה, ונרות אחרי סוף הסדרה מקבלים אזהרה; (3) תחילת ההצעה בטבלה היא התאריך שלה, לא הנר שלפניו; (4) ערך שמור עם שבר (חודש, שנה, אורך הצעה) חוזר לברירת המחדל; (5) ה-API מחזיר את `hold_years`, כדי שהשורה "After N years" תתאים למספרים שלה; (6) אין נקודה כפולה בסוף אזהרה. ממצא 7 (השנה בטבלה לא עוברת דרך `format`) לא שונה: שנה היא תווית, כמו ב-`PlannerTaxYearsTable`, ו-`format` היה מציג "2,021". ‏simplify לא רץ: לא נשארה כפילות שכדאי להסיר.
- **תיקונים מהיועץ לפני הניקוי:** הפקדת דצמבר נספרה בשנה הבאה (התאריך שלה הוא השנייה הראשונה של החודש הבא), ועכשיו היא בשנה שלה; ה-endpoint קורא את שער בנק ישראל ישירות (`usd_ils` מעדיף את שער השוק של Yahoo כשיש), ו-Yahoo רק כגיבוי; ‏`start` מוגבל משנת 1990; הודעת ה-skipped אומרת שהסיבה יכולה להיות תחילת השער; חלוקה באפס ב-`index_net` כשאין נר מדד.
- **הלשוניות:** התשובה הייתה לשוניות ESPP / RSU / Together, ו-ES3 מוסיף את ESPP. בפועל ES3 מוסיף כרטיסים בלי לשוניות (לשונית אחת לבד היא מוזרה), והלשוניות נכנסות ב-ES4. אז ישתנו המפתחות ב-`controls.json` של ESPP plan.
- **החלטות שלי (רשומות ב-ADR):** יום קנייה שאינו יום מסחר לוקח את הנר שלפניו; הצעה שעוד פתוחה בנר האחרון לא נכללת; מכירה היא הנר הראשון בתאריך או אחריו; ב-3(i) "סוף 24 החודשים" הוא יום הקנייה; המדד ממוסה ב-25% בלי מס יסף; האפשרות של ממוצע 30 יום להכנסת העבודה לא נבנתה.

### 2026-12-05 — ‏Phase ES: ‏ES4, ‏RSU ושתי התוכניות יחד (‏ADR 0114)
- **המסגרת:** הסבב השני של ה-session (דרך B, אחרי ES3). השאלות נשאלו לפני ES3, והתשובות ב-`docs/ES_PLAN.md`.
- **מה נבנה:**
  - **המנוע** (`equity_lots.py`): ‏`settle` פוצל ל-`split` (לכל מניה, על הנרות שלה) ול-`tax_lots` (מס השנה על כל המנות יחד), ו-`join` מחבר מנות של שתי מניות. ‏`rsu_lots`: מענק כל שנה מהראשון, שוויו ממוצע 30 ימי המסחר שלפניו (`rsu_reference`), הבשלות שוות כל f חודשים, וה-cliff אוסף את ההבשלות שלפניו. הבשלה ביום שאינו יום מסחר עוברת לנר הבא, ומנה שמבשילה אחרי הנר האחרון נספרת כ-unvested. ל-`Lots` נוספו `start` (תחילת ההצעה או המענק) ו-`invested` (הסכום שנכנס למדד). ‏`curve` רץ על כמה החזקות (`Holding`) לפי הזמן.
  - **API:** ‏`/api/planner/equity-plan` מקבל `espp`, ‏`rsu` או את שניהם. מנה נושאת `kind`, ‏`symbol`, ‏`currency` ו-`start`; בסיכום יש `unvested` ו-`apart_tax` (כל תוכנית לבד); כלל מסומן `chosen` כשכל התוכניות בחרו בו.
  - **Frontend:** כרטיס Both plans (המדד וביטוח לאומי עברו אליו), לשוניות ESPP / RSU / Together (רכיב `Tabs` של UX10), כרטיס RSU plan, ותצוגת תוצאות אחת לשלוש הלשוניות (`PlannerEquityResults`), עם עמודות לפי התוכנית.
- **בדיקות:** ‏8 וקטורים ידניים חדשים (`test_equity_rsu.py`); מודל ה-golden קיבל את `golden_rsu` (הליכה בלוח השנה), ושתי התוכניות על מניה אחת ממוסות יחד בכל כלל ובכל קובץ נתונים, ב-`rtol=1e-9`. וקטורי ה-ESPP לא השתנו. ‏hypothesis: אין lookahead בהבשלות ובעקומה, כל מניה שהוענקה הבשילה או ממתינה, ומס שתי התוכניות מסתכם לפי השנים בכל סדר. ארבע בדיקות API חדשות, ‏vitest ללשוניות, ‏E2E ל-ES4, ‏guide-coverage וצילום חדש.
- **ניקוי:** ‏ponytail ‏(full) קיצר את לולאת הכללים ב-API והסיר `.copy()` מיותר. ‏code-review ‏(high, ‏`84f2935..HEAD`) מצא 4 ממצאים, וכולם תוקנו: (1) העקומה הכניסה למדד את הנטו של מנת RSU אילו נמכרה בהבשלה, אבל מחושב על כל ההיסטוריה, כולל הבשלות מאוחרות באותה שנה שמעלות את המדרגה. זו הייתה הצצה קדימה. עכשיו `at_vest` מחושב מחדש בכל נקודה רק מהנרות שעד אליה (`Holding.vest_net`), ובדיקת תכונה חדשה משווה עקומה על נרות חתוכים לעקומה המלאה. וידאתי שהבדיקה נכשלת על הקוד הישן; (2) שדה ספירה קיבל שבר (2.5), והשרת החזיר 422. עכשיו `PlannerNumber` מציג "Enter a whole number."; (3) מנות ה-RSU יצאו לפי סדר המענקים. עכשיו הם לפי תאריך ההבשלה ואחר כך המענק, וההשוואה למודל ה-golden ממיינת את הפלט שלו באותו סדר (המודל עצמו והערכים שלו לא השתנו); (4) ‏`summary.shares` חיבר מניות של שתי חברות שונות. עכשיו הוא `null` כשהמניות שונות. ‏simplify לא רץ: ‏ponytail כבר קיצר, והכפילות היחידה (חישוב הנטו בהבשלה ב-API ובעקומה) הפכה לפונקציה אחת, `at_vest`.
- **בדיקות אחרי התיקונים:** כל ה-vitest ‏(1665), כל ה-pytest, ‏pyright מלא, ‏`planner.spec.ts` ו-`digits.spec.ts` ‏(20 E2E). בבדיקת ה-API של RSU לבד נוסף עוגן: הנקודה האחרונה של קו המדד בעקומה שווה ל-`index_net` של הסיכום. זמן: המקרה הקיצוני (37 שנים, ‏20 מענקים, הבשלה חודשית, 2,180 מנות) לוקח 1.1 שניות במקום 0.54; עם ברירות המחדל זה אלפיות שנייה, ולכן אין צורך ב-job.
- **החלטות שלי (רשומות ב-ADR 0114):** הבשלה ביום שאינו יום מסחר עוברת לנר הבא; מנות שומרות שברים של מניה; שווי המענק רק ממחיר הסגירה היומי; הסכום של מנת RSU שנכנס למדד ממוסה עם מנות ה-RSU לבד; הלשונית הנבחרת לא נשמרת ברענון; בטבלת המנות, ‏`index_net` מחושב על כל ההיסטוריה (הטבלה נקראת בנר האחרון).
- **הבא:** ‏ES5 (עולמות, סיכון הריכוז, והכסף אל Market plan ו-Withdraw). מודל מומלץ: ‏Opus 5.5, ‏high.

## דמו של Phase DT לפי סבבים (צעדים 301 עד 472; הועבר כמו שהוא מ-HANDOFF ב-DT16, 2026-12-10)

‏המסלול המאוחד נמצא ב-HANDOFF.md ("דמו שממתין לסוף", מסלול Phase DT).

**מסלול Phase DT: ‏DT1 (ההיסטוריה של ה-setup, ‏ADR 0122)**
301. ‏[DT1] על AAPL ב-1D לצייר Trade plan (‏Long, יעד בערך 2 ATR למעלה, סטופ 1 ATR למטה, 20 נרות). בסרגל הצד, בטאב Trade plan יש עכשיו שני טאבים: **Plan** (בדיוק כמו קודם, אותם מספרים) ו-**History**.
302. ‏[DT1] ב-History: באינטרוול יומי האפשרות "Opening-range breakout (intraday bars)" מושבתת, ו-Setup = Close crosses a level. השדה **Level** מתחיל במחיר הכניסה של הציור, מעוגל ל-tick (למשל 21.44). ללחוץ **Run**: מופיע שלד טעינה, ואחריו כרטיס **Setup history**.
303. ‏[DT1] בכרטיס: ה-hit rate נטו, ה-break-even, רווח הבר-סמך של Wilson ומספר ה-configurations שנוסו, ופסק דין (‏Above / Below / Cannot tell yet / Costs). בטבלה שורות All history, ‏Since…, ‏Random bar ו-Random bar, recent, עם עמודות **R gross** ו-**R net** זו ליד זו. ‏"Against a random bar" מראה את ה-lift נטו ואת ה-t שלו. זו התשובה לשאלה אם ה-setup מנצח נר אקראי אחרי עלויות.
304. ‏[DT1] לשנות Commission ל-0: מופיעה ההערה "The drawing or the fields changed since this Run". ללחוץ Run: ה-break-even יורד, ו-"configurations tried" עולה ל-2. ‏Run נוסף על אותו טופס לא מעלה את המספר.
305. ‏[DT1] לעבור ל-5m (בשעות שיש נתונים): **Opening-range breakout** פעיל, עם Range = 30 min. ‏Run. אם טבלת ה-spread של הסימבול מוכנה, ה-spread נגבה; אחרת מופיעה ההודעה "Spread not charged: …". לפתוח **Details**: טבלת regime × volatility (תא עם פחות מ-20 כניסות מראה "too few"), ה-MAE/MFE והכניסות האחרונות עם ה-R שלהן.
306. ‏[DT1] ‏Setup = A strategy's entries: לבחור אסטרטגיה שמורה או קובץ Python, ואז Run. ה-Random bar זהה לזה של ה-level באותו סימבול ואינטרוול. לעבור ל-SPY: ה-Level חוזר למחיר הכניסה של הציור, ולא נשאר הערך שהוקלד ב-AAPL.
307. ‏[DT1] ‏**Save as my default**: ב-**Settings → My defaults** מופיע "Setup history" עם Setup, ‏Commission, ‏Slippage ו-Spread. לשנות שם את Commission, לחזור ל-History ולוודא שהטופס התעדכן. ‏**Reset to app default** מחזיר את ה-Opening range, ‏0.05% ו-Paid.
308. ‏[DT1] ‏**Settings → Day trading**: ‏Interval confidence = 99%, ואז Run: הרווח רחב יותר. ‏Reset section מחזיר ל-95%, ו-Undo מחזיר. בחיפוש להקליד `confidence`: מופיע "Interval confidence · Day trading". ‏Near (‏5) גדול או שווה ל-Far (‏15) לא נשמר.
309. ‏[DT1] בתחתית הטאב, הערת survivorship והקישור "how it is measured" פותח את דף ה-Learn **Setup history**: הדוגמה המחושבת (‏p* ברוטו 33.0%, נטו 36.3%), ‏Wilson ו-Šidák, ‏MAE/MFE והמגבלות.
310. ‏[DT1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_setup_history.py tests/golden/test_golden_setup_history.py tests/property/test_setup_history_properties.py tests/api/test_setup_history.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/components/SetupHistoryPanel.test.tsx src/components/setupHistoryView.test.ts src/store
   npm run e2e -- --trace off e2e/guide-coverage.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.
**מסלול Phase DT, המשך: ‏DT2 (שעון הסשן) ו-DT3 (כללי יציאה), ‏ADR 0124**
323. ‏[DT2] על AAPL ב-1D לצייר Trade plan: בטאב Plan יש תיבה **Same time of day (intraday bars only)** מושבתת, ובחלק החדש **Exit rules** ה-Stop rule הוא Manual עם ההודעה "The stop and target as drawn". הטבלה Chances והמספרים זהים למה שהיה לפני הסבב.
324. ‏[DT2] לעבור ל-5m (בשעות שיש נתונים, עם חודש של נרות לפחות) ולצייר Trade plan בבוקר. לסמן **Same time of day**: מופיעה שורה "Same time of day: paths that started within ±2 bars…", עם שעת ה-flat-by של אותו יום ומספר הנרות שנשארו. בטבלה עמודות **All history** ו-**Since …** (60 ימים), השורה **Still open at flat-by** ו-**Price at flat-by** (‏5%, ‏median, ‏95%) במחירים עולים, גם ב-Short. ‏"Neither by bar … or flat-by". מתחת ל-Calibration הערה שהיא של התוכנית הרגילה.
325. ‏[DT2] כשאין מספיק מסלולים מופיע "No plan: … fewer than 100 past paths at this time of day: widen ± k". ב-**Settings → Day trading → Session clock** להעלות את **Same time of day, ± bars** ל-5: מספר המסלולים עולה.
326. ‏[DT2] ‏**Flat by** = My time, ו-**My flat-by time** = 15:30 (שעון ניו יורק). שעה לא חוקית (25:00) מסומנת ולא נשמרת. בטאב Plan שעת ה-flat-by זזה ל-15:30, והאופק מתקצר. כניסה אחרי 15:30 נותנת "No plan: … draw the entry earlier, or turn Same time of day off". ביום מסחר מקוצר (למשל 2025-11-28) ה-close של 13:00 קובע.
327. ‏[DT2] בטאב **History** עם flat-by של 15:30, ‏Run: הכניסות נסגרות ב-15:30, ו-"configurations tried" עולה ב-1. עם Flat by = The close, המספרים ומספר ה-configurations כמו ב-DT1.
328. ‏[DT3] ב-**Exit rules**, ‏Stop rule = **% from the entry**, ‏Distance = 1%, ‏Target = 2R: מופיעים הסטופ והיעד על ה-tick, ובדיקת ה-spread ("The spread at that time of day is …: a stop at … or beyond passes", או "Spread floor not checked: …"). ‏**Apply to the drawing** מזיז את היעד והסטופ של הציור פעם אחת. לחיצה נוספת לא מזיזה שוב.
329. ‏[DT3] ‏Stop rule = **K × ATR(14)** עם K = 2: מופיע ה-ATR. ‏**Opening range: mid** ו-**low (long) / high (short)** ב-5m: מופיע הטווח של 30 הדקות (ה-Range של טאב History). כניסה לפני שהטווח נגמר: "The 30-minute opening range is still forming at the entry", ו-Apply כבוי. ב-1D שתי האפשרויות מושבתות עם "(intraday bars only)".
330. ‏[DT3] הסירובים, כל אחד עם התיקון שלו, ו-Apply כבוי: סטופ צמוד מדי (ה-mid של טווח צר) נותן "The stop is too close to the entry for the spread…"; יעד שה-close האחרון כבר עבר נותן "The last close is already beyond the target"; כניסה אחרי flat-by נותנת "The entry is at or after flat-by…".
331. ‏[DT3] ‏Stop rule = **From history (MAE/MFE)** לפני Run: "Run the History tab first". ‏Run ב-History, וחזרה ל-Plan: הסטופ מעבר ל-MAE של המנצחים ב-90% והיעד ב-MFE של כל הכניסות ב-50%, עם הסימון in-sample. אחרי Apply ה-R של הציור משתנה, אבל ה-From history נשאר באותם מחירים. אם מזיזים את הכניסה: "The entry moved since the History tab's Run: Run it again".
332. ‏[DT3] ‏**Save as my default** בטופס: ב-**Settings → My defaults** מופיע **Exit rules** (‏Stop rule, ‏Stop distance %, ‏K × ATR(14)). ב-**Settings → Day trading → Exit rules**: ‏Target with a stop rule (R), האחוזונים של MAE ו-MFE ו-**Stop at least × the spread**. כשמשנים את הכפולה ל-1, הסטופ הצמוד עובר.
333. ‏[DT2/DT3] הקישור "how it is measured" פותח את דף ה-Learn **Trade plan**, עם הסעיפים החדשים "Same time of day and flat-by" (דוגמה: ‏10:30, ‏205 מסלולים, ‏64 נרות עד 15:55, ‏28 ביום המקוצר) ו-"Exit rules" (טבלת הדוגמה: ‏99.00, ‏99.14, ‏99.97 נדחה, ‏99.55, ‏99.38).
334. ‏[DT2/DT3] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis tests/golden/test_golden_session_clock.py tests/property/test_session_clock_properties.py tests/api/test_session_clock.py tests/api/test_setup_history.py tests/api/test_trade_plan.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/components/TradePlanPanel.test.tsx src/components/SetupHistoryPanel.test.tsx src/components/exitRulesView.test.ts src/components/SettingsDialog.test.tsx src/store
   npm run e2e -- --trace off e2e/guide-coverage.spec.ts e2e/drawings.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT4 ו-DT5 (גודל והבדיקה לפני עסקה, ‏ADR 0126)**
347. ‏[DT4] לצייר Trade plan על AAPL (‏1D), ולפתוח בטאב **Size & check**: שורת הגודל ("Long N at …: −$… at the stop (a plan, not a guarantee), bound by …"), המחיר האחרון עם הגיל שלו ("Last price: …, 3 min old"), וטבלת **Sizing limits** עם השורה הקובעת מסומנת "(binding)". בלי Run ב-History, שורת Kelly היא **Not computed** והסולם Thin (רבע מה-max loss).
348. ‏[DT4] בטאב **History**, ‏Run על אותו ציור, וחזרה ל-Size & check: שורת Kelly ("Kelly at the hit rate's lower bound: …"), חלק ה-neither, וטבלת **Evidence criteria** (‏Firings, ‏Interval width, ‏Recent hit, ‏PBO "Skipped"). להזיז את הציור: Kelly חוזר ל-Not computed עד Run חדש.
349. ‏[DT4] לבטל **Enter now, at the market** כשהמחיר כבר מעבר לכניסה (long שהכניסה שלו מעל המחיר): שורה "A resting order at … is already past it". לסמן שוב, כשהמחיר הטרי גרוע מהכניסה: הגודל לפי המחיר הטרי ("Sized at it, the worse price"), ואם reward to risk יורד מתחת למינימום, הגודל 0 עם ההסבר. ב-Replay התיבה כבויה.
350. ‏[DT5] ‏**Pre-trade check**: ‏PASS או BLOCK, וכל סיבה עם **Blocks:** או **Warning:** ו-**Fix:**. מחוץ ל-09:45 עד 15:30 (שעון ניו יורק): ‏BLOCK על החלון. מחיר ישן מ-15 דקות: ‏BLOCK על גיל המחיר ("The price is 2 days old (at most 15 minutes)").
351. ‏[DT5] ‏PASS (בשעות המסחר) → **Add to today’s entries** → **Add it**: הרשומה ב-**Today’s entries**, והשורה "Today at the stops with this one" גדלה. אותו ציור שוב: ‏BLOCK על duplicate. ‏**Remove** מחזיר. להזיז את הציור כשהאישור פתוח: האישור נסגר.
352. ‏[DT5] ‏**Account** = חשבון paper (מ-Agents): ההון והמזומן שלו בשורה "Account: paper account …", הפוזיציות שלו ב-"Counted" (בלי סטופ: "1-day 99% VaR"), ועסקאות שסגר היום נספרות בעסקאות היום. ביצוע בצד ההפוך של פוזיציה שהחשבון מחזיק: "an exit, only warned" (ובצד ההפוך של רשומה ב-Today’s entries אין exit). שום דבר לא נכתב לחשבון.
353. ‏[DT5] ‏**Check a list**: ‏Add the drawing שלוש פעמים, לשנות סמל ומשקל (למשל MSFT, ‏3), ‏Budget, ‏**Check the list**: טבלת **Checked list** עם הפרוסה ("capped" או "dropped"), היחידות, הגבול הקובע (גם "Slice"), גיל המחיר ו-PASS/BLOCK עם הסיבות. שורה חוזרת על אותו סמל וצד: duplicate. עם מזומן קטן ב-Settings, השורה השנייה קטנה, כי הראשונה כבר השתמשה במזומן.
354. ‏[DT4/DT5] ‏**Settings → Day trading**: החלקים **Sizing** ו-**Pre-trade check** (‏1% ו-3%, ‏cap ‏25%, הזמנה עד $25,000, ‏buffer ‏5%, ‏rr ‏1.5, חמש עסקאות ביום, החלון). ‏0 בשדה = כבוי. שינוי משנה מיד את הטאב; סולם שלא בסדר (moderate מעל strong) חוזר לברירת המחדל.
355. ‏[DT5] ב-Agents, כרטיס של פקודה (ticket), בחלק Size: ‏**Check against my limits** מציג את אותו גודל ובדיקה למספרים של המודל (בלי Kelly ובלי סולם), והמספרים של הכרטיס לא משתנים.
356. ‏[DT4/DT5] הקישור "how it is sized and checked" פותח את דף ה-Learn **Sizing a trade and the pre-trade check**, עם ההערה על כלל ה-PDT (‏FINRA ביטלה אותו, ולכן אין שמירה כזו).
357. ‏[DT4/DT5] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_position_size.py tests/unit/analysis/test_pre_trade.py tests/api/test_trade_size.py tests/api/test_accounts.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/components/SizeCheckPanel.test.tsx src/components/CheckListSection.test.tsx src/components/sizingView.test.ts src/agents/TicketCheck.test.tsx src/components/SettingsDialog.test.tsx
   npm run e2e -- --trace off e2e/guide-coverage.spec.ts e2e/drawings.spec.ts e2e/number-fields.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT6 ו-DT7 (סורק ORB, הכללים היומיים והתראות מהתוכנית ומהשעון, ‏ADR 0127)**
358. ‏[DT6] ב-Strategy, ברשימת הקבצים: קבוצה **Built-in daily rules (read only)** עם חמשת הכללים (‏`daily_close_high`, ‏`daily_bull_flag`, ‏`daily_reclaim_mean`, ‏`daily_rsi_oversold`, ‏`daily_oversold_bounce`). להריץ אחד מהם ב-backtest על AAPL (‏1D): הוא רץ כמו קובץ Python רגיל. שמירת קובץ בשם של כלל מובנה נדחית ("is a built-in strategy").
359. ‏[DT6] ברצועת הצד, הכפתור **Scan** (קבוצת Market): טבלה של הרשימה הפתוחה, הכי נסחרים קודם, עם State (‏Not open yet, ‏Range forming, ‏Waiting, ‏Matched the rule, ‏Expired, ‏No data), ‏Level, ‏Last עם הגיל שלו ("2 min old"), ‏Distance ו-Rel. volume. בתחתית: הטקסט על הטיית הניצולים, ו-"A row matched a rule; it is not a buy and not advice. Paper only."
360. ‏[DT6] ‏**Side** = Both: שורה ל-long (↑) ושורה ל-short (↓) לכל סמל. ‏**Universe**: הסריקה עוברת ל-universe (רק מניות ו-ETF של ארה"ב; השאר תחת "Left out" עם הסיבה). ‏**Scan now** סורק שוב. בשעות המסחר הטאב מתרענן לבד בכל סגירה של נר 5m, עד סוף חלון הכניסה.
361. ‏[DT6] ‏**Settings → Day trading → Scan**: ‏Opening range, ‏Volume multiple (‏0: כבוי), ‏Rank by, ‏Relative volume over, ‏Liquidity minimum ו-Scan the universe. שינוי Side ב-Settings משנה מיד את הטאב (כל עוד לא שונה בטאב עצמו).
362. ‏[DT6] בשעות המסחר, על שורה ב-Waiting: ‏**Alert me** יוצר התראת ORB להיום ("Alert set: … ORB long trigger (15 min)"), והיא מופיעה בטאב Alerts עם "on <היום>".
363. ‏[DT7] לצייר Trade plan על AAPL, ובטאב Plan: ‏**Alert my plan**. ההודעה "Alerts set for <יום>: the stop, the target and flat-by." ובטאב Alerts שלוש התראות: "AAPL stop …", ‏"AAPL target …", ‏"AAPL flat by 15:55", כולן "on <יום>". ב-long הסטופ crossing down והיעד crossing up; ב-short הפוך. תוכנית של יום שעבר מתוארכת להיום, או לסשן הבא אחרי הסגירה.
364. ‏[DT7] ‏**Create alert** (‏Alt+A), ‏Watch = **Time of day**: ‏At (exchange clock) ו-Before the close (מסומן לבד לשעה אחרי 15:00). ‏Trigger = Every day. שעה שכבר עברה היום: ההודעה אומרת "Its time had passed today: from the next trading day". אין צלצול בסוף שבוע או בחג.
365. ‏[DT7] ‏Watch = **Opening bell** (‏Minutes after the open), ‏**% move from yesterday's close** (‏Direction ו-Move %, פעם ביום), ‏**ORB trigger** (‏Side, בלי Trigger ובלי תאריך). ב-Price: ‏Trigger = **Re-arm when the price is back** (רק למחיר; מעבר ל-Watch אחר מחזיר ל-Only once).
366. ‏[DT7] ‏**Only on (exchange date, optional)**: התראה מתוארכת ליום עתידי מראה "on <תאריך>", ולא מצלצלת לפניו. תאריך של יותר משבעה ימים אחורה נדחה עם הסבר.
367. ‏[DT7] בטאב Alerts: התראה שהיום שלה עבר מסומנת **Expired**, ‏Resume כבוי, והכפתור **Delete expired (n)** מוחק את כולן. ‏re-arm אחרי צלצול: "Waiting for the price back". צלצול שהוחמץ כש-ChartLab היה סגור (באותו יום): ביומן "late, due <שעה>".
368. ‏[DT7] ‏**Settings → Day trading → Alerts**: ‏Re-arm when the price is back by %, ‏% move from yesterday's close, ‏Flat-by alert minutes before, ‏Opening bell minutes after the open. התראה חדשה מתחילה מהערכים האלה.
369. ‏[DT7] התראות שנוצרו לפני הסבב (מחיר ואינדיקטור) נשארות כמו שהיו, ומתנהגות אותו דבר. 100 התראות לכל היותר: ההודעה אומרת כמה למחוק, ואם יש expired, מציעה למחוק אותן. מעל 30 סמלים ב-stream, הטאב כותב אילו נקראים כל 15 שניות.
370. ‏[DT6/DT7] דפי ה-Learn: חמשת הכללים (‏20-day closing high ועוד), **The ORB scan** (עם הטיית הניצולים) ו-**Alerts of the plan and the clock**.
371. ‏[DT6/DT7] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_alerts_clock.py tests/unit/data/test_alerts.py tests/api/test_alerts.py tests/api/test_scan.py tests/api/test_strategies.py tests/golden/test_golden_daily_rules.py tests/golden/test_golden_orb_scan.py tests/property/test_daily_rules_properties.py tests/property/test_orb_scan_properties.py; cd ..
   cd frontend; npx vitest run src/components/ScanPanel.test.tsx src/components/AlertForm.test.tsx src/components/AlertMyPlan.test.tsx src/components/scanView.test.ts src/api/alerts.test.tsx src/api/scan.test.ts
   npm run e2e -- --trace off e2e/scan.spec.ts e2e/alerts.spec.ts e2e/guide-coverage.spec.ts e2e/drawings.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT8 (חדשות לפני העסקה, ‏ADR 0128)**
372. ‏[DT8] בטאב News של AAPL: ליד כל כותרת, אחרי המקור והשעה, התנועה של יום הכותרת מסגירת אתמול: "-1.23% from yesterday’s close" (ובזמן המסחר גם "…, 30 s old"). כותרת אחרי הסגירה או בסוף שבוע שייכת ליום המסחר הבא, ולפני הפתיחה כתוב "not open yet", אף פעם לא 0% של שבת.
373. ‏[DT8] יום שזז 3% או יותר לכל כיוון מסומן **MOVING**. מתחת לכל כותרת התגיות שלה (למשל `earnings`, `people`, `regulatory`), ובלי שום "חיובי" או "שלילי".
374. ‏[DT8] ‏**New since you looked:** לסגור את הטאב, לחכות לכותרת חדשה (או לבחור סמל שלא נפתח שבוע), ולפתוח שוב: הכותרות שהגיעו מאז מסומנות **New**, וליד הכותרת "Latest headlines" הכפתור **Mark all seen (n new)** מנקה אותן. אחרי restart של ChartLab הסימון נשמר (הוא ב-app.db). ב-replay אין New.
375. ‏[DT8] ‏**Next earnings** (מניה בלבד, לא ETF): להקליד תאריך, לבחור When (‏Time unknown, ‏Before the open, ‏After the close) ו-**Save date**. אחרי רענון הדף התאריך עדיין שם, ו-**Clear date** מוחק אותו. מתחת לטופס מוצגות כותרות ה-earnings של הימים האחרונים.
376. ‏[DT8] לצייר Trade plan שמחזיק את התאריך (למשל כניסה יום לפני דוח After the close): בטאב Plan, מתחת ל-Alert my plan, מופיע **Earnings** עם "Earnings inside the trade: <תאריך>, after the close". בלי תאריך: **Unknown**, "Earnings date unknown: none entered (News tab)". עסקה שנגמרת לפני הדוח: "Next earnings after the trade". עם Same time of day העסקה נגמרת ב-flat-by, ודוח After the close של אותו יום יוצא "after the trade".
377. ‏[DT8] ב-**Size & check** אותה אזהרה מופיעה ברשימת הסיבות כ-**Warning** עם Fix, וה-PASS נשאר PASS (אף פעם לא BLOCK).
378. ‏[DT8] ‏**Settings → Day trading → News:** ‏MOVING at % from yesterday’s close, ‏New and earnings headlines, days back, ו-Tags shown (עשר תיבות). להסתיר תגית: היא נעלמת מהטאב, והספירה לפי נר, הסימונים בגרף וה-event study לא משתנים. החיפוש בהגדרות מוצא את שלושתן.
379. ‏[DT8] דף ה-Learn **News before the trade**: טבלת המילים של כל תגית (בדיוק כמו בקוד), "חדש מאז", הנוסחה של התנועה, ‏MOVING ואזהרת הדוח.
380. ‏[DT8] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_day_move.py tests/unit/data/test_news_tags.py tests/unit/data/test_earnings.py tests/api/test_news_before_trade.py tests/api/test_news.py tests/api/test_trade_size.py tests/unit/data/test_alerts.py; cd ..
   cd frontend; npx vitest run src/components/NewsPanel.test.tsx src/components/newsView.test.ts src/components/EarningsWarning.test.tsx src/components/SizeCheckPanel.test.tsx src/components/TradePlanPanel.test.tsx src/api/news.test.ts
   npm run e2e -- --trace off e2e/news.spec.ts e2e/guide-coverage.spec.ts e2e/drawings.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT11 (הסתברות אחת מכוילת וטווחי conformal, ‏ADR 0130)**
393. ‏[DT11] על AAPL ‏1D לצייר Trade plan (כניסה, target ו-stop). ב-Trade plan יש עכשיו ארבעה טאבים: ‏Plan, ‏History, ‏Size & check ו-**Odds**. בטאב Odds: ‏Meta-label model = None, כפתור Run, ומתחתיו "The setup input is the History tab’s form: …" עם ה-setup של הטופס ב-History.
394. ‏[DT11] ‏**Run**: ‏Skeleton קצר, ואז כרטיס Odds: אחוז אחד, "P(target before stop), calibrated", ‏Badge "Beats the constant" או "Does not beat the constant", ו-Brier combined ו-constant עם 3 ספרות, ‏Break-even, before costs ו-Events now. אם לא מנצח את הקבוע, הכיתוב אומר שהמספר הוא ה-base rate ולא edge (שום דבר לא מוסתר).
395. ‏[DT11] טבלת **Out of sample**: ‏Combined, כל מקור לבד (‏Forecast, ‏Meta-label, ‏Regime, ‏Setup history, ‏Session clock) ו-Constant (the base rate), עם Brier ומספר הנרות, ומתחתיה דיאגרמת ה-Reliability.
396. ‏[DT11] טבלת **The sources now**: כל מקור Kept עם המשקלים שלו, ‏"Weight 0: adds nothing" (הוסר כי המודל הצליח באותה מידה בלעדיו), או "Left out" עם הסיבה (ב-1D: ‏Session clock "intraday bars only"; ‏Meta-label "no saved model chosen"), ועמודה Kept in refits באחוזים.
397. ‏[DT11] טבלת הטווחים: שמונה שורות (‏Forecast ו-Zero, ‏Split ו-Normalised by volatility, ‏80% ו-90%), עם Stated ליד Measured ("…% of n"), הטווח עכשיו ב-% ובמחירים. לגרור את ה-target כך שהציור יהיה ארוך מ-60 נרות ו-Run: שורות ה-Forecast נעלמות, ו-Forecast "Left out: the forecast's horizon is 60 bars at most".
398. ‏[DT11] לבחור מודל שמור ב-**Meta-label model** ו-Run: בלי כרטיס Meta-label filter שחושב, השורה אומרת "not computed yet: open the model's Meta-label filter card". אחרי פתיחת הכרטיס ו-Run נוסף, המקור נכנס (או "the model has no walked trade on this symbol and side").
399. ‏[DT11] ב-History לשנות את ה-Setup (למשל ל-Close crosses a level), לחזור ל-Odds: השורה מתחת לשדות מתעדכנת, וכתוב "The drawing or the fields changed since this Run". ב-5m (‏intraday) מקור ה-Session clock נכנס.
400. ‏[DT11] ‏**Settings → Day trading → Probabilities**: ‏Range coverage, lower % (80) ו-higher % (90), ‏Calibration (‏Auto, ‏Isotonic, ‏Platt), ‏Platt below, calibration points (500), ‏Least events (50) ו-Least residuals (100). לשים Least events = 10000 ו-Run: אין אחוז, הכרטיס "Not enough yet" עם "(x of 10,000 events)", ובטווחים "Not enough yet (… residuals)" בלי מספר. ‏Reset section מחזיר הכול.
401. ‏[DT11] דף ה-Learn **Odds** (הקישור "how it is measured"): הנוסחאות של stacking, ‏purging וה-embargo, ‏isotonic ו-Platt, ‏Brier, ‏split conformal והגרסה המנורמלת, ההבטחה של conformal, הנחת ה-exchangeability, ומה היא לא אומרת. "A probability is information, not a recommendation."
402. ‏[DT11] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_odds.py tests/golden/test_golden_odds.py tests/api/test_odds.py tests/api/test_setup_history.py tests/unit/test_meta_filter.py tests/golden/test_golden_setup_history.py; cd ..
   cd frontend; npx vitest run src/components/OddsPanel.test.tsx src/components/oddsView.test.ts src/components/SetupHistoryPanel.test.tsx src/store
   npm run e2e -- --trace off e2e/drawings.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT12 (כרטיס "למה" ומה היה משנה את ההחלטה, ‏ADR 0132)**
417. ‏[DT12] על AAPL ‏1D לצייר Trade plan, ובטאב **Odds** ללחוץ Run. מתחת לכרטיס של DT11 (עם האזהרה "Does not beat the constant" אם היא שם, תשובה 9) יש אזור **Why this probability**: טבלה עם Intercept, שורה לכל עמודה של כל מקור Kept (‏Now, ‏Standardised x, ‏Weight β, ‏β · x), שורת "unknown now" לכל דגל, ו-**Log-odds, the sum**. מקור עם משקל 0 או Left out אין לו שורה.
418. ‏[DT12] השורה שמתחת לטבלה: "sigmoid(L) = … before the calibration; Isotonic: linear between (…) and (…)" (או "flat at … on this step" על מדרגה שטוחה, "flat at … beyond its knots" מעבר לקצוות, או Platt עם a ו-b) "gives p, against the break-even …: it reaches it / it falls short". ה-p וה-break-even זהים למספרים בכרטיס של DT11.
419. ‏[DT12] אזור **What would change the decision**: "The log-odds at which p meets the break-even: …" (נקודה, טווח עם "a flat step of the map at the threshold", או "every / no log-odds reaches it"). טבלת **Input, the rest held**: לכל עמודה הערך שבו p פוגש את ה-break-even ("at X", ‏"from X to Y", ‏"up to X", ‏"from X up"), דגל מראה "toggled, p would be …", ועמודה שלא יכולה להגיע אומרת למה.
420. ‏[DT12] טבלת החיפוש של הנר האחרון: **Close, now …** בטווח של ±4σ√h עד tick, ו-**Wicks times k, now 1.00** מ-0 עד 4 בדיוק 0.01. בכל שורה Lower ו-Higher: "between X and Y" או "None in the range". ההערה: "Each is searched alone", ושזה what-if של המודל, לא סיבה ולא המלצה. אם אף מקור Kept לא קורא את המחיר: "no input the model keeps reads the price: neither changes p".
421. ‏[DT12] טאב **Size & check**: אזור **How each limit is computed**: לכל גבול ממה הוא עשוי, כמה הוא מרשה ב-$, במה מחלקים ("the risk a unit" או "the price"), ויחידות לפני ואחרי עיגול; הגבול הקובע מסומן "(binding)" ומספר היחידות שלו זהה לכרטיס של DT4.
422. ‏[DT12] ההערה שמתחת: "Sized as this screen would after the stop moves (no History Run, so no Kelly and a thin ladder), a limit on … binds now; with the stop at X … the other kind would." (או "none, …" עם הסיבה), ו-"Reward to risk falls to your minimum with the stop at X: farther, the check blocks." לגרור את ה-stop מעבר ל-X: ה-check חוסם על Reward to risk.
423. ‏[DT12] אזור **Every rule of the check**: כל הכללים, גם אלה שעוברים, עם State, ‏Value, ‏Threshold (עם האופרטור) ו-Room. ה-Pass וה-Block זהים לפסק הדין של DT5 (למשל "Stop on the losing side" ‏Pass). כלל שעבר עם Room שלילי מופיע רק עם הערה שמסבירה למה.
424. ‏[DT12] ‏**Settings → Day trading → What would change it**: ארבעה שדות: ‏"Close searched, sigmas times the square root of the horizon" (4), ‏"Range searched, up to this multiple of the wicks" (4), ‏"Range's tolerance" (0.01) ו-"Grid points each side before the bisection" (40). לשים את הראשון = 1 ו-Run ב-Odds: טווח החיפוש של ה-Close צר יותר. ‏Reset section מחזיר הכול. אף מספר של DT11 או DT4 לא זז בגלל השדות האלה.
425. ‏[DT12] דף ה-Learn **Why: the terms and what would change the decision** (הקישור "how it is computed"): הסכום של ה-log-odds, ההיפוך של ה-isotonic וה-Platt, הפתרון של קלט אחד (ליניארי, וריבועי בשעון הסשן), החיפוש על הנר האחרון, ה-stop שמחליף את סוג הגבול, ומה זה לא אומר.
426. ‏[DT12] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_why.py tests/golden/test_golden_why.py tests/api/test_why.py tests/api/test_odds.py tests/api/test_trade_size.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/components/whyView.test.ts src/components/OddsWhy.test.tsx src/components/SizeWhy.test.tsx src/components/OddsPanel.test.tsx src/components/SizeCheckPanel.test.tsx
   npm run e2e -- --trace off e2e/drawings.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT13 (יומן ההחלטות וכיול הביטחון שלך, ‏ADR 0133)**
427. ‏[DT13] על AAPL לצייר Trade plan, ובטאב **Odds** ללחוץ Run. לעבור ל-**Size & check**: מתחת ל-Pre-trade check יש אזור **Record decision**. השורה "DT11’s probability: …, frozen with the decision" מראה את ה-p של ה-Run. הכפתורים **Record as entered** ו-**Record as skipped** מושבתים עד שמקלידים אחוז שלם בין 1 ל-99.
428. ‏[DT13] להקליד 65, הערה, וללחוץ **Record as entered**: מופיע "Recorded as entered, AAPL at your 65.00%: see the Journal tab". להזיז את ה-target ולחזור: השורה של DT11 אומרת "none (the drawing changed since the Odds Run)". ב-Bar Replay, או על גרף של שניות, הכפתורים מושבתים, ו-tooltip מסביר למה.
429. ‏[DT13] טאב חמישי **Journal**: ההחלטה ברשימה עם השעה, Entered, ‏65.00%, ‏DT11 ו-**Open**, ומתחת מה שהוקפא: entry/stop/target לפי ה-tick, היחידות מול הגודל של DT4, רמת הראיות, PASS או BLOCK ואילו כללים הופרו. אם נכנסת מול BLOCK, או עם יותר יחידות מהגודל, מופיע "Entered against a BLOCK" או "Larger than the size". ההחלטה לא נכנסת ל-Today's entries.
430. ‏[DT13] שתי דיאגרמות אמינות (שלך ושל DT11 על אותן החלטות), טבלת **Brier score** (You, all / You, with DT11 / DT11 מול Constant) וטבלת הסלים: מתחת ל-20 החלטות סגורות, ומתחת ל-5 בסל, מופיע "Not enough yet" בלי מספר.
431. ‏[DT13] ‏**Add a note** מוסיף שורה "Later: …". ‏**Void it** דורש סיבה: ההחלטה נשארת ברשימה עם "Void: …", ויוצאת מהציונים. ההחלטה עצמה לא משתנה. ‏**Only AAPL** מסנן לסימבול של הגרף.
432. ‏[DT13] אחרי שהחלון של החלטה עובר (למשל החלטה על 5m עם h קטן, למחרת): התוצאה מופיעה (Target, ‏Stop, ‏Neither או Not filled, עם R), נקבעת פעם אחת, ולא זזה גם כשמשנים הגדרות. טבלת **Your rules** סופרת: מי שהפר כלל, מי ששמר, ומי שדילג.
433. ‏[DT13] ‏**Settings → Day trading → Journal**: ‏Reliability bins (10), ‏Decisions a bin needs (5) ו-Decisions a Brier score needs (20). לשים 1 ו-1: הסלים והציונים מראים מספרים. החלטה שכבר נרשמה לא משתנה. ‏Reset section מחזיר הכול.
434. ‏[DT13] דף ה-Learn **The decision journal** (הקישור "how it is scored"): מה מוקפא, איך נקבעת התוצאה (הכלל של DT1, ומילוי בתוך נר בצד השמרני), ‏Brier, הקבוע של Laplace, הסלים ו-Wilson.
435. ‏[DT13] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/golden/test_golden_decisions.py tests/property/test_decisions_properties.py tests/unit/analysis/test_decisions.py tests/unit/storage/test_decisions_store.py tests/api/test_journal.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/components/journalView.test.ts src/components/JournalPanel.test.tsx src/components/RecordDecision.test.tsx src/components/SizeCheckPanel.test.tsx src/components/OddsPanel.test.tsx
   npm run e2e -- --trace off e2e/drawings.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts e2e/a11y.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT14 (שולחן המסחר היומי, ‏ADR 0135)**
‏450. ‏[DT14] בסרגל הימני, בקבוצת Market אחרי Scan, יש אייקון חדש **Desk**. הטאב מראה שורה "AAPL: N of 11 steps done." ומתחתיה 11 שלבים לפי הסדר: Scan, ‏News and earnings date, ‏Trigger, ‏Exits, ‏Setup history and session clock, ‏Calibrated odds and range, ‏Size and evidence, ‏Pre-trade check, ‏Why card, ‏Alerts from the plan, ‏Record in the journal. לכל שלב יש מצב (Done, ‏Waiting, ‏Missing, ‏Blocked, ‏Stale) עם סימן ועם הסיבה במילים. לחיצה על שלב פותחת בתוכו את הרכיב של הטאב עצמו, ורק שלב אחד פתוח בכל פעם.
‏451. ‏[DT14] בשעות המסחר, על סימבול שה-Scan מצא: שלב Scan הוא Done ("is in the scan: it matched the rule"), ושלב Trigger מראה את המחיר, את השעה ואת הגיל של הסגירה האחרונה. ‏**Draw the plan** עובר ל-5m ומצייר Trade plan: הכניסה בסגירה של הנר הסגור האחרון, ה-stop וה-target לפי כלל ה-opening range ו-R של Settings › Day trading › Exits. מופיע toast "Drawn on 5m: …", ושלב Exits הופך ל-Done "The stop and the target stand (a plan, not a guarantee)".
‏452. ‏[DT14] כשכללי היציאה מסרבים (למשל stop בצד הלא נכון), שום דבר לא מצויר, ובשלב מופיעה רשימה "Why it is not drawn" עם הסיבות של ה-endpoint. החלפת סימבול מוחקת את הרשימה.
‏453. ‏[DT14] שלב Setup history: ‏**Run** (על 5m צריך לפחות חודש של נרות 5m, אחרת השלב אומר "The History Run failed" ונשאר Missing). אחרי Run השלב הוא Done, ואחרי כמה נרות הוא אומר "N bars ago". הזזת ה-stop על הגרף הופכת אותו ל-**Stale** "The drawing moved since the History Run", ו-Run חדש מחזיר Done. מתחת לטופס מופיע שעון הסשן (המסלולים של ה-History).
‏454. ‏[DT14] שלב Calibrated odds: ‏**Run**, ואז Done "of this drawing and this bar". בנר חדש הוא **Stale** "A new bar since the Odds Run", ושלב Why card אומר שהוא צריך Odds Run על הציור ועל הנר האלה. כשה-p המכויל נמוך מ-break-even, ‏1/(1+R), שלב Pre-trade check מוסיף אזהרה "The calibrated probability … is under break-even" שאף פעם לא הופכת PASS ל-BLOCK. גם בטאב Size & check מופיעה אותה אזהרה.
‏455. ‏[DT14] השלבים Size, ‏Check ו-Why מראים את אותם חלקים של Size & check (גבולות, ‏PASS או BLOCK עם התיקון, כרטיס "למה"). תג **Skipped** מופיע רק על שלב שלא נעשה כשעשית פעולה בשלב מאוחר יותר (ציור, Run, התראות, החלטה). שלב שאומר לא (Blocked) או שהתיישן (Stale) לא מסומן Skipped.
‏456. ‏[DT14] שלב Alerts from the plan: ‏**Alert my plan** הופך אותו ל-Done "armed". השהיית התראת ה-stop בטאב Alerts מחזירה אותו ל-Waiting "Not every alert of the plan is armed". הזזת הציור הופכת אותו ל-Stale "at other prices".
‏457. ‏[DT14] שלב Record in the journal: בלי History Run על הציור הכפתורים כבויים עם הסיבה; כשה-check חוסם אפשר רק **Record as skipped**. ב-Settings › Day trading › Desk לבטל את "Require a History Run before a decision" ואת "No “entered” on a BLOCK": שני הכפתורים נפתחים. אחרי הקלטה השלב הוא Done, וטאב Journal מראה החלטה זהה לזו שנרשמת מ-Size & check על אותם קלטים. טאב Size & check עצמו לא השתנה.
‏458. ‏[DT14] ב-Settings › Day trading › Desk › Desk steps shown לבטל שלב: הוא נעלם מהרשימה, והמונה "of N steps" קטן. ב-Bar Replay השורה העליונה אומרת "read only", ‏Draw the plan, ‏Add to today’s entries ו-Record כבויים עם הסיבה.
‏459. ‏[DT14] הקישור "how the desk works" פותח את דף ה-Learn **The day-trade desk**, וכפתור ה-? של הטאב פותח את פרק המדריך **The day-trade desk** עם הצילום.
‏460. ‏[DT14] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_desk.py tests/api/test_trade_size.py tests/api/test_journal.py tests/api/test_settings.py tests/property/test_desk_properties.py tests/unit/test_alpaca_safety.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/desk src/components/SizeCheckPanel.test.tsx src/components/RightSidebar.test.tsx src/store
   npm run e2e -- --trace off e2e/desk.spec.ts e2e/a11y.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
**מסלול DT, המשך: ‏DT15 (סקילים של Claude, ‏ADR 0136)**
‏461. ‏[DT15] התקנה:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-skills.ps1
   ```
   צפוי: "Copied 19 folders to …\.claude\skills" (18 סקילים ועוד `chartlab-common`). ב-Claude Code, מכל תיקייה, הקלדה של `/chartlab-` מראה 18 סקילים. סקילים אחרים שיש לך ב-`~\.claude\skills` לא נגעו.
‏462. ‏[DT15] כש-ChartLab סגור: `/chartlab-plan AAPL --interval 1D --h 10` עונה בשורה אחת "ChartLab is not running at http://127.0.0.1:8000 …" ולא ממציא מספר.
‏463. ‏[DT15] לפתוח את ChartLab ולצייר Trade plan על AAPL ‏1D. ‏`/chartlab-plan AAPL --interval 1D --h N`, כש-N הוא רוחב הקופסה בנרות: הטבלה (P(fill), ‏P(target first), ‏E[R], ‏Kelly, ‏Brier) זהה למספרים בטאב Plan, באותן ספרות. בלי ציור התשובה היא "No Trade plan drawing on AAPL: draw one on the chart, or type --time, --entry, --target, --stop."
‏464. ‏[DT15] ‏`/chartlab-odds` ו-`/chartlab-why` עם אותם `--interval` ו-`--h`: ה-p, ‏"beats the constant" או "does not beat the constant", טבלת המקורות והטווחים זהים לטאב Odds אחרי Run. ‏why מראה את האיברים של ה-log-odds, את הסף ואת טבלת הגבולות של כרטיס "למה" של הגודל.
‏465. ‏[DT15] ‏`/chartlab-size AAPL` ו-`/chartlab-check AAPL`: היחידות, הגבול הקובע, ‏PASS או BLOCK עם הסיבות והתיקונים, כמו ב-Size & check לפני History Run (בלי Kelly, הסולם thin). רשימת Today's entries לא משתנה.
‏466. ‏[DT15] ‏`/chartlab-history AAPL --interval 5m --h 12 --setup orb` (צריך חודש של נרות 5m): הטבלה עם Wilson אחרי Šidák, פסק הדין והשורה "Counted among the trials (a configuration tried before is not counted again): m = …". אותו Run שני לא מגדיל את m. בטאב History, אחרי Run על אותה תצורה, אותו m.
‏467. ‏[DT15] ‏`/chartlab-session AAPL --interval 5m --h 12`, ‏`/chartlab-orb` ו-`/chartlab-news AAPL`: השעון עם flat-by, הסורק עם גיל כל סגירה ושורת ה-survivorship, והכותרות עם התגים ו-"new". אחרי news, "New since you looked" בטאב News לא השתנה.
‏468. ‏[DT15] כתיבה: `/chartlab-alert-plan AAPL` על ציור תוך-יומי. Claude מראה את הבקשה ("Nothing was sent. With --yes this sends POST /api/alerts/plan …") ושואל. אחרי "כן" יש שלוש התראות בטאב Alerts. ‏`/chartlab-alerts list`, ואז pause ו-delete על אחת מהן: כל אחת שואלת קודם. ‏Claude לא מפעיל את הסקילים האלה לבד (רק כשמקלידים אותם).
‏469. ‏[DT15] ‏`/chartlab-journal record AAPL --interval 5m --h 12 --skipped`: ‏Claude שואל מה ההסתברות שלך (1 עד 99) ולא מציע אחת. אחרי "כן" ההחלטה בטאב Journal. ‏`void ID --text "…"` משאיר אותה גלויה עם הסיבה, וההחלטה עצמה לא משתנה.
‏470. ‏[DT15] קריאה בלבד: `/chartlab-brief` (תנועות עם גיל כל מחיר, כותרות, עצירות ו-regime), ‏`/chartlab-scan <strategy>`, ‏`/chartlab-backtest <strategy> AAPL` (עם השורה שהריצות נספרו), ‏`/chartlab-risk AAPL` ו-`/chartlab-agents`. ‏`/chartlab-planner`: לתאר תוכנית חיסכון במילים; ‏Claude בונה את הבקשה, מראה אותה ומריץ. שום דבר לא נשמר ב-Planner.
‏471. ‏[DT15] ב-Settings › Numbers לשנות למשל percent ל-1 ספרה ו-Negative ל-brackets: הפלט של הסקילים עוקב (‏12.5%, ‏(1.20)) כמו המסך. דף המדריך **Claude skills** נפתח מ-Learn.
‏472. ‏[DT15] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/skills tests/unit/test_alpaca_safety.py tests/unit/test_guide.py; cd ..
   cd backend; uv run python -m ruff check . ../.claude/skills --config pyproject.toml; uv run python -m pyright; cd ..
   .\scripts\install-skills.ps1 -Remove
   ```
   צפוי: הכול passed, ‏ruff ו-pyright נקיים, ו-"Removed the ChartLab skills from …".

## הדמו של Phase DEF לפי סבבים (‏DEF0 עד DEF10)
הועבר כמו שהוא מ-`HANDOFF.md` ב-DEF11 (2026-12-10). במקומו, ב-HANDOFF, מסלול משותף אחד לפי סדר הסעיפים ב-Settings (צעדים 586 עד 689).

**מסלול Phase DEF: ‏DEF0 (מסמך ההגדרות ו-My defaults, ‏ADR 0119)**
271. ‏[DEF0] להפעיל את האפליקציה מהאייקון. ה-theme וה-accent שבחרת קודם נשארו (הם עברו מהדפדפן למסמך ב-`app.db` בפתיחה הראשונה).
272. ‏[DEF0] ללחוץ על גלגל השיניים (**Settings**): הדיאלוג גבוה, ובצד שמאל רשימת סעיפים: ‏Appearance, ‏Chart, ‏My defaults, ‏Storage ו-About. ‏↑ ו-↓ עוברים ביניהם. ה-`?` בכותרת פותח את הסעיף המתאים בפרק החדש **Settings** במדריך.
273. ‏[DEF0] בשדה **Search settings** להקליד `zone`: מופיע הכפתור "Time zone · Chart". לחיצה עליו פותחת את Chart. להקליד `qwerty`: ‏"No setting matches “qwerty”."
274. ‏[DEF0] ב-Appearance לבחור Paper, ואחר כך **Reset section**: חוזר ל-Dark, והודעה עם **Undo** מחזירה את Paper. ב-Chart לכבות Volume ואז **Reset all**: הכול חוזר לברירת המחדל, ו-Undo מחזיר.
275. ‏[DEF0] ‏**Export…**: יורד הקובץ `chartlab-settings.json`. לשנות theme, ואז **Import…** עם הקובץ: ה-theme חוזר למה שהיה בקובץ, ומופיעה ההודעה "Settings imported.". קובץ שאינו JSON (למשל קובץ `.txt` ששמו שונה ל-`.json`): הודעה אדומה "not a settings file", ושום דבר לא משתנה.
276. ‏[DEF0] סרגל הצד → **Risk**: לבחור Side = Short ו-Confidence = 95%, ואז **Save as my default**: מופיעה ההודעה "Saved as my default; also in Settings › My defaults.".
277. ‏[DEF0] לרענן (F5) ולפתוח שוב את Risk: הטופס נפתח על Short ו-95%. ב-**Settings → My defaults** מופיע "Risk tab" עם Position, ‏Side ו-Confidence. לשנות שם את Position ל-20,000, לפתוח שוב את Risk ולוודא שהוא נפתח על 20,000.
278. ‏[DEF0] ב-Risk ללחוץ **Reset to app default**: חוזר ל-10,000, ‏Long ו-99%, והכפתור מושבת. ב-My defaults מופיע "Nothing saved yet". (‏Delete ברשימה עובד באותו אופן, עם Undo.)
279. ‏[DEF0] לפתוח את האפליקציה בשני חלונות. בחלון אחד לשנות theme, ובשני לכבות Volume. אחרי רענון של שניהם נשמרים גם ה-theme וגם ה-Volume.
280. ‏[DEF0] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_settings.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/store src/components/SettingsDialog.test.tsx src/components/MyDefaultButtons.test.tsx
   npm run e2e -- --trace off e2e/shell.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF: ‏DEF1 (מספרים, ‏ADR 0120)**
281. ‏[DEF1] ‏**Settings → Numbers**: בראש הסעיף טבלת **Preview**, שורה לכל סוג (Price, ‏Change, ‏P&L, ‏Ratio וכו') ועמודות 2.345, ‏−2.345, ‏1,234,567.891 ו-0. בלי שינוי, הכול נראה כמו היום (2.35, ‏+2.35%, ‏0.00).
282. ‏[DEF1] ‏**Rounding** = Half to even: בשורה Number, ‏2.345 הופך ל-2.34. ‏**Digits after the point › Ratio** = 0: השורה Ratio מראה 2 ו-1,234,568. ב-Percent ו-Money יש רק 0 עד 2; ב-Statistic וב-₪/$ rate עד 4.
283. ‏[DEF1] ‏**Thousands separator** = Narrow space, ‏**Negative numbers** = Brackets, ‏**Zero** = Bare: ‏(2.34), ‏1 234 567.89 ו-0. לסגור את הדיאלוג: ה-watchlist, ה-Data window וה-KPI של Backtest מתעדכנים מיד, בלי רענון.
284. ‏[DEF1] ‏**Prices** = Fixed digits for every price, ‏**Price digits** = 4: המקרא, ציר המחיר וה-crosshair מראים 4 ספרות. לחזור ל-By the symbol’s tick.
285. ‏[DEF1] ‏**Negative numbers** = Red only, where coloured: השינוי היומי ב-watchlist וב-legend מופיע באדום בלי מינוס; טקסט שאינו צבוע (למשל השורה Number בתצוגה) שומר את המינוס.
286. ‏[DEF1] לכבות **Color gains and losses**: רווח והפסד בצבע הטקסט הרגיל, והמינוס חוזר. לכבות **Plus sign on gains**: ‏+2.35% הופך ל-2.35%.
287. ‏[DEF1] ‏**Large numbers** = Compact from 1M: בשורה Number, ‏1,234,567.891 הופך ל-1.23M; ה-Volume תמיד מקוצר.
288. ‏[DEF1] קליק ימני על הגרף → **Copy price** (עם Narrow space): בלוח נשאר מספר נקי בלי רווחים. ב-Agents, הטקסט של הערה חדשה כתוב לפי ההגדרות (למשל סוגריים).
289. ‏[DEF1] ‏**Reset section** ב-Numbers: הכול חוזר לברירת המחדל, ו-Undo מחזיר. רענון (F5) וגם ניקוי של נתוני הדפדפן: ההגדרות נשארות (הן ב-`app.db`). בחיפוש להקליד `round`: מופיע "Rounding · Numbers".
290. ‏[DEF1] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_display.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/components/formatNumber.test.ts src/components/NumbersSettings.test.tsx src/components/ChartContextMenu.test.tsx
   npm run e2e -- --trace off e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF: ‏DEF2 (תאריכים, שעה ומטבע, ‏ADR 0121)**
291. ‏[DEF2] ‏**Settings**: ברשימת הסעיפים יש עכשיו **Dates & time** ו-**Currency**. ‏**Time zone** עבר מ-Chart ל-Dates & time, והערך השמור עבר איתו (מסמך ההגדרות בגרסה 2). בלי שינוי, הכול נראה כמו היום: ‏20/11/2026, שעון 24 שעות, השבוע מתחיל ביום ראשון, ‏₪ לפני המספר.
292. ‏[DEF2] ‏**Date format** = YYYY-MM-DD: התצוגה, ה-Data window, טבלאות ה-trades, ה-crosshair של הגרף (‏2026-11-20 16:30) ושדות התאריך (ה-placeholder ‏YYYY-MM-DD) מתעדכנים מיד. בשדה תאריך אפשר להקליד 20261120 והוא הופך ל-2026-11-20. ‏ISO נקרא תמיד, בכל פורמט.
293. ‏[DEF2] ‏**Date format** = Month’s name: ‏"20 Nov 2026", וחודש לבד ‏"Nov 2026" (ב-Planner, ‏Rate scenario › Period from). ‏MM/DD/YYYY: ‏11/20/2026, ו-11/20/2026 שמוקלד נקרא נכון.
294. ‏[DEF2] ‏**Clock** = 12 hours: השעון בשורה התחתונה (‏4:30:05 PM UTC+2), שעות הציר של גרף תוך-יומי וה-crosshair ב-AM/PM. התוויות הקצרות של הציר (שנה, חודש, יום) נשארות כמו שהן.
295. ‏[DEF2] ‏**Week starts on** = Monday: ה-DatePicker (לחצן היומן ליד שדה תאריך) מתחיל ב-Mo. ב-Backtest על BTC-USD, בטאב Performance, הריבועים היומיים מתחילים ביום שני (ובראשון כשההגדרה היא Sunday). במניה (שני עד שישי) אין שורת ראשון.
296. ‏[DEF2] ‏**Seconds**: בברירת המחדל, התראה שנורתה ב-14:30:05 מראה את השניות, כמו היום. ‏Clock and every event: כל זמן אירוע עם שניות. ‏Nowhere: השעון בלי שניות, אבל נרות של 1s עד 30s עדיין מראים אותן.
297. ‏[DEF2] לסמן **Relative times on events**: בהתראות (Alerts), בחדשות, ב-Practice (saved), ב-Recommendations ("made by the scheduled run at") ובביקורות של הסוכן מופיע "3 min ago" עד שבוע, ומעבר לשבוע התאריך. מעבר עם העכבר מראה את הזמן המלא. מתעדכן כל דקה.
298. ‏[DEF2] ‏**Currency**: ‏**Shekel sign** = ILS נותן ‏ILS 1,234.00 (עם רווח), ו-**Sign’s place** = After נותן ‏1,234.00 ILS ו-‏−1,234.00 ILS. ב-Planner וב-Agents הסכומים מתעדכנים מיד, וכך גם היחידה בתוך שדות הכסף (‏₪ הופך ל-ILS). ‏**Dollar sign** = USD: ‏USD 5.00. הערה חדשה של הסוכן נכתבת באותה צורה.
299. ‏[DEF2] ‏**Reset section** ב-Dates & time מחזיר גם את ה-Time zone, ו-Undo מחזיר. רענון וניקוי נתוני הדפדפן: ההגדרות נשארות (ב-`app.db`). קובץ שיוצא ב-DEF1 (‏Export…) עדיין נטען ב-Import, וה-Time zone שלו עובר ל-Dates & time. בחיפוש להקליד `zone`: מופיע "Time zone · Dates & time".
300. ‏[DEF2] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_display.py tests/api/test_settings.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components/dateSettings.test.ts src/components/DatesSettings.test.tsx src/components/formatNumber.test.ts src/components/dayReturns.test.ts src/store/settingsSync.test.ts
   npm run e2e -- --trace off e2e/dates.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF3 (הממשק, ‏ADR 0123)**
311. ‏[DEF3] ‏**Settings**: הסעיף הראשון ברשימה הוא עכשיו **General**, והדיאלוג נפתח עליו. בלי שינוי, הכול נראה ומתנהג כמו היום: הגרף בפתיחה, הסשן האחרון חוזר, הודעות נשארות 5 שניות, אין צלילים.
312. ‏[DEF3] ‏**Start-up view** = Markets: לסגור את הדפדפן ולפתוח את `http://localhost:5173/` (בלי `#`): נפתח Markets. כתובת עם `#/chart` עדיין פותחת את הגרף (כתובת תמיד מנצחת). שינוי ההגדרה עצמו לא מזיז את המסך שמאחורי הדיאלוג. ‏**Planner opens on** = Last tab: ה-Planner נפתח על הטאב האחרון שהיה פתוח.
313. ‏[DEF3] לבטל **Restore the last session**, לבחור **Start-up symbol** (אפשר להקליד `spx`, והשדה מראה SPX) ו-**Start-up interval** = 1W, ולרענן: גרף אחד על הסמל וה-interval שנבחרו. האינדיקטורים והשרטוטים נשארים.
314. ‏[DEF3] ‏**Ask before** = Always: הסרה של אינדיקטור אחד (או שרטוט, או התראה) שואלת קודם; Cancel משאיר אותו, Remove מסיר, ו-Undo בהודעה מחזיר. גם Reset section, ‏Reset all, ‏Reset של ה-Planner וטעינת תרחיש שואלים. ‏Never (Undo only): גם הסרה של כמה פריטים יחד לא שואלת.
315. ‏[DEF3] ‏**Messages stay** = 15 seconds: הודעה נשארת 15 שניות. ‏Until closed: הודעה נשארת עם כפתור × עד שסוגרים אותה. הודעה עם Undo או Show נשארת לפחות 5 שניות גם כשנבחר 3.
316. ‏[DEF3] ‏**Sounds**: לסמן Alert fired, להזיז את **Volume** וללחוץ **Test sound**: נשמע צליל. לכל אירוע (התראה, ריצה ארוכה שנגמרה, המלצות חדשות) צליל משלו.
317. ‏[DEF3] ‏**Browser notifications**: ללחוץ **Allow notifications** ולאשר בדפדפן. כשהלשונית של ChartLab מוסתרת והתראה נורית, מופיעה התראה של Windows. אם הדפדפן חסם, מופיעה שורה שמסבירה איך לאפשר.
318. ‏[DEF3] ‏**Appearance › Density** = Comfortable: הכפתורים והשדות גבוהים יותר (‏32px), הטקסט באותו גודל. ‏**Motion** = Reduced: בלי אנימציות, גם כש-Windows לא מבקש. ‏**Focus ring** = Bold: טבעת המיקוד ב-Tab עבה יותר.
319. ‏[DEF3] ‏**Gain and loss colors** = Red up, green down: הצבעים מתהפכים ב-watchlist, ב-Markets, בטבלאות, בנרות (אם לא נבחרו צבעי נרות משלך) ובתצוגות המקדימות של ה-Theme. ‏Blue up, orange down: כחול/כתום, וזוג ה-Correlation עובר לסגול/טורקיז. שגיאות נשארות אדומות. ‏**Gain and loss text** = Bold.
320. ‏[DEF3] ‏**Font**, ‏**Numbers font** ו-**Chart text** (‏10 עד 16 px, או Follow text size): הטקסט של האפליקציה ושל הגרף מתעדכן מיד. גופן שלא מותקן במחשב נופל לגופן של היום. ‏**Watchlist heatmap**: ‏Off, ‏Subtle, ‏Normal (היום) או Strong.
321. ‏[DEF3] לרענן, ואז לנקות את נתוני הדפדפן ולרענן שוב: כל ההגדרות נשארות (ב-`app.db`). קובץ שיוצא ב-DEF2 נטען ב-Import, וה-heatmap שלו (כן/לא) הופך ל-Normal/Off.
322. ‏[DEF3] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_settings.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components/SettingsDialog.test.tsx src/components/useSessionStart.test.tsx src/store/startPlace.test.ts src/store/notify.test.ts src/store/generalSettings.test.ts src/store/settingsSync.test.ts src/styles/tokens.test.ts
   npm run e2e -- --trace off e2e/interface.spec.ts e2e/a11y.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF4 (ברירות מחדל לגרף ו-default chart, ‏ADR 0125)**
335. ‏[DEF4] ‏**Settings → Chart**: מתחת ל-Candles, ‏Last price line ו-Volume יש שדות חדשים: **Grid lines**, ‏**Crosshair**, ‏**Legend values**, ‏**Bars at opening** (150), ‏**Right margin (bars)** (5), ‏**Session breaks** ו-**Countdown** (שניהם כבויים). אחריהם הקבוצות **Grid of charts** ו-**New chart**, והחלק **Default chart** ("No default chart"). בלי שינוי, הגרף נראה ומתנהג כמו היום.
336. ‏[DEF4] ‏**Grid lines** = Horizontal: הקווים האנכיים נעלמים מיד בכל הגרפים הפתוחים. ‏Off: אין רשת. ‏**Crosshair** = Magnet to close: הקו האופקי נצמד ל-close של הנר. ‏Magnet to OHLC: נצמד ל-O/H/L/C הקרוב.
337. ‏[DEF4] ‏**Legend values** = Change only: ב-legend אין O H L C, רק השינוי. ‏Prices only: רק O H L C.
338. ‏[DEF4] ‏**Bars at opening** = 300: אחרי Reset chart view (‏Alt+R) רואים בערך 300 נרות. ‏**Right margin** = 30: רווח של 30 נרות אחרי הנר האחרון, גם אחרי לחיצה על כפתור טווח (1M). ערך כמו 80 מסומן ולא נשמר.
339. ‏[DEF4] ‏**Session breaks** ב-5m (או 1h): קו מקווקו דק בצבע הרשת לפני הנר הראשון של כל יום (ביום של הבורסה; ב-BTC לפי UTC). ב-1D אין קווים.
340. ‏[DEF4] ‏**Countdown** בזמן שהשוק פתוח (או על BTC בכל שעה), ב-5m: מתחת לתווית המחיר האחרון בציר יש תווית שנייה שסופרת `mm:ss` עד סגירת הנר. ב-1D היא סופרת עד 16:00 (‏`h:mm:ss`). כשהשוק סגור, ב-1W וב-1M אין תווית. על חוזה (ES) בערב, אחרי פתיחת הסשן, היא סופרת עד 17:00 של מחר.
341. ‏[DEF4] ‏**Grid of charts**: ‏Split, columns = 60%, ולבחור **Two charts side by side**: הקו בין הגרפים ב-60%. לגרור אותו ואז לחיצה כפולה: חוזר ל-60% (לא ל-50%). לבטל **Small chart**: גרפים קטנים מקבלים legend מלא. להגדיר Small chart under width = 900: גם גרף ברוחב 640 נחשב קטן.
342. ‏[DEF4] להוסיף SMA ו-RSI, לעבור ל-1W ול-Line. קליק ימני על הגרף → **Save as default chart**: הודעה עם Undo. ‏Undo: אין default chart. לשמור שוב.
343. ‏[DEF4] לחזור ל-1D, ‏Candles, בלי האינדיקטורים. ‏**Chart grid → Four charts**: הגרף הפתוח לא השתנה, ושלושת החדשים על אותו סמל ב-1W, ‏Line, עם SMA ו-RSI. עם **Sync interval** פעיל, החדשים מקבלים את ה-interval של הגרף הפעיל. להוסיף אינדיקטור לגרף הפעיל: אין התנגשות עם אלה של הגרפים החדשים (כל אחד נמחק לבד).
344. ‏[DEF4] ‏**Settings → Chart → Default chart**: ה-interval, ה-type, ה-source, ה-scale והאינדיקטורים מוצגים וניתנים לשינוי (Remove מסיר אינדיקטור). ‏**Layout** (ובחלון צר גם More) מכיל **Save as default chart** ו-**Reset default chart**. ‏Reset default chart (עם Ask before = Always שואל קודם) ו-Undo בהודעה (אחרי סגירת הדיאלוג) מחזיר. גם Reset section ו-Reset all מאפסים אותו, עם Undo.
345. ‏[DEF4] ‏**General → Restore the last session** כבוי, ורענון: גרף אחד לפי ה-default chart, על ה-Start-up symbol וה-Start-up interval. לנקות את נתוני הדפדפן ולרענן: כל הגדרות ה-Chart וה-default chart נשארים (ב-`app.db`). ב-375px, עם Comfortable ו-140%, הסעיף Chart נכנס בלי גלילה הצידה.
346. ‏[DEF4] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_settings.py tests/property/test_default_chart_properties.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/store src/chart src/components/ChartSettings.test.tsx src/components/ChartContextMenu.test.tsx src/components/useSessionStart.test.tsx src/components/useDefaultChartCheck.test.tsx src/components/GridSplitter.test.tsx src/components/LegendOHLC.test.tsx
   npm run e2e -- --trace off e2e/chart-defaults.spec.ts e2e/multichart.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF5 (נתונים, אחסון וזיכרון, ‏ADR 0129)**
381. ‏[DEF5] ‏**Settings → Market data**: רשימת ה-providers לפי הסדר (Yahoo, ‏Alpaca, ‏Tiingo). ליד כל אחד רק "No key needed", ‏"Key set" או "No key:" עם הפקודה (`.\scripts\alpaca-keys.ps1`). המפתח עצמו לא מופיע בשום מקום: לא במסך, לא ב-Export… ולא ב-`/api/settings/status`. ‏provider בלי מפתח כבוי, ואי אפשר לסמן אותו.
382. ‏[DEF5] ‏**Move Alpaca up** (או לבטל את Tiingo): מופיעה ההודעה "The providers and Offline apply after a restart of ChartLab." לסגור את ChartLab ולפתוח מהקיצור: ההודעה נעלמה והשרשרת החדשה פועלת. ‏**Use .env’s order** מחזיר ל-`DATA_PROVIDERS`. גם **Offline** מחכה ל-restart, ו-`OFFLINE=1` ב-`.env` תמיד גובר.
383. ‏[DEF5] ‏**Watchlist prices every** = 5 seconds: ה-watchlist מתעדכן כל 5 שניות מיד, בלי restart. ‏**Headlines every** = 15. ‏**Other bars cached** ו-**Bank of Israel series kept** מראים את הערך של `.env` עם **Use .env’s (…)**. ‏**Backfill from**: השנים כתובות בלי פסיק (2016).
384. ‏[DEF5] ‏**Dollar rate source**: מתחת לשדה "USD/ILS 3.xxx on <date> (Bank of Israel)". לבחור **Yahoo**: השורה מתחלפת מיד לשער ולמקור של Yahoo.
385. ‏[DEF5] **קודם Reset לתוכנית:** ‏Planner → Market plan → **Reset**, ואז להריץ. בכרטיס Net value, ב-hover: "Dollar rate: the Bank of Israel (Yahoo after its last day)…". לשנות ב-Settings ל-Yahoo: תוכנית שלא נערכה עוברת ל-Yahoo. לערוך שדה אחד (או משיכה ב-Withdraw), ולהחזיר את Settings ל-Bank of Israel: התוכנית נשארת עם Yahoo. תוכנית ששמורה מלפני DEF5 נשארת עם Yahoo כמו קודם, עד Reset. חשבונות הנייר (Agents) ו-Evaluation נשארים על השער הרשמי של בנק ישראל, בלי קשר להגדרה.
386. ‏[DEF5] ‏**Settings → Storage → On disk**: הגדלים של `app.db`, ‏`bars.db` והגיבויים. ‏**Clear the bars cache** שואל קודם, ו-Cancel לא עושה כלום. אחרי אישור: "Cleared N bars." עם Undo, ואחרי Undo: "Put N bars back.". לנקות שוב, לסגור ולפתוח את ChartLab: הגרף מוריד מחדש. האסטרטגיות, החשבונות וההגדרות לא נגעו.
387. ‏[DEF5] ‏**Backup policy**: ‏**Back app.db up** = From 03:00, ו-**Keep daily** = 14. ‏**Second backup folder** = `Z:\nothing`, ואז Enter: שגיאה מתחת לשדה, ושאר ההגדרות עדיין נשמרות. תיקייה אמיתית (למשל ב-OneDrive): "Backups also go to …", ו-**Back up now** מעתיק גם לשם.
388. ‏[DEF5] ‏**Limits**: ‏**Memory a request may use** = 0.5: ‏Withdraw → simulate עם הרבה worlds נדחה עם "0.5 GB at most". להחזיר ל-2. ‏**Bars a strategy run reads** = 100,000: אסטרטגיה שכבר רצה על 1m רצה שוב (לא מה-cache), על 100,000 bars.
389. ‏[DEF5] ‏**This browser**: רשימת המפתחות `chartlab.*` עם הגודל של כל אחד. ‏**Forget local layout state** שואל, ואז רוחבי הפאנלים והקיפולים חוזרים לברירת המחדל. ‏Undo מחזיר אותם. ההגדרות וה-layouts לא נגעו.
390. ‏[DEF5] ‏**Settings → Currency**: ‏**Home currency** = Dollars, ו-**Totals in both currencies on the summary cards**: בתצוגה המקדימה "A card’s total" = `$… (₪12,345.00)`. בכרטיסים של Market plan, ‏Equity וחשבון הנייר הסכומים בדולר, והשקלים בסוגריים. ‏**Euro sign** ו-**Pound sign** משנים את שורות Euros ו-Pounds, ו-"Pence (London)" נכתב `1,234.50p`.
391. ‏[DEF5] דפדפן נקי (חלון InPrivate): כל מה ששונה ב-381 עד 390 שם, כי זה שמור ב-`app.db`. ‏Reset section של Market data ושל Storage מחזיר הכול לברירת המחדל.
392. ‏[DEF5] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_settings_live.py tests/api/test_data_settings.py tests/unit/planner/test_usd_ils.py tests/unit/data/test_bar_cache.py tests/unit/test_backup.py tests/api/test_planner.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/components/MarketDataSettings.test.tsx src/components/StorageSettings.test.tsx src/components/DatesSettings.test.tsx src/store/settingsSync.test.ts src/store/dataSettings.test.ts src/store/plannerStore.test.ts src/store/equityStore.test.ts src/api/historyLimit.test.ts
   npm run e2e -- --trace off e2e/data-settings.spec.ts e2e/interface.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF6 (חישובים וברירות מחדל ל-backtest, ‏ADR 0131)**
403. ‏[DEF6] ‏**Settings → Calculations**: שלוש קבוצות. ‏**Metrics of a run**: ‏Annualisation = "Measured from the bars (365.25 days)", ‏Risk-free rate = 0, ‏Standard deviation = "Sample (n − 1)". ‏**VaR levels**: שש תיבות (80.00% עד 99.50%), ‏90.00%, ‏95.00% ו-99.00% מסומנות; אי אפשר לסמן רביעית או לבטל את האחרונה. ‏**Resampling and holdout**: ‏Luck check draws = 1,000, ‏Seed = 0, ‏Held out = 30, ‏Trades a leaderboard row needs = 30.
404. ‏[DEF6] ‏**Settings → Backtests**: ‏Capital 100,000, ‏Commission 0.05%, ‏A coin’s commission 0.25%, ‏Slippage 0, ‏Commission a unit ו-a fill 0, ‏Measured spread = "Quoted (bid-ask)", ‏Auction fills כבוי; ‏A new strategy: ‏Sizing = "A share of the equity (%)", ‏Sizing value 100, ‏Profile at start-up = Position.
405. ‏[DEF6] **קודם Reset לטופס:** בטאב Strategy לבחור את "Example: MA 20/50 cross with the weekly trend" על AAPL ‏1D, ובאזור Backtest ללחוץ **Reset to app default** (הודעה "Back to the app’s default."). ‏**Run backtest**: להעתיק את ה-Sharpe מטאב Performance. מתחת לתוצאות אין שורה "computed with".
406. ‏[DEF6] ב-Settings → Calculations לשים Risk-free rate = 4 ו-Enter: התוצאה שעל המסך לא זזה (אותו Sharpe). ‏**Run backtest** שוב: ה-Sharpe וה-Sortino נמוכים יותר, ה-CAGR, העסקאות וההון זהים, ומתחת לתוצאות: "The volatility, Sharpe and Sortino computed with a risk-free rate of 4.00% a year (Settings › Calculations)." גם ב-Sweep, ב-Walk-forward וב-Research מופיעה אותה שורה.
407. ‏[DEF6] ‏Annualisation = "252 trading days" ו-Standard deviation = "Population (n)": ריצה חדשה אומרת "computed with years of 252 trading days, a risk-free rate of 4.00% a year, the population standard deviation (n)". ה-Deflated Sharpe ומספר ה-trials לא משתנים בגלל ההגדרה (הם תמיד על המוסכמה של האפליקציה). ‏Reset section של Calculations מחזיר הכול, וריצה חדשה בלי השורה.
408. ‏[DEF6] ‏Luck check draws = 500 ו-Seed = 7, ואז Evaluate → Luck: "Redrawn 500 times from seed 7.". שתי ריצות עם אותו seed נותנות בדיוק אותם מספרים.
409. ‏[DEF6] ‏VaR levels: לבטל 90.00% ולסמן 97.50%. בטאב Risk ה-Confidence מציע רק 95.00%, ‏97.50% ו-99.00%, וכל הטבלאות (כולל ה-backtest של ה-VaR) בשלוש הרמות האלה. ‏My default של Risk עם רמה שלא נבחרה נפתח ברמה הקרובה ביותר.
410. ‏[DEF6] ‏Held out = 20: ב-Ideas הטקסט אומר "80%" in sample; ב-Leaderboard הפופאפ "How the leaderboard ranks" אומר "the last 20% of the span" ושההגדרות שייכות לריצה חדשה. ריצה שנעצרה עם 30: הכפתור הופך מ-Resume ל-Run, עם ההערה ש-Run מחליף את הריצה האחרונה. ‏Trades a leaderboard row needs = 40: שורה עם פחות עסקאות בריצה חדשה אומרת "(40 needed)".
411. ‏[DEF6] ‏Settings → Backtests → Capital = 50000: בטאב Strategy (אחרי Reset ב-405) ה-Capital של הטופס 50000 מיד. לכתוב בטופס Capital = 7000 ו-Enter, ואז לשנות ב-Settings ל-60000: הטופס נשאר 7000 (נערך). ‏**Save as my default** בטופס: ב-Settings → Backtests ה-Capital הוא 7,000. ‏**Reset to app default**: הטופס וה-Settings חוזרים ל-100,000, כולל ה-More costs (borrow ו-range slippage).
412. ‏[DEF6] על BTC: עמלת הטופס 0.25% (A coin’s commission); חזרה ל-AAPL: ‏0.05%. ‏Save as my default על BTC כותב את A coin’s commission ב-Settings, לא את של המניה.
413. ‏[DEF6] ‏Profile at start-up = Swing, לסגור ולפתוח את ChartLab: ‏Strategy וה-Leaderboard נפתחים על Swing (אם אין אסטרטגיה פתוחה; כתובת תמיד גוברת). ‏"The last one": נפתח על הפרופיל האחרון.
414. ‏[DEF6] ‏Trade plan: בטאב Plan, ‏Account = 25000 ו-Risk % = 0.5, ואז **Save as my default**. ציור Trade plan חדש נפתח עם 25,000 ו-0.5. ב-Settings → My defaults יש קבוצה "Trade plan" עם Account, ‏Risk % ו-Delete (שואל, עם Undo).
415. ‏[DEF6] דפדפן נקי (חלון InPrivate): ההגדרות של Calculations ו-Backtests שם, כי הן ב-`app.db`. ריצה ששמורה מלפני DEF6 (Research שמור) נפתחת כמו שהייתה, בלי שורת "computed with".
416. ‏[DEF6] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_calc.py tests/api/test_calc_defaults.py tests/api/test_settings.py tests/api/test_agent_limits.py tests/api/test_leaderboard.py tests/api/test_risk.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/components/CalculationsSettings.test.tsx src/components/calcText.test.ts src/components/StrategyBacktest.test.tsx src/components/Leaderboard.test.tsx
   npm run e2e -- --trace off e2e/calculations-settings.spec.ts e2e/strategy.spec.ts e2e/interface.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF7 (סוכנים ו-Claude, ‏ADR 0134)**
436. ‏[DEF7] ‏**Settings → Agents**: ארבע קבוצות. ‏**A new account**: ‏Account capital ‏₪100,000.00, ‏Portfolio target volatility % = 10, ‏Limits of = Position, והגבולות שלו (Exposure 100, ‏Per symbol 25, ‏Positions 12, ‏Daily loss כבוי, ‏Kill switch 20). ‏**Recommendations**: ‏Recommendations a board = 5, ‏Board capital ‏$100,000.00, ‏Board target volatility % = 10, ‏Show the meta-label filter מסומן. ‏**The paper service**: ‏Checks every (seconds) = 30, ‏Background from = 15:00, ‏Background hours = 9. ‏**Meta-label filter**: ‏50, ‏10, ‏12, ‏8.
437. ‏[DEF7] ‏Limits of = Day: הגבולות של Day (‏Positions 8, ‏Daily loss 2, ‏Kill switch 10). לכבות את Daily loss limit: רק Day משתנה, ‏Position נשאר. לכתוב 2.5 ב-Recommendations a board: נשמר 3 (מספר שלם). ‏Events a variable for GAM לא עולה מעל Up to GAM above ולא יורד מתחת ל-Down to linear below.
438. ‏[DEF7] ‏Recommendations a board = 3 ו-Board capital = 20000: בטאב Recommendations של Agents ה-Capital הוא 20000, ‏board חדש מראה 3 כרטיסים, כל כרטיס "Capital (1/3)", ובכרטיס Capital split "over 3 times". ‏board ששמור מלפני השינוי נשאר עם המספרים שלו.
439. ‏[DEF7] לכבות את Show the meta-label filter: אף כרטיס לא מראה את שורת המסנן, וכרטיס Filter נעלם. להדליק בחזרה: הכול חוזר. ‏Events a model needs = 60: המסנן מחושב מחדש לכלל החדש, ונשמר ליד זה של היום (בחזרה ל-50 הישן נמצא מיד).
440. ‏[DEF7] טאב Accounts → כרטיס **Portfolio** → **Start a portfolio**: ‏Amount ₪ = מה שב-Settings (‏Account capital), ה-Target volatility % מ-Settings, והגבולות הם המחמירים מבין הפרופילים שנבחרו. לכתוב 70000 ולחצו **Save as my default**: הודעה, וב-Settings → Agents ה-Account capital הוא 70,000.00. ‏**Reset to app default**: הטופס ו-Settings חוזרים ל-100,000. אותו דבר ב-**Start an account** (ההון והגבולות של הפרופיל) וב-**New paper agent** (ה-target, כשיש שני מודלים או יותר).
441. ‏[DEF7] חשבון שכבר רץ לא משתנה כשמשנים את Settings: אותה הגדרה, אותו hash ואותו P&L. תיק עם Equal או Fixed נשלח עם target 10 גם כש-Settings אומר אחרת (ה-target הוא רק של risk parity).
442. ‏[DEF7] ‏Background from = 16:00 ו-Background hours = 8, ואז:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-agents.ps1
   ```
   המשימה המתוזמנת נקבעת לימי חול 16:00 עד 00:00 (‏`-At`/`-Hours` מפורשים גוברים). ‏Checks every = 60: טאב Accounts מתרענן כל דקה.
443. ‏[DEF7] ‏**Settings → Claude**: לכל אחת משש המשימות (Strategy text to rules, ‏Ideas, ‏Research, ‏Leaderboard, ‏Agent reviews, ‏Why this ticket) ‏Model = Claude Opus 5.5 ו-Effort = medium; ‏Longest answer = 16,000 tokens; ‏Stop Claude above a monthly budget לא מסומן. בלי מפתח ב-`.env` מופיע "No key in .env: Claude is off".
444. ‏[DEF7] ‏Agent reviews = Claude Haiku 5.5 ו-low: הבוחר ליד **Review now** בטאב Reviews נפתח על Haiku ו-low (גם אם הטאב כבר היה פתוח). לשנות שם ל-Sonnet: רק התשובה הזאת, ‏Settings לא משתנה. ‏Why this ticket: הכרטיס Why שואל עם מה שנבחר.
445. ‏[DEF7] לסמן Stop Claude above a monthly budget: ‏Budget a month = 20. מתחת: "2026-12 (האזור של Dates & time): $0.00 of $20.00 · 0 calls", ואחרי קריאות טבלאות Task ו-Model עם Calls ו-Cost. מתחת לכל כפתור של Claude: "This month: $X of $20.00 · N calls".
446. ‏[DEF7] ‏Budget a month = 1 (אחרי קריאה אחת או שתיים שעברו את הדולר): מתחת לכפתורים מופיעה התראה "This month’s Claude budget ($1.00) is spent", וכל קריאה ל-Claude נעצרת לפני שהיא נשלחת (402). להעלות את התקציב: חוזר לעבוד. ההערכה היא לפי מחירון, לא החשבונית.
447. ‏[DEF7] ‏Longest answer = 4000 ובקשה ארוכה ב-Research: תשובה שנחתכה אומרת שהגיעה לגבול ואיפה לשנות אותו, והיא נספרת במונה.
448. ‏[DEF7] ‏Reset section של Agents ושל Claude מחזיר הכול. דפדפן נקי (InPrivate): ההגדרות שם, כי הן ב-`app.db`. המפתח עצמו לא מופיע בשום מקום (‏Export של Settings מראה רק את ההגדרות).
449. ‏[DEF7] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_agent_settings.py tests/api/test_agent_defaults.py tests/api/test_claude_meter.py tests/api/test_accounts.py tests/api/test_recommendations.py tests/api/test_settings.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/agents src/components/AgentsClaudeSettings.test.tsx
   npm run e2e -- --trace off e2e/agents-settings.spec.ts e2e/agents.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF9 (‏Employer equity, ‏ADR 0137)**
480. ‏[DEF9] ‏**Settings → Equity**: שבע קבוצות: ‏A new plan, ‏ESPP, ‏RSU, ‏Worlds, ‏Tax and Market, ‏The chart’s Equity compare ו-Display. הערכים כמו לפני הסבב: ‏Credit points 2.25, ‏Start, years back 5, ‏Start month ‏January (12 חודשים ברשימה), ‏Contribution 15%, ‏Discount 15%, ‏Offering 6, ‏Hold 3, ‏Grant 10,000, ‏Grants 5, ‏Vest 4, ‏Cliff 12, ‏Vests ‏Every quarter, ‏Equity worlds 1000, ‏Equity seed 1, ‏Equity block 12, ‏Years 10, ‏Assumed CPI 2, ‏Lookback 6, ‏Capital rate 25, ‏Marginal rate 47, ‏Sweep months back 60.
481. ‏[DEF9] טאב **Planner → Equity** בדפדפן נקי (InPrivate): השדות מראים את מה שב-Settings. לשנות ב-Settings את Credit points ל-3: השדה בטאב הופך ל-3 בלי רענון. להקליד בטאב 4: שינוי נוסף ב-Settings (2.5) כבר לא נוגע בו.
482. ‏[DEF9] ‏**Reset inputs** בטאב: כל השדות חוזרים לערכי Settings, המניות, המשכורת והחיסכון נשארים, ומופיע toast "Inputs reset" עם **Undo** שמחזיר את מה שהיה.
483. ‏[DEF9] ‏**Save as my default** בטאב: ההודעה "Saved as my default; also in Settings › Equity.", והערכים מופיעים ב-Settings › Equity. מספר שלם עם שבר (Worlds 250.6) נשמר מעוגל (251). ‏**Reset to app default** מחזיר את ערכי האפליקציה גם ב-Settings וגם בטאב.
484. ‏[DEF9] רק מניית RSU (בלי ESPP), עם התחלה שהוקלדה (למשל ינואר לפני 7 שנים): ‏Save as my default שומר ב-Settings ‏Start, years back = 7, וההתחלה של ה-RSU לא זזה.
485. ‏[DEF9] ‏Assumed CPI = 3 ב-Settings, ואז בטאב Equity לבחור Tax year של שלוש שנים קדימה ומשכורת: מתחת לטבלה מופיע "move by an assumed 3.00% CPI a year". שנה ידועה (2026, 2027) לא משתנה עם ה-CPI. תוצאת **Worlds** לא משתנה עם ה-CPI ולא הופכת ל-stale (כל עולם זז לפי ה-CPI שלו).
486. ‏[DEF9] ב-Display: ‏Worlds values first = Nominal, ותוצאת Worlds חדשה נפתחת על Nominal. לבטל את Show the concentration line: הקו של 10% נעלם מהגרף של Worlds. ‏Equity opens on = RSU: פתיחה של הטאב פותחת את RSU; ‏The last one shown זוכר את האחרון.
487. ‏[DEF9] ‏A new Market plan adds the Equity sales = on, ואז ‏Reset inputs ב-Market: ‏"Add the Equity tab’s sales as deposits" מסומן. תוכנית Market שמורה לא משתנה.
488. ‏[DEF9] גרף חדש, ‏**Equity compare** בסרגל: הפאנל נפתח עם ה-Discount, ה-Lookback והמסים של Settings. ‏Save as my default ו-Reset to app default של הפאנל (בלשונית Compare ובלשונית Sweep) כותבים ל-Settings › Equity › The chart’s Equity compare. גרף שכבר פתח פאנל ו-layout שמור שומרים את שלהם.
489. ‏[DEF9] ערך מחוץ לטווח: ‏Capital rate 100 לא נכנס (השדה עוצר ב-99), ובקשה ל-API עם `assumed_cpi_pct: 11` מחזירה 422. תוכנית שמורה מלפני הסבב מראה אותם מספרים בדיוק.
490. ‏[DEF9] התחלה של תוכנית שמורה: אחרי רענון, שינוי של Start, years back ב-Settings לא מזיז את ההתחלה של התוכנית (היא שלה, כדי שלא תזוז שנה כל ינואר). ‏Reset inputs מחזיר אותה לעקוב.
491. ‏[DEF9] ‏375px, ‏Comfortable ו-140% טקסט: ‏Settings › Equity והטאב Equity נכנסים בלי גלילה הצידה, והכפתורים נראים.
492. ‏[DEF9] במדריך: ‏Settings › Equity עם הצילום החדש, ‏Settings › Planner (חסר מ-DEF8, נוסף עכשיו), ושורות Alert checks ו-News ב-Day trading.
493. ‏[DEF9] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_equity_settings.py tests/api/test_equity_defaults.py tests/property/test_assumed_cpi_properties.py tests/unit/test_calc.py tests/api/test_settings.py tests/unit/test_guide.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/planner src/components/EquitySettings.test.tsx src/api
   npm run e2e -- --trace off e2e/equity-settings.spec.ts e2e/equity-compare.spec.ts e2e/equity-sweep.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
494. ‏[DEF8] ‏**Settings → Planner**: הקבוצות Worlds, ‏Inflation, ‏Taxes, ‏Study fund, ‏Provident fund ו-Retirement. הערכים כמו לפני הסבב: ‏Worlds 1,000, ‏Retire worlds 500, ‏Seed 1, ‏Block 12, ‏Background from worlds 0, ‏Inflation source ‏Assumed, ‏mean 2.5, ‏σ 0, ‏persistence 0, ‏Gains tax 25, ‏Dividend tax 25, ‏Early study-fund tax 47, ‏Retirement age 67.
495. ‏[DEF8] טאב **Planner → Compare** בדפדפן נקי (InPrivate): ‏Worlds, ‏Seed ו-Block של Simulate מראים את מה שב-Settings. לשנות ב-Settings את Seed ל-7: השדה ב-Compare הופך ל-7 בלי רענון. להקליד ב-Compare ‏Seed 3: שינוי נוסף ב-Settings כבר לא נוגע בו.
496. ‏[DEF8] ‏**Simulate** ב-Compare: הכותרת של התוצאה היא "Simulation: 1,000 worlds, block bootstrap, seed 3" (ה-seed שבו העולמות הוגרלו).
497. ‏[DEF8] ‏**Save as my default** ליד Simulate ב-Compare: ההודעה "Saved as my default; also in Settings › Planner.", והערכים מופיעים ב-Settings › Planner. ‏**Reset to app default** מחזיר 1,000, ‏1 ו-12 גם ב-Settings וגם בטופס.
498. ‏[DEF8] טאב **Market**: ‏Inflation mean 3 ואז **Save as my default** בתחתית הטופס, ואחר כך **Reset to app default**: האינפלציה חוזרת ל-2.5 בשתי האפשרויות (A ו-B), גם אחרי "apply as option B" מתוכנית שמורה.
499. ‏[DEF8] ‏Background from worlds = 5000 ב-Settings, ואז Simulate ב-Compare עם 1,000 עולמות: הכפתור כותב "Simulating…", ואין פס התקדמות ואין Cancel. עם 0 (ברירת המחדל) חוזרים פס ההתקדמות ו-Cancel.
500. ‏[DEF8] טאב **Withdraw**: ‏Save as my default ליד Simulate ו-Retire (‏Worlds, ‏Retirement age, ‏Provident fund taken as, ‏Early study-fund tax) כותבים ל-Settings › Planner רק את השדות של הקבוצה שלהם.
501. ‏[DEF8] תוכנית שמורה ב-My plans נפתחת עם הערכים שלה ולא עוקבת אחרי Settings. תוכנית ישנה בלי הגדרות Withdraw משאירה את Withdraw כמו שהיה, כולל מה שעקב.
502. ‏[DEF8] ‏**Settings → Day trading → Alert checks**: ‏Price check, ‏Indicator check, ‏Cooldown, ‏Screen refresh, ‏History size ו-Delete dated alerts after, כולם עם הערכים של לפני הסבב (15 ש', 60 ש', 60 ש', 5 ש', 200, 7). ‏Price check = 60: התראת זמן (opening bell) עדיין מצלצלת בזמן.
503. ‏[DEF8] ‏**Settings → Day trading → News**: ‏Show news marks (כבוי) הוא אותו מתג כמו זה שבמקרא של הגרף. להדליק באחד ולראות שהשני דלוק. ‏Earnings headlines shown = 5: בטאב News מופיעות 5 כותרות earnings.
504. ‏[DEF8] ‏375px, ‏Comfortable ו-140% טקסט: ‏Settings › Planner והטאבים של Planner נכנסים בלי גלילה הצידה. במדריך, פרק Planner ב-`settings.md` עם הצילום החדש `settings-planner.png`.
505. ‏[DEF8] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_planner_settings.py tests/api/test_planner_defaults.py tests/api/test_rates_scenario.py tests/unit/data/test_alerts.py tests/unit/test_calc.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/planner src/components
   npm run e2e -- --trace off e2e/planner-settings.spec.ts e2e/planner.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase DEF, המשך: ‏DEF10 (האינדיקטורים והציורים שלי, ‏ADR 0139)**
506. ‏[DEF10] ‏**Settings → Indicators & drawings**: ‏Drawing tools (‏Magnet, ‏Stay in drawing mode), ‏Favourite indicators, ‏My indicators ו-My drawing tools. בלי שום דבר שמור, כל רשימה כותבת איפה מתחילים. המועדפים וה-Magnet שהיו בדפדפן לפני הסבב מופיעים כאן (עברו פעם אחת ל-`app.db`).
507. ‏[DEF10] להוסיף EMA, לפתוח את ההגדרות שלו (‏Edit settings), ‏Length 20, ‏Line style ‏Dashed, ולבטל Visible של קו אחד אם יש כמה. ‏**Save as my default**: ההודעה מזכירה את Settings › Indicators & drawings, ושם מופיעים רק Length 20 והקו שהשתנה.
508. ‏[DEF10] להוסיף EMA נוסף (מ-Indicators, מה-command palette או מהתפריט של הגרף): הוא נפתח כ-EMA 20 מקווקו. ה-EMA הראשון, ‏layout שמור וה-default chart לא זזים.
509. ‏[DEF10] בפאנל של EMA: ‏**Reset to defaults** מחזיר לברירת המחדל שלי (20). ‏**Reset to app default** מחזיר ל-9 ומוחק את שלי, ו-**Undo** בהודעה מחזיר גם את האינדיקטור וגם את השדות ל-20.
510. ‏[DEF10] ב-Settings › Indicators & drawings: לשנות את Length של EMA ל-30 (השדה עוצר ב-0 וב-5001), לשנות צבע של קו, ואז **Delete** עם Undo.
511. ‏[DEF10] לצייר Trend line, לפתוח את ההגדרות שלו (לחיצה כפולה), ‏Line width 3 ו-Line style ‏Dashed, ואז **Save as my default** מתחת ל-Style. ה-Trend line הבא נפתח עבה ומקווקו, והראשון לא זז. ‏Rectangle בלי מילוי ו-Text בגודל 24 עובדים אותו דבר.
512. ‏[DEF10] ‏**Reset to app default** בפאנל של הציור: הציור חוזר למראה של האפליקציה, ו-Undo מחזיר גם אותו וגם את ברירת המחדל שלי.
513. ‏[DEF10] ‏Magnet ו-Stay in drawing mode שמשנים ב-Settings משתנים גם בסרגל הציור, וההפך. אחרי ניקוי של הדפדפן (InPrivate) הם, המועדפים וברירות המחדל שלי עדיין שם. ‏**Reset section** מחזיר את Magnet ו-Stay למצב כבוי, ומשאיר את המועדפים ואת ברירות המחדל שלי.
514. ‏[DEF10] ‏Export… ואז Import… של קובץ ההגדרות: ברירות המחדל של האינדיקטורים והציורים חוזרות. קובץ עם `rsi` ו-`length: 0`, או עם `fill` ל-Trend line, נדחה עם הסיבה.
515. ‏[DEF10] ‏375px, ‏Comfortable ו-140% טקסט: ‏Settings › Indicators & drawings נכנס בלי גלילה הצידה.
516. ‏[DEF10] במדריך: הסעיף Indicators & drawings ב-`settings.md` עם הצילום החדש `settings-tools.png`, ‏My default בהגדרות האינדיקטור (`indicators-and-analysis.md`) ובסרגל הציור (`chart.md`).
517. ‏[DEF10] הבדיקות של הסבב על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_my_indicator_defaults.py tests/property/test_my_defaults_properties.py tests/api/test_settings.py tests/api/test_layouts.py tests/unit/test_guide.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/store src/drawings src/components
   npm run e2e -- --trace off e2e/my-tools-defaults.spec.ts e2e/drawings.spec.ts e2e/indicators.spec.ts e2e/chart-defaults.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

## הדמו של Phase QB לפי סבבים (‏QB1 עד QB6 ו-QB8; צעדים 690 עד 856; הועבר כמו שהוא מ-HANDOFF ב-QB9, 2026-12-12)

**מסלול Phase QB (‏QB1, ‏ADR 0142)**
690. ‏[QB1] להפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   ב-Sectors, טאב **Residuals** (האחרון). מופיעה אזהרת Survivorship, ואין מתג Total/Price return.
691. ‏[QB1] בטבלה יש שורה לכל מניה אמריקאית שיש לה ETF של הסקטור (למשל NVDA מול XLK, ‏JPM מול XLF). העמודות: ‏ETF, ‏β market, ‏β sector, ‏R², ‏Residual vol/yr, ‏Half-life, ‏κ/yr ו-s-score. כל המספרים עם 2 ספרות אחרי הנקודה לכל היותר (R² עם 3). מניה שה-half-life שלה מחוץ ל-2 עד 30 ימים מקבלת "—" ב-s-score.
692. ‏[QB1] מניה עם |s| מעל 1.25 מסומנת בכתב מודגש בעמודת ה-s-score.
693. ‏[QB1] לחיצה על שם מניה (למשל JPM): מעל הטבלה מופיעים שני גרפים, ה-s-score לאורך זמן עם קו ב-0, והתשואה המצטברת של ה-residual. לחיצה נוספת מסתירה אותם.
694. ‏[QB1] ‏Settings › **Quant**: ‏Regression window = 90 ו-Enter. הטבלה ב-Residuals מתעדכנת. ‏Shortest half-life = 40 כשה-Longest הוא 30: הערך לא נשמר. ‏**Reset section** מחזיר ל-60, ‏2, ‏30 ו-1.25. החיפוש מוצא את "Regression window".
695. ‏[QB1] בגרף, על NVDA ‏1D: להוסיף את האינדיקטור **Residual Mean Reversion (s-score)**. ב-pane משלו יש קו s עם רמות ב-±1.25 ו-±0.5. ‏Sector ETF = "By the stock's sector" (‏XLK). על SPY או על מניה של ת"א הקו ריק.
696. ‏[QB1] בהגדרות האינדיקטור: ‏Half-life from = 40, ‏Half-life to = 10: הודעת שגיאה במקום pane ריק.
697. ‏[QB1] ‏Learn › המעבדה: ‏residual_mr על JPM מציג קו (לא ריק). דף הלימוד **Residual mean reversion** נפתח מהקישור בטאב.
698. ‏[QB1] ‏Trade plan על JPM ‏1D, טאב **Odds**: ברשימת המקורות יש שורה שישית, **Residual s-score (QB1)**. על SPY הוא "left out" עם "a US stock with a sector ETF only". בכרטיס ה-why של DT12 יש גם את המקור הזה.
699. ‏[QB1] ‏Strategy › Leaderboard, פרופיל Position: יש 7 משפחות, ביניהן **Residual mean reversion**. ‏Research על JPM עם המשפחה הזו: אין luck check, וכתוב "No luck check for the s-score: the copies shuffle one symbol's days."
700. ‏[QB1] לשמור את הגרסה "both" של Residual mean reversion ולהוסיף אותה לחשבון נייר: נדחית עם "for backtests only". הגרסה "long" נשמרת ונוספת.
701. ‏[QB1] הבדיקות של QB1 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_beta.py tests/golden/test_golden_beta.py tests/property/test_residual_mr_properties.py tests/api/test_residuals.py tests/api/test_leaderboard.py
   cd ..\frontend; npx vitest run src/research src/store/quantSettings.test.ts
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB2a, ‏ADR 0143)**
702. ‏[QB2a] להפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   ב-Sectors, טאב **Portfolio** (האחרון). אין מתג Total/Price return. למעלה אזהרת **In sample** קבועה, ואין אזהרת Survivorship.
703. ‏[QB2a] הגרף: עקומת ה-frontier (תשואה לשנה מול תנודתיות לשנה) ושש נקודות עם שמות: ‏1/N, ‏Minimum variance, ‏Mean-variance, ‏Tangency, ‏Equal risk (ERC), ‏Hierarchical (HRP). ‏Minimum variance יושבת בקצה השמאלי של העקומה.
704. ‏[QB2a] הטבלה **Portfolios against 1/N**: לכל תיק תשואה, תנודתיות ו-Sharpe ב-In sample וב-Walked forward, ועמודת **Against 1/N** עם "Beats 1/N" או "Does not beat 1/N" במילים. השורה שמעל הטבלה מונה מי ניצח ואת השאר. כל המספרים עם 2 ספרות אחרי הנקודה לכל היותר.
705. ‏[QB2a] לחיצה על שם תיק (למשל Equal risk (ERC)): מתחת לטבלה, המשקל של כל סימול והחלק שלו ב-VaR וב-ES (נורמלי ו-FHS). סכום החלקים בעמודה שווה ל-VaR של התיק בטבלה העליונה.
706. ‏[QB2a] ‏**VaR level** = 99%: ה-VaR וה-ES גדלים. ‏**Add the other markets' indexes**: ‏TA35 נכנס, ומופיעה ההערה "Weekly returns". התאריך בהערה שמתחת לטבלאות הוא יום אמיתי מהשבוע האחרון (לא 1977).
707. ‏[QB2a] ‏**Set** = Information Technology: מופיעה אזהרת Survivorship, ולחיצה על "see the sectors by their ETFs" עוברת ל-Rotation.
708. ‏[QB2a] ‏Settings › **Quant** › **Portfolio**: ‏Covariance = EWMA, ‏Expected return = Sample, ‏Covariance window = 100.5 ו-Enter (נשמר כ-101). הטאב Portfolio מתעדכן, וההערה שמתחת לטבלאות אומרת "EWMA covariance" ו-"the sample's". ‏**Reset section** מחזיר ל-Ledoit-Wolf, ‏Bayes-Stein, ‏252, ‏0.94 ו-3. החיפוש מוצא את "Risk aversion λ".
709. ‏[QB2a] ‏Agents › Accounts › **Start a portfolio** (וגם New paper agent עם שני מודלים): תחת Weights יש שתי אפשרויות חדשות, **Equal risk (ERC): each adds the same risk** ו-**Hierarchical (HRP): by clusters of correlation**. ברירת המחדל נשארת Equal. תיק שנפתח עם ERC מציג בפרטי החשבון "(equal risk contribution)".
710. ‏[QB2a] ‏Settings › General › **Sectors opens on** מציע גם Portfolio. דף הלימוד **Portfolio optimization** נפתח מהקישור בטאב ומ-Settings › Quant.
711. ‏[QB2a] הבדיקות של QB2a על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/analysis/test_optimal.py tests/golden/test_golden_optimal.py tests/property/test_optimal_properties.py tests/api/test_portfolio_lab.py tests/unit/test_portfolio_weights_pin.py tests/api/test_agent_limits.py
   cd ..\frontend; npx vitest run src/research src/store/quantSettings.test.ts src/components/QuantSettings.test.tsx
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB2b, ‏ADR 0145)**
724. ‏[QB2b] להפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   ב-Sectors יש טאב חדש אחרון, **ETF lab**. אין בו מתג Total/Price return. למעלה שתי אזהרות קבועות: **Paper only** (כולל העמלה של ה-backtester, ‏0.05% מכל עסקה) ו-**Survivorship**.
725. ‏[QB2b] ‏**Set** = SPY against the sector ETFs (ברירת המחדל). השורה שמעל הטבלה אומרת במילים אילו שיטות מנצחות את ה-Sharpe של 1/N נטו מעלויות, כמה לא, ואילו מנצחות את SPY.
726. ‏[QB2b] הטבלה: שורת SPY עצמו ("The benchmark"), ואחריה 1/N, ‏Minimum variance, ‏Mean-variance, ‏Long-only, capped, ‏L1 limit, ‏L2 (ridge), ‏Turnover cost, ‏Least MAD, ‏Style replica. בכל שורה Return/yr, ‏Vol/yr, ‏Sharpe, ‏Deflated, ‏Tracking error, ‏Active share, ‏Turnover/yr, ‏Costs/yr, ‏Holdings, ו-**Against 1/N** ו-**Against SPY** במילים. ‏Least MAD: "Walked forward only in Every setting". ‏Style replica: ‏Active share ‏0.00%. כל המספרים עם 2 ספרות לכל היותר (חוץ מ-R² שהוא סטטיסטיקה, 3).
727. ‏[QB2b] ‏**Style analysis and implied returns**: לכל ETF של סקטור משקל style (הסכום 100%), תשואה מרומזת וממוצע החלון. ההערה מתחת אומרת כמה מ-SPY הם מסבירים (R²).
728. ‏[QB2b] ‏**Run every setting**: פס התקדמות עם Cancel. ‏Cancel באמצע עוצר בלי שגיאה. ריצה עד הסוף: טבלת **Every setting's walk** עם 67 שורות (שיטה, חלון 126/252/504, ‏λ ‏1/3/10/∞; ל-Mean-variance אין ∞, כי זה Minimum variance), ‏Deflated לכל אחת, ושורה "Run … trials so far". אחרי הריצה, ‏Deflated מופיע גם בטבלה העליונה. ריצה שנייה עם אותן הגדרות לא מגדילה את מספר ה-trials. אחרי שינוי של Most in one symbol ב-Settings › Quant מופיעה ההערה **Other settings**, וריצה חוזרת מוסיפה trials רק ל-Long-only, capped, ל-Turnover cost ול-Least MAD.
729. ‏[QB2b] ‏**Set** = XLK against Information Technology (וגם QQQ against its members, ו-TA35 against Tel Aviv): המניות של הקבוצה, "Not run yet for this set.", ו-R² נמוך יותר.
730. ‏[QB2b] טאב **Portfolio**: מתחת לטבלה הקיימת כותרת **Under constraints, net of costs** עם 1/N, ‏Long-only, capped, ‏L1 limit, ‏L2 (ridge), ‏Turnover cost ו-Least MAD ("In the ETF lab"). עמודות Holdings, ‏Turnover/yr, ‏Costs/yr ו-Against 1/N במילים, וטבלת משקלות לכל שיטה. המספרים של ששת התיקים של QB2a לא השתנו.
731. ‏[QB2b] ‏Settings › **Quant** › **Constraints**: ‏Most in one symbol (‏0.25), ‏Gross limit (L1) (‏1.6), ‏L2 penalty η (‏1), ‏Turnover cost τ (‏0.5). ‏Most in one symbol = 0.4: בטאב Portfolio אף משקל של Long-only, capped לא עולה על 40%. ‏0 נדחה (חייב להיות מעל 0). ‏Reset section מחזיר את ארבעתם.
732. ‏[QB2b] ‏Agents › Accounts › **Start a portfolio** (וגם New paper agent עם שני מודלים): תחת Weights אפשרות חדשה **Capped minimum variance: long-only, 25% at most each**. ברירת המחדל נשארת Equal. חשבון שנפתח איתה מציג בפרטים "(capped minimum variance)". חשבונות קיימים לא זזו.
733. ‏[QB2b] ‏Settings › General › **Sectors opens on** מציע גם ETF lab. דף הלימוד **Constrained portfolios and the ETF lab** נפתח מהקישורים בטאבים ומ-Settings › Quant.
734. ‏[QB2b] הבדיקות של QB2b על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_constrained.py tests/golden/test_golden_constrained.py tests/golden/test_golden_etf_lab.py tests/property/test_constrained_properties.py tests/api/test_etf_lab_api.py tests/api/test_portfolio_lab.py tests/unit/analysis/test_optimal.py tests/property/test_optimal_properties.py tests/unit/test_portfolio_weights_pin.py; cd ..
   cd frontend; npx vitest run src/research src/store/quantSettings.test.ts src/components/QuantSettings.test.tsx src/agents
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB3, ‏ADR 0147)**
740. ‏[QB3] להפעיל:
   ```powershell
   cd $HOME\chartlab
   .\scripts\dev.ps1 -Open
   ```
   ‏Settings › **Quant**: סעיף חדש אחרון **Family of strategies** עם **FDR method** (‏Benjamini-Hochberg), ‏**False discovery rate q** (‏0.10), ‏**SPA and StepM level α** (‏0.05) ו-**Mean block** (‏21 days), ומתחת קישור **How it works** לדף **Tests on a family: FDR, SPA and StepM**. ‏Mean block = 10.6 נשמר כ-11. ‏Reset section מחזיר את ארבעתם.
741. ‏[QB3] ‏Strategy › **Evaluate** על AAPL עם SMA cross, ‏**Sweep** של length: מתחת להערה של PBO ו-Deflated Sharpe שתי שורות חדשות: "The best point against buy-and-hold: **Survives the family** / **Does not survive the family** (q …, p …)" ופסקה "Tests on the family against buy-and-hold: k of n distinct candidates survive it …", עם SPA (‏consistent, ‏lower, ‏White's Reality Check), מספר ה-draws וה-block. ‏p ו-q עם 3 ספרות, כל השאר עם 2 לכל היותר. ה-tooltip של כל תא אומר גם הוא את ה-verdict. אין בשום מקום "buy" או "proven" (רק "a candidate to study").
742. ‏[QB3] ה-sweep חוזר תוך שניות גם עם 400 נקודות (החישוב הוא מכפלת מטריצות אחת). המספרים הקיימים (‏Sharpe, ‏PBO, ‏Deflated Sharpe, ה-best) לא השתנו.
743. ‏[QB3] ‏**Luck & skill**: שורה חדשה בסוף: "Against buy-and-hold on the same bars, its excess redrawn in blocks of N: Survives the family / Does not survive the family (q …, p …)". שינוי של Seed ב-Settings › Calculations משנה את ה-p, ואותו seed נותן אותה תוצאה.
744. ‏[QB3] ‏Strategy › **Leaderboard**, פרופיל Position, ‏**Run** עד הסוף: בטבלה עמודה חדשה **Survives** ‏(k/n סימולים, או — לפני שנבדק). בפירוט של שורה עמודה **Family** לכל סימול במילים, שנשברת לשורות ברוחב הטאב. מתחת לטבלה **Tests on each symbol's family** (נפתח בלחיצה) עם פסקה לכל סימול.
745. ‏[QB3] אחרי ריצה שהסתיימה, לשנות ב-Settings › Quant את α ל-0.01: מופיעה ההערה "Its tests on a family used other settings than Settings › Quant's now: Run tests the same rows again from their kept returns, walking nothing." ‏**Run** מסתיים מהר (אין walk), ומספר השורדים לא עולה. ריצה שנעצרה באמצע עדיין מציעה **Resume** אחרי שינוי כזה.
746. ‏[QB3] ‏**Save as vN** על שורה ואחר כך Agents › Recommendations על המודל: בכרטיס (ticket) תחת Evidence שורה **Its family**: "Survives the family against buy-and-hold" או "Does not survive the family against buy-and-hold". זה סימון בלבד: אף החלטה של חשבון נייר לא משתנה.
747. ‏[QB3] ‏Sectors › **ETF lab**, ‏**Run every setting** עד הסוף: בטבלת **Every setting's walk** שתי עמודות חדשות **Family vs 1/N** ו-**Family vs SPY** במילים (בשורת 1/N: "The benchmark" ו-verdict מול SPY). מתחת לטבלה שתי פסקאות: מול SPY ומול 1/N.
748. ‏[QB3] אחרי שינוי של **False discovery rate q** ב-Settings › Quant, ה-ETF lab מראה **Other settings: … (its tests on the family)**. ריצה חוזרת מעדכנת את העמודות.
749. ‏[QB3] טאב **Odds** בכלי Trade plan, ‏**Run**: בטבלת ה-Brier שתי עמודות חדשות, **p** ו-**Among the sources**: "Beats the constant (q …)" או "Not shown better (q …)" לכל מקור שנבדק, "Not tested" למקור בלי p. המספרים הקיימים (‏Brier, ‏Skill) לא השתנו.
750. ‏[QB3] דף הלימוד **Tests on a family: FDR, SPA and StepM** נפתח מהקישורים ב-Evaluate, ב-Leaderboard, ב-ETF lab וב-Settings › Quant: הנוסחאות, דוגמה מחושבת של BH ושש p-values, והמגבלות.
751. ‏[QB3] הבדיקות של QB3 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_family.py tests/unit/test_family_returns.py tests/golden/test_golden_family.py tests/property/test_family_properties.py tests/api/test_evaluate.py tests/api/test_etf_lab_api.py tests/api/test_odds.py tests/api/test_leaderboard.py tests/api/test_calc_defaults.py; cd ..
   cd frontend; npx vitest run src/components src/research src/store src/agents
   npm run e2e -- --trace off e2e/strategy.spec.ts e2e/sectors.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB4, ‏ADR 0148)**
752. ‏[QB4] להפעיל אחרי עדכון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\update.ps1
   cd backend; uv run python ..\scripts\check_universe.py; cd ..
   ```
   צפוי: 25 ה-ETF החדשים (‏SMH, ‏IGV, ‏XBI, ‏IHI, ‏KRE, ‏KBE, ‏IAI, ‏XOP, ‏OIH, ‏ITB, ‏XRT, ‏XME, ‏JETS, ‏MTUM, ‏QUAL, ‏VLUE, ‏USMV, ‏RSP, ‏TLT, ‏IEF, ‏SHY, ‏HYG, ‏LQD, ‏GLD, ‏UUP) בלי FAIL, ועם 1h של Alpaca. סימול שנכשל: לומר לי, והוא יוצא מ-`universe.toml`.
753. ‏[QB4] רענון ההרכב (צריך מפתחות Alpaca ב-`.env` בשביל שינויי השם):
   ```powershell
   cd $HOME\chartlab
   .\scripts\research-universe.ps1
   git diff --stat backend/config/research
   ```
   צפוי: "503 members today, 242 past members, as of …", שורות "OLD -> NEW" של שינויי שם מ-Alpaca (למשל FB -> META), ו-"N renames written". אם `renames.csv` השתנה: לשלוח לי את ה-diff (או לעשות commit ו-push), כדי שהחברה שהחליפה שם תהיה סימול אחד.
754. ‏[QB4] ‏Sectors › טאב **Universe** חדש בסוף. לפני Load: "Nothing loads before Load: 745 members …", העובדות: ‏Members ‏745: 503 today, 242 past; ‏Loaded 0; ‏ETFs ‏x of 40 loaded; ‏Membership as of 18 Aug 2026. הטבלה "Today's members by sector" עם 11 סקטורים ושורת **Past members, or no sector** ‏(242). אזהרת Survivorship אומרת "known once the load ends". שום דבר לא יורד לפני הלחיצה (Data quality שקט).
755. ‏[QB4] ‏**Load**: הכפתור מתחלף בשורה "Loading in the background: n of 745 loaded, m still queued", שמתעדכנת כל 5 שניות. עמודת Loaded בטבלה מתמלאת בסבב על הסקטורים (סקטור אחרי סקטור, לא אחד שלם קודם), ורק אחר כך החברים מהעבר. הגרף וה-watchlists לא מאטים.
756. ‏[QB4] בסוף הטעינה (כשעה ויותר): "Loaded: … the backfill queue keeps their bars current"; ‏**Loaded … (k from Alpaca)** לחברים מהעבר ש-Yahoo כבר לא מחזיק; טבלת **Missing members** עם סיבה לכל אחד ("no provider has its bars", או "its bars cover x% of its sessions in the index … another company's"); האזהרה נותנת "y% of the 242 past members are missing". ‏Failing מופיע רק אם ספק נכשל (ניסיון חוזר עד שעה).
757. ‏[QB4] סגירה ופתיחה של האפליקציה באותו יום: ה-Load נשמר, ושום חבר לא יורד שוב (בתור אין מאות jobs של research לפני החדשות וה-intraday). למחרת כל חבר נקרא פעם אחת.
758. ‏[QB4] ‏Settings › Quant › **Research universe** › **Daily bars from** = 2020: ב-Universe מספר החברים קטן (מי שיצא מהמדד לפני 2020 לא נספר ולא יורד), והחסרים נבדקים שוב. חזרה ל-2016: שום דבר לא יורד שוב (ה-cache כבר מתחיל ב-2016), רק החסרים נבדקים שוב. הורדה מלאה מחדש קורית רק אם ה-Load הראשון היה בשנה מאוחרת יותר.
759. ‏[QB4] ה-trading universe: ב-watchlist ובחיפוש הסימולים קבוצה חדשה **Industry, factor and cross-asset ETFs** עם 25 ה-ETF, אבל חברי ה-S&P 500 שאינם ב-universe הרגיל לא מופיעים בחיפוש, ב-ORB scan או ב-screener. ‏Sectors › Returns עדיין מראה ETF אחד לכל סקטור.
760. ‏[QB4] אם הוספת מפתחות Alpaca רק אחרי Load: החברים מהעבר שסומנו חסרים נבדקים שוב בהפעלה הבאה (חלקם יבואו מ-Alpaca).
761. ‏[QB4] המדריך: ‏Help › Sectors › **Universe**, ו-Settings › **Quant** › שורת **Research universe**. ה-NOTICE כולל את הקרדיט ל-fja05680/sp500 ‏(MIT) ול-Wikipedia ‏(CC BY-SA).
762. ‏[QB4] הבדיקות של QB4 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_research.py tests/unit/data/test_research_backfill.py tests/api/test_research_universe.py tests/unit/data/test_providers.py tests/unit/data/test_alpaca.py tests/unit/data/test_universe.py tests/unit/data/test_backfill.py tests/unit/data/test_bar_service.py; cd ..
   cd frontend; npx vitest run src/research src/store src/components/QuantSettings.test.tsx
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB5, ‏ADR 0149)**
763. ‏[QB5] אחרי עדכון: Sectors › טאב **Relations** חדש (לפני Universe). לפני ריצה: "Not computed yet" וכפתור **Recompute**. כדי שיהיו מניות רבות במטריצה צריך Load של QB4 (צעד 755); בלעדיו המטריצה היא רק מניות ה-trading universe.
   ```powershell
   cd $HOME\chartlab
   .\scripts\update.ps1
   .\scripts\dev.ps1 -Open
   ```
764. ‏[QB5] ‏**Recompute**: שורת התקדמות עם **Cancel**. ‏Cancel עוצר את הריצה (לא נשמר כלום, התוצאה הקודמת נשארת). ‏Recompute שוב: ריצה מלאה של כ-500 מניות לוקחת פחות מכמה דקות, והאפליקציה לא מאטה (התהליך נפרד).
765. ‏[QB5] אחרי הריצה: השורה "Computed … on the bars of …", והעובדות: ‏Stocks (כמה מתוך חברי ה-S&P 500 באותו יום), ‏Matrix (‏Returns, ‏504 ימים, ו-signals מעל λ+, שזה מספר ה-clusters), ‏Breaks, ‏Inside their range (קרוב ל-95%), ו-**Left out** עם הסיבה לכל קבוצה.
766. ‏[QB5] ‏**Group** = The trading universe's stocks: עץ MST, נקודה לכל מניה בצבע הסקטור שלה, קווים עבים יותר לקורלציה גבוהה. בחירת **Watchlist**, סקטור ו-**Cluster**: עץ משלהם. קבוצה מעל 50 מניות שומרת את המחוברות ביותר. קליק על נקודה מציג את המניה למטה.
767. ‏[QB5] טבלת **Clusters**: לכל cluster המניות, הקורלציה הממוצעת והסקטורים העיקריים. קליק על "Cluster N" מציג את העץ שלו. צפוי ש-clusters גדולים יתאימו בערך לסקטורים (בנקים יחד, שבבים יחד), עם חריגים מעניינים.
768. ‏[QB5] טבלת **Correlation breaks** (גלילה חלקה גם עם 500 שורות): ‏Break קודם, אחר כך Below its range, ‏Inside ו-No range yet. לכל מניה ‏rho מול ה-ETF של הסקטור, הגבול התחתון, ‏p ו-q. קליק על שורה: גרף הקורלציה המתגלגלת מול הגבול בשנה האחרונה, וכרטיס **factor exposure** של המניה.
769. ‏[QB5] כרטיס factor exposure: שורות Alpha, ‏Market (‏SPY), ‏Momentum (‏MTUM - SPY), ‏Quality, ‏Value, ‏Low volatility, ‏Size (‏IWM - SPY), עם beta, ‏t של Newey-West (מודגש כש-|t| ≥ 2) והתרומה לשנה; משפט במילים ("…'s return is mostly market: …"); ההערה שאלה tilts של ETF ארוכים, לא הפקטורים האקדמיים. אם חסר ETF: "No daily bars of … here yet".
770. ‏[QB5] ‏Settings › Quant › **Relationships**: ‏Matrix of = Residuals, או שינוי Break window. בטאב מופיעה הערה שההגדרות השתנו מאז הריצה; ה-thread מריץ מחדש לבד תוך כרבע שעה (או Recompute). אם עשית Cancel לריצה של ה-thread, הוא לא מתחיל אותה שוב עד סשן חדש או הגדרות חדשות.
771. ‏[QB5] ריצה לבד: לפני Load של QB4, להשאיר את האפליקציה פתוחה אחרי סגירת השוק (23:00 שעון ישראל): כש-95% ממניות ה-trading universe קיבלו את הנר של היום (התור מרענן אותן), הריצה מתחילה לבד, ו-"on the bars of" מראה את היום. אחרי Load: חברי ה-S&P 500 נטענים פעם אחת בכל הפעלה, ולכן הריצה על יום מסוים מתחילה בהפעלה הבאה (למשל ב-15:00 למחרת עם הרקע של `install-agents.ps1`), כשהחברים נטענו עם הנר שלו. לא ריצה על נרות של אתמול.
772. ‏[QB5] התראה: בגרף, **Create alert** › Watch = **Correlation break in a watchlist** › Watchlist. ה-Trigger מתחיל ב-Every. ‏Create. ב-Your alerts שורה "Correlation break in <name>"; קליק עליה פותח את Sectors › Relations. אחרי הריצה הבאה: צלצול לכל מניה שנשברה מחדש (BH על מניות ה-watchlist), עם השם והמספרים. מחיקת ה-watchlist: הערה על ההתראה.
773. ‏[QB5] ‏Agents › לוח ההמלצות: בכרטיס של מניה שורה **Correlation with its sector** (‏Break / Below its range / Inside, ‏rho מול הגבול וה-ETF). ‏Strategies › backtest › טאב Calendar: כרטיס factor exposure של האסטרטגיה (תשואות שבועיות בבדיקה על נרות שבועיים). ‏Agents › חשבון נייר שרץ: כרטיס **Factor exposure** מתחת ל-Risk.
774. ‏[QB5] המדריך ודפי הלימוד: ‏Help › Sectors › **Relations**, ‏Settings › Quant › **Relationships**, ודפי Learn ‏**Relationships** ו-**Factor exposure**. הבדיקות של QB5 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_relations.py tests/golden/test_golden_relations.py tests/property/test_relations_properties.py tests/api/test_relations_api.py tests/unit/data/test_alerts_break.py tests/unit/data/test_alerts.py; cd ..
   cd frontend; npx vitest run src/research src/components/AlertForm.test.tsx src/agents
   npm run e2e -- --trace off e2e/sectors.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB6, ‏ADR 0152)**

808. ‏[QB6] אחרי עדכון, בגרף יומי של AAPL: ‏**Indicators** › בדיאלוג משפחה חדשה **Versus a benchmark** (‏Rolling Beta, ‏Rolling Correlation, ‏Relative Strength), ו-ADX, ‏12-1 Momentum ו-52-Week High Nearness ב-Oscillators, ‏Keltner Channels ו-Supertrend ב-Bands & channels, ‏RVOL ו-Anchored VWAP ב-Volume.
   ```powershell
   cd $HOME\chartlab
   .\scripts\update.ps1
   .\scripts\dev.ps1 -Open
   ```
809. ‏[QB6] ‏**ADX and DMI**: ‏pane עם שלושה קווים (‏ADX כתום, ‏+DI ירוק, ‏-DI אדום) וקווי רמה ב-20 וב-25; הערכים בין 0 ל-100.
810. ‏[QB6] ‏**Supertrend**: קו אחד מתחת לנרות (ירוק) במגמת עלייה ומעליהם (אדום) בירידה, בלי חיצים; הקו מתחלף כשסגירה חוצה אותו. בהגדרות: ‏ATR length ‏10, ‏Factor ‏3, ‏Source ‏hl2.
811. ‏[QB6] ‏**Keltner Channels**: שלושה קווים כחולים סביב המחיר, ורקע כתום חלש בנרות שבהם ה-Bollinger Bands כולם בתוך הערוץ (‏squeeze). כיבוי **Mark squeeze** בהגדרות מעלים את הרקע ומכבה את שדות ה-BB.
812. ‏[QB6] ‏**12-1 Momentum** (שבר, ‏0.25 = ‏25.00%, עם קו ב-0) ו-**52-Week High Nearness** (מתחת ל-1, ‏1 ביום שיא); בהגדרות שלו, ‏**High of** = ‏Highs מחליף לגבוהים. שני דפי ה-Learn מציגים את המחקר (‏Jegadeesh-Titman, ‏George-Hwang) ואת המגבלות.
813. ‏[QB6] ‏**RVOL** בגרף 5m של AAPL: היסטוגרמה עם קו ב-1; בר של פתיחה נמדד מול הפתיחות של 20 הימים הקודמים, לא מול הבר שלפניו. בגרף יומי: מול 20 הימים הקודמים. בהגדרות **Time of day in** ‏= By exchange.
814. ‏[QB6] ‏**Anchored VWAP**: בסרגל הציור משמאל אייקון עוגן חדש, **Anchored VWAP (click a bar to anchor it)**, אחרי ה-Eraser. לחיצה: הכפתור לחוץ והודעה "Click a bar to anchor the VWAP there (Esc cancels)"; לחיצה על נר מוסיפה Anchored VWAP (ורוד) שמתחיל בנר הזה, והמקרא מראה את התאריך ("AVWAP 04/03/2024"). שוב לחיצה על הכלי ואז Esc: לא נוסף כלום, והציור חוזר לעבוד.
815. ‏[QB6] ‏**Edit settings** של ה-AVWAP: שדה **Anchor** עם תאריך (הקלדה או לוח שנה) וכפתור **Pick on chart**, שסוגר את הפאנל; לחיצה על נר אחר מזיזה את אותו AVWAP (לא מוסיפה חדש). בגרף 5m הבחירה מדויקת לנר. ריקון שדה ה-Anchor מעלים את הקו.
816. ‏[QB6] ‏**Rolling Beta**, ‏**Rolling Correlation** ו-**Relative Strength** על AAPL עם Benchmark ‏= Auto: מול XLK (הסקטור). ‏Beta סביב 1 עם קווים ב-0 וב-1, ‏Correlation בין -1 ל-1. ב-SPY עם Auto: שום קו (לא מול עצמו). ב-TEVA.TA או BTC-USD עם Auto: שום קו (אין בנצ'מרק בשקלים או לקריפטו), לא ניחוש. בחירת Benchmark ‏= QQQ מהרשימה מחליפה.
817. ‏[QB6] ‏Relative Strength ‏**Show** ‏= Slope: השיפוע על 63 נרות כשבר; ב-Ratio, יחס קטן (מניה של 5$ מול SPY) מוצג בציר עם 2 ספרות (‏0.01), אבל ה-Data window מראה את הערך המלא.
818. ‏[QB6] המדריך ודפי הלימוד: ‏Help › Chart › The drawing toolbar (שורת Anchored VWAP), ‏Help › Indicators and analysis › Indicator settings (שדה תאריך ו-Benchmark) ו-Versus a benchmark, ועשרה דפי Learn חדשים. הבדיקות של QB6 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/indicators tests/golden/test_golden_qb6.py tests/golden/test_talib_qb6.py tests/property/test_qb6_properties.py tests/api/test_indicators.py; cd ..
   cd frontend; npx vitest run src/components/useAnchorPick.test.tsx src/api/indicators.test.ts
   npm run e2e -- --trace off e2e/avwap.spec.ts e2e/indicators.spec.ts e2e/guide-coverage.spec.ts e2e/digits.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase QB (‏QB8, ‏ADR 0155)**

844. ‏[QB8] אחרי עדכון, ‏Agents › טאב חדש **Ranking** (אחרי Recommendations): הפס **Shown only** ("candidates to study on paper, not orders"), כפתור **Recompute**, והשורה "Not computed yet" או "Computed X ago on the bars to <date>". אין בשום מקום את המילה buy.
845. ‏[QB8] ‏**Recompute**: פס התקדמות עם זמן שנותר וכפתור **Cancel**. לחיצה על Cancel עוצרת; לחיצה נוספת על Recompute מסיימת (בפעם הראשונה, על כל ה-research universe, כמה דקות). המסך עונה מיד גם כשסוגרים ופותחים אותו (מה-cache).
846. ‏[QB8] העובדות: **Stocks** (כמה מניות עם נרות וכמה חברי S&P 500 ביום האחרון), ‏**Past members** (כמה חברים בעבר נשארו בחוץ ולמה), ‏**Test** (מאיזה יום, האופקים, מינימום המניות ביום, ‏BH q, והעלות לצד), ושורת ה-survivorship.
847. ‏[QB8] ‏**The gate: the composite** (טבלת Composite tests): שורה לכל אופק עם Rank-IC, ‏NW t, ‏p חד-צדדי, ‏q, ימים, מניות ביום, ‏Top − bottom נטו, ‏Sharpe ו-Verdict. אם הוא לא עובר באופק של הלוח: האזהרה "The composite did not pass the test, so nothing ranks the stocks: the board stays empty", והלוח ריק. זו תוצאה כנה.
848. ‏[QB8] ‏**Each feature alone (information)**: ‏16 שורות (ארבעה features בארבעה אופקים, p דו-צדדי, ‏BH על כל ה-16). מתחת, שורה לכל feature: "higher/lower ranks higher (set in advance); alone: ..." (עובר לבד, ה-q שלו, או שה-IC שלו הפוך לכיוון שנקבע).
849. ‏[QB8] ‏**The regime as sources**: ‏Curve, ‏Credit, ‏Dollar ו-Concentration, וכמה מועמדים השאירו כל אחד (במקום אחר משקלו 0, וה-Details אומר למה).
850. ‏[QB8] אם ה-composite עובר: הלוח, ובכל שורה Rank, ‏Entry/Stop/Target (בדיוק של ה-tick של הסימול), ‏P(target first) עם טווח, ‏E[R] נטו עם טווח, ‏Size של DT4, ו-**PASS** או **BLOCK** של DT5. ‏**Details** פותח את העדויות, הסיבות והתיקונים של DT5, ואת המצב של כל מקור. מתחת: "Not on the board: ..." עם הסיבה (correlated with X (ρ), the board is full, או too few recent days).
851. ‏[QB8] ‏**The forward record**: אחרי שהאופק של לוח שנשמר נסגר (10 ימי מסחר), שורה עם התשואה הממוצעת של המועמדים נטו מול הממוצע של מניות ה-trading. לפני כן: "No stored board has reached its horizon yet."
852. ‏[QB8] ‏Settings › Quant › **Ranking**: תיבות האופקים (של אופק הלוח מושבתת), ‏**Board horizon**, ‏**IC needs at least**, ‏**Quantiles**, ‏**Cost a side**, ‏**Candidates with odds**, ‏**Board size**, ‏**Most correlation**, ‏**Regime trend**, ‏**Stop** ו-**Target**. ‏Board size מעל Candidates with odds מזיז גם אותו. אחרי שינוי, בטאב Ranking: "Settings › Quant or Day trading changed since this run: Recompute to use them."
853. ‏[QB8] ריצה לבד: כשהאפליקציה פתוחה אחרי הסגירה (וכשלרוב המניות יש את הנר של היום), הריצה מתחילה לבד, וה-"Computed X ago" מתעדכן.
854. ‏[QB8] ‏Paper בלבד: אחרי ריצה, ה-tickets בטאב Recommendations וחשבונות הנייר ב-Accounts לא השתנו.
855. ‏[QB8] המדריך: ‏Help › Agents › **Ranking** (השער, כל feature לבד, הלוח והרקורד), ‏Settings › **Quant** (שורת Ranking), ודף ה-Learn ‏"Cross-sectional ranking".
856. ‏[QB8] הבדיקות של QB8 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_ranking.py tests/unit/test_ranking_run.py tests/golden/test_golden_ranking.py tests/property/test_ranking.py tests/api/test_ranking_api.py tests/api/test_settings.py; cd ..
   cd frontend; npx vitest run src/agents src/components/QuantSettings.test.tsx src/store/quantSettings.test.ts
   npm run e2e -- --trace off e2e/agents.spec.ts e2e/digits.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

## הדמו של Phase LP לפי סבבים (‏LP1 עד LP10; צעדים 775 עד 990; הועבר כמו שהוא מ-HANDOFF ב-LP11, 2026-12-13)

**מסלול Phase LP (‏LP1 ו-LP2, ‏ADR 0150)**
775. ‏[LP1] פתיחה מחדש של האפליקציה (קיצור הדרך מעדכן). בסרגל הימני, בקבוצה **Pages**, הכפתור **Open calendar** (היה "Later › Calendar"). לחיצה פותחת את דף **Calendar**, והכתובת היא `#/calendar`. גם `Alt+Shift+6` וגם "Open calendar" ב-command palette (‏`Ctrl+K`) פותחים אותו.
776. ‏[LP1] החודש הנוכחי בטבלה של שבועות, שני ראשון, והיום מסומן. בדצמבר 2026: ‏25/12 **Christmas** ‏(NYSE calendar), ‏24/12 **Early close** ‏(13:00, ‏NYSE calendar), ובינואר 2027 ‏(**Next month**) ‏1/1 **New Year's Day** ו-4/1 **Bank of Israel rate decision** ‏(16:00, ‏Bank of Israel).
777. ‏[LP1] בחודש הראשון שמשהו מה-watchlists שלך מופיע בו: ‏**Dividend** של מניה אמריקאית (על ה-ex-date, עם הסכום, למשל $0.26, ותאריך התשלום כשיש), ‏**Split** ‏(יחס חדש/ישן, או Reverse split), ‏**Earnings** ‏(עם "before the open"/"after the close" כשידוע). ליד כל אירוע המקור: ‏Alpaca, ‏NYSE calendar, ‏Bank of Israel, ‏Your date, או "Yahoo, unofficial, may move" (ו-"estimated" כש-Yahoo נותן חלון).
778. ‏[LP1] בפתיחה הראשונה של היום ייתכן שורה "Still reading …: they fill in by themselves". אחרי דקה-שתיים היא נעלמת והדיבידנדים והדוחות מופיעים בלי רענון. סימבול שהספק שלו נכשל לא נשאר "Still reading" (ניסיון חוזר אחרי שעה).
779. ‏[LP1] ‏**Agenda** ‏(ה-SegmentedControl "Calendar view"): אותו חודש כרשימה לפי ימים. ‏**This month** מחזיר להיום.
780. ‏[LP1] הסינון: ‏**Watchlist** = watchlist אחד: רק הסימבולים שלו. אם כולם לא בבורסה האמריקאית (למשל רק מניות ת"א), החגים וה-half days של NYSE לא מוצגים. ביטול הסימון של **Holidays**, ‏**Half days**, ‏**Earnings** וכן הלאה מסתיר את הסוג.
781. ‏[LP1] תאריך דוח שהזנת בעצמך (Trade plan › News, ‏DT8) מחליף את של Yahoo באותו רבעון: מופיע עם "Your date", ושל Yahoo נעלם.
782. ‏[LP1] לחיצה על אירוע של מניה: הגרף נפתח על המניה, גלול ליום שלה. על 1W או 1M: על הנר של השבוע/החודש שמכיל את היום (לא על הבא). לחיצה על חג או החלטת ריבית: הגרף של הסימבול הנוכחי, באותו יום.
783. ‏[LP2] גרף יומי של מניה עם דיבידנדים (למשל AAPL): עיגולים עם **D** מעל הנרות של ה-ex-date, **E** מעל הנר של כל דוח, **S** מעל split, ו-**H** מעל יום מסחר מקוצר (למשל 27/11). חג לא מסומן (אין לו נר). על 5m: ‏D ו-E על הנר הראשון של היום, H ודוח "after the close" על האחרון.
784. ‏[LP2] ליד ה-legend: תג כמו **Earnings in 73 days** או **Half day in 11 days**, והתאריך והמקור ב-tooltip ("Yahoo, unofficial, may move" לדוח של Yahoo). על גרף של מניה מת"א או של מטבע קריפטו אין H ואין "Half day in …".
785. ‏[LP2] לחיצה על **E**, ‏**D** או **S**: דף Calendar נפתח על החודש של האירוע. הלחיצה לא מוסיפה ציור.
786. ‏[LP2] החלטה מתועדת ב-Trade plan › Size & check שנכנסה ויצאה: על הגרף של הסימבול שלה, חץ במחיר הכניסה (למעלה ל-long, למטה ל-short) וריבוע במחיר היציאה, ירוקים כשהרווחת, אדומים כשהפסדת, כחולים כשהיא עוד פתוחה. החלטה שבוטלה (Void) לא מסומנת.
787. ‏[LP2] לחיצה על החץ: Trade plan נפתח על טאב **Journal**, וההחלטה מסומנת במסגרת ומוצגת. גלילה ביומן לא קופצת חזרה אליה. מעבר לטאב אחר וחזרה ל-Trade plan: הוא לא נפתח שוב לבד על Journal.
788. ‏[LP2] ‏Settings › **Chart** › **Markers on the bars**: ‏Earnings (E), ‏Dividends, on the ex-date (D), ‏Splits (S), ‏Half days (H), ‏My journal’s fills and exits דלוקים; ‏The paper accounts’ entries and exits כבוי. ביטול של כל אחד מוריד את הסימונים שלו מכל הגרפים, ושל Half days גם את "Half day in …". נשמר אחרי פתיחה מחדש.
789. ‏[LP2] סימון **The paper accounts’ entries and exits**: על גרף של סימבול שחשבון נייר סחר בו, חיצים בכניסות וריבועים ביציאות (ירוק או אדום לפי הכניסה של אותה אסטרטגיה). לחיצה: ‏Agents › Accounts נפתח על החשבון, בטאב Journal, והשורה מסומנת.
790. ‏[LP2] ‏Object tree (בסרגל הימני): קטע **Markers** עם Calendar events (E, D, S, H), ‏Journal trades ו-Paper account trades. ‏**Hide** מסתיר את הקבוצה מכל הגרפים, **Show** מחזיר. לא נשמר אחרי פתיחה מחדש (כמו ציורים שהוסתרו).
791. ‏[LP2] הסימונים לא מזיזים נר או ערך של אינדיקטור. ‏Replay, ‏backtest trades, signals ו-news ממשיכים להופיע יחד איתם (רשימה אחת).
792. ‏[LP2] Lightweight Charts מדווח את ה-id של הסימון שנלחץ (`hoveredInfo.objectId`), וזה נבדק ב-Chromium. אם לחיצה על סימון לא עושה כלום ב-Windows, לשלוח לי.
793. ‏[LP1] המדריך: ‏Help › Chart › **The calendar** (עם הצילום), השורה של Pages › Open calendar, ‏Settings › Chart › Markers on the bars, ו-`Alt+Shift+1–6` ב-Reference.
794. ‏[LP1+LP2] הבדיקות של LP1 ו-LP2 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/data/test_calendar_events.py tests/api/test_calendar.py tests/unit/test_paper_fills.py tests/api/test_accounts.py tests/api/test_settings.py tests/unit/test_alpaca_safety.py; cd ..
   cd frontend; npx vitest run src/calendar src/chart src/components src/store src/agents
   npm run e2e -- --trace off e2e/calendar.spec.ts e2e/chart-marks.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP3, ‏ADR 0151)**
795. ‏[LP3] ‏Settings › **Day trading**, מתחת ל-Journal: קבוצה חדשה **Journal tags** עם שלוש שורות: **Setup** ‏(Breakout, ‏Pullback, ‏Opening range, ‏Reversal), ‏**Mistake** ‏(Entered early, ‏Moved the stop, ‏Too large, ‏No plan) ו-**Emotion** ‏(FOMO, ‏Fear, ‏Confident, ‏Revenge). ליד כל תגית מספר ההחלטות שמחזיקות אותה (בהתחלה 0).
796. ‏[LP3] שינוי שם: לכתוב שם אחר בשדה של תגית וללחוץ Enter (או לצאת מהשדה): נשמר מיד. שם שכבר קיים באותה קבוצה (גם באותיות אחרות, למשל "fomo") נדחה בהודעה "already has a tag", והשם הישן חוזר.
797. ‏[LP3] ‏**New mistake tag** = "Chased" ו-**Add**: התגית נוספת בסוף השורה. ‏**×** ליד תגית: שאלת אישור (אם Settings › General › Confirm שואל), ואחריה ההודעה "Deleted tag: …" עם **Undo**, שמחזיר את התגית עם ההחלטות שלה.
798. ‏[LP3] ‏Trade plan › **Check** › **Record decision**: מתחת ל-Note שלוש שורות של checkboxes (Setup, ‏Mistake, ‏Emotion). לסמן Breakout ו-FOMO, ואחר כך **Record as entered**: הסימונים מתאפסים, וב-Settings המספר ליד Breakout ו-FOMO עולה ל-1.
799. ‏[LP3] טאב **Journal**: מתחת להחלטה החדשה השורה "Tags: Breakout FOMO". ה-calibration, ה-Brier וטבלת הכללים לא משתנים בגלל תגית.
800. ‏[LP3] ‏**Edit tags** בהחלטה ישנה: לסמן Moved the stop ו-**Save tags**: השורה מתעדכנת. ‏**Cancel** סוגר בלי לשמור. גם בהחלטה שבוטלה (Void) אפשר לערוך תגיות.
801. ‏[LP3] הרשימה **Tag** מעל ההחלטות: ‏Moved the stop מציג רק את ההחלטות שמחזיקות אותה, ו-**Any tag** מציג את כולן. תגית בלי החלטות: "No decision matches."
802. ‏[LP3] מחיקת תגית שמסומנת כרגע בסינון או ב-Record decision: הסינון חוזר ל-Any tag והרשימה מלאה, והרישום הבא עובר בלי שגיאה (התגית שנמחקה פשוט לא נשלחת).
803. ‏[LP3] ‏Agents › Accounts › חשבון › **Journal**: עמודה חדשה **Setup** עם שם האסטרטגיה של כל שורה, כתגית לקריאה בלבד.
804. ‏[LP3] סגירה ופתיחה של האפליקציה: התגיות והקישורים נשמרים. גיבוי של `app.db` ‏(`.\scripts\backup.ps1`) כולל אותם.
805. ‏[LP3] המדריך: ‏Help › Indicators and analysis › **Check** (התגיות ב-Record decision) ו-**Journal** (שורת Tags), ‏Settings › **Day trading** (‏Journal tags), ‏Agents › The journal (עמודת Setup).
806. ‏[LP3] הבדיקות של LP3 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_journal_tags.py tests/api/test_journal.py; cd ..
   cd frontend; npx vitest run src/components/JournalPanel.test.tsx src/components/RecordDecision.test.tsx src/components/JournalTagsFields.test.tsx src/components/TagPicker.test.tsx src/agents
   npm run e2e -- --trace off e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
807. ‏[LP3] הטאב **Size & check** של Trade plan נקרא עכשיו **Check** (בקשת המשתמש, 2026-12-12): כל חמשת הטאבים (Plan, ‏History, ‏Check, ‏Odds, ‏Journal) בשורה אחת ובאותו גובה, בלי שם ששובר לשתי שורות. בפנים לא השתנה דבר. גם ה-Desk, המדריך, דפי ה-Learn והסקילים קוראים לו Check.

**מסלול Phase LP (‏LP4, ‏ADR 0153)**

819. ‏[LP4] אחרי עדכון, ‏Trade plan › טאב **Journal**: מעל **Decisions** קטע חדש **Lessons**, עם השורה "N entered decisions closed with an R". החלטות פתוחות, שבוטלו (Void) או שדולגו לא נספרות.
   ```powershell
   cd $HOME\chartlab
   .\scripts\update.ps1
   .\scripts\dev.ps1 -Open
   ```
820. ‏[LP4] טבלה לכל קבוצה (Setup, ‏Mistake, ‏Emotion): לכל תגית n, ‏Target first עם הרווח, ‏Mean R, ‏Total R, ‏"Without it" (ההחלטות בלעדיה) ו-**Family test**. עם מעט החלטות כל השורות אומרות **too few**, בלי מספר.
821. ‏[LP4] ‏Settings › Day trading › Journal › **Decisions a tag needs** (ברירת מחדל 5) = 1: השורות מקבלות מספרים. ‏Family test מראה "—" כשאין הבדל שעובר את המשפחה, **not tested** כשאחד הצדדים מתחת למינימום, ו-**worse** או **better** (עם q) רק כשהתגית שורדת את מבחן ה-FDR על כל התגיות. להחזיר ל-5.
822. ‏[LP4] לחיצה על שם של תגית בטבלה: הרשימה **Decisions** מציגה רק את ההחלטות שלה, והרשימה **Tag** מראה אותה. לחיצה נוספת מחזירה את כולן.
823. ‏[LP4] ‏**Skipped, as if taken**: שורה אחת לכל ההחלטות שדולגו, בנפרד מהסכומים, באותם מספרים כמו שורת Skipped בטבלה **Your rules**.
824. ‏[LP4] ‏**Mean R by weekday and hour of the decision**: השעה בשעון הבורסה ולא בשעון התצוגה. למשל, החלטה על AAPL שנרשמה ב-16:30 שעון ישראל נופלת בעמודה 9:00 (ניו יורק). תא מתחת למינימום כתוב **too few** ולא צבוע.
825. ‏[LP4] ‏**Total R by day**: לוח של החודש של התוצאה האחרונה. יום עם תוצאה צבוע בירוק או באדום, עם ה-R שלו. החצים **Previous month** ו-**Next month** מדפדפים. לחיצה על יום מסננת את ההחלטות שנסגרו בו, ו-**Clear the day** מחזיר את כולן.
826. ‏[LP4] ‏**Paper trades by strategy**: אם לחשבונות הנייר יש עסקאות סגורות, טבלה לפי אסטרטגיה עם **Won** (יציאה בצד הנכון), תשואה ממוצעת ותשואה כוללת מול שאר האסטרטגיות, ומבחן משפחה משלה. בלי עסקאות: "No paper account has closed a trade yet."
827. ‏[LP4] ‏Settings › Quant › False discovery rate q או השיטה (BY): הסימונים worse ו-better משתנים רק דרך המבחן. אף מספר של DT13 (Brier, ‏bins, ‏Your rules) לא משתנה.
828. ‏[LP4] סימבול מת"א (TEVA.TA): השעה במפת החום בשעון ישראל.
829. ‏[LP4] המדריך: ‏Help › Indicators and analysis › **Journal** (שורות Lessons והתמונה החדשה), ‏Settings › **Day trading** (‏Decisions a tag needs), ודף ה-Learn ‏"The decision journal" › **The lessons** (מבחן הפרמוטציה וה-BH).
830. ‏[LP4] הבדיקות של LP4 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_lessons.py tests/unit/test_paper_lessons.py tests/api/test_journal_lessons.py tests/api/test_journal.py tests/api/test_accounts.py; cd ..
   cd frontend; npx vitest run src/components/JournalPanel.test.tsx src/components/lessonsView.test.ts src/components/journalView.test.ts src/components/JournalSettingsFields.test.tsx
   npm run e2e -- --trace off e2e/lessons.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP5, ‏ADR 0154)**

831. ‏[LP5] אחרי עדכון, לצייר **Trend line** על AAPL שהנקודה השנייה שלו אחרי הנר האחרון (לגרור את הגרף שמאלה קודם). בסרגל הצף של הציור יש כפתור חדש **Add alert** (פעמון עם פלוס).
   ```powershell
   cd $HOME\chartlab
   .\scripts\update.ps1
   .\scripts\dev.ps1 -Open
   ```
832. ‏[LP5] ‏**Add alert** פותח את **Create alert on AAPL** עם **Watch** = **Trend line**. מתחת לשדות כתוב "The line is at … on the last bar", המחיר בטיק של הסימבול. **Create alert**: בטאב Alerts מופיעה השורה **Trend line, AAPL 1D: crossing**.
833. ‏[LP5] קליק ימני על הקו: התפריט של הגרף מתחיל ב-**Add alert on Trend line**. קליק ימני על שטח ריק: השורה הזו לא מופיעה.
834. ‏[LP5] לגרור את הקו כך שיעבור את המחיר: ההתראה **לא** מצלצלת (הזזה היא לא חצייה), והיא נשארת Active על הרמה החדשה.
835. ‏[LP5] ‏**Parallel channel** ו-Add alert: יש שדה **Edge** ‏(Upper edge, ‏Lower edge). ‏**Rectangle** ו-Add alert: ‏**Condition** הוא Entering, ‏Exiting או Entering or exiting, ואין Re-arm. ‏Fib או Text: אין כפתור Add alert.
836. ‏[LP5] גרף ב-**log** ‏(`log` בסרגל התחתון) ו-Add alert על ray: "The line is at" שונה ממה שהיה בגרף ליניארי, ומתאים למקום שבו הקו נראה.
837. ‏[LP5] ‏**At bar close (1D)** מסומן: הרמז אומר "Checked when each 1D bar closes". מחיר חי שחוצה את הקו לא מצלצל עד סגירת הנר.
838. ‏[LP5] ‏trend line שכל כולו בעבר (לא מגיע לנר האחרון): ‏Create alert מסרב, עם ההודעה "The trend line ended on DD/MM/YYYY: move its end or use a ray".
839. ‏[LP5] מחיקת הקו מההתראה של צעד 832 (Del, הפח בסרגל הצף, ה-Object tree או Edit settings › Delete): מופיעה השאלה **Delete Trend line and its alert?** עם **Delete both**, **Delete Trend line only** ו-**Cancel**. השאלה מופיעה גם כש-Settings › General › Confirm הוא Never.
840. ‏[LP5] ‏**Delete Trend line only**: ההתראה עוברת ל-Paused עם "Its drawing was deleted: it resumes if the drawing comes back". ‏**Undo** בהודעה מחזיר את הקו, וההתראה חוזרת ל-Active לבד.
841. ‏[LP5] ‏**Delete both**: הקו וההתראה נעלמים. ‏**Undo** מחזיר את שניהם.
842. ‏[LP5] ‏Drawing tools › Remove objects › Remove N drawings… כשלציור יש התראה: הכפתורים הם **Remove 1 drawing and 1 alert** ו-**Remove 1 drawing, keep the alerts**. בגרף של 5s, ‏Add alert על קו לא מציע את הקו, והרמז אומר "A drawing alert needs a chart of 1m or longer".
843. ‏[LP5] הבדיקות של LP5 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_drawing_line.py tests/unit/data/test_alerts_drawing.py tests/api/test_alerts_drawing.py tests/api/test_alerts_before_lp5.py tests/api/test_alerts.py; cd ..
   cd frontend; npx vitest run src/drawings/alertLine.test.ts src/components/drawingAlerts.test.tsx src/drawings/manager.test.ts src/components/useDrawings.test.tsx src/components/RemoveConfirm.test.tsx
   npm run e2e -- --trace off e2e/drawing-alerts.spec.ts e2e/alerts.spec.ts e2e/drawings.spec.ts e2e/guide-coverage.spec.ts

**מסלול Phase LP (‏LP6, ‏ADR 0156)**

857. ‏[LP6] אחרי עדכון, לשים על AAPL את **EMA**, לשנות את Length ל-50 ואת הצבע לאדום, ולהוסיף **RSI**. לפתוח את **Indicators** (או `/`): בעמודה השמאלית יש קבוצה חדשה **Templates** עם 0, אחרי Recently used.
858. ‏[LP6] ‏**Templates**: כתוב "No templates yet: put indicators on the chart, then Save as template.". ‏**Save as template…** פותח את **Save as template**. שם `Swing setup` ו-**Save template**: ההודעה "Saved template “Swing setup” (2 indicators).".
859. ‏[LP6] לפתוח שוב את Templates: השורה **Swing setup**, ומתחתיה "EMA 50, RSI 14". בצד ימין רואים את שני האינדיקטורים, אחד בכל שורה.
860. ‏[LP6] להסיר את שני האינדיקטורים מהגרף. ‏`Ctrl+K`, להקליד `apply template`: יש **Apply template: Swing setup (Replace)** ו-**(Add)**. ‏Replace מחזיר את EMA 50 באדום ואת RSI 14 (ב-Edit settings הצבע אדום). ההודעה היא "Applied “Swing setup” (Replace): 2 indicators." עם **Undo**, ו-Undo (או `Ctrl+Z`) מחזיר את הגרף הריק בצעד אחד.
861. ‏[LP6] כש-EMA 50 על הגרף, **Add** מהדיאלוג (או Enter על התבנית): מתווסף רק RSI 14, וההודעה אומרת "1 already on the chart, skipped.". בגרף עם 19 אינדיקטורים, ‏Add מוסיף אחד, וההודעה מונה את מה שלא נכנס "(20 at most)".
862. ‏[LP6] ‏**Save as template…** בשם `Swing setup` שוב, עם אינדיקטורים אחרים: נשאלת השאלה **Replace template “Swing setup”?**, וגם כש-Settings › General › Confirm הוא Never. ‏**Replace template**, ואז **Undo** בהודעה מחזיר את התבנית הקודמת.
863. ‏[LP6] ‏**Rename…** לשם `Trend`: ההודעה "Renamed “Swing setup” to “Trend”." עם Undo, שמחזיר את השם. שם שכבר תפוס: "A template named “…” already exists.". ‏**Delete**: "Deleted template “Trend”.", ו-Undo מחזיר אותה.
864. ‏[LP6] תבנית ישנה (לדמות אותה כשהאפליקציה פתוחה):
   ```powershell
   cd $HOME\chartlab
   $body = '{"templates":[{"name":"Old","items":[{"id":"ema","version":0,"params":{"length":9,"source":"close","offset":0}}]}]}'
   Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/templates/import -ContentType 'application/json' -Body $body
   ```
   אחרי רענון של הדף, בשורה של **Old** כתוב "Can't apply: EMA: saved with version 0, now version 1". ‏Replace ו-Add כבויים, וב-palette ההחלה אומרת "Can't apply “Old”: …" ולא משנה כלום בגרף.
865. ‏[LP6] ‏Settings › **Export…**: בקובץ `chartlab-settings.json` יש `templates` ליד `settings`. למחוק תבנית, ואז **Import…** של הקובץ: "Settings and N templates imported.", והתבנית חזרה. קובץ שיוצא לפני LP6 נטען כמו קודם ("Settings imported."), והתבניות לא נגעו.
866. ‏[LP6] הבדיקות של LP6 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_templates.py tests/api/test_lp6_unchanged.py tests/unit/storage/test_documents_store.py tests/api/test_layouts.py tests/api/test_my_indicator_defaults.py; cd ..
   cd frontend; npx vitest run src/components/templateActions.test.ts src/components/IndicatorsDialog.test.tsx src/components/CommandPalette.test.tsx src/components/SettingsDialog.test.tsx
   npm run e2e -- --trace off e2e/templates.spec.ts e2e/indicators.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP7, ‏ADR 0158)**

916. ‏[LP7] אחרי עדכון, ‏Symbol search ולהקליד `AAPL/SPY`: השורה הראשונה היא **AAPL/SPY** בקבוצה Pair, והשם נגמר ב-"(a new pair)". ‏Enter: הגרף נפתח כקו, ובמקרא כתוב "· 1D · Pair" עם התג Synthetic, ולידו "Pair: drawn as a line". ה-close של הנר האחרון הוא ה-close של AAPL חלקי זה של SPY, עם ארבע ספרות.
917. ‏[LP7] להקליד שוב `AAPL/SPY`: הזוג מופיע כמו שנשמר, בלי "(a new pair)". להקליד `SPX/QQQ` (רגל לפי שם התצוגה שלה): נפתח הזוג `^GSPC/QQQ`, ובפעם השנייה הוא נמצא שוב באותה הקלדה.
918. ‏[LP7] ‏`AAPL-SPY` (spread, תמיד מתחת לאפס): קו. בסרגל התחתון **%**, ‏**100** ו-**log** כבויים, וה-tooltip אומר "AAPL-SPY has values at or below zero: the log, % and indexed scales need prices above zero". גם בתפריט של קליק ימני הם כבויים, וב-`Ctrl+K` הם לא מופיעים. ‏**Compare** נותן הודעה שמתחילה ב-"No compare:" ולא מוסיף קו. בניתוח שצריך מחיר חיובי (למשל Risk) כתוב "has bars at or below zero: this needs a positive price".
919. ‏[LP7] ‏**New synthetic symbol…**: ‏Kind = **Pair of two symbols (ratio or spread)**, ואז **Symbol A**, ‏**Symbol B**, ‏**Formula** ו-**Open pair**. ‏`TEVA.TA` מול `SPY`: הזוג בדולרים, לפי השער של היום הקודם (Settings › Market data). ‏`TEVA.TA` מול `LUMI.TA`: נשאר בשקלים. זוג שנשמר נפתח לקריאה בלבד, ו-**Delete** מוחק אותו.
920. ‏[LP7] בגרף של `AAPL/SPY`: ‏5m ו-1h עובדים (הרגליים מחוברות לפי הזמן), ואין נרות שניות. גלילה אחורה ב-5m טוענת עוד היסטוריה כמו בגרף של AAPL.
921. ‏[LP7] בגרף של AAPL, ‏**100** בסרגל התחתון: הנר הגלוי הראשון הוא 100, וגלילה מזיזה את הבסיס. ‏Compare עם SPY: הסולם נשאר **100** ולא עובר ל-%, ושני הקווים מתחילים ב-100. אותו דבר דרך קליק ימני › **Indexed to 100 scale** ודרך `Ctrl+K` ‏`indexed`.
922. ‏[LP7] ‏Chart type › **Baseline**: הקו ירוק מעל ה-close של הנר הגלוי הראשון ואדום מתחתיו, והרמה זזה בגלילה. ‏Source: **Close** מסומן.
923. ‏[LP7] לשמור layout עם Baseline ו-100, ולרענן: שניהם חוזרים. ‏**Save as default chart** (קליק ימני) שומר גם אותם, וגרף חדש בגריד נפתח איתם. ‏layout ישן נפתח כמו קודם.
924. ‏[LP7] ב-Planner, נכס `SYN:AAPL_SPY` נדחה ("cannot be bought or held"), וגם חשבון נייר עם זוג נדחה.
925. ‏[LP7] נוספו למדריך: ‏`docs/guide/chart.md` (החיפוש, Baseline, הסרגל התחתון והנעילה) ו-`docs/guide/planner.md` ‏("Pair symbols"), ובצילומים bottom-bar, ‏overview ו-several-charts רואים את **100**.
926. ‏[LP7] דף ה-Learn ‏`synthetic-symbols` (‏"A pair: two symbols as one"): הנוסחאות, החיבור לפי זמן, השער לפני היום, ולמה אין hedge ratio.
927. ‏[LP7] הבדיקות של LP7 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_pairs.py tests/api/test_pair_symbols.py tests/api/test_lp7_unchanged.py tests/api/test_synthetic.py tests/api/test_agents.py tests/unit/data/test_alerts.py tests/api/test_layouts.py; cd ..
   cd frontend; npx vitest run src/api/pairs.test.ts src/chart src/store src/components/BottomBar.test.tsx src/components/SymbolSearchDialog.test.tsx src/components/SyntheticSymbolDialog.test.tsx src/components/ChartTypeMenu.test.tsx src/components/CommandPalette.test.tsx src/components/ChartContextMenu.test.tsx src/components/MinuteIntervalMenu.test.tsx
   npm run e2e -- --trace off e2e/pairs.spec.ts e2e/smoke.spec.ts e2e/synthetic.spec.ts e2e/chart-defaults.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP8, ‏ADR 0160)**

946. ‏[LP8] אחרי עדכון, גרף של AAPL ב-**1h**, להוסיף **EMA** ‏(`/`), ‏Length 20, ובהגדרות **Interval** ‏= **1D**: במקרא כתוב **EMA 20 (1D)**, והקו מצויר כמדרגות.
947. ‏[LP8] הקו משתנה רק בנר הראשון של כל session, ובכל שעות היום יש לו אותו ערך: הערך של EMA 20 על הנרות היומיים שנסגרו לפני היום הזה. הנר החי של היום לא נקרא, גם לא בשעה האחרונה.
948. ‏[LP8] הרשימה של Interval: ‏**Chart's**, ‏1h, ‏4h, ‏1D, ‏1W, ‏1M. ‏**4h** על גרף 1h: הקו משתנה אחרי שבלוק של 4h מסתיים, והבלוק של אחר הצהריים מגיע לבוקר שלמחרת.
949. ‏[LP8] לעבור ל-**1D**: אותו EMA מצויר כרגיל על הנרות היומיים, והמקרא עדיין **(1D)**. לעבור ל-**1W**: אין קו, ובמקרא כתוב **Needs a chart shorter than 1D**. לחזור ל-1h: הקו חוזר.
950. ‏[LP8] ב-**VWAP**, ‏**Pivots** או **Prev HLC** אין שדה Interval (הם מעוגנים ל-session או לזמן, או שהם כבר קוראים את התקופה הקודמת).
951. ‏[LP8] ‏Bar replay על גרף ה-1h: הקו נחתך בסמן, וכל שעה מראה רק ימים שכבר נסגרו לפניה.
952. ‏[LP8] ‏Alt+A על הגרף, ‏Watch ‏= **EMA 20 (1D)**, ‏Create alert. בטאב Alerts ההתראה כתובה על 1h, והיא יורה רק על נר שעה שנסגר, מול ה-EMA היומי של הימים שנסגרו.
953. ‏[LP8] טאב Strategy, פרופיל **Swing**: ב-"About the Swing profile" כתוב Context ‏**4h, 1D, 1W, 1M (once its bar has closed)**. בעורך, ב-interval של אינדיקטור יש **4h (closed bars)**, ו-backtest עם תנאי עליו רץ. אסטרטגיות שמורות נפתחות ורצות כמו קודם, עם אותם מספרים.
954. ‏[LP8] שמירה: לרענן את הדף: ה-EMA 20 (1D) חוזר. ‏**Save as default chart**: גרף חדש בגריד נפתח איתו. ‏**Save as template**, ואחרי זה **Add**: ה-EMA 20 (1D) נוסף, גם כשיש כבר EMA 20 בלי interval. ‏**Save as my default** בהגדרות: ‏EMA חדש נפתח על 1D. ‏layout, תבנית ו-My defaults ישנים נפתחים כמו קודם.
955. ‏[LP8] המדריך: ‏`docs/guide/indicators-and-analysis.md` (השדה Interval בהגדרות, ותבנית ששומרת את ה-interval), ‏`strategies.md` (טבלת הפרופילים וה-interval בעורך) ו-`chart.md` (התראה על אינדיקטור עם interval). ‏ADR 0160.
956. ‏[LP8] הבדיקות של LP8 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_higher_interval.py tests/property/test_higher_interval_properties.py tests/api/test_lp8_unchanged.py tests/unit/data/test_alerts.py tests/unit/test_backtest_signals.py tests/api/test_strategies.py tests/api/test_templates.py tests/api/test_my_indicator_defaults.py
   cd ..\frontend; npx vitest run src/components src/store src/api src/chart
   npm run e2e -- --trace off e2e/higher-interval.spec.ts e2e/indicators.spec.ts e2e/strategy.spec.ts e2e/alerts.spec.ts e2e/templates.spec.ts e2e/chart-defaults.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP9, ‏ADR 0161)**

957. ‏[LP9] אחרי עדכון, בסרגל הימני (קבוצת Pages) ללחוץ **Open screener** (או `Ctrl+K` › **Open screener**, או `Alt+Shift+7`). נפתח דף **Screener**, והכתובת היא `#/screener`.
958. ‏[LP9] ‏**Screen** ‏= **The trading universe**, עם השורה המוכנה **Change % > 0**, ואז **Run screen**. ב-top bar מופיע Screener עם אחוזים, והטבלה מראה את מי שעלה ביום האחרון שנסגר, עם **Last bar**, ‏**Price**, ‏**Age (days)** ו-**Change %**. מעל הטבלה כתוב "N of M symbols pass; K do not; L left out", והזמן של החישוב.
959. ‏[LP9] ‏**Add row**, ובשורה החדשה **Volume ÷ 20-day mean** ‏> 2, ואז Run: נשארים רק הסימולים שעלו בווליום כפול מהרגיל. ‏`^GSPC` מופיע ברשימה שמתחת לטבלה עם **no volume**, ולא נעלם בשקט.
960. ‏[LP9] בורר הקבוצה: **any of these (OR)**, ואחרי זה **an odd number of these (XOR)**: התוצאה משתנה בהתאם. ‏**Add group** מוסיף קבוצה שגם היא צריכה לעבור ("and" בין הקבוצות). ‏**×** מוחק שורה או קבוצה.
961. ‏[LP9] שורה עם **Regime** ‏= **trend**, ושורה עם **Sector** ‏**is one of** (בחירה לפי שם). שורה עם אינדיקטור: בצד ימין לבחור **EMA · …**, ‏Length 20, ו-interval **1W (closed bars)**: עמודה **EMA 20 (1W)** נוספת לטבלה, והערך שלה שווה ל-EMA 20 (1W) בגרף היומי באותו יום.
962. ‏[LP9] אינדיקטור ארוך, למשל **SMA** עם Length 1000: ‏BTC-USD ו-TEVA.TA נשארים בחוץ עם "too young: SMA 1000 needs 1000 daily bars, it has …".
963. ‏[LP9] ‏VWAP, ‏Opening range, ‏Order flow ו-Pivots לא מופיעים ברשימת האינדיקטורים של ה-screener.
964. ‏[LP9] קליק על כותרת עמודה ממיין לפיה (▲), וקליק נוסף הופך את הכיוון (▼). ערך ריק נשאר בסוף. קליק על סימול פותח את הגרף היומי שלו.
965. ‏[LP9] ‏**Add to <watchlist>**: הסימולים שבטבלה נוספים ל-watchlist שבצד הגרף, וההודעה אומרת כמה נוספו וכמה כבר היו בו.
966. ‏[LP9] ‏Run על כל ה-universe ומיד **Stop**: הטבלה מראה את מה שהספיק, וכתוב "Stopped: only the symbols reached so far".
967. ‏[LP9] ‏**Name** ‏= Movers, ‏**Save screen**, ואחרי זה Run. לרענן את הדף, ב-**Saved** לבחור Movers: הקבוצות, המקור והתוצאה האחרונה חוזרים, עם זמן החישוב. ‏**Rename** ו-**Delete**, ואז Undo בהודעה, מחזירים אותו. ב-Settings ‏**Export…**: בקובץ יש `screens` (בלי התוצאות), ו-**Import…** ממזג לפי שם. המדריך: ‏`docs/guide/chart.md` ‏("The screener") ו-ADR 0161.
968. ‏[LP9] הבדיקות של LP9 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_screens.py tests/unit/analysis/test_screen.py tests/api/test_lp9_unchanged.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/screener src/components/RightSidebar.test.tsx src/components/SettingsDialog.test.tsx
   npm run e2e -- --trace off e2e/screener.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase LP (‏LP10, ‏ADR 0163)**

980. ‏[LP10] אחרי עדכון, על AAPL ‏1D עם EMA 9: קליק ימני על הגרף › **Download CSV: bars** (או `Ctrl+K` › **Download CSV: bars**). יורד קובץ בשם `AAPL_1D_bars_<היום>.csv`. ב-Excel הוא נפתח ישר, בעמודות: `time`, ‏`open` עד `volume`, ‏`EMA 9 · EMA`, ‏`adjusted`, ‏`transform` ו-`exchange_tz` (‏America/New_York). המחירים מלאים, למשל 23.4912345678, ולא מעוגלים ל-23.49 כמו על המסך.
981. ‏[LP10] לגלול שמאלה בגרף עד שנטענים נרות ישנים יותר, ולהוריד שוב: בקובץ יש יותר שורות. ב-replay הקובץ נגמר בנר של הסמן. ב-Heikin Ashi שם הקובץ הוא `AAPL_1D_heikin-ashi_bars_…`, ובעמודה `transform` כתוב `heikin_ashi`. אינדיקטור מוסתר (העין) לא נכנס לקובץ, ו-EMA 20 (1D) על גרף 1h נכנס עם הערך שלו בכל נר, כמו שהוא מצויר.
982. ‏[LP10] על 1m: הזמנים בקובץ הם ISO ב-UTC, למשל `2026-11-20T14:30:00Z`, ולא בשעון של המסך.
983. ‏[LP10] ‏Strategy › Backtest › **Run backtest**. בפאנל התוצאות, בטאב Overview: ‏**Download CSV** (שם הכפתור "Download CSV: equity") מוריד את `AAPL_1D_equity_<האסטרטגיה>_<היום>.csv`, עם `time`, ‏`equity` ו-`buy_and_hold_equity`. בטאב Trades הוא מוריד את העסקאות עם `entry_time`, ‏`pnl`, ‏`ret` (שבר, לא אחוז), ‏`mae` ו-`mfe`.
984. ‏[LP10] ‏Trade plan › Journal › Decisions: ‏**Download CSV** מוריד את ההחלטות שברשימה. עם **Only AAPL** או **Tag** נכנסות רק ההחלטות שעל המסך, וכשהסינון לא משאיר אף החלטה הכפתור לא מופיע. לכל קבוצת תגיות יש עמודה משלה (`setup_tags`, ‏`mistake_tags`, ‏`emotion_tags`), וכל הערה בשורה משלה בתוך התא.
985. ‏[LP10] ‏Agents › Accounts › חשבון › **Closed trades** › **Download CSV**: כל העסקאות, גם הפתוחות (`open` = true). בטאב **Journal**: כל השורות שהסוכן כתב, וה-`detail` כ-JSON. שם הקובץ הוא `paper_<שם החשבון>_trades_…`, ושם בעברית נשמר.
986. ‏[LP10] ‏Alerts › Log › **Download CSV**: כל ההתראות שצלצלו, עם המחיר המלא, ‏`kind`, ‏`late` ו-`exchange_tz`.
987. ‏[LP10] ‏Screener › Run screen, ואז מיון לפי עמודה › **Download CSV**: השורות בסדר שעל המסך, וכל כותרת היא התווית וה-key, למשל `Change % (change_pct)`. מתחת ל-Left out יש **Download CSV** נוסף, עם `symbol` ו-`reason`. ל-screen שמור, שם הקובץ הוא `screener_<שם>_…`.
988. ‏[LP10] ‏Strategy › Leaderboard אחרי ריצה › **Download CSV**: השורות כמו שהן, וגם אחרי **Read the rows on** סקטור (ואז שם הסקטור בשם הקובץ). ‏Agents › Ranking: ‏**Download CSV** מעל הלוח ומעל ה-forward record.
989. ‏[LP10] ה-Planner: הקבצים שלו (למשל **Download CSV: exit months**) נשארו כמו שהיו, עם אותו שם ואותו תוכן. במדריך: ‏`docs/guide/chart.md` ‏("CSV files"), ו-ADR 0163.
990. ‏[LP10] הבדיקות של LP10 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_lp10_unchanged.py tests/api/test_alerts_before_lp5.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components src/planner src/screener src/agents
   npm run e2e -- --trace off e2e/csv.spec.ts e2e/planner.spec.ts e2e/screener.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

## הדמו של Phase NT לפי סבבים (‏NT1 עד NT7; צעדים 969 עד 979 ו-1028 עד 1110; הועבר כמו שהוא מ-HANDOFF ב-NT8, 2026-12-15)

**מסלול Phase NT (‏NT1, ‏ADR 0162)**

969. ‏[NT1] אחרי עדכון, להתקין את הבוט. ב-Telegram לפתוח את **@BotFather**, לשלוח `/newbot`, לבחור שם ולהעתיק את ה-token. ואז:
   ```powershell
   cd $HOME\chartlab
   .\scripts\telegram-setup.ps1
   ```
   ‏Notepad נפתח על `.env`: להדביק את ה-token אחרי `TELEGRAM_BOT_TOKEN=`, לשמור ולסגור. הסקריפט כותב "The token works: the bot is @…" ומבקש לשלוח לבוט הודעה כלשהי (עד 2 דקות). אחרי ההודעה: "Saved TELEGRAM_CHAT_ID in .env", ובטלגרם מגיעה הודעת הבדיקה "ChartLab is connected…". בשום שלב לא מודפסים ה-token או ה-chat id.
970. ‏[NT1] להריץ שוב את אותה פקודה: עכשיו היא רק בודקת (‏`getMe`) ושולחת הודעת בדיקה. הסקריפטים לא נבדקו כאן (אין PowerShell בסביבה), אז זה הצעד שבודק אותם.
971. ‏[NT1] להפעיל מחדש את ChartLab (`.\scripts\dev.ps1 -Open`), ‏Settings › **Notifications**: כתוב **Set up and sending.**, ‏**Send a test message** שולח הודעה לטלפון ומראה "Sent: look at your phone.". ‏Settings › Keys & privacy: ‏**Telegram bot** ‏Set, וב-"What leaves the machine" יש Telegram עם `api.telegram.org`.
972. ‏[NT1] ‏Alt+A, ‏Watch ‏= **Time of day**, ‏At = הדקה הבאה (שעון הבורסה, ביום מסחר), ‏Create alert. כשהיא יורה: הודעה בטלגרם "ChartLab alert: AAPL", השם, השעה, ובסוף "Condition met, not a recommendation; paper only.". באפליקציה מופיעים ה-toast והצליל כמו קודם.
973. ‏[NT1] בטבלת **Channels** לבטל את **Time of day: Telegram**, ולפתוח שוב Alt+A עם Time of day: המתג **Send to Telegram** כבוי. לסמן אותו ידנית ליצור התראה: היא כן תגיע לטלגרם (המתג של ההתראה גובר על הסוג). לבטל את **Time of day: App** ו-**Sound**: התראה כזו לא מראה toast ולא משמיעה צליל.
974. ‏[NT1] ‏Quiet hours: לשים **Quiet from** = עכשיו ו-**Quiet to** = עוד 5 דקות, וליצור שתי התראות זמן בתוך החלון. בזמן החלון לא מגיע כלום, והמצב הוא "quiet hours now". בסוף החלון מגיעה הודעה אחת: "ChartLab: 2 alerts while quiet (…)". להחזיר ל-00:00 ו-07:00.
975. ‏[NT1] להתקין מחדש את המשימה של הרקע, כדי שתרוץ מסביב לשעון:
   ```powershell
   cd $HOME\chartlab
   .\scripts\install-agents.ps1
   ```
   צפוי: "Scheduled 'ChartLab agents' around the clock from the Windows sign-in, every 15 minutes.". ב-Task Scheduler יש שני triggers (‏At log on ו-One time עם חזרה כל 15 דקות, ללא סוף), ו-"Stop the task if it runs longer than" כבוי. ב-Settings › Agents מסומן **Background always, from the Windows sign-in**.
976. ‏[NT1] לסגור את ChartLab (כולל החלון של dev.ps1). תוך דקה ה-backend הנסתר עולה, והתראה שיורה מגיעה לטלגרם גם בלי שהאפליקציה פתוחה. מחשב שהיה בשינה או כבוי יותר מ-30 דקות: אחרי שהוא חוזר מגיעה "ChartLab is back up after a gap…". ב-08:00 מגיעה הודעת "ChartLab is running: N active alerts".
977. ‏[NT1] (לא חובה) לבטל את Background always ב-Settings › Agents ולהריץ שוב את `install-agents.ps1`: המשימה חוזרת לימי חול 15:00 עד 00:00. ‏`install-agents.ps1 -At 14:00` לבד עובד גם כשהמתג דלוק (השעות נלקחות מההגדרות).
978. ‏[NT1] המדריך: ‏`docs/guide/settings.md` (‏Notifications, ‏Agents › Background always, ‏Keys & privacy) ו-`chart.md` (‏Send to Telegram ו-Telegram תחת Alerts), עם הצילום החדש `img/settings-notifications.png`.
979. ‏[NT1] הבדיקות של NT1 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/unit/test_telegram.py tests/unit/test_telegram_safety.py tests/unit/test_alpaca_safety.py tests/unit/test_notify_service.py tests/api/test_notify.py tests/api/test_privacy_settings.py tests/api/test_agent_settings.py tests/unit/data/test_alerts.py
   cd ..\frontend; npx vitest run src/components src/store src/api
   npm run e2e -- --trace off e2e/alerts.spec.ts e2e/agents-settings.spec.ts e2e/keys-privacy.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT2, ‏ADR 0165)**

1028. ‏[NT2] אחרי עדכון, פאנל ה-Watchlist › ‏**Alerts**: יש שני טאבים, **Alerts** ו-**Watchers**. בטאב Watchers כתוב "No watchers yet", ויש כפתור **Create watcher**.
1029. ‏[NT2] ‏**Create watcher** › ‏Template = **Moving averages lined up (SMA)**, ‏Watch = **A watchlist** (רשימה שלך), ‏Bars = 1D, ‏Fire = **Re-arm**. מופיעות ארבע שורות: ‏SMA 20 > SMA 50, ‏SMA 50 > SMA 200, וכל ממוצע מעל הערך שלו לפני 5 נרות. ‏**Create watcher**: ה-watcher מופיע ברשימה עם "watchlist <השם> · 1D bars". הוא לא יורה מיד: ההיסטוריה רק קובעת את המצב.
1030. ‏[NT2] לנסות את שלוש התבניות האחרות: **Golden cross**, ‏**52-week high + RVOL** (שתי שורות: ‏Donchian 1 מעל Donchian 252 של הנר הקודם, ‏RVOL > 2) ו-**Keltner squeeze release**. כל אחת ממלאת את השורות, ואפשר לערוך אותן לפני השמירה.
1031. ‏[NT2] ‏Screener: לבנות screen (למשל Change % > 3) › ‏**Watch this screen**. נפתח Create watcher עם אותן קבוצות, אותו שם ואותו scope.
1032. ‏[NT2] ‏watcher על AAPL ‏(Watch = **This symbol**), ‏Bars = **5m**: מופיע המתג **Extended hours**. ב-1D הוא לא מופיע.
1033. ‏[NT2] כש-watcher יורה: מגיעה הודעה בטלגרם עם השם, ערכי החוק בנר (למשל `SMA 20 231.40 > SMA 50 228.10 AND …`), המחיר ב-tick של הסימבול, ובסוף "Condition met, not a recommendation; paper only.". אין בה buy ואין sell. נר שנסגר בזמן ש-ChartLab היה סגור יורה פעם אחת, מסומן **late**.
1034. ‏[NT2] ‏Settings › **Notifications** › ‏**Watchers**: ‏**Watcher × symbol pairs** ‏(1,000), ‏**Re-arm after (bars)** ‏(3), ‏**Research check at** ‏(06:00). בטבלת **Channels** יש שורה **Watcher**: לבטל בה את Telegram, ואז ב-Create watcher המתג **Send to Telegram** כבוי.
1035. ‏[NT2] לשים **Watcher × symbol pairs** = 10, וליצור watcher על **The trading universe**. השמירה נדחית עם "… over the cap of 10". התראת מחיר רגילה עדיין נוצרת. להחזיר ל-1,000.
1036. ‏[NT2] למחוק watchlist שיש עליו watcher. ‏watcher כזה כבר לא בודק כלום, ומופיעה לו הערה. יצירת התראות אחרות לא נחסמת.
1037. ‏[NT2] ‏Sectors › Universe › **Load** (אם עוד לא). ‏Create watcher › ‏Watch = **The research universe (nightly)**: ה-Bars ננעל על 1D. ‏watcher כזה בודק פעם אחת אחרי כל סשן של NYSE, מ-06:00 (בשעון של Settings › Dates & time), ורק כש-95% מהמניות כבר עם הנר של אותו יום. בבוקר ברשימה כתוב "the research universe, nightly", ומניות שעוד לא היו להן הנר מופיעות בהערה. בלי Load היצירה נדחית עם "Load the research universe first".
1038. ‏[NT2] ‏Pause ואז Resume ל-watcher: מה שקרה בזמן ההשהיה לא יורה. ‏Delete ואז **Undo**: ה-watcher חוזר עם אותו scope.
1039. ‏[NT2] המדריך: ‏`docs/guide/chart.md` ‏("Watchers", כולל "How soon", כלומר העיכוב של ה-provider, ו-Watch this screen ב-screener) ו-`settings.md` ‏(Notifications › Watchers, ושורת Watcher ב-Channels). וגם ADR 0165.
1040. ‏[NT2] הבדיקות של NT2 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt2_unchanged.py tests/api/test_watchers.py tests/api/test_watch_tail.py tests/api/test_watcher_templates.py tests/unit/test_watch.py tests/unit/test_watchers_research.py tests/unit/test_watchers_timing.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components src/screener src/store src/api
   npm run e2e -- --trace off e2e/alerts.spec.ts e2e/screener.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT3, ‏ADR 0166)**

1041. ‏[NT3] אחרי עדכון, בגרף של AAPL ‏(1D) › ‏Indicators › ‏**Expression**: נפתח pane חדש עם הביטוי `close`. בהגדרות שלו, בשדה **Expression**, לכתוב `rsi(14) - 50` ולצאת מהשדה. הקו מתחלף, וב-legend מופיע הטקסט (טקסט ארוך נחתך אחרי 24 תווים עם "…"). ‏**Expression (on price)** עם `(high + low) / 2` מצויר על המחיר עצמו.
1042. ‏[NT3] באותו שדה לכתוב `close > hour`: מתחת לשדה מופיעה שגיאה עם מספר עמודה ("Column …"), והיא אומרת ש-`hour` הוא רק לנרות תוך-יומיים. הגרף לא משתנה, כי ביטוי שגוי לא נשמר.
1043. ‏[NT3] כפתור העיפרון ליד השדה פותח את העורך המלא. לכתוב `ris`, ‏Tab משלים ל-`rising(`. לכתוב `sma(20) > sma(50)`, בשדה השם `trend` ‏› ‏**Save expression**. הביטוי מופיע ברשימה של השמורים, ו-**Insert $trend** מוסיף אותו לטקסט. ‏Esc סוגר רק את העורך, לא את חלון ההגדרות.
1044. ‏[NT3] ‏Screener: בשורה, בצד השמאלי › הקבוצה **Expression** › לכתוב `$trend and rsi(14) < 70`. האופרטור מתחלף ל-**is true**, והצד הימני נעלם. ‏Run: ה-screen רץ. אחרי שמירה וטעינה מחדש, השורה מראה את הטקסט המלא (`sma(20) > sma(50) and rsi(14) < 70`), כי הכלל שומר את הטקסט אחרי ש-`$trend` נפרש. ביטוי מספרי (`rsi(14)`) עם is true נדחה עם "a number is not true or false: compare it (e.g. > 0)".
1045. ‏[NT3] ‏Alerts › ‏Watchers › ‏**Create watcher**: יש select חדש, **Rule**, עם **Conditions and expressions** (ברירת המחדל) ו-**A Python strategy**. בשורה: ‏Expression = `$trend`, ‏**Create watcher**. ה-watcher נשמר עם הטקסט המלא. אם `$a` ו-`$b` ארוכים כך שהטקסט אחרי הפריסה עובר 500 תווים, הבדיקה אומרת "too long with its saved expressions written out" עוד לפני השמירה.
1046. ‏[NT3] כש-watcher של ביטוי יורה, ההודעה בטלגרם מראה את הטקסט ואת הערך: `close > sma(20) true` לביטוי של אמת/שקר, או הטקסט ואחריו המספר דרך `fmt` (מחיר ב-tick של הסימבול). ביטוי ארוך מ-80 תווים נחתך עם "…". בהודעה אין buy ואין sell.
1047. ‏[NT3] ‏Create watcher › ‏Rule = **A Python strategy** › ‏**Strategy file** = ‏`breakout_weekly_trend`, ‏**Fires on** = **both**, והפרמטרים של הקובץ מופיעים מתחת. ‏Template נעלם, והשם מתמלא בשם האסטרטגיה. ‏**Create watcher**: ברשימה כתוב "· strategies/breakout_weekly_trend.py, both entry". כשהוא יורה, ההודעה היא "long entry rule met" (או short; שני הצדדים באותו נר הם שתי שורות בהודעה אחת).
1048. ‏[NT3] להעתיק קובץ ל-`strategies\cheat.py` שקורא את העתיד (למשל `np.roll(bars.close, -1) > bars.close`), ולנסות ליצור עליו watcher: השמירה נדחית עם הודעת lookahead. אחר כך לשבור קובץ שכבר יש עליו watcher (למשל `1 / 0` בתוך `signals`): בבדיקה הבאה ה-watcher הזה מושהה עם הערה שמסתיימת ב-"paused", וה-watchers האחרים ממשיכים לירות.
1049. ‏[NT3] ‏Learn › ‏**Expression**: הדף נפתח. ב-**Try it** הפרמטר **Expression** הוא שדה טקסט (לא slider), ואפשר לכתוב בו `rsi(14) - 50`. ‏Settings › ‏Indicators & drawings: אם נשמר my default ל-Expression, הטקסט שלו הוא שדה שאפשר לערוך.
1050. ‏[NT3] המדריך: ‏`docs/guide/chart.md` ‏("Expressions" ושורת Rule ב-Create watcher), ‏`strategies/README.md` ‏(`SPEC["lookback"]` ו-watcher), דף ה-learn ‏`docs/indicators/expression.md`, ו-ADR 0166.
1051. ‏[NT3] הבדיקות של NT3 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt3_unchanged.py tests/api/test_expressions.py tests/api/test_expr_tail.py tests/api/test_strategy_watchers.py tests/golden/test_golden_expr.py tests/golden/test_golden_expr_indicator.py tests/property/test_expr_properties.py tests/unit/test_expr_parser.py tests/unit/test_expr_safety.py tests/unit/test_expr_watchers_timing.py tests/unit/test_telegram.py; cd ..
   cd frontend; npx vitest run src/components src/screener src/api
   npm run e2e -- --trace off e2e/alerts.spec.ts e2e/screener.spec.ts e2e/indicators.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT4, ‏ADR 0167)**

1052. ‏[NT4] אחרי עדכון, פאנל ה-Watchlist › ‏**Alerts**: יש שלושה טאבים, **Alerts**, ‏**Watchers** ו-**Follow-ups**. ב-Follow-ups שלושה חלקים, **Open**, ‏**Closed** ו-**Records**. בהתחלה כתוב "No open follow-up: a watcher’s firing, or an alert’s with a plan, opens one.", ‏"No follow-up has closed yet." ו-"No record yet.".
1053. ‏[NT4] ‏Settings › **Notifications** › ‏**Follow-ups**: מסומן "Follow every watcher's firings". התוכנית של ברירת המחדל היא Long, ‏**Horizon** 10, ‏**Counted in** = Bars, בלי Stop ובלי Target. ‏**Check-ins after** = ‏`1h, 1d, 1w`, ‏**Record's fewest trades** = 20, ‏**Keep closed trades** = 0 (לתמיד), ה-spread המונח ‏0.02% (ארה"ב), ‏0.10% (ת"א) ו-0.05% (קריפטו), וה-benchmarks ‏SPY, ‏`^TA125.TA` ו-BTC-USD. ‏"Money amounts in messages" מסומן. בטבלת **Channels** יש שורה חדשה, **Follow-up**.
1054. ‏[NT4] ב-Check-ins after לכתוב `1x`: מתחת לשדה מופיעה שגיאה, וההגדרה הקודמת נשארת. להחזיר ל-`1h, 1d, 1w`.
1055. ‏[NT4] ‏Watchers › ‏**Create watcher**: יש fieldset בשם **Follow-up**, עם ‏**Shadow trade** = **Settings’ plan**. לבחור **Its own plan**: מופיעים Side, ‏Horizon, ‏Counted in, ‏Benchmark, ‏Stop ו-Target (‏None, ‏% of the entry או ATR multiples, עם המרחק) ו-**Exit condition** ‏(None, ‏When the rule turns false, ‏An expression turns true). כשבוחרים An expression turns true מופיע שדה ביטוי (למשל `close < sma(20)`). לשמור עם Stop = ATR multiples 2 ו-Target = % of the entry 5.
1056. ‏[NT4] ‏Create watcher › ‏Rule = **A Python strategy**: אין Side ואין Exit condition, כי האסטרטגיה קובעת את הצד, ואות היציאה שלה הוא תנאי היציאה. ‏Shadow trade = **None** שומר watcher בלי מעקב.
1057. ‏[NT4] ‏Alerts › ‏**Create alert** על מחיר: גם שם יש **Follow-up**, אבל ברירת המחדל היא **None**. ‏**Its own plan** מוסיף מעקב, וב-Exit condition יש רק None. בהתראת זמן אין Follow-up בכלל.
1058. ‏[NT4] כש-watcher יורה: ב-Follow-ups › ‏Open מופיעה שורה עם "Waiting for the next bar’s open". אחרי שהנר הבא נפתח מופיעים ‏Entry, ‏now, האחוזים gross ו-net, ה-benchmark על אותו זמן, ‏best ו-worst, וה-stop וה-target במחיר (ב-tick של הסימבול). כש-spread לא נמדד כתוב "spread assumed 0.02% a side". ירייה נוספת בזמן שהעסקה פתוחה לא פותחת עסקה שנייה, ונספרת כ-"1 firing while open".
1059. ‏[NT4] טלגרם: אחרי שעה של מסחר מגיעה הודעה כמו "AAPL, Moving averages lined up, fired 14/12 10:31: entry 231.20; now 236.10, +2.12% gross, +2.02% net (+$4.67 a unit); SPY +0.40% over the same time; best +3.01%, worst −0.82%; stop and target not hit". אין בה buy ואין sell. ביציאה מגיעה שורה עם "closed at the target", ‏"at the stop", ‏"at the horizon's close" או "on the exit condition, at the next open", ועם ה-R כשיש stop. לבטל את "Money amounts in messages": הסכום בסוגריים נעלם. ‏watcher של ה-research universe שולח רק את ההודעה של היציאה.
1060. ‏[NT4] ‏Closed: עסקה שנסגרה מראה "exit … at the target" (או at the stop, ‏at the horizon); אם הנר נגע בשתי הרמות, כתוב "(its bar touched both)" והיציאה היא ב-stop.
1061. ‏[NT4] ‏Records: לכל התראה, מספר העסקאות הסגורות והפתוחות. מתחת ל-20 סגורות כתוב "Too few: 3 of the 20 closed trades a record needs". מעל המינימום: הממוצע net עם interval של bootstrap, ‏won עם interval של Wilson, ה-R הממוצע (כשיש stop), ‏target first (כשיש stop וגם target), ‏buy-and-hold על אותם חלונות, וה-random bar עם מספר ההגרלות. (מאז NT5 השורה "Against the research: comes with NT5." נעלמה; ל-watcher שנוצר ב-Watch this מופיעה במקומה ההשוואה למחקר, ראו צעד 1075.)
1062. ‏[NT4] ‏CSV: ‏**follow-up trades** ו-**follow-up records** מורידים קבצים עם כל העמודות, בדיוק המלא.
1063. ‏[NT4] בעסקה פתוחה ‏› **I took it: AAPL …**: נפתח טופס עם Entry, ‏Stop ו-Target מלאים, ‏"Your P(target before stop), %", ‏"Units taken (empty: DT4’s size)" ו-Note. בלי הסתברות הכפתור **Record as entered** חסום, עם "Type your probability, a whole percent from 1 to 99". אחרי 60 והקלקה: ההחלטה מופיעה ב-Journal, והעסקה מקושרת אליה. שום דבר לא נשלח לברוקר.
1064. ‏[NT4] המדריך: ‏`docs/guide/chart.md` ‏("Follow-ups", עם צילום חדש `follow-ups.png`) ו-`settings.md` ‏(Notifications › Follow-ups, ושורת Follow-up ב-Channels). וגם ADR 0167.
1065. ‏[NT4] הבדיקות של NT4 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt4_unchanged.py tests/api/test_follow_ups.py tests/api/test_strategy_watchers.py tests/unit/test_follow_up.py tests/unit/test_follow_up_service.py tests/property/test_follow_up_properties.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/components src/store src/api
   npm run e2e -- --trace off e2e/alerts.spec.ts e2e/follow-ups.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT5, ‏ADR 0168)**

1066. ‏[NT5] אחרי עדכון, ‏Settings › **Quant** › ‏**Event studies**: ה-horizons הם ‏1, ‏5, ‏10 ו-21 נרות (אחד עד שישה, כל אחד בין 1 ל-63), ‏**Default horizon** = 10, ו-**Occurrences at least** = 20.
1067. ‏[NT5] ‏Sectors (מחקר) › טאב חדש, **Events**, ליד הטאבים הקיימים. אין בו את המתג של ה-returns. בטופס: Title, ‏Set (‏Symbols, ה-trading universe, ה-research universe, ה-watchlists), ‏Symbols, ‏Fill from a group, ‏Bars (‏1D, ‏1h, ‏5m), ‏Side, ‏"X: the condition", ‏Weekdays, ‏Months, ‏Around an event ו-Sweep.
1068. ‏[NT5] ‏Title = `Mondays`, ‏Symbols = AAPL, ‏Bars = 1D, ‏Side = Long, ב-Weekdays לסמן Mon, ‏**Run the study**: מופיעה התקדמות עם Cancel. בתשובה, ב-"The study": ‏Computed, ‏Symbols, ‏Occurrences, ‏Costs (ה-commission וה-slippage של Settings › Backtests, וה-spread כמו ב-follow-ups), ‏Tests (מספר ה-p-values במשפחה, ה-q של ה-FDR, ה-draws וגודל הבלוק, וכמה תנאים נוסו על הסט הזה).
1069. ‏[NT5] הטבלה **Each horizon**: לכל horizon, מספר ה-occurrences והתאריכים, ה-mean net עם interval, ה-median, ‏5 עד 95%, ה-hit rate עם Wilson, ה-baseline (שאר הנרות של אותם סימבולים), ה-edge עם interval, ‏p ו-q (מסומן כשעובר), ה-t של Newey-West, ה-random times, ו-MFE / MAE. ‏horizon מתחת ל-20 כתוב "Too few: 12 of the 20 a horizon needs (Settings › Quant)". כל מספר עם לכל היותר 2 ספרות אחרי הנקודה, וספירות מעל 999 עם פסיק (למשל "1,300 on 1,300 dates").
1070. ‏[NT5] ‏**Run the study** שוב בלי לשנות כלום: התשובה מגיעה מיד מה-cache, עם אותו Computed.
1071. ‏[NT5] ‏**Add group** ושורה `RSI(14) < 30`. ב-**Sweep** לבחור את השורה, וב-**Values** לכתוב `25, 30, 35`. אחרי הריצה מופיע **Variant** עם שלושה ערכים, וה-Tests סופר את כל הווריאנטים וה-horizons כמשפחה אחת. שינוי של הקבוצות מאפס את ה-Sweep.
1072. ‏[NT5] ‏**Around an event** = Earnings: ‏**From bar** ו-**To bar** מתחילים מ-0. ב-Holiday, ‏Early close או BoI rate אפשר לרדת עד −20, כי הם ידועים מראש. בחזרה ל-Earnings ערך שלילי עולה ל-0.
1073. ‏[NT5] ‏Bars = 1h: מופיע **Hours** (‏0 עד 23, בשעון של הבורסה). ‏Set = research universe: ‏Bars רק 1D, ומתחת לתשובה מופיעה הערת ה-survivorship. סימבול בלי נתונים מופיע ב-**Left out** עם הסיבה, והריצה ממשיכה.
1074. ‏[NT5] ‏**By year and by regime** (ב-**Horizon** שנבחר), ‏**The average path** (ה-Mean עם רצועה של 10 עד 90% וה-Baseline), ‏**Each symbol** (רק כשיש כמה סימבולים) ו-**Occurrences**. הקלקה על occurrence פותחת את הגרף על הנר הזה; ה-entry מוצג ב-tick של הסימבול.
1075. ‏[NT5] ‏**Watch this** על watchlist (או על סימבול אחד): ‏toast "Created watcher: …", וב-Alerts › ‏Watchers מופיע watcher של every turn עם follow-up ב-Horizon. הכפתור כבוי, עם הסיבה, בחלון סביב אירוע, ברשימת סימבולים מוקלדת ומתחת למינימום ("Too few occurrences at 10 bars: a watcher needs a studied edge."). אחרי שה-watcher צובר עסקאות סגורות, ב-Follow-ups › ‏Records מופיעה השורה "Against its study “Mondays”: … net (…) over … occurrences at 10 bars, long", וכשה-interval של הרשומה לא נוגע בזה של המחקר: "The edge may have decayed: the record’s interval of the mean misses the study’s.".
1076. ‏[NT5] ‏CSV: ‏**event study summary** (שורה לכל variant ו-horizon) ו-**event study occurrences** מורידים קבצים בדיוק המלא.
1077. ‏[NT5] ‏**Save as** = `Mondays`, ‏**Save the study**: הוא מופיע ב-**Saved studies**. פתיחה שלו ממלאת את הטופס ומראה את התשובה; ‏**Delete the saved study** מוחק אותו.
1078. ‏[NT5] שום דבר לא נשלח לברוקר: ‏Watch this יוצר watcher ועסקת צל על נייר בלבד.
1079. ‏[NT5] המדריך: ‏`docs/guide/research.md` ‏("Events", עם צילום חדש `research-events.png`) ו-`settings.md` ‏(Quant › Event studies). וגם ADR 0168.
1080. ‏[NT5] הבדיקות של NT5 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt5_unchanged.py tests/api/test_event_research.py tests/unit/analysis/test_event_research.py tests/api/test_follow_ups.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/research src/components
   npm run e2e -- --trace off e2e/events.spec.ts e2e/alerts.spec.ts e2e/follow-ups.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT6, ‏ADR 0169)**

1081. ‏[NT6] אחרי עדכון, ‏Settings › **Notifications**: שדה חדש **Board prices every (s)** = 2 (בין 1 ל-30). ‏Settings › **General** › ‏Start-up view: יש בו גם **Watch board**.
1082. ‏[NT6] ‏`Alt+Shift+8` (או ב-rail הימני **Open watch board**, או `Ctrl+K` › ‏**Open watch board**, או הכתובת `#/board`): נפתח מסך **Watch board**. בלי watchers פעילים מופיע "No active watchers" עם כפתור **Create watcher**.
1083. ‏[NT6] ‏Alerts › ‏**Watchers**: כפתור חדש **Open the board** פותח את אותו מסך.
1084. ‏[NT6] ליצור watcher (למשל התבנית של SMA 20 על AAPL, ‏trigger = every). תוך כמה שניות (לא דקה) מופיעה שורה: ‏Watcher, ‏Symbol, ‏State (‏Met או Not met), ‏Conditions "N of M", ‏Distance ב-% (וב-ATR כששני הצדדים מחירים), ‏Last price ב-tick של הסימבול עם הגיל שלו, ‏Feed, ‏Last check / Next check ו-Telegram. בלי לרענן.
1085. ‏[NT6] הסדר הוא **Closest to firing**: קודם השורות שחסרים להן הכי מעט תנאים, ואחר כך לפי המרחק. ‏Paused ו-No data בסוף. הקלקה על כותרת ממיינת לפיה, והקלקה נוספת הופכת את הכיוון. ‏**Closest to firing** מחזיר את הסדר.
1086. ‏[NT6] ‏**Filter by watcher** ו-**Filter by state** מסננים. כשלא נשארה שורה מופיע **Clear filters**.
1087. ‏[NT6] הקלקה על ה-State של שורה פותחת מתחת לטבלה את **Conditions**: לכל שורה של הכלל: הקבוצה, הערך, ה-threshold, אם היא מתקיימת והמרחק. השורה שמכריעה מודגשת. בשורה של Sector או Regime הערך מופיע בשם (למשל Technology או trend), ולא כמספר.
1088. ‏[NT6] הקלקה על ה-Symbol פותחת את הגרף ב-interval של ה-watcher עם האינדיקטורים שהכלל קורא.
1089. ‏[NT6] ‏**Pause** בשורה: ה-State הופך ל-Paused, והסימבול לא נבדק. ‏**Resume**: הוא חוזר לבדיקה בבדיקה הבאה, בלי לירות על מה שפספס.
1090. ‏[NT6] ‏**Mute** בשורה: ב-Telegram מופיע Muted. הירי של הסימבול הזה עדיין נרשם ב-log, אבל לא נשלח לטלגרם. ‏**Unmute** מחזיר.
1091. ‏[NT6] ‏**Columns** מסתיר ומחזיר עמודות (נשמר בדפדפן). ‏**Download CSV** מוריד את השורות שעל המסך, בסדר שלהן, בדיוק המלא.
1092. ‏[NT6] בזמן מסחר (עם מפתחות Alpaca), ה-Last price של סימבול אמריקאי זז כל 2 שניות, וה-Feed הוא Live (או Polled אחרי 30 סימבולים). ‏watcher של ה-research universe מופיע עם Feed = Nightly.
1093. ‏[NT6] לסגור את ChartLab ולפתוח שוב: הלוח מופיע מיד עם הערכים האחרונים (הם שמורים ב-`app.db`). מחיקה של watcher או pause שלו מוחקת את השורות שלו.
1094. ‏[NT6] המדריך: ‏`docs/guide/chart.md` ("The watch board", עם צילום חדש `watch-board.png`, ו-Open the board ב-Watchers), ‏`settings.md` ‏(Board prices every, ‏Start-up view) ו-`reference.md` ‏(Alt+Shift+1 עד 8). וגם ADR 0169.
1095. ‏[NT6] הבדיקות של NT6 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt6_unchanged.py tests/api/test_board_api.py tests/unit/test_board.py tests/unit/test_board_timing.py tests/api/test_watchers.py tests/unit/data/test_live.py; cd ..
   cd frontend; npx vitest run src/board src/api src/components src/store
   npm run e2e -- --trace off e2e/board.spec.ts e2e/alerts.spec.ts e2e/follow-ups.spec.ts e2e/events.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.

**מסלול Phase NT (‏NT7, ‏ADR 0170)**

1096. ‏[NT7] אחרי עדכון, ‏Settings › **Quant**: סעיף חדש **Research agent** עם **Holdout** = 30 (% of the bars), ‏**Candidates a run** = 1,000, ‏**Finalists to the holdout** = 20, ‏**Proposals a run at most** = 5, ‏**Horizon** = 10 bars, ‏**Run every night** כבוי, ‏**Nightly set** = The research universe, ו-**Telegram on new nightly proposals** דלוק.
1097. ‏[NT7] ‏Sectors: טאב חדש **Agent** אחרי Events. בלי ריצות מופיע "No proposal to show: most runs propose nothing...".
1098. ‏[NT7] ‏Set = **The trading universe**, ‏Side = Long, ‏**Candidates** = 300, ‏**Run the agent**: מופיע פס התקדמות עם **Cancel**, והגרף ושאר המסכים ממשיכים לעבוד בזמן הריצה. בסוף, תחת **The last run**: ‏Run ‏(just now), ‏Space ("The plain space of the templates asked (80 atoms)"), ‏Symbols ("N studied of N"), ‏Holdout ("From <תאריך>, the last 30% of the bars; 1 run looked at it") ו-Candidates ("300 in this run, 20 to the holdout, 300 ever tried..."). מתחת יש טבלה **The other finalists** עם Why not לכל שורה.
1099. ‏[NT7] להריץ שוב בדיוק אותו דבר: ‏"2 runs looked at it", אותו תאריך ב-Holdout, ו-"ever tried" גדל (הזוגות והשלשות החדשים נספרים, והבודדים לא נספרים פעמיים).
1100. ‏[NT7] לשנות ב-Settings › Quant את **Holdout** ל-10, ולהריץ שוב על אותו set: התאריך של ה-Holdout לא זז, והוא עדיין 30% (היום הראשון נשמר, כדי שנרות ששפטו finalist לא ייסרקו אחר כך). ‏Horizon = 5 ‏(set, ‏side ו-horizon חדשים): עכשיו ‏10%, מתאריך מאוחר יותר. להחזיר את Holdout ל-30.
1101. ‏[NT7] ‏Candidates = 10,000 ו-Run, ואז **Cancel** אחרי כמה שניות: הכפתור חוזר מיד, וב-The last run מופיע "Stopped".
1102. ‏[NT7] ‏Templates: לבטל את שש התבניות: ‏Run the agent נכבה. לסמן רק **QB8's features**: הכפתור חוזר, והריצה אומרת "with QB8's features" ב-Space.
1103. ‏[NT7] עם מפתח Claude ב-`.env`: ‏**Goal for Claude (optional)** = "short-term mean reversion after a drop", ‏Run: ה-Space אומר "Claude narrowed the space toward the goal: ..." עם פחות atoms, ורק מתבניות שמסומנות. בלי מפתח: הודעה שמסבירה ש-Claude כבוי, ושאפשר להריץ בלי goal.
1104. ‏[NT7] הצעה (אם יש, למשל אחרי כמה ריצות על **The research universe** עם Candidates גבוה; רוב הריצות לא מציעות כלום, וזו התשובה הכנה): כרטיס עם הכלל במילים ובביטוי, טבלה **Discovery and holdout** זו מול זו, ‏**Holdout tests** ‏(p ו-q עם 3 ספרות, ‏StepM, ‏SPA, ‏Deflated Sharpe), ‏**Double costs**, ‏**Stability**, ‏**The follow-up**, ‏**Chosen from**, ורשימה **Why this may be luck**.
1105. ‏[NT7] ‏**Approve** בכרטיס: ‏toast "Created watcher: Agent: ..., with a 10 bars follow-up". ב-Alerts › Watchers מופיע ה-watcher (trigger every) עם follow-up. ‏**Dismiss** בכרטיס אחר: הוא נעלם מהרשימה, וב-**Show** = All, decided ones too הוא מופיע כ-"Dismissed (still counted)".
1106. ‏[NT7] הצעה על Set = Symbols עם שני סימולים: ‏Approve נדחה עם "save these symbols as a watchlist first".
1107. ‏[NT7] ‏Settings › Quant › ‏**Run every night** דלוק (עם ה-backend ברקע של `install-agents.ps1`): אחרי הסגירה הבאה מופיעה ב-log ריצה שמתחילה ב-"Nightly". אם היא הציעה משהו, מגיעה לטלגרם הודעה אחת ("ChartLab research agent: N new proposals ..."), והיא נספרת בתקרה היומית.
1108. ‏[NT7] אחרי Approve, כשהרשומה של ה-follow-up יוצאת מהאינטרוול של ה-holdout (זה לוקח שבועות), הכרטיס מסומן **Flagged for review**, ונשאר מוצג גם ב-"Waiting and flagged".
1109. ‏[NT7] המדריך: ‏`docs/guide/research.md` (‏"Agent", עם צילום חדש `research-agent.png`) ו-`settings.md` ‏(Research agent). וגם ADR 0170.
1110. ‏[NT7] הבדיקות של NT7 על Windows:
   ```powershell
   cd $HOME\chartlab
   cd backend; uv run python -m pytest tests/api/test_nt7_unchanged.py tests/api/test_agent.py tests/unit/analysis/test_agent_search.py tests/unit/test_notify_service.py tests/unit/test_guide.py; cd ..
   cd frontend; npx vitest run src/research src/store src/components
   npm run e2e -- --trace off e2e/agent.spec.ts e2e/alerts.spec.ts e2e/board.spec.ts e2e/events.spec.ts e2e/follow-ups.spec.ts e2e/guide-coverage.spec.ts
   ```
   צפוי: הכול passed.
