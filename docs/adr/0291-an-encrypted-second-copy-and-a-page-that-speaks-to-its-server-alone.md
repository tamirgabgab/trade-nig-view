# ADR 0291 — An encrypted second copy, and a page that speaks to its server alone

- Status: Accepted (2026-12-29)
- Round: DH1 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0091 (backups), 0056 (this machine only), 0129 (Settings › Storage), 0141 (keys) and 0174
  (the nightly run). No change of `app.db`. `cryptography`, which `mcp` already brought, is now a dependency of its own.

## Context
The second folder's copies of `app.db` were plain: whoever reaches a synced folder reads the holdings, the trades and the notes. The server refused other sites' changes, but
told the browser nothing about the page itself. And nothing watched the libraries.

The user chose (2026-12-29): the password in `.env`, made by a script; without one the copies go on plain, with a warning; one that disappears stops the second copy; the old copies are encrypted
on a click; and an issue at night for the app's libraries at any severity, for the tools from high.

## Decisions
### The second copy
- **The format** (`storage/sealed.py`): a line that names it, a salt, a nonce, AES-256-GCM, the tag over all of it. The key is scrypt of the password with the file's own salt. The numbers are in
  the format's name: a change of them is a new one, and the old copies still open by theirs.
- **A copy counts only after it was opened again** and compared, byte for byte, with the backup it was made from. Nothing decrypted is written to the second folder.
- **`data/backups` stays plain.** `app.db` is plain beside it, and a password on the same disk would protect nothing there. BitLocker does.
- **No fall back.** With encrypted copies in the folder and no password, nothing is copied and Settings and the notification centre say so. A library that Windows blocks fails the second copy, not the
  app: it is loaded on use.
- **Of two copies of one moment the encrypted one is kept.** The tiers count both kinds together.
- **The restore takes a folder** (`-Folder`), so a new computer restores from the synced one. The password is `.env`'s, or typed; a wrong one changes nothing.
- **The password** has 30 letters and digits that do not read as one another (149 bits). It is printed once, in the user's own window, and never again.

### The page
`default-src 'self'`, and what the app needs beside it: `style` attributes (KaTeX places a formula's letters by them; the learn pages set its HTML), and `data:` and `blob:` for pictures and small fonts. A script or a style
sheet inside the page is refused, and so is any other host. `/api/docs` alone may load Swagger from its host. `X-Frame-Options`, `nosniff` and `no-referrer` go with it.

The browser reports a blocked thing only to its console, so a missing chart would pass unseen: `freshStart` makes every E2E test fail on one. It found the two exceptions above.

### The scans
- **Keys:** GitHub already scans this public repository and refuses a push with a key it knows. A test of ours fails before that, on the shapes of the project's own keys, on an `.env` and on a database that is not a
  fixture. The tests' fakes are listed whole.
- **Libraries:** nightly, never on a push, which did not make the vulnerability. A check that could not run fails too: silence would read as "none".

## Not done
- `app.db` itself is not encrypted.
- Swagger's page depends on another host, as before.

## The review
Fourteen findings, all fixed, each held by a test. The ones that would have hurt:
- **On a new computer** the password's script made a second password when the second folder was not known, and reading the settings made an empty `app.db`, whose "upgrade" backup pushed a real copy out of the second
  folder. The script now asks for the folder first, and nothing reads settings from an `app.db` that is not there.
- **An encrypted copy put in `data/backups` by hand** pushed the plain backup of its moment out. Only the second folder's functions count encrypted files.
- **A typed password with `${...}`** was read back from `.env` as another. It is read back after writing, and refused.
- **The policy dropped the paper's size** of the printed report and the tax papers, a `<style>` in the page. The sheets are named pages of the style sheet now, and the PDF's size is tested.
- **The nightly check** skipped libraries that only Windows installs, and counted a moderate advisory without a rating as serious.
