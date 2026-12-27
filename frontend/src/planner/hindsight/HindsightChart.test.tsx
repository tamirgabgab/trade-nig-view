import { fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightResult } from '../../api/hindsight.ts';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import { HINDSIGHT } from '../../test/hindsightBody.ts';
import { HindsightBetween } from './HindsightBetween.tsx';
import { HindsightChart } from './HindsightChart.tsx';

const LINE = HINDSIGHT.line;

beforeEach(() => {
  useHindsightStore.setState({ colours: { AAPL: '1' } });
});

function chart(changes: Partial<typeof LINE> = {}) {
  const onPick = vi.fn();
  const drawn = (mark: { day: string } | null) => (
    <HindsightChart
      line={{ ...LINE, ...changes }}
      actions={HINDSIGHT.actions}
      mark={mark}
      without="No limit"
      onPick={onPick}
    />
  );
  const { rerender } = render(drawn(null));
  const svg = screen.getByRole('img', { name: /^My money over time/ });
  const mark = (day: string) => {
    rerender(drawn({ day }));
  };
  const series = (name: string) => [...svg.querySelectorAll(`[data-series="${name}"]`)];
  return { svg, series, onPick, mark };
}

describe('HindsightChart', () => {
  it('paints what was held under the line, cash hatched, and says it in words', () => {
    const { svg, series } = chart();
    expect(svg).toHaveAccessibleName(
      'My money over time: Net ₪100,000.00 on 31/12/2024, ₪60,000.00 put in. Held: AAPL, Cash',
    );
    expect(series('AAPL').map((p) => (p as SVGElement).style.fill)).toEqual([
      'var(--color-series-1)',
    ]);
    expect((series('Cash')[0] as SVGElement).style.fill).toMatch(/^url\(/);
    expect(series('Net')).toHaveLength(1);
    // The names stand on their areas: read with no colour at all.
    expect(within(svg).getByText('Cash')).toBeInTheDocument();
    expect(
      screen.getByText('31/12/2024 · Net ₪100,000.00 · Profit +₪40,000.00 · Put in ₪60,000.00', {
        exact: false,
      }),
    ).toBeVisible();
    expect(screen.getByText(/^Auto: linear/)).toBeVisible();
  });

  it('on a log scale paints the largest holding, over a strip of the shares', async () => {
    const user = userEvent.setup();
    const { series } = chart();
    expect(series('AAPL')).toHaveLength(1);
    await user.selectOptions(screen.getByLabelText('Scale'), 'Log');
    expect(series('AAPL')).toHaveLength(2);
    expect(screen.getByText(/^The area has the colour of the largest holding/)).toBeVisible();
    await user.selectOptions(screen.getByLabelText('Scale'), 'Linear');
    expect(series('AAPL')).toHaveLength(1);
  });

  it('says why a log scale is not drawn, when nothing was left on a day', async () => {
    const user = userEvent.setup();
    const { series } = chart({ net: [49_900, 0, 70_000, 97_100, 97_000, 100_000] });
    await user.selectOptions(screen.getByLabelText('Scale'), 'Log');
    expect(screen.getByText(/^Linear: on some day nothing was left/)).toBeVisible();
    expect(screen.queryByText(/The area has the colour of the largest/)).toBeNull();
    expect(series('Net')[0]?.getAttribute('d')).not.toMatch(/NaN|Infinity/);
  });

  it('draws the ways beside it only when asked, and none before a sale’s costs', async () => {
    const user = userEvent.setup();
    const { series } = chart();
    expect([series('Equal split'), series('S&P 500')].map((s) => s.length)).toEqual([0, 0]);
    await user.click(screen.getByLabelText('Equal split'));
    await user.click(screen.getByLabelText('S&P 500'));
    expect([series('Equal split'), series('S&P 500')].map((s) => s.length)).toEqual([1, 1]);
    expect(screen.getByText(/Equal split ₪80,000.00 · S&P 500 ₪70,000.00/)).toBeVisible();
    await user.selectOptions(screen.getByLabelText('The line'), 'held');
    expect(series('Equal split')).toHaveLength(0);
    expect(screen.getByLabelText('Equal split')).toBeDisabled();
    await user.selectOptions(screen.getByLabelText('The line'), 'real');
    // 100,000 over a CPI of 1.11, and what was put in over each day's own.
    expect(screen.getByText(/Net, real ₪90,090.09 · Profit \+₪30,381.35/)).toBeVisible();
  });

  it('on a log scale runs a line that reached zero along the foot, and draws the rest of it', async () => {
    const user = userEvent.setup();
    const { series } = chart({ even: [49_900, 0, 0, 75_000, 75_000, 80_000] });
    await user.click(screen.getByLabelText('Equal split'));
    await user.selectOptions(screen.getByLabelText('Scale'), 'Log');
    const d = series('Equal split')[0]?.getAttribute('d') ?? '';
    expect(d).not.toMatch(/NaN|Infinity/);
    expect(d.match(/L/g)).toHaveLength(5);
  });

  it('shows the whole graph again for a marked day out of the zoom, and only then', () => {
    const { svg, mark } = chart();
    // jsdom draws nothing and has no pointer capture: a client x is the SVG's px.
    const plot = svg as unknown as SVGSVGElement;
    plot.getBoundingClientRect = () => ({ left: 0, width: 640 }) as DOMRect;
    plot.setPointerCapture = () => undefined;
    plot.releasePointerCapture = () => undefined;
    const zoomed = () => screen.queryByRole('button', { name: /^Reset zoom/ }) !== null;
    const zoom = () => {
      fireEvent.pointerDown(svg, { button: 0, clientX: 300 });
      fireEvent.pointerMove(svg, { clientX: 620 });
      fireEvent.pointerUp(svg, { clientX: 620 });
      expect(zoomed()).toBe(true);
    };
    zoom(); // from the middle of 2022 on
    mark('2023-01-03');
    expect(zoomed()).toBe(true);
    mark('2021-01-04');
    expect(zoomed()).toBe(false);
    zoom();
    mark('2021-01-04'); // the same day, asked for again
    expect(zoomed()).toBe(false);
  });

  it('has no S&P 500 to ask for when it could not be read', () => {
    chart({ index: null });
    expect(screen.queryByLabelText('S&P 500')).toBeNull();
  });

  it('a click on a mark asks for its day', () => {
    const { svg, onPick } = chart();
    const deposit = svg.querySelector('[data-mark="deposit"]');
    if (deposit) fireEvent.click(deposit);
    expect(onPick).toHaveBeenCalledWith('2021-01-04');
  });

  it('the user’s own colour shows everywhere, until it is reset', () => {
    const { series } = chart();
    expect(screen.queryByRole('button', { name: 'Reset colours' })).toBeNull();
    fireEvent.change(screen.getByLabelText('Colour of AAPL'), { target: { value: '#ff8800' } });
    expect((series('AAPL')[0] as SVGElement).style.fill).toBe('rgb(255, 136, 0)');
    fireEvent.click(screen.getByRole('button', { name: 'Reset colours' }));
    expect((series('AAPL')[0] as SVGElement).style.fill).toBe('var(--color-series-1)');
  });
});

describe('HindsightBetween', () => {
  const rows = () =>
    within(screen.getByRole('table', { name: 'Net profit between deposits' }))
      .getAllByRole('row')
      .slice(1)
      .map((r) =>
        within(r)
          .getAllByRole('cell')
          .slice(0, 8)
          .map((c) => c.textContent),
      );
  const show = (between: Partial<HindsightResult['between']> = {}) =>
    render(
      <HindsightBetween result={{ ...HINDSIGHT, between: { ...HINDSIGHT.between, ...between } }} />,
    );

  it('a row between one deposit and the next, which add up to the whole net profit', () => {
    show();
    expect(screen.getByLabelText('By')).toHaveValue('deposits');
    expect(rows()).toEqual([
      ['04/01/2021', '03/01/2022', 'AAPL', '₪0.00', '₪50,000.00', '₪60,100.00', '+₪10,100.00', '20.20%'],
      ['03/01/2022', '31/12/2024', 'Cash, AAPL', '₪60,100.00', '₪10,000.00', '₪100,000.00', '+₪29,900.00', '42.65%'],
    ]); // prettier-ignore
    expect(screen.getByText(/All of them add up to \+₪40,000.00/)).toBeVisible();
    const bars = screen.getByRole('img', { name: /^Net profit of 2 parts/ });
    expect(bars.querySelectorAll('rect[height]:not([class*="hover"])').length).toBeGreaterThan(1);
  });

  it('with one deposit it opens by year, a loss in its colour', async () => {
    const user = userEvent.setup();
    show({ deposits: HINDSIGHT.between.deposits.slice(0, 1) });
    expect(screen.getByLabelText('By')).toHaveValue('year');
    expect(rows().map((r) => r[6])).toEqual([
      '+₪10,000.00',
      '+₪27,100.00',
      '−₪2,100.00',
      '+₪5,000.00',
    ]);
    expect(screen.getByText('−₪2,100.00')).toHaveClass(/bad/);
    await user.selectOptions(screen.getByLabelText('By'), 'Deposit');
    expect(rows()).toHaveLength(1);
  });
});
