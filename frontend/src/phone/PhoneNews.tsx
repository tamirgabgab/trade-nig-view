import { Headlines } from '../components/Headlines.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useSymbolNews } from '../components/useSymbolNews.ts';
import { useChartStore } from '../store/chartStore.ts';
import styles from './Phone.module.css';

const never = () => false;

/** The headlines of the chart's symbol on the phone (PH3), to read: what came before unusual news, the
 *  next earnings' date and what was seen already are the computer's. */
export function PhoneNews() {
  const symbol = useChartStore((s) => s.symbol);
  const { news } = useSymbolNews(null);
  return (
    <div className={styles.rows}>
      <h3>{symbolName(symbol)}</h3>
      <Headlines news={news} picked={null} fresh={never} />
    </div>
  );
}
