import { sectorColour } from '../components/sectorColour.ts';
import styles from './Research.module.css';

/** The 8 px dot of a sector's colour, beside its name (G0); the name carries the meaning. */
export function SectorDot({ sector }: { sector: string | null | undefined }) {
  return (
    <span className={styles.dot} style={{ background: sectorColour(sector) }} aria-hidden="true" />
  );
}
