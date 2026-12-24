import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { Strategy } from '../api/strategies.ts';
import { emptySide, toStrategy } from './ruleDraft.ts';
import { SizingEditor } from './SizingEditor.tsx';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import { costsText, sizingText } from './strategyText.ts';

const BASE: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };
const STOP = { on_opposite: true, atr_length: 14, stop: { kind: 'percent' as const, value: 5 } };

describe('SizingEditor', () => {
  it('marks its units and its money as amounts, a percent not (QW5)', () => {
    const at = (kind: 'units' | 'money' | 'equity') => (
      <SizingEditor
        strategy={{ ...BASE, sizing: { kind, value: 50, var_cap: null, forecast: 'har' } }}
        onChange={vi.fn()}
      />
    );
    const { rerender } = render(at('units'));
    expect(screen.getByRole('spinbutton', { name: 'Units' })).toHaveAttribute('data-amount');
    rerender(at('money'));
    expect(screen.getByRole('spinbutton', { name: 'Money' })).toHaveAttribute('data-amount');
    rerender(at('equity'));
    expect(screen.getByRole('spinbutton', { name: '% of the equity' })).not.toHaveAttribute(
      'data-amount',
    );
  });

  it('sets a kind with its starting value, a value and a VaR cap', async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<SizingEditor strategy={BASE} onChange={onChange} />);
    await user.selectOptions(screen.getByLabelText('Position size'), 'volatility');
    expect(onChange).toHaveBeenLastCalledWith({
      ...BASE,
      sizing: { kind: 'volatility', value: 15, var_cap: null, forecast: 'har' },
    });
    const sized: Strategy = {
      ...BASE,
      sizing: { kind: 'money', value: 10_000, var_cap: null, forecast: 'har' },
    };
    rerender(<SizingEditor strategy={sized} onChange={onChange} />);
    const money = screen.getByRole('spinbutton', { name: 'Money' });
    await user.clear(money);
    await user.type(money, '25000{Enter}');
    expect(onChange).toHaveBeenLastCalledWith({
      ...sized,
      sizing: { ...sized.sizing, value: 25_000 },
    });
    await user.click(screen.getByRole('checkbox', { name: 'Cap the one-bar 99% VaR' }));
    expect(onChange).toHaveBeenLastCalledWith({
      ...sized,
      sizing: { ...sized.sizing, var_cap: 2 },
    });
  });

  it('offers the forecast of a volatility target, and drops it with another kind', async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<SizingEditor strategy={BASE} onChange={onChange} />);
    expect(screen.queryByLabelText('Volatility forecast')).not.toBeInTheDocument();
    const sized: Strategy = {
      ...BASE,
      sizing: { kind: 'volatility', value: 15, var_cap: null, forecast: 'har' },
    };
    rerender(<SizingEditor strategy={sized} onChange={onChange} />);
    await user.selectOptions(screen.getByLabelText('Volatility forecast'), 'har_rv');
    const realized = { kind: 'volatility', value: 15, var_cap: null, forecast: 'har_rv' } as const;
    expect(onChange).toHaveBeenLastCalledWith({ ...sized, sizing: realized });
    expect(sizingText(realized)).toBe(
      'a size for 15% volatility a year (the HAR-RV forecast from the 5m bars)',
    );
    rerender(<SizingEditor strategy={{ ...sized, sizing: realized }} onChange={onChange} />);
    await user.selectOptions(screen.getByLabelText('Position size'), 'units');
    expect(onChange).toHaveBeenLastCalledWith({
      ...sized,
      sizing: { kind: 'units', value: 100, var_cap: null, forecast: 'har' },
    });
  });

  it('offers a fixed risk only with a stop', () => {
    const { rerender } = render(<SizingEditor strategy={BASE} onChange={vi.fn()} />);
    expect(
      screen.getByRole('option', { name: /Fixed risk at the stop \(needs a stop\)/ }),
    ).toBeDisabled();
    rerender(<SizingEditor strategy={{ ...BASE, exits: STOP }} onChange={vi.fn()} />);
    expect(screen.getByRole('option', { name: 'Fixed risk at the stop' })).toBeEnabled();
  });
});

describe('sizingText', () => {
  it('says how much each entry trades', () => {
    expect(sizingText(undefined)).toBe('all of the equity');
    expect(sizingText({ kind: 'equity', value: 25, var_cap: null, forecast: 'har' })).toBe(
      '25% of the equity',
    );
    expect(sizingText({ kind: 'risk', value: 1, var_cap: 2, forecast: 'har' })).toBe(
      'the size that loses 1% of the equity at the stop, its one-bar 99% VaR at most 2% of the equity',
    );
  });
});

describe('costsText', () => {
  it('names the commission and every other cost that is set', () => {
    expect(costsText(DEFAULT_COSTS)).toBe('0.05% a fill');
    expect(costsText({ ...DEFAULT_COSTS, slippage_bps: 5, borrow_pct: 3 })).toBe(
      '0.05% a fill, 5 bps slippage, 3% a year to borrow',
    );
  });
});

describe('toStrategy', () => {
  it('keeps the sizing when the rules are edited', () => {
    const sizing = { kind: 'units' as const, value: 30, var_cap: null, forecast: 'har' as const };
    const s = toStrategy(
      { profile: 'position', description: '', sizing },
      emptySide(),
      emptySide(),
      [],
    );
    expect(s.sizing).toEqual(sizing);
  });
});
