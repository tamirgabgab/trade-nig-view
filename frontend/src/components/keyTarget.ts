/**
 * True for a key press with no Ctrl/Meta/Alt that nothing handled yet, typed outside a text
 * field: the shared condition of the global shortcuts (ticker letters, `/`, `?`).
 */
export function isBareKeyOutsideField(event: KeyboardEvent): boolean {
  if (event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return false;
  const target = event.target;
  if (!(target instanceof HTMLElement)) return true;
  if (target.isContentEditable) return false;
  return !['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);
}

/** `?` typed outside a text field: the keyboard shortcuts dialog. */
export function opensShortcuts(event: KeyboardEvent): boolean {
  return event.key === '?' && isBareKeyOutsideField(event);
}

/** Ctrl+K (Cmd+K on a Mac), also inside text fields, as in most apps, by physical key (a Hebrew
 *  layout too): the command palette. */
export function opensPalette(event: KeyboardEvent): boolean {
  return (event.ctrlKey || event.metaKey) && !event.altKey && event.code === 'KeyK';
}

/** Ctrl+/ (Cmd+/), also inside text fields, by physical key (`Slash` on a Hebrew layout too):
 *  open or close the chat (XY8). A bare `/` is Add indicator. */
export function togglesChat(event: KeyboardEvent): boolean {
  return (
    (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.code === 'Slash'
  );
}

/** Ctrl+F (Cmd+F), also inside text fields: find a condition on the chart (WV1). */
export function opensFind(event: KeyboardEvent): boolean {
  return (
    (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.code === 'KeyF'
  );
}

/** Alt+<letter> (no other modifier), by physical key: `code` is `KeyT` for Alt+T on any layout. */
export function altKey(code: string, shift = false): (event: KeyboardEvent) => boolean {
  return (event) =>
    event.altKey &&
    event.shiftKey === shift &&
    !event.ctrlKey &&
    !event.metaKey &&
    event.code === code;
}

/** Alt+Shift+M: hide or show amounts (QW5), also inside a field or a dialog. */
export const hidesAmounts = altKey('KeyM', true);

/** Not typed into a text field (those have their own Ctrl+Z). */
function outsideField(event: KeyboardEvent): boolean {
  const target = event.target;
  if (!(target instanceof HTMLElement)) return true;
  return !target.isContentEditable && !['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);
}

const STEPS: Record<string, number> = { ArrowUp: -1, ArrowDown: 1, Home: -Infinity, End: Infinity };

/** Whether Space would page something: `at` is inside an element that scrolls. */
function pages(at: Element | null): boolean {
  for (let e = at; e !== null; e = e.parentElement) {
    if (e.scrollHeight > e.clientHeight && /auto|scroll/.test(getComputedStyle(e).overflowY))
      return true;
  }
  return false;
}

/** How far a key moves through the watchlist (0: not its key); `pressed` was clicked last. */
export function flipStep(event: KeyboardEvent, pressed: Element | null): number {
  if (event.defaultPrevented || event.ctrlKey || event.metaKey || !outsideField(event)) return 0;
  const arrow = STEPS[event.key] ?? 0;
  if (event.altKey) return event.shiftKey || !Number.isFinite(arrow) ? 0 : arrow;
  const target = event.target;
  const onRow = target instanceof Element && target.matches('tr[data-symbol]');
  if (event.key !== ' ') return onRow && !event.shiftKey ? arrow : 0;
  const onChart = target instanceof Element && target.id === 'chart-main';
  const free = onRow || onChart || (target === document.body && !pages(pressed));
  return free ? (event.shiftKey ? -1 : 1) : 0;
}

type Key = Pick<KeyboardEvent, 'ctrlKey' | 'metaKey' | 'altKey' | 'shiftKey' | 'code'>;

/** Ctrl+Z (Cmd+Z). */
export const undoes = (event: Key) =>
  (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.code === 'KeyZ';

/** Ctrl+Y or Ctrl+Shift+Z. */
export const redoes = (event: Key) =>
  (event.ctrlKey || event.metaKey) &&
  !event.altKey &&
  ((!event.shiftKey && event.code === 'KeyY') || (event.shiftKey && event.code === 'KeyZ'));

/** Undo the last chart change. */
export const undoesChart = (event: KeyboardEvent) => undoes(event) && outsideField(event);

export const redoesChart = (event: KeyboardEvent) => redoes(event) && outsideField(event);

/** Ctrl+S (Cmd+S): save the layout now (also inside fields, instead of the browser's save). */
export function savesLayout(event: KeyboardEvent): boolean {
  return (
    (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.code === 'KeyS'
  );
}

/** Shift+→ outside text fields: the next replay bar. */
export function stepsReplay(event: KeyboardEvent): boolean {
  return (
    event.shiftKey &&
    !event.ctrlKey &&
    !event.metaKey &&
    !event.altKey &&
    event.key === 'ArrowRight' &&
    !event.defaultPrevented &&
    outsideField(event)
  );
}

/** Alt+S: copy the chart image. `code`, not `key`: Option+S on a Mac types "ß". */
export function copiesSnapshot(event: KeyboardEvent): boolean {
  return event.altKey && !event.ctrlKey && !event.metaKey && event.code === 'KeyS';
}
