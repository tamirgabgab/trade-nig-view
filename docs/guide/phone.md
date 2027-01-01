# On the phone

ChartLab stays on your computer. A phone you pair once opens it from anywhere, over a private network of your own
devices, **to look and not to change**: no trade, no setting, no run. Until you set it up, nothing of this exists: the
computer answers itself alone, as it always did.

It is an app there, with an icon and a window of its own, and its pages are made for a finger.

## What you need

- **Tailscale** on the computer and on the phone, signed in to **one account of your own**. It joins your devices in a
  private network, encrypted from one to the other. You make the account; ChartLab signs in to nothing and keeps no key
  of it.
- **A computer name that says nothing personal.** The phone needs HTTPS, and HTTPS writes the computer's name in a
  public list of certificates: the name, not the way in. Rename it in Tailscale's admin console (Machines) first if it
  holds your own name.
- **The computer on and awake,** with ChartLab running.

## Set it up

```powershell
cd $HOME\chartlab
.\scripts\phone-setup.ps1
```

It stops at the first thing that is missing and says what to do about it; run it again after that. In order, it checks
that Tailscale is connected, that **nothing of this computer is shared with the internet** (Tailscale's *funnel*) and
that nothing else has the same port. Then it asks before the name is published, and shares one port of ChartLab with
your own devices alone. If ChartLab does not yet run when its window is closed, it offers to set that up too
([Settings › Agents](learn:guide-settings#agents)' **Background always**). At the end, close ChartLab and open it again.

Run it again at any time to check that everything is in place.

## Pair a phone

![Settings › Phone with a code](img/settings-phone.png)

1. On the computer: Settings › **Phone** › **Show a code**.
2. On the phone, with Tailscale on: point the camera at the square and open the link, or type the address in Chrome.
3. Type the eight digits there and press **Pair this phone**.

![The phone's first page](img/phone-pair.png)

A code works once, for five minutes. Five wrong tries end it, and the [notification
centre](learn:guide-chart#the-notification-centre) says so, as it says when a phone was paired. **Show another code**
ends the one on the screen.

**Paired phones** lists each phone, when it was paired and when it was last seen. **Disconnect** works at once: the
phone's next request is refused, and it asks for a code again. A phone is also forgotten after 90 days without a visit.

**A lost phone:** Disconnect it here, and remove it from your network in Tailscale's admin console. The phone's own
lock is the first lock: whoever holds it open sees what you see.

## Install the app

In Chrome on the phone, once it is paired: the menu `⋮` › **Add to Home screen** › **Install** (some versions say **Install app**). ChartLab gets an icon
among your apps and opens without an address bar, on [Today](learn:guide-chart#today). It is the same page: nothing is
downloaded from a store, and an update of your computer's ChartLab is the phone's too.

## The app

![Today on the phone](img/phone-today.png)

- **The bar at the bottom:** Today, Portfolio, Chart, Markets, and **More** with Alerts, Calendar and Status. Android's
  Back goes to the page before.
- **The eye at the top:** your amounts are **hidden every time you open the app**, and again each time you leave it, so
  the list of open apps does not show them either. One tap on the eye shows them. Percents and market prices are always
  shown. The computer's own switch is not touched.
- **The bell:** the same [notifications](learn:guide-chart#the-notification-centre) as on the computer; marking them read
  is done there.

![The holdings on the phone](img/phone-holdings.png)

The **portfolio** has four tabs, Holdings, Performance, Net worth and Income, and `⋯` has the other five as they are on
the computer. Holdings are two lines each, the largest first. **Last session** and **Since bought** choose what the
second line says, and the phone remembers it. A tap on a holding opens the rest: its units, price, cost, gain and weight,
and the way to its page. A table wider than the screen scrolls sideways by itself.

What adds, edits or deletes is not shown on the phone, and is refused if it is asked for.

## The chart

![The chart on the phone](img/phone-chart.png)

It is the phone's own chart: your computer's layout does not change it, and it does not change your layout. It opens on
the last symbol, interval and indicators you had there.

- **Another symbol:** tap its name at the top to search, or the list at the bottom left for your **watchlists**, with
  each symbol's price and change.
- **Indicators:** the button beside it. EMA 20, EMA 50, SMA 200 and Bollinger Bands over the price, and RSI or MACD
  under it, one at a time. They are [computed as on the computer](learn:guide-chart#indicators-and-market-structure).
- **The ranges** (1D to All) scroll sideways. The interval is a list at the top.
- **With your fingers:** one moves the chart, two zoom. **Press and hold** to read a bar: its open, high, low and close
  are at the top, and a tap ends it.
- **Stretched by a finger on the prices?** Tap a range, and the prices fit the screen again.
- **Turn the phone sideways** and the chart has the whole screen; turn it back for the rest.
- **Your drawings** are shown and cannot be moved there. Live prices run only while the chart is on the screen, for the
  battery.

## Alerts, the calendar and Markets

- **Alerts** (in More): what rang, the newest first, then each alert and watcher with its state. A tap opens its chart.
  Alerts are made, paused and deleted on the computer; Telegram still sends them to you as they ring.
- **Calendar** (in More): what is ahead from today, day by day. **Month** has the whole month, and **Filters** chooses
  the kinds.
- **Markets:** the indexes, the movers, then the sectors by what each did. A sector opens its stocks, the best first,
  and a stock opens its chart. The news, the breadth and the macro values follow.

## What a phone may read

| On the phone | Only on the computer |
|---|---|
| Today, a day's page, the calendar | Planner, Sectors, Agents, Screener, Wall, the watch board |
| The real portfolio, every tab | Adding, importing or changing anything in it |
| A chart of its own with your drawings, the watchlists, the alerts | Layouts; changing a watchlist, an alert or a drawing |
| Markets, a symbol's page, Status | Settings, keys, backups, the chat with Claude |

It is a closed list on the computer: whatever is not on it is refused, whatever the phone's page asks for. Something
changed on the phone (a symbol, an interval) stays on the phone, and your computer's settings and layouts stay as you
left them.

## Close it again

```powershell
cd $HOME\chartlab
.\scripts\phone-setup.ps1 -Remove
```

It ends the sharing and forgets every phone. Then close ChartLab and open it again.

## When it does not open

- **The phone says that the site cannot be reached:** the computer is off or asleep, ChartLab does not run there, or
  Tailscale is off on one of them.
- **"The computer is off or asleep":** the app is open and the computer stopped answering. What is on the screen is from
  before, with its time, and it fills in by itself when the computer is back.
- **There is no Install in Chrome's menu:** open the address that Settings › Phone shows, in Chrome and not inside another
  app, and pair the phone first.
- **It asks for a code again:** the phone was disconnected, 90 days passed, or Chrome's data was cleared. Pair it
  again.
- **"Invalid host header":** the computer was renamed since. Run the setup script again, then close ChartLab and open it.
- **"Not on the phone":** that part is only on the computer.
