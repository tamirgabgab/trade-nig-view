import { TOOL_SHORTCUTS } from './drawingTools.ts';

interface Shortcut {
  keys: string[];
  action: string;
}

/**
 * Every keyboard shortcut of the app, by section: the `?` dialog lists them, and the user guide's
 * table (docs/guide/reference.md) is checked against them (shortcuts.test.ts).
 */
export const SHORTCUT_SECTIONS: { title: string; shortcuts: Shortcut[] }[] = [
  {
    title: 'Every view',
    shortcuts: [
      {
        keys: ['Ctrl+K'],
        action:
          'Open the command palette (symbols, actions, settings, what you saved, a calculator)',
      },
      { keys: ['Ctrl+/'], action: 'Open or close the Claude chat' },
      { keys: ['?'], action: 'Show keyboard shortcuts' },
      {
        keys: ['Alt+Shift+1–9', 'Alt+Shift+0'],
        action:
          'Go to Chart, Markets, Sectors, Planner, Agents, the Calendar, the Screener, the Watch board, the Portfolio or (0) Today',
      },
      { keys: ['Alt+←'], action: 'Back: the place before, or close the open dialog' },
      { keys: ['Alt+Q'], action: 'Quick look at the focused row’s symbol, or close it' },
      { keys: ['Alt+Shift+M'], action: 'Hide or show your amounts' },
      {
        keys: ['Alt+click'],
        action: 'Where a number comes from (with Alt held, the pointer shows a number that has it)',
      },
      { keys: ['Alt+W'], action: 'Explain mode: each number with an explanation is a button' },
      { keys: ['Ctrl+S'], action: 'Save the layout' },
      {
        keys: ['Ctrl+Enter'],
        action:
          'Run, in a field of the Planner’s Market, Apartment, Compare or Withdraw, or of Strategy’s Build or Backtest',
      },
      { keys: ['Esc'], action: 'Close a dialog, panel or menu' },
    ],
  },
  {
    title: 'Chart',
    shortcuts: [
      { keys: ['A–Z'], action: 'Search a symbol (start typing a ticker)' },
      { keys: ['Space', 'Alt+↓'], action: 'Next symbol of the watchlist' },
      { keys: ['Shift+Space', 'Alt+↑'], action: 'Previous symbol of the watchlist' },
      { keys: [','], action: 'Type an interval: 15, 4h, D, W or M, then Enter' },
      { keys: ['/'], action: 'Add an indicator' },
      { keys: ['F'], action: 'Star the highlighted indicator (in the indicators list)' },
      { keys: ['Alt+S'], action: 'Copy the chart image' },
      { keys: ['Alt+R'], action: 'Reset the chart view' },
      { keys: ['Alt+1–4'], action: 'Make chart 1 to 4 of the grid the active one' },
      { keys: ['Alt+A'], action: 'Create an alert' },
      {
        keys: ['Ctrl+F'],
        action: 'Find where a condition became true on the chart; Enter and Shift+Enter move',
      },
      { keys: ['Shift+→'], action: 'Next bar in a bar replay' },
      { keys: ['Ctrl+Z'], action: 'Undo the last chart change' },
      { keys: ['Ctrl+Y', 'Ctrl+Shift+Z'], action: 'Redo' },
    ],
  },
  {
    title: 'Lists and menus',
    shortcuts: [
      { keys: ['↑', '↓'], action: 'Move the selection' },
      { keys: ['Enter'], action: 'Pick the selected item' },
      { keys: ['Tab'], action: 'Move to the next control' },
      {
        keys: ['Ctrl+click', 'Ctrl+Space'],
        action: 'Pick a row for one action on several symbols (Ctrl+Space in the watchlist)',
      },
      { keys: ['Shift+click'], action: 'Pick the rows from the last one picked to this' },
    ],
  },
  {
    title: 'Tabs',
    shortcuts: [
      { keys: ['←', '→'], action: 'The previous or next tab' },
      { keys: ['Home', 'End'], action: 'The first or last tab' },
    ],
  },
  {
    title: 'Toolbars',
    shortcuts: [
      { keys: ['↑', '↓'], action: "Move along the drawing toolbar or the sidebar's icons" },
      { keys: ['Home', 'End'], action: 'Their first or last button' },
      { keys: ['→'], action: "Open a drawing tool group's list" },
    ],
  },
  {
    title: 'Drawing',
    shortcuts: [
      ...TOOL_SHORTCUTS.map((t) => ({ keys: [t.shortcut ?? ''], action: t.label })),
      { keys: ['Shift'], action: 'Keep a line at 45 degrees while drawing' },
      { keys: ['Del'], action: 'Delete the selected drawing' },
      { keys: ['Alt+Shift+H'], action: 'Hide or show all drawings' },
    ],
  },
];
