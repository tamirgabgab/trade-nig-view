"""docs/guide/controls.json for FL1, as text (its order and layout stay)."""
p = '/home/user/trade-nig-view/docs/guide/controls.json'
s = open(p, encoding='utf-8').read()
def sub(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a)
    s = s.replace(a, b)
line = '    "{}": "{}",\n'
sub(line.format('Screener › Rename', 'guide-chart#the-screener') + line.format('Screener › Delete', 'guide-chart#the-screener'),
    line.format('Screener › Saved screen actions', 'guide-chart#the-screener'))
sub('Create watcher › Group 1 › Row 1.1 › Row 1.1: until"', 'Create watcher › Group 1 › Row 1.1 › Row 1.1: stays true until"')
sub('Row 1.1: until value (until checked)', 'Row 1.1: until value (stays true until checked)')
sub(line.format('Settings › Search settings', 'guide-settings#search-reset-export-and-import'),
    line.format('Settings › Search settings', 'guide-settings#search-reset-export-and-import')
    + line.format('Settings › Changed only', 'guide-settings#search-reset-export-and-import'))
first = line.format('Command palette › Close', 'guide-chart#keyboard-shortcuts-and-the-command-palette')
sub(first, ''.join(line.format('Symbol › ' + n, 'guide-chart#the-symbol-menu') for n in
    ('Open on the chart', 'Open beside the chart', 'Create alert…', 'Add note…', 'Copy AAPL')) + first)
row = line.format('Watchlist row menu › Move to <section>', 'guide-chart#the-watchlist')
sub(row, row + ''.join(line.format(n, t) for n, t in (
    ('Symbol menu (right-click) › Open in chart <n> (<symbol>) (several charts shown)', 'guide-chart#the-symbol-menu'),
    ('Symbol menu (right-click) › Edit note… (a symbol with a note)', 'guide-chart#the-symbol-menu'),
    ('Symbol menu (right-click) › Add to <list> (a symbol the open list does not have)', 'guide-chart#the-symbol-menu'),
    ('Screener › Saved screen actions › Rename to “…” / Delete “…” (a saved screen open)', 'guide-chart#the-screener'),
    ('Settings › Changed only › Reset <setting> (a changed setting)', 'guide-settings#search-reset-export-and-import'))))
pat = '    "^Portfolio › Holdings › Holdings › Prices of [^›]+$": "guide-portfolio#your-own-prices",\n'
sub(pat, '    "^Portfolio › Holdings › Holdings › [\\\\^A-Z0-9.=-]+$": "guide-portfolio#holdings-and-cost",\n' + pat)
open(p, 'w', encoding='utf-8').write(s)
import json; d = json.loads(s); print({k: len(v) for k, v in d.items()})
