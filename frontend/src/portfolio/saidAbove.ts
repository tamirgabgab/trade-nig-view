import { createContext } from 'react';

/** The warnings the page shows above its tabs at this moment (DP1): a tab does not say them again.
 *  None on the phone, in a dialog of the app's and where the value could not be read. */
export const SaidAbove = createContext<readonly string[]>([]);
