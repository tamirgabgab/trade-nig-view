import { createContext } from 'react';

/** The names the expressions under it may read as `@name`: what a state machine remembers (LK14). */
export const RememberedNames = createContext<readonly string[]>([]);
