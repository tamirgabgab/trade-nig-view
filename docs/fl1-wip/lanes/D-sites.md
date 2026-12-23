# Lane D: what the maps ask of each file (full text)


## frontend/src/components/WindowTitle.tsx  (NEW)
- [window :1] New file: the title (React's <title>) and the installed app's badge

## frontend/src/components/WindowTitle.test.tsx  (NEW)
- [window test] New: the chart's title with a price and a change, a loss with its minus also under 'Red only' and in brackets under Brackets, no quote yet, the last symbol's quote not shown under the next one, a page's name with no amount, '(3) ' and '(99+) ', the badge call when the browser has it

## frontend/src/components/GeneralSettings.tsx
- [window :25] VIEW_NAMES built from VIEW_NAME plus 'Last view'; the choices stay START_VIEWS (:97)

## frontend/src/components/CommandPalette.test.tsx
- [window test] New: 'portfolio new window' calls window.open with /#/portfolio and leaves the first window's view alone
- [find test :23-31] Add: run a command, open again, it is first under Recent; a command on an indicator on the chart is not kept. The beforeEach already resets uiStore

## frontend/src/components/CommandPaletteSearch.tsx
- [find :23-25] 8: read recentCommands and pass it to filterCommands
- [find :42-45] 8: onPick notes the command unless its group is 'On the chart'

## frontend/src/components/commands.ts
- [find :23-33] 8: filterCommands(commands, query, recent = []); on an empty query the Recent group first, those ids out of the featured list

## frontend/src/components/commands.test.ts
- [find test :41-54] Stays right with recent defaulting to []; add: Recent first, current labels, unknown ids dropped, nothing listed twice, no Recent once a query is typed

## frontend/src/components/usePaletteCommands.ts
- [window :385] The 'New window' commands, one per page

## frontend/src/routes.ts
- [window :55] New VIEW_NAME (the ten names on screen) beside VIEW_SLUG

## frontend/src/store/layoutSync.ts
- [window :193] The guard in saveNow and scheduleSave (:231); Ctrl+S sets it (:217); reset beside loaded (:270)

## frontend/src/store/layoutSync.test.ts
- [window test] New: a window on a page saves nothing, on pagehide too, until its chart is shown, and Ctrl+S there still saves. The existing eight cases run on the default view 'chart' and stay as they are, the 409 one (:85-102) included

## frontend/src/store/notify.ts

## frontend/index.html
- [window :5] <link rel="manifest"> beside the icon

## frontend/public/manifest.webmanifest  (NEW)
- [window :1] New file: the manifest

## scripts/_common.ps1
- [window :67] New Get-AppBrowser and Open-Page

## scripts/dev.ps1
- [window :32] Open-Page $AppUrl when ChartLab is already open
- [window :45] Open-Page $AppUrl when it was started another way
- [window :102] Open-Page $AppUrl on the normal start (:103), and the line above it ('Opening the browser...')
- [window :5] Help text of -Open (:5-10)

## scripts/install-shortcut.ps1
- [window :28] Shortcut's description and the closing lines (:35-36): text only, no need to install again

## .github/workflows/ci.yml
- [window :237] The Windows one-process step also checks the manifest's type and calls Get-AppBrowser
