import { screen } from '@testing-library/react';

import { useSymbols } from '../api/market.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { setSymbolNames, symbolName } from './symbolName.ts';

test('a symbol goes by its short name once the list is read; one it lacks keeps its ticker', () => {
  expect(symbolName('^GSPC')).toBe('^GSPC');
  setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
  expect(symbolName('^GSPC')).toBe('SPX');
  expect(symbolName('NOPE')).toBe('NOPE');
});

/** As App does: the root reads the symbols, a screen below it only prints a name. */
function Root() {
  useSymbols();
  return <Movers />;
}
const Movers = () => <p>First mover: {symbolName('^GSPC')}</p>;

test('a screen that never reads the symbols shows the name when the list arrives after it', async () => {
  let answer: (r: Response) => void = () => undefined;
  stubApi({
    '/api/symbols': () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  renderWithQuery(<Root />);
  expect(await screen.findByText('First mover: ^GSPC')).toBeVisible();
  answer(
    Response.json([
      {
        symbol: '^GSPC',
        display: 'SPX',
        name: 'S&P 500',
        type: 'index',
        group: 'US',
        exchange: 'NYSE',
      },
    ]),
  );
  expect(await screen.findByText('First mover: SPX')).toBeVisible();
});
