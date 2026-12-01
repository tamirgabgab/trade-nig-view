/** The GICS sectors in the universe's order: the order of the --color-sector-* tokens (G0). */
const GICS = [
  'Information Technology',
  'Communication Services',
  'Consumer Discretionary',
  'Financials',
  'Health Care',
  'Industrials',
  'Consumer Staples',
  'Energy',
  'Utilities',
  'Materials',
  'Real Estate',
];

/** The backend's group of the symbols with no sector (app.api.sectors.NO_SECTOR). */
const NO_SECTOR = 'No sector';

/**
 * A sector's colour, the same wherever it is drawn (G0): a GICS sector takes its own token, any
 * other group (the Tel Aviv shares) the twelfth, and no sector the market's muted grey. A colour
 * names nothing by itself: every mark that wears one is labelled.
 */
export function sectorColour(sector: string | null | undefined): string {
  if (!sector || sector === NO_SECTOR) return 'var(--color-text-muted)';
  const index = GICS.indexOf(sector);
  return `var(--color-sector-${String(index < 0 ? GICS.length + 1 : index + 1)})`;
}
