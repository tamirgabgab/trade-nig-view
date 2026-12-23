import { expect, it } from 'vitest';

import { trialsText } from './evaluationText.ts';
import { setSymbolNames } from './symbolName.ts';

it('counts the trials on the symbol by its short name (FL1)', () => {
  setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
  expect(trialsText(3, null, '^GSPC')).toBe(
    '3 configurations of these rules tried on SPX; no Deflated Sharpe (no returns to judge).',
  );
});
