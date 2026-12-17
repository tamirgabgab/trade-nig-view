import { render, screen, within } from '@testing-library/react';

import type { IndicatorInfo, OutputInfo } from '../api/indicators.ts';
import { OperandPicker } from './OperandPicker.tsx';

const output = (name: string, readable = true): OutputInfo => ({
  name,
  label: name,
  plot: 'line',
  color: '#000000',
  lineWidth: 1,
  style: {},
  requires: null,
  readable,
});

const ICHIMOKU: IndicatorInfo = {
  id: 'ichimoku',
  version: 1,
  name: 'Ichimoku Cloud',
  shortName: 'Ichimoku',
  category: 'bands',
  categoryLabel: 'Bands & channels',
  overlay: true,
  params: [],
  outputs: [output('tenkan'), output('chikou', false), output('cloud_a')],
  levels: [],
  levelFill: null,
  learnSlug: 'ichimoku',
  description: '',
  intradayOnly: false,
  higherInterval: false,
};

it('does not offer an output that rules cannot read (the lagging span)', () => {
  render(
    <OperandPicker
      value={{ kind: 'price', price: 'close' }}
      onChange={() => undefined}
      indicators={[ICHIMOKU]}
      intervals={[]}
      allowNumber
      label="Left"
    />,
  );
  const options = within(screen.getByRole('combobox', { name: 'Left' }))
    .getAllByRole('option')
    .map((o) => o.getAttribute('value'));
  expect(options).toContain('ind:ichimoku:tenkan');
  expect(options).toContain('ind:ichimoku:cloud_a');
  expect(options).not.toContain('ind:ichimoku:chikou');
});
