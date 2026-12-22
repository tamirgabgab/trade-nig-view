/**
 * What is drawn behind the chart. A module with no imports: the chart and workspace stores read
 * it while they are created (from localStorage), and an import cycle through `settingsStore`
 * would otherwise leave it uninitialised in the built bundle, and the chart opened on the
 * defaults (ER5).
 */
export const BACKDROPS = [
  'solid',
  'gradient',
  'topo',
  'ghost',
  'image',
  'candles',
  'ticker',
  'aurora',
  'dots',
  'blueprint',
  'grain',
  'hatch',
  'regime',
] as const;
export type Backdrop = (typeof BACKDROPS)[number];
