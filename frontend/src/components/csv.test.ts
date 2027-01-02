import { useUiStore } from '../store/uiStore.ts';
import { csvFileName, csvTime, downloadCsv, toCsv, toTsv } from './csv.ts';
import { setAmountsHidden } from './formatNumber.ts';

const blobs = vi.hoisted(() => [] as Blob[]);
vi.mock('./downloadBlob.ts', () => ({ downloadBlob: (blob: Blob) => blobs.push(blob) }));

describe('downloadCsv', () => {
  it('keeps the full numbers while the screen hides them, and says so (QW5)', async () => {
    const table = { headers: ['value'], rows: [[1234.5]] };
    downloadCsv(table, 'a.csv');
    expect(useUiStore.getState().toast).toBeNull();
    setAmountsHidden(true);
    downloadCsv(table, 'a.csv');
    setAmountsHidden(false);
    expect(await blobs.at(-1)?.text()).toContain('1234.5');
    expect(useUiStore.getState().toast?.message).toContain('full numbers');
  });
});

describe('toCsv', () => {
  it('writes raw numbers and ISO dates, a row a line, for Excel', () => {
    const csv = toCsv(
      ['date', 'amount', 'note'],
      [
        ['2020-01-15', 1234.5, 'first'],
        ['2020-02-15', -62.25, null],
      ],
    );
    // A byte-order mark so Excel reads UTF-8, and CRLF line ends.
    expect(csv).toBe('\uFEFFdate,amount,note\r\n2020-01-15,1234.5,first\r\n2020-02-15,-62.25,\r\n');
  });

  it('quotes what would break a cell', () => {
    const csv = toCsv(['name'], [['a,b'], ['say "hi"'], ['two\nlines'], [' plain ']]);
    expect(csv.split('\r\n').slice(1, 5)).toEqual([
      '"a,b"',
      '"say ""hi"""',
      '"two\nlines"',
      ' plain ',
    ]);
  });

  it('never lets a cell start a formula', () => {
    // A cell that starts with =, +, - or @ would run in a spreadsheet: text gets an apostrophe.
    expect(toCsv(['x'], [['=1+1'], ['@cmd'], [-5], ['-5 as text']])).toBe(
      "\uFEFFx\r\n'=1+1\r\n'@cmd\r\n-5\r\n'-5 as text\r\n",
    );
  });
});

describe('toCsv for the exports (LP10)', () => {
  it('writes every number at full precision, so it reads back as the same number', () => {
    const values = [0.1 + 0.2, 1 / 3, 123456.78901234567, -2.5e-12, 1e21, Number.MIN_VALUE];
    const cells = toCsv(
      ['x'],
      values.map((v) => [v]),
    )
      .split('\r\n')
      .slice(1, -1);
    expect(cells.map(Number)).toEqual(values);
  });

  it('leaves a missing value empty: null, NaN and the infinities', () => {
    expect(toCsv(['a', 'b', 'c', 'd'], [[null, NaN, Infinity, -Infinity]])).toBe(
      '﻿a,b,c,d\r\n,,,\r\n',
    );
  });

  it('writes a yes or no as true or false', () => {
    expect(toCsv(['open'], [[true], [false]])).toBe('﻿open\r\ntrue\r\nfalse\r\n');
  });
});

describe('toTsv, for the clipboard (DP1)', () => {
  it('puts a tab between two cells, and no text breaks a row or starts a formula', () => {
    const rows = [
      ['=1+1', -5, null],
      ['a\tb\r\nc', 0.1 + 0.2, '2026-12-01'],
    ];
    expect(toTsv({ headers: ['x', 'y', 'z'], rows })).toBe(
      "x\ty\tz\r\n'=1+1\t-5\t\r\na b c\t0.30000000000000004\t2026-12-01",
    );
  });
});

describe('csvTime', () => {
  it('keeps a day as it is and writes a moment in ISO 8601 UTC', () => {
    expect(csvTime('2026-12-12')).toBe('2026-12-12');
    expect(csvTime(1797085800)).toBe('2026-12-12T14:30:00Z');
    expect(csvTime(1797085800.25)).toBe('2026-12-12T14:30:00.250Z');
    expect(csvTime(null)).toBeNull();
  });
});

describe('csvFileName', () => {
  it('names what and when, with characters a file cannot hold made dashes', () => {
    const today = new Date(2026, 11, 13, 1, 30); // 01:30 local: the local day, not UTC's
    expect(csvFileName(['AAPL', '1D', 'bars'], today)).toBe('AAPL_1D_bars_2026-12-13.csv');
    expect(csvFileName(['AAPL/SPY', '1h', 'trades', 'MA: 20 / 50?'], today)).toBe(
      'AAPL-SPY_1h_trades_MA-20-50_2026-12-13.csv',
    );
    expect(csvFileName(['journal', null, ''], today)).toBe('journal_2026-12-13.csv');
    expect(csvFileName(['paper', 'חשבון ראשי', 'trades'], today)).toBe(
      'paper_חשבון-ראשי_trades_2026-12-13.csv',
    );
    expect(csvFileName(['screener', '?!', 'left-out'], today)).toBe(
      'screener_left-out_2026-12-13.csv',
    );
  });
});
