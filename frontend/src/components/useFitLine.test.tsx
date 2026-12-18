import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Kpi } from './Kpi.tsx';

/** jsdom does not lay out: each value's widths are stubbed, the text 9 px a character. */
function layout(boxWidth: number) {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(boxWidth);
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (
    this: HTMLElement,
  ) {
    // At the smaller size the text is narrower: it fits there.
    const perChar = this.dataset['fit'] === 'small' ? 6 : 9;
    return perChar * this.textContent.length;
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('useFitLine (UT1)', () => {
  it('leaves a value that fits at its size', () => {
    layout(200);
    render(
      <dl>
        <Kpi label="Equity" value="₪1,234.00" />
      </dl>,
    );
    expect(screen.getByText('₪1,234.00')).not.toHaveAttribute('data-fit');
  });

  it('steps a value too wide for its box down one size, measured at its own size each time', () => {
    layout(100);
    const { rerender } = render(
      <dl>
        <Kpi label="Since start" value="+₪665,803.54" />
      </dl>,
    );
    // 12 characters × 9 px = 108 > 100: small, and it stays small on a render (no swing).
    expect(screen.getByText('+₪665,803.54')).toHaveAttribute('data-fit', 'small');
    rerender(
      <dl>
        <Kpi label="Since start" value="+₪665,803.54" />
      </dl>,
    );
    expect(screen.getByText('+₪665,803.54')).toHaveAttribute('data-fit', 'small');
    // A shorter value back at its own size.
    rerender(
      <dl>
        <Kpi label="Since start" value="+₪5.00" />
      </dl>,
    );
    expect(screen.getByText('+₪5.00')).not.toHaveAttribute('data-fit');
  });
});
