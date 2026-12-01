import css from '../styles/tokens.css?raw';
import { sectorColour } from './sectorColour.ts';

describe('sectorColour', () => {
  it('gives each GICS sector its own token, in the universe order', () => {
    expect(sectorColour('Information Technology')).toBe('var(--color-sector-1)');
    expect(sectorColour('Real Estate')).toBe('var(--color-sector-11)');
  });

  it('gives another market group the twelfth and no sector the muted grey', () => {
    expect(sectorColour('Tel Aviv 35')).toBe('var(--color-sector-12)');
    expect(sectorColour(null)).toBe('var(--color-text-muted)');
    expect(sectorColour('No sector')).toBe('var(--color-text-muted)');
  });

  it('names only tokens that exist', () => {
    for (let i = 1; i <= 12; i++) expect(css).toContain(`--color-sector-${String(i)}:`);
  });
});
