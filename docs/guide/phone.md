# On the phone

ChartLab stays on your computer. A phone you pair once opens it from anywhere, over a private network of your own
devices, **to look and not to change**: no trade, no setting, no run. Until you set it up, nothing of this exists: the
computer answers itself alone, as it always did.

The pages look on the phone as they do on the computer today: readable, with small buttons. An app with an icon, and
screens made for a finger, are still to come.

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

## What a phone may read

| On the phone | Only on the computer |
|---|---|
| Today, a day's page, the calendar | Planner, Sectors, Agents, Screener, Wall, the watch board |
| The real portfolio, every tab | Adding, importing or changing anything in it |
| The chart with your layout and indicators, the watchlists, the alerts | Saving a layout, an alert or a drawing |
| Markets, a symbol's page, Status | Settings, keys, backups, the chat with Claude |

It is a closed list on the computer: whatever is not on it is refused, whatever the phone's page asks for. Something
changed on the phone (a theme, a symbol) stays on the phone, and your computer's settings and layouts stay as you left
them. **Hide amounts** turned on there stays on there.

## Close it again

```powershell
cd $HOME\chartlab
.\scripts\phone-setup.ps1 -Remove
```

It ends the sharing and forgets every phone. Then close ChartLab and open it again.

## When it does not open

- **The phone says that the site cannot be reached:** the computer is off or asleep, ChartLab does not run there, or
  Tailscale is off on one of them.
- **It asks for a code again:** the phone was disconnected, 90 days passed, or Chrome's data was cleared. Pair it
  again.
- **"Invalid host header":** the computer was renamed since. Run the setup script again, then close ChartLab and open it.
- **"Not on the phone":** that part is only on the computer.
