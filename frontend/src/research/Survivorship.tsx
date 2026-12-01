import { LearnLink } from '../components/LearnLink.tsx';
import styles from './Research.module.css';

/**
 * The warning every view of members carries (E3, ADR 0068): the stocks of each sector were chosen
 * in 2026, so their past looks better than the sector's was; the sector ETFs are the cleaner
 * series, and `onEtfs` goes to them.
 */
export function Survivorship({ onEtfs }: { onEtfs?: (() => void) | undefined }) {
  return (
    <p className={styles.warning} role="note">
      <strong>Survivorship:</strong> these members are the leading stocks of 2026. A stock that led
      its sector in 2026 mostly rose to get there, so over past years this view looks better than
      the sector was. The sector ETFs held whatever the index held at the time
      {onEtfs !== undefined && (
        <>
          :{' '}
          <button type="button" className={styles.inline} onClick={onEtfs}>
            see the sectors by their ETFs
          </button>
        </>
      )}
      . More in <LearnLink target="market-breadth#limits">Market breadth</LearnLink>.
    </p>
  );
}
