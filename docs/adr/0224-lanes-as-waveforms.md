# ADR 0224 — The Logic analyzer's lanes as waveform lines, with the user's names, colours and buses

- Status: Accepted (2026-12-22)
- Round: LK9b, asked for by the user when LK9 was shown; extends ADR 0221. No verdict, firing, message or saved rule
  changes. No new dependency, no `app.db` schema version (the settings document grows two fields).

## Context
LK9 drew a true run as a filled block. The user, a verification engineer, asked for what a waveform viewer shows: a line
that goes from 0 to 1 and back (GTKWave's green line), colours and names of their own, and several bits read as one bus.
Three questions were answered, each with the recommendation: a bus shows its bits, with a switch to hex or a count; the
conditions green, the rule in the accent and what is undecided red, and a colour of its own for any condition or group;
names in the Logic analyzer only.

## Decisions
- **A line by default, filled blocks as a setting** (Settings › Chart › Logic analyzer lanes, `chart.lane_style`). Only the
  shape differs: the colours, the red band of an undecided bar and the buses are the same in both.
- **The colours are pinned tokens** (`--color-wave`, `--color-error`), not the gain and loss pair, which Appearance can swap or
  turn blue and orange: true is no gain. Undecided differs by its shape too (a band with a line in its middle).
- **A lane is known by its text** (`key`; the second lane of the same text is `… #2`), not by its place, so editing another
  row of the rule keeps what the user gave the rest. A row whose own text changes is another condition and starts plain.
- **A group's colour is its conditions' too,** unless one has its own. The server names the lanes over each one (`under`),
  because a lane's group may be on the page before.
- **A bus is the server's** (`buses` in the request): it stands under the rule in its lanes' place, counts as one of the
  twelve, opens to its lanes, and carries their states whole. So a bus holds its value also while its lanes are folded away.
  The page writes the value (bits, hex digits, how many are true), so the format and the name ask nothing of the server.
  The bits run in the rule's order from the left. A lane is in one bus, the rule's own in none, and a bus of fewer than two
  lanes of the rule is none.
- **An undecided bit is `x`,** in its place among the bits, in its hex digit, or for the whole count, and the cell is red: a
  value with an unknown in it is not a number.
- **Saved in the settings document** (`tools.lanes`), by watcher or by Expression indicator, the newest 100 rules. Not in the
  watcher: saving its rule resets its state, and its log and messages keep the condition's own words. The whole map is one
  value of the settings' merge, as a default chart is: a condition's text has dots, and a name taken off must be saved too.
  The editor writes at once, with no Save button.

## Consequences
- Deleting a watcher leaves its look until a hundred newer rules push it out; it is a few hundred bytes.
- Two windows that name lanes at the same moment: the last one saved wins.
- What is folded, and which rule is open, are still not kept (ADR 0221).
