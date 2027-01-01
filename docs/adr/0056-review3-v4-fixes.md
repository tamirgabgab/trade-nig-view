# ADR 0056 — Review 3, V4 fixes: this machine only, numbers within ±1e15, 2 GB of memory at most, one step for a check and its write

- Status: Accepted (2026-11-30); amended by ADR [0207](0207-one-process-and-a-smaller-bundle.md): the app is one
  process, its API on 127.0.0.1:8000 and its page on 5173 of 127.0.0.1 and ::1, both on this machine only. Amended by ADR
  [0320](0320-a-door-for-the-phone.md): one more port on 127.0.0.1, opened by the user, for a paired phone that only reads.

## Context
Review 3's V4 round (`docs/REVIEW3.md`) read the API, the storage and the app's security, and fuzzed every route
offline. It found:
- **V4-1:** a page of another site could reach the backend through DNS rebinding and save and run a Python file.
- **V4-2, V4-7:** requests that take gigabytes of memory.
- **V4-3 to V4-6, V4-8:** values that gave a 500 instead of a 422.
- **V0-1:** a lifespan that closed nothing.
- **Low:** a few races and smaller gaps.

The user decided (2026-11-29):
- **Limits:** cap the memory only, at 2 GB; time stays uncapped. Some maximums the screens allow are above it.
- **Trials:** measure the cost of a write, document it, and keep the design.
- **A family removed while a run uses it:** refuse it with a message.
- **Everything else:** fix every finding.

## Decision
- **This machine only (V4-1).**
  - **The Host check:** the backend answers the host names in `CHARTLAB_ALLOWED_HOSTS` (default `localhost`,
    `127.0.0.1`, `::1`). Any other `Host` is a 400 `invalid_host`. That is a page whose DNS name was pointed at
    127.0.0.1.
  - **The Origin check:** a POST, PUT, PATCH or DELETE whose `Origin` is not the app's own page is a 403
    `foreign_origin`. This stops CSRF: a POST without a body needs no CORS preflight (`/leaderboard/{profile}/stop`,
    `/spread/profile`).
    - **The app's own page:** an allowed host on a port of `CHARTLAB_CORS_ORIGINS` (the frontend's: 5173, or E2E's
      5183), or this backend's own origin (`/api/docs`). A page of another server on localhost, such as a notebook,
      is refused.
    - **An unparseable Origin:** a 403 too (it was a 500 in the first version).
  - **No Origin:** a request without one passes (scripts, curl, the tests).
  - **Phone or LAN:** both servers listen on 127.0.0.1, so nothing is blocked today. A phone has a door of its own (ADR 0320);
    never add another device's name to the variable, which would let it change everything.
- **Every number in a JSON body within ±1e15 and finite (V4-6).**
  - **How:** a middleware parses the body with `json.loads` hooks and refuses `NaN`, `±Infinity`, `1e308` or a
    400-digit integer with a 422 `validation_error`.
  - **Why ±1e15:** the largest amounts the screens send are about 1e12.
  - **Before:** these values ran to infinities. They gave an `IndexError` in `explain.lead`, `null` in fields that
    are not nullable, and overflows.
  - **The trade plan's levels:** query parameters, held to `(0, 1e15]`.
  - **The planner's fields:** at most `LARGEST` = 1e15 by default (`PlannerNumber`), so the screen cannot hold a
    number every planner call and the scenario's autosave would refuse.
  - **`brownian_reference`:** under a drift too strong for `exp` it evaluates the same ratio over $e^{b}$.
  - **A sweep's step:** a step too small for a float is refused, not counted.
  - **An integer parameter:** one past the float's range reads as not finite.
  - **A body nested past the parser:** it is still FastAPI's 400 (the middleware leaves it to the route).
- **Bounded inputs (V4-3, V4-4, V4-8).**
  - **Seeds:** `≥ 0`.
  - **Dates that build a calendar:** a synthetic symbol's `first_date`, a recurring deposit's `start` and the spread's
    `start`/`end` stop at `LAST_DAY` = 2200-12-31. Past it, the calendars ran out of years.
  - **A time zone:** any error from the zone database (a name too long for a file, say) is a 422.
- **A return shape that cannot exist (V4-5).**
  - **The rule:** a negative memory lowers the variance the drift is fitted on, by the factor
    $\ell = 1 + \gamma_0 \cdot c / (1 + m_0)^2$. When $\ell < 0.5$ (`MIN_LIFT`) the shape is refused ("a memory
    nearer 0 or a smaller sigma").
    - **At $\ell \le 0$:** the root of a negative number gave complex values.
    - **Just above 0:** the daily mean ran off. With phi -0.9 and sigma 33.98 %, closes reached about 1e281, then
      infinities.
    - **Why 0.5:** the correction is second order. Measured on 400 years at 8 %, a year's mean growth was 1.39 at
      $\ell$ = 0.48 and 7.4 at 0.09. It is already 1.108 at 0.81. The user kept 0.5 (2026-11-30): the aim is to keep strange
      numbers out, not to tune the model.
  - **Definitions already saved:** a definition a newer rule refuses is skipped when the app starts. It is logged and
    kept in `app.db`, not served, until a new definition under its name replaces it.
- **2 GB of memory at most (V4-2, V4-7).** `MEMORY = 2e9` in `app/api/deps.py`. Each estimate below comes from
  tracemalloc, and a request over the limit is a 422 that says what to lower.
  - **A withdraw simulation:** about `runs × (months + 1) × (400 + 50 × assets)` bytes. That is about 19 GB at the
    form's maximum before.
  - **A sweep:** about `points × bars × 70` bytes. That is 7 GB on 5m bars before.
  - **Time is not capped (the user's choice).** At their maximums these stay slow:
    - A planner simulation: about 12 minutes.
    - An anchored walk-forward on 5m bars: about an hour.
    - A research: about 3,800 runs.
    - A first `indicators` call with nothing cached: about 14 s.
- **The lifespan (V0-1).** On shutdown the app does three things:
  - It stops the leaderboard's jobs and the spread profiles.
  - It closes every store's connection to `app.db`.
  - It closes the Claude client.

  That ends the 6,282 sqlite `ResourceWarning`s of a test run.
- **One step for a check and its write.**
  - **Deleting a synthetic symbol:** a watchlist saved meanwhile is read again and cleaned too. A watchlist saved
    after its own clean-up, before the definition is gone, may still hold the symbol, so a watchlist reads (and saves
    back) without a symbol the universe no longer knows.
  - **`SyntheticSymbols.all()`:** it reads under the lock, so a delete cannot raise a `KeyError` in the middle.
  - **The leaderboard:**
    - **`Jobs.idle()`:** it holds the jobs' lock, so no run starts while a request checks that none runs and writes.
    - **A Run:** its document is written and its job started inside it. Before, two Runs at once could overwrite a
      finished leaderboard, then get a 409.
    - **Removing one of Claude's families:** a 409 "A leaderboard run is using this family; stop it first" while
      a run is alive. Nothing is deleted, and the run goes on.
- **`app.db` (low).** Every store has its own connection, and the leaderboard writes from a thread. So each
  connection opens in WAL mode (a reader never waits for a writer) and waits 30 s, not 5, for another write. The
  bar cache already does both.
- **The assistant (low).**
  - **The history:** a user turn in it is at most 5,000 characters (the text's 4,000 and the context the app adds).
    Before, it carried 200,000.
  - **A name from Claude (a strategy's or an idea's):** made saveable by `saveable_name()`, next to
    `DocumentName`'s rule. `/` and control characters become `-`, the name is cut to 60 characters, and a name of dots
    becomes the fallback. There is no second paid call.
- **A scenario (low).** A scenario's state is nested 64 levels deep at most. At 255, the response could not be
  serialized, so the scenario was saved but could not be read back.
- **The trials (info, kept).** One document per structure and symbol holds every trial. Measured per write:
  - 1,000 trials: 2.5 ms.
  - 10,000 trials: 21.5 ms.
  - 100,000 trials: 281 ms (22 MB).

  A leaderboard run adds up to points × windows trials per symbol to its `leaderboard:<profile>` structure, so about
  20 runs on one profile reach 100,000.

## Consequences
- A page served by another host, or a tool that sends another `Origin`, cannot change anything. Another device
  opens the app by the phone's door alone (ADR 0320), never by its name in `CHARTLAB_ALLOWED_HOSTS`.
- The 500s the fuzz found are 422s with a message, or 400s.
- Some form maximums are refused by the memory limit: a 5,000-world, 100-year withdraw simulation, or a sweep of more
  than about 120 points on 5m bars. The message names what to lower.
- The numbers and the indicators are unchanged. Only inputs that gave a 500 or impossible values are now refused.
