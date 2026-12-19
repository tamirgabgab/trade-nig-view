import { useUiStore } from '../store/uiStore.ts';
import { screenContext } from './screenContext.ts';

describe("The chat's screen context", () => {
  it('names only the view on the real portfolio, no holding (XY12: the ledger is private)', () => {
    useUiStore.setState({ view: 'portfolio', pageTabs: {} });
    expect(screenContext()).toEqual({ view: 'portfolio', tab: null });
  });
});
