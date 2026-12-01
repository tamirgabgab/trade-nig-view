import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { UnitVolatilitySelect } from './UnitVolatilitySelect.tsx';

describe('UnitVolatilitySelect', () => {
  it('offers the three ways to measure a bar and reports the one chosen', async () => {
    const onChange = vi.fn();
    render(<UnitVolatilitySelect value="yang_zhang" onChange={onChange} />);
    const select = screen.getByLabelText('Volatility by');
    expect(select).toHaveValue('yang_zhang');
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      'Yang-Zhang, a month',
      'Realized (5m bars), a month',
      'HAR-RV forecast, the next day',
    ]);
    await userEvent.setup().selectOptions(select, 'har_rv');
    expect(onChange).toHaveBeenCalledWith('har_rv');
  });
});
