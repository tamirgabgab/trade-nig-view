# ADR 0323 — The phone's last look, and what was before what is ahead

- Status: Accepted (2027-01-01)
- Round: PH4 of Phase PH ([PH_PLAN.md](../PH_PLAN.md)), on ADR 0320 (the door), 0321 (the phone's app: no service worker, until now), 0322 (its chart)
  and 0254 (a server that does not answer). `app.db` stays at version 21. No new library. The review is [PH_REVIEW.md](../PH_REVIEW.md).

## Context
The user's computer is on only some of the time they want to look. With it off, Chrome showed its own error page; with the app already open, what was on
the screen stayed and nothing else opened. Before the round they also said what matters to them on the phone: **more of the past than of the future**.

The user's decisions (2027-01-01): keep everything, amounts too; for seven days; the charts of what is held and every chart opened; no lock of ChartLab's
own for now.

## Decisions
### 1. What was, first
- Holdings has every transaction under it, the newest first, a year at a time, to read; a tap opens the page of its day.
- The calendar opens on **Past**: this month's days and the last's, the newest first. **Ahead** and **Month** are a tap away. Both agendas are one
  answer, by whole months, so it is the same one tomorrow.
- On the phone alone Today puts what is coming up, the goals and the calendar under the rest, each group in the order Customize gave it.
- The chart goes to a day, by the computer's own control.

### 2. What is kept: the answers the app holds
- React Query already holds each answer with the time it came. On the phone each is also put in the browser's IndexedDB, as it is, with that time. So
  the pages need no second way to read, a computed `POST` is kept as a `GET` is, and only what the door gives can be there.
- **They are put back only when the computer does not answer,** one by one as a page comes to ask for them, where nothing newer is. An app that is opened with
  the computer on never shows a kept number while the new one is on its way.
- **Until it answers, nothing more is asked of it** (React Query's own "offline", which the app says by the computer's silence and not by the browser's idea of a
  network). Else a tab opened a minute later would ask in vain and show an error over its kept numbers. What was on its way goes on: one late answer to "are you there"
  on a weak line ends no reading, and what fails is filled as the rest.
- **A question is the same one tomorrow.** Some hold the day they are asked on (the tax year, now or wait, the calendar's months, a symbol's next events): it is kept as *today*. An
  indicator is asked again at each new bar: its newest answer takes the last one's place, or an open minute chart would fill the phone.
- **The line with the time.** In place of the computer's card: *No answer from the computer. As of 01/01/2027 15:42.* The time is the **oldest** of the
  answers on the screen, so nothing there is older than it says. It stays when the chart has the whole screen. What was not kept is said too, by one sentence and not
  a page that reads for ever.
- **Read ahead.** With the app open and the computer on, the portfolio's tabs are drawn once outside the page, one after the other, then the daily chart
  of each share held. Each asks for exactly what it will ask for when it is opened, so a tab that changes needs no list changed. Once an hour at most.
- An answer is of one build of the app: another may hold it in another form, so it is deleted and read again. So is the page: an opening with the computer on keeps
  the newer one, and the hour between two readings begins only when both the answers and the page are kept.

### 3. Opening without the computer
- A service worker of some 50 lines (`frontend/public/phone-sw.js`), registered on the phone alone. It answers only for the page and its files, which the app
  puts aside, and never for an answer of the API. **With the computer on the page is always the computer's**, so an update, or a phone that was disconnected, is
  seen at once.
- Off is not one thing. A phone with no network fails at once; **a computer that sleeps is silent**, so the page waits three seconds, and the app then does not
  wait for the same silence again; a computer that is on with ChartLab closed is answered for by the private network, with a 502 of its own. ChartLab's own 502s
  say why in JSON, and stay errors.
- An app left in the background and come back to asks again for what it shows (PH2 left the numbers as they were). Until the answer, or the line, it shows what it
  had: four seconds at most.

### 4. Deleted
- What is older than seven days: not put back, and deleted at each opening. An app left open that long without the computer empties too.
- All of it, at once, by the switch in More (**Keep what I read**).
- All of it by Disconnect: the page a phone without a key gets empties the browser's storage for this address, the page's files and the worker included. It does so
  only after the computer itself said that the phone is not paired. One word stays: that the switch was off, so a new pairing keeps nothing either.

## Consequences
- **Amounts are on the phone, in the browser's private storage, not encrypted by ChartLab.** Android encrypts it with the phone's own lock. A key of ChartLab's would
  lie beside what it locks, unless a fingerprint made it, and the user chose no lock for now.
- **A phone that is lost and off keeps what it read** until it reaches the computer or is opened after seven days: Disconnect cannot reach it before. A deletion needs the
  app to run.
- The door's rule stands: its answers are still `no-store`, so the browser's own cache holds none of them. What is kept is kept on purpose, in one place.

## Checked
- In the browser (`demo-ph.spec.ts`, steps 2533 to 2540): the same value without the computer as with it; every tab and a holding's chart that were never opened there; the
  line that goes by itself; seven days later nothing, in the store too; the switch; after Disconnect no database, no file, no worker and no setting.
- Against a server stopped with a signal (asleep) the numbers are there in 3.9 s, and in 0.9 s against one that answers 502.
- **Not checked here:** a real phone over the private network. Those are the demo's steps.

## Left out
A lock with a fingerprint (asked, not now); waking the computer from away; updating in the background; the month's printed report.
