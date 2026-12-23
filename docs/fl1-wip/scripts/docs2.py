import re
R = '/home/user/trade-nig-view/'
p = R + 'docs/adr/README.md'
L = open(p, encoding='utf-8').read().split('\n')
note = {
 '[0119]': "amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md)",
 '[0158]': "amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md)",
 '[0186]': "amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md)",
 '[0207]': "amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md)",
}
done = set()
for i, l in enumerate(L):
    for k, v in note.items():
        if l.startswith('| ' + k):
            cells = l.rstrip().rstrip('|').rsplit('|', 1)
            status = cells[1].strip()
            assert status.startswith('Accepted'), (k, status[:60])
            new = status + ('; ' if status == 'Accepted' else ', ') + v if status == 'Accepted' else status + '; ' + v
            L[i] = f'{cells[0]}| {new} |'
            done.add(k)
assert done == set(note), done
row = ("| [0245](0245-one-name-one-menu-the-keys-and-a-window.md) | FL1, amends 0119, 0158, 0186 and 0207: a symbol's short name wherever the app writes "
 "it, its ticker in values, addresses, inputs and CSV files, and as typed in the ledger and the Planner; one right-click menu on the button that "
 "stands for a symbol, in every list; Space, Shift+Space and Alt+arrows through the watchlist while it is on screen, one undo step, the "
 "symbols passed left out of Recent; the window's title with the price and the unread count, a window of its own from the desktop icon, a page in "
 "a new window, one window ringing and a hidden one still asking; one index of every setting behind the search, the dots, Changed only and one "
 "setting's Reset; glossary definitions on hover | Accepted |")
idx = max(i for i, l in enumerate(L) if l.startswith('| [0244]'))
L.insert(idx + 1, row)
open(p, 'w', encoding='utf-8').write('\n'.join(L))

def sub(name, pairs):
    p = R + name; s = open(p, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:100])
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)

sub('.ux-profile.md', [
("""- **Settings that change the look** are root attributes read by `tokens.css` (ADR 0123): `data-theme`, `data-accent`,
""", """- **Marks** (FL1, ADR 0245): a dotted underline means a glossary term, its definition on hover or focus
  (`components/Term.tsx`), and nothing else; an 8 px accent dot after a Settings section's name means that something in
  it differs from the app's defaults (never the only sign: the section says how many, in words).
- **A symbol** is written by its short name, `symbolName(symbol)` (SPX, not `^GSPC`), except what the user typed; the
  button or tile that stands for it carries `data-symbol-menu`, which gives it the symbol menu on a right-click (ADR 0245).
- **Settings that change the look** are root attributes read by `tokens.css` (ADR 0123): `data-theme`, `data-accent`,
"""),
])
