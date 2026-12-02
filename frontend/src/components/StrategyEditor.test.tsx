import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';

import type { RulesStrategy, TraderProfile } from '../api/strategies.ts';
import { INDICATORS, renderWithQuery, stubApi } from '../test/render.tsx';
import { calendarOnly, fromStrategy, toStrategy, type Row } from './ruleDraft.ts';
import { StrategyEditor } from './StrategyEditor.tsx';
import { conditionText } from './strategyText.ts';

const CALENDAR_SPEC = {
  id: 'calendar',
  version: 1,
  name: 'Calendar',
  short_name: 'Calendar',
  category: 'structure',
  category_label: 'Structure',
  overlay: false,
  inputs: [],
  params: [
    {
      name: 'calendar',
      type: 'enum',
      default: 'auto',
      label: 'Calendar',
      min: null,
      max: null,
      step: null,
      options: ['auto', 'nyse', 'tase', 'weekdays'],
      option_labels: ['By exchange', 'NYSE', 'TASE (weekdays)', 'Monday to Friday'],
      requires: null,
    },
  ],
  outputs: ['weekday', 'day', 'month'].map((name) => ({
    name,
    label: name === 'weekday' ? 'Weekday (Mon = 1)' : name,
    plot: 'line',
    color: '#2962FF',
    line_width: 1,
    style: {},
    requires: null,
  })),
  levels: [],
  level_fill: null,
  warmup: 0,
  learn_slug: 'calendar',
  description: '',
  intraday_only: false,
};

const PROFILE: TraderProfile = {
  id: 'position',
  label: 'Position',
  description: '',
  decisionIntervals: ['1D'],
  contextIntervals: ['1W'],
  capPeriod: 'month',
  defaultMaxTrades: 10,
  overnight: true,
};

const weekday = (op: Row['op'], right: Row['right']): Row => ({
  left: {
    kind: 'indicator',
    id: 'calendar',
    params: { calendar: 'auto' },
    output: 'weekday',
    interval: null,
  },
  op,
  right,
});
const above: Row = {
  left: { kind: 'price', price: 'close' },
  op: 'gt',
  right: { kind: 'indicator', id: 'sma', params: { length: 20 }, output: 'ma', interval: null },
};
const side = (entry: Row[][], exit: Row[][] = []) => ({
  entry,
  exit,
  entryFill: 'next_open' as const,
  exitFill: 'next_open' as const,
});

describe('the rule draft', () => {
  it('numbers each indicator once and comes back the same', () => {
    const s = toStrategy(
      { profile: 'position', description: '' },
      side([[weekday('eq', { kind: 'value', value: 1 }), above]], [[above]]),
      side([[weekday('in', { kind: 'values', values: [4, 5] })]]),
      [],
    );
    expect(s.indicators).toEqual([
      { id: 'calendar', params: { calendar: 'auto' }, interval: null },
      { id: 'sma', params: { length: 20 }, interval: null },
    ]);
    expect(s.short?.entry?.[0]?.[0]?.right).toEqual({ values: [4, 5], ago: 0 });
    const back = fromStrategy(s);
    expect(back.long.entry).toEqual([[weekday('eq', { kind: 'value', value: 1 }), above]]);
    expect(back.short.entry[0]?.[0]?.right).toEqual({ kind: 'values', values: [4, 5] });
  });

  it('keeps the bars ago of a price and an indicator', () => {
    const back: Row = {
      left: { kind: 'price', price: 'close', ago: 2 },
      op: 'gt',
      right: { ...above.right, ago: 1 } as Row['right'],
    };
    const s = toStrategy({ profile: 'position', description: '' }, side([[back]]), side([]), []);
    expect(s.long?.entry?.[0]?.[0]).toMatchObject({
      left: { price: 'close', ago: 2 },
      right: { indicator: 0, ago: 1 },
    });
    expect(fromStrategy(s).long.entry).toEqual([[back]]);
  });

  it('keeps the entry order, its bases on the renumbered indicators', () => {
    // A saved breakout: a stop at the 55-bar channel's upper edge (indicator 1 of the strategy).
    const donchian = { id: 'donchian', params: { length: 55 }, interval: null };
    const order = {
      kind: 'stop' as const,
      long_at: { indicator: 1, output: 'upper', ago: 0 },
      time_in_force: 'bars' as const,
      bars: 1,
    };
    const base = {
      profile: 'position' as const,
      description: '',
      indicators: [{ id: 'sma', params: { length: 20 }, interval: null }, donchian],
      entry: order,
    };
    // The rules edited down to one on the weekday: the SMA is gone, the channel is not.
    const s = toStrategy(base, side([[weekday('eq', { kind: 'value', value: 1 })]]), side([]), []);
    expect(s.indicators?.[1]).toEqual(donchian);
    expect(s.entry).toEqual({ ...order, short_at: null });
    expect(s.indicators).toHaveLength(2); // the calendar and the channel
    expect(
      toStrategy({ profile: 'position', description: '' }, side([]), side([]), []),
    ).not.toHaveProperty('entry');
  });

  it('knows which rules are on the calendar only', () => {
    expect(calendarOnly([[weekday('eq', { kind: 'value', value: 1 })]])).toBe(true);
    expect(calendarOnly([[weekday('eq', { kind: 'value', value: 1 }), above]])).toBe(false);
    expect(calendarOnly([])).toBe(true);
  });

  it('says weekdays and months by name', () => {
    const s = toStrategy(
      { profile: 'position', description: '' },
      side([[weekday('in', { kind: 'values', values: [1, 5] })]]),
      side([]),
      [],
    );
    const c = s.long?.entry?.[0]?.[0];
    if (c === undefined) throw new Error('no condition');
    expect(conditionText(c, s.indicators ?? [])).toBe(
      'CALENDAR(auto) weekday is one of {Mon, Fri}',
    );
  });
});

function Harness({ start }: { start: RulesStrategy }) {
  const [strategy, setStrategy] = useState(start);
  return (
    <>
      <StrategyEditor strategy={strategy} profile={PROFILE} onChange={setStrategy} />
      <output data-testid="json">{JSON.stringify(strategy)}</output>
    </>
  );
}

describe('StrategyEditor', () => {
  it('builds Monday at the open to Wednesday at the close', async () => {
    stubApi({ '/api/indicators': { body: [...INDICATORS, CALENDAR_SPEC] } });
    const user = userEvent.setup();
    const start = toStrategy(
      { profile: 'position', description: '' },
      side([[above]]),
      side([]),
      [],
    );
    renderWithQuery(<Harness start={start} />);
    const json = () => JSON.parse(screen.getByTestId('json').textContent) as RulesStrategy;

    const entry = screen.getByRole('group', { name: 'Long: enter when' });
    await within(entry).findAllByRole('option', { name: 'Calendar · Weekday (Mon = 1)' });
    // A price rule fills at the next open: this bar's open is not offered.
    const fill = within(entry).getByRole('combobox', { name: 'Long: enter when fill' });
    expect(within(fill).getByRole('option', { name: "at this bar's open" })).toBeDisabled();

    await user.selectOptions(
      within(entry).getByRole('combobox', { name: /enter when 1\.1: left/ }),
      'ind:calendar:weekday',
    );
    expect(within(entry).getByRole('combobox', { name: /enter when 1\.1: value/ })).toHaveValue(
      '1',
    );
    expect(within(fill).getByRole('option', { name: "at this bar's open" })).toBeEnabled();
    await user.selectOptions(fill, 'open');

    const exit = screen.getByRole('group', { name: 'Long: exit when' });
    await user.click(within(exit).getByRole('button', { name: '+ rule' }));
    await user.selectOptions(
      within(exit).getByRole('combobox', { name: /exit when 1\.1: left/ }),
      'ind:calendar:weekday',
    );
    await user.selectOptions(
      within(exit).getByRole('combobox', { name: /exit when 1\.1: value/ }),
      'Wed',
    );
    await user.selectOptions(
      within(exit).getByRole('combobox', { name: 'Long: exit when fill' }),
      'close',
    );

    const s = json();
    expect(s.indicators).toEqual([
      { id: 'calendar', params: { calendar: 'auto' }, interval: null },
    ]);
    expect(s.long?.entry).toEqual([
      [
        {
          left: { indicator: 0, output: 'weekday', ago: 0 },
          op: 'eq',
          right: { value: 1, ago: 0 },
        },
      ],
    ]);
    expect(s.long?.exit?.[0]?.[0]?.right).toEqual({ value: 3, ago: 0 });
    expect([s.long?.entry_fill, s.long?.exit_fill]).toEqual(['open', 'close']);

    // "is one of" turns the value into a set of days.
    await user.selectOptions(
      within(entry).getByRole('combobox', { name: /enter when 1\.1: operator/ }),
      'in',
    );
    await user.click(within(entry).getByRole('button', { name: 'Tue' }));
    expect(json().long?.entry?.[0]?.[0]?.right).toEqual({ values: [1, 2], ago: 0 });
  });

  it('keeps parameters on a new output, a value for "=" and the set of a row moved up', async () => {
    stubApi({ '/api/indicators': { body: [...INDICATORS, CALENDAR_SPEC] } });
    const user = userEvent.setup();
    const day = (values: number[]): Row => ({
      left: {
        kind: 'indicator',
        id: 'calendar',
        params: { calendar: 'nyse' },
        output: 'day',
        interval: null,
      },
      op: 'in',
      right: { kind: 'values', values },
    });
    const start = toStrategy(
      { profile: 'position', description: '' },
      side([[day([5]), day([20, 21])]]),
      side([]),
      [],
    );
    renderWithQuery(<Harness start={start} />);
    const json = () => JSON.parse(screen.getByTestId('json').textContent) as RulesStrategy;
    const entry = screen.getByRole('group', { name: 'Long: enter when' });
    await within(entry).findAllByRole('option', { name: 'Calendar · Weekday (Mon = 1)' });

    // The second row moves up: its own set shows, not the first row's.
    await user.click(within(entry).getByRole('button', { name: 'Remove Long: enter when 1.1' }));
    expect(within(entry).getByRole('textbox', { name: /1\.1: values/ })).toHaveValue('20, 21');

    // Another output of the same indicator keeps its parameters.
    const row = within(entry).getByRole('group', { name: 'Long: enter when 1.1' });
    await user.selectOptions(within(row).getByRole('combobox', { name: /: left$/ }), [
      'ind:calendar:month',
    ]);
    expect(json().indicators).toEqual([
      { id: 'calendar', params: { calendar: 'nyse' }, interval: null },
    ]);
    const [leftAgo] = within(row).getAllByRole('spinbutton', { name: 'bars ago' });
    if (leftAgo === undefined) throw new Error('no bars ago');
    await user.type(leftAgo, '1{Enter}');
    expect(json().long?.entry?.[0]?.[0]?.left).toEqual({ indicator: 0, output: 'month', ago: 1 });

    // A month compared with an indicator, then "=": the right side becomes a month again.
    await user.selectOptions(within(row).getByRole('combobox', { name: /: operator$/ }), 'gt');
    await user.selectOptions(within(row).getByRole('combobox', { name: /: right$/ }), [
      'ind:calendar:day',
    ]);
    await user.selectOptions(within(row).getByRole('combobox', { name: /: operator$/ }), 'eq');
    expect(json().long?.entry?.[0]?.[0]?.right).toEqual({ value: 1, ago: 0 });
  });
});
