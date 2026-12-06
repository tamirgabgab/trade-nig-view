import { fireEvent, screen } from '@testing-library/react';

import type { Ticket } from '../api/agents.ts';
import { renderWithQuery } from '../test/render.tsx';
import { sizeBody } from '../test/sizeBody.ts';
import { TicketCheck } from './TicketCheck.tsx';

const TICKET = {
  symbol: 'AAPL',
  action: 'buy',
  close: 100,
  reference: 100,
  order: { kind: 'market', price: null },
  exits: { stop: 97, target: 106 },
} as unknown as Ticket;

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

it('checks a model’s ticket against my limits only on request, without Kelly or the ladder', async () => {
  const sent: unknown[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((_url: string, init?: RequestInit) => {
      sent.push(JSON.parse(init?.body as string));
      return Promise.resolve(json(sizeBody({ binding: 'max_loss', units: 33 })));
    }),
  );
  renderWithQuery(<TicketCheck ticket={TICKET} />);
  expect(sent).toEqual([]);
  fireEvent.click(screen.getByRole('button', { name: 'Check against my limits' }));
  expect(await screen.findByText(/My limits: 33 shares, bound by max loss a trade/)).toBeVisible();
  expect(sent[0]).toMatchObject({ symbol: 'AAPL', entry: 100, stop: 97, target: 106, model: true,
                                  immediate: true }); // prettier-ignore
  vi.unstubAllGlobals();
});

it('says why a ticket without a stop cannot be sized, and skips a close', () => {
  const bare = { ...TICKET, exits: null } as unknown as Ticket;
  renderWithQuery(<TicketCheck ticket={bare} />);
  expect(screen.getByText(/no stop or target to size by/)).toBeInTheDocument();
  const close = { ...TICKET, action: 'close' } as unknown as Ticket;
  const { container } = renderWithQuery(<TicketCheck ticket={close} />);
  expect(container).toBeEmptyDOMElement();
});
