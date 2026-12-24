import { flipStep, opensFind } from './keyTarget.ts';

/** What `flipStep` says of `key` pressed on `on` (the body: nothing has the focus). */
function step(
  key: string,
  on: Element = document.body,
  init: KeyboardEventInit = {},
  pressed: Element | null = null,
): number {
  let says = NaN;
  const listen = (event: KeyboardEvent) => {
    says = flipStep(event, pressed);
  };
  window.addEventListener('keydown', listen);
  on.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init }));
  window.removeEventListener('keydown', listen);
  return says;
}

const at = (selector: string) => document.querySelector(selector) as HTMLElement;

beforeEach(() => {
  document.body.innerHTML = `
    <main id="chart-main" tabindex="-1"></main>
    <table><tbody><tr data-symbol="AAPL" tabindex="0"><td>AAPL</td></tr></tbody></table>
    <div id="panel" style="overflow-y: auto"><p>News</p></div>
    <button>Fit</button>
    <input type="checkbox" /><textarea></textarea><select></select>`;
});
afterEach(() => {
  document.body.innerHTML = '';
});

describe('flipStep, the keys of the watchlist (FL1)', () => {
  it.each([
    ['ArrowDown', {}, 1],
    ['ArrowUp', {}, -1],
    ['Home', {}, -Infinity],
    ['End', {}, Infinity],
    [' ', {}, 1],
    [' ', { shiftKey: true }, -1],
    ['ArrowDown', { altKey: true }, 1],
    ['ArrowUp', { altKey: true }, -1],
    ['ArrowDown', { shiftKey: true }, 0],
    ['Enter', {}, 0],
    ['a', {}, 0],
  ])('on a row %j %o moves %d', (key, init, moves) => {
    expect(step(key, at('tr'), init)).toBe(moves);
  });

  it('goes on by Space from the chart and with nothing focused; the plain arrows do not', () => {
    for (const on of [document.body, at('#chart-main')]) {
      expect(step(' ', on)).toBe(1);
      expect(step(' ', on, { shiftKey: true })).toBe(-1);
      for (const key of ['ArrowDown', 'ArrowUp', 'Home', 'End']) expect(step(key, on)).toBe(0);
    }
  });

  it('leaves Space to a focused button, where Alt+↓ and Alt+↑ work', () => {
    expect(step(' ', at('button'))).toBe(0);
    expect(step('ArrowDown', at('button'), { altKey: true })).toBe(1);
    expect(step('ArrowUp', at('button'), { altKey: true })).toBe(-1);
  });

  it('leaves Space to the panel whose text was pressed last, while it has more to show', () => {
    const panel = at('#panel');
    const text = at('p');
    expect(step(' ', document.body, {}, text)).toBe(1); // it all fits: nothing to page
    // jsdom has no layout.
    Object.defineProperty(panel, 'scrollHeight', { value: 900 });
    Object.defineProperty(panel, 'clientHeight', { value: 300 });
    expect(step(' ', document.body, {}, text)).toBe(0);
    expect(step(' ', document.body, { shiftKey: true }, text)).toBe(0);
    expect(step(' ', at('tr'), {}, text)).toBe(1); // a row has the focus: the press is over
    expect(step('ArrowDown', document.body, { altKey: true }, text)).toBe(1);
    text.remove(); // e.g. a result of a closed dialog
    expect(step(' ', document.body, {}, text)).toBe(1);
    panel.style.overflowY = 'hidden';
    expect(step(' ', document.body, {}, panel)).toBe(1);
  });

  it.each(['input', 'textarea', 'select'])('is silent in a field (%s)', (field) => {
    expect(step(' ', at(field))).toBe(0);
    expect(step('ArrowDown', at(field), { altKey: true })).toBe(0);
  });

  it.each([
    [' ', { ctrlKey: true }],
    [' ', { metaKey: true }],
    [' ', { altKey: true }],
    ['ArrowDown', { ctrlKey: true }],
    ['ArrowDown', { altKey: true, shiftKey: true }],
    ['ArrowDown', { altKey: true, ctrlKey: true }],
    ['Home', { altKey: true }],
    ['End', { altKey: true }],
  ])('leaves %j with %o to the others', (key, init) => {
    expect(step(key, at('tr'), init)).toBe(0);
  });

  it('leaves a key that a control has already taken', () => {
    at('button').addEventListener('keydown', (event) => {
      event.preventDefault(); // the closed Chart type button opens its menu
    });
    expect(step('ArrowDown', at('button'), { altKey: true })).toBe(0);
  });
});

it('Ctrl+F is Find by its physical key, on a Hebrew layout too (WV1)', () => {
  const key = (init: KeyboardEventInit) => opensFind(new KeyboardEvent('keydown', init));
  expect(key({ code: 'KeyF', key: 'כ', ctrlKey: true })).toBe(true);
  expect(key({ code: 'KeyF', key: 'f', metaKey: true })).toBe(true);
  expect(key({ code: 'KeyF', key: 'f' })).toBe(false); // stars the highlighted indicator
  expect(key({ code: 'KeyF', key: 'F', ctrlKey: true, shiftKey: true })).toBe(false);
  expect(key({ code: 'KeyF', key: 'f', altKey: true })).toBe(false); // the Fib tool
});
