import { fireEvent, render, screen } from '@testing-library/react';

import type { Plane } from '../api/plane.ts';
import { PhasePlane } from './PhasePlane.tsx';
import { PlaneNotes } from './PlanePanel.tsx';

const axis = (label: string, values: (number | null)[], lines: number[] = []) => ({
  label,
  kind: 'number' as const,
  values,
  lo: 0,
  hi: 100,
  lines,
});

const PLANE: Plane = {
  symbol: 'AAPL',
  interval: '1D',
  adjusted: true,
  extended: false,
  time: ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'],
  quantities: ['rsi(14)', 'adx(14)'],
  x: axis('rsi(14)', [null, 20, 30, 50, 60], [40]),
  y: axis('adx(14)', [10, 20, 30, 40, 50]),
  met: '-1100',
  region: [[0, 40, 0, 100]],
  held: [],
  fixed: [],
};

const draw = (plane: Plane, trail: 10 | 30 = 10) =>
  render(<PhasePlane plane={plane} trail={trail} decimals={2} zone="UTC" title="AAPL, 1D bars" />);
const circles = (box: HTMLElement) => [...box.querySelectorAll('[data-points] circle')];

describe('PhasePlane (LK10)', () => {
  it('places each defined bar, a true one filled, and joins the last ones', () => {
    const { container } = draw(PLANE);
    expect(circles(container).map((c) => c.getAttribute('r'))).toEqual([
      '3.5',
      '3.5',
      '2.5',
      '2.5',
    ]);
    // No line from the bar in its warm-up.
    expect(container.querySelectorAll('[data-trail] line')).toHaveLength(3);
    expect(container.querySelectorAll('[data-region] rect')).toHaveLength(1);
    // The region ends on the threshold's line.
    const [area, line] = [
      container.querySelector('[data-region] rect'),
      container.querySelector('line[x1][stroke-dasharray], line[class*="line"]'),
    ];
    const end = Number(area?.getAttribute('x')) + Number(area?.getAttribute('width'));
    expect(end).toBeCloseTo(Number(line?.getAttribute('x1')), 6);
  });

  it('draws and says an undecided bar apart from one that is not true (LK16)', () => {
    const { container, rerender } = draw({ ...PLANE, met: '-1-0-' });
    const broken = () => container.querySelectorAll('[data-points] [class*="undecided"]').length;
    expect(broken()).toBe(2);
    expect(container).toHaveTextContent('adx(14) 50.00 · undecided');
    // Two numbers with no condition have no verdict at all.
    const plane = { ...PLANE, met: '-----', region: null };
    rerender(<PhasePlane plane={plane} trail={10} decimals={2} zone="UTC" title="AAPL" />);
    expect(broken()).toBe(0);
    expect(container).not.toHaveTextContent('undecided');
  });

  it('reads the last bar, or the one nearest to the pointer', () => {
    const { container } = draw(PLANE);
    expect(container).toHaveTextContent('rsi(14) 60.00 · adx(14) 50.00 · not true');
    const second = circles(container)[1];
    const box = container.querySelector('[data-pointer]');
    if (second === undefined || box === null) throw new Error('not drawn');
    // jsdom lays nothing out: the plot's box is at 0, 0.
    fireEvent.pointerMove(box, {
      clientX: Number(second.getAttribute('cx')) - Number(box.getAttribute('x')),
      clientY: Number(second.getAttribute('cy')) - Number(box.getAttribute('y')) + 3,
    });
    expect(container).toHaveTextContent('rsi(14) 30.00 · adx(14) 30.00 · true');
    fireEvent.pointerLeave(box);
    expect(container).toHaveTextContent('rsi(14) 60.00');
  });

  it('draws no head when the last bar has no value', () => {
    const { container } = draw({ ...PLANE, x: axis('rsi(14)', [1, 2, 3, 4, null]) });
    expect(container.querySelector('[data-last]')).toBeNull();
    expect(container).toHaveTextContent('rsi(14) — · adx(14) 50.00');
  });
});

describe('PlaneNotes (LK10)', () => {
  const notes = (plane: Partial<Plane>) =>
    render(<PlaneNotes plane={{ ...PLANE, ...plane }} decimals={2} />).container;

  it('counts the true bars among the decided ones', () => {
    expect(notes({})).toHaveTextContent('Not true on the last bar. True on 2 of 4 bars (filled).');
  });

  it('names what is held, what blocks and what is fixed', () => {
    const box = notes({
      region: [],
      held: [
        { label: 'close < 90', met: false, blocks: true },
        { label: 'held(close > open, 2)', met: null, blocks: false },
      ],
      fixed: [{ label: 'sma(5)', value: 101.5, kind: 'price' }],
    });
    expect(box).toHaveTextContent(
      'a condition below, held as it is on the last bar, blocks the rule',
    );
    const [first, second] = screen.getAllByRole('listitem');
    expect(first).toHaveTextContent('✗ falseclose < 90blocks');
    expect(second).toHaveTextContent('undecidedheld(close > open, 2)');
    expect(second).not.toHaveTextContent('blocks');
    expect(box).toHaveTextContent('Kept at the last bar’s value: sma(5) 101.50.');
  });

  it('says when no value or no single condition opens an empty region', () => {
    expect(notes({ region: [] })).toHaveTextContent('no value of these two numbers');
    const held = [{ label: 'a > 1', met: false, blocks: false }];
    expect(notes({ region: [], held })).toHaveTextContent('hold the rule back together');
    expect(notes({ region: null })).toBeEmptyDOMElement();
  });
});
