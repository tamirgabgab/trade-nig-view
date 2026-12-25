import type { Today } from '../api/today.ts';

/** A trend portfolio's fill is a part bought or sold, not a trade opened or closed. */
export const fillName = ({ part, action }: Today['accounts'][number]['fills'][number]) =>
  action === 'entry' ? (part ? 'Buy' : 'Entry') : part ? 'Sell' : 'Exit';
