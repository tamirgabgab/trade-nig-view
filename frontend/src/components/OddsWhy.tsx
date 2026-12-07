import styles from './ForecastPanel.module.css';
import { format, formatPrice } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import { inputText, mapText, type OddsExplain, shownValue, SOURCES, starText } from './whyView.ts';

const r = (x: number) => format(x, 'ratio');
const p = (x: number) => format(x, 'fraction');

/**
 * The Odds tab's "why" card (DT12, ADR 0132): each source's term of the stacked log-odds, the
 * sum, the calibration step and the break-even; then what would change the decision, one input
 * at a time and the last bar's close and range. Read only: every number is the backend's.
 */
export function OddsWhy({ e, decimals }: { e: OddsExplain; decimals: number }) {
  const [close, range] = [
    e.searches.find((s) => s.what === 'close'),
    e.searches.find((s) => s.what === 'range'),
  ];
  return (
    <>
      <section className={styles.section} aria-label="Why this probability">
        <h3 className={styles.heading}>Why this probability</h3>
        <div className={styles.scroll}>
          <table className={styles.table} aria-label="Odds terms">
            <thead>
              <tr>
                <th scope="col">Input</th>
                <th scope="col">Now</th>
                <th scope="col">Standardised x</th>
                <th scope="col">Weight β</th>
                <th scope="col">β · x</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Intercept</th>
                <td>—</td>
                <td>—</td>
                <td>—</td>
                <td data-digits>{r(e.intercept)}</td>
              </tr>
              {e.terms.map((t) => (
                <tr key={`${t.source}-${t.column}`}>
                  <th scope="row">
                    {SOURCES[t.source]}: {t.column}
                  </th>
                  <td>{t.value === null ? 'Unknown' : shownValue(t.value, t.shown)}</td>
                  <td data-digits>{r(t.x)}</td>
                  <td data-digits>{r(t.beta)}</td>
                  <td data-digits>{r(t.term)}</td>
                </tr>
              ))}
              {e.flags.map((f) => (
                <tr key={`${f.source}-flag`}>
                  <th scope="row">{SOURCES[f.source]}: unknown now</th>
                  <td>{f.unknown ? 'Yes' : 'No'}</td>
                  <td>—</td>
                  <td data-digits>{r(f.gamma)}</td>
                  <td data-digits>{r(f.term)}</td>
                </tr>
              ))}
              <tr>
                <th scope="row">Log-odds, the sum</th>
                <td>—</td>
                <td>—</td>
                <td>—</td>
                <td data-digits>{r(e.log_odds)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className={styles.note}>
          A weight of 0 or a source left out has no row: the Sources table says why. Each term is
          rounded on screen and the sum is of the full numbers, so the rows may miss it by a digit.
        </p>
        <p className={styles.summary}>
          sigmoid({r(e.log_odds)}) = {p(e.p_raw)} before the calibration; {mapText(e.calibration)}{' '}
          gives {p(e.p)}, against the break-even {p(e.threshold)}:{' '}
          {e.reaches ? 'it reaches it' : 'it falls short'}.
        </p>
      </section>
      <section className={styles.section} aria-label="What would change it">
        <h3 className={styles.heading}>What would change the decision</h3>
        <p className={styles.note}>The log-odds at which p meets the break-even: {starText(e)}.</p>
        {e.inputs.length > 0 && (
          <div className={styles.scroll}>
            <table className={styles.table} aria-label="Odds inputs">
              <thead>
                <tr>
                  <th scope="col">Input, the rest held</th>
                  <th scope="col">Now</th>
                  <th scope="col">p meets the break-even</th>
                </tr>
              </thead>
              <tbody>
                {e.inputs.map((i) => (
                  <tr key={`${i.source}-${i.column}`}>
                    <th scope="row">
                      {SOURCES[i.source]}: {i.column}
                    </th>
                    <td>{i.value === null ? 'Unknown' : shownValue(i.value, i.shown)}</td>
                    <td>{inputText(i, p)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <table className={styles.table} aria-label="Odds searches">
          <thead>
            <tr>
              <th scope="col">The last bar</th>
              <th scope="col">Searched</th>
              <th scope="col">Lower</th>
              <th scope="col">Higher</th>
            </tr>
          </thead>
          <tbody>
            {close !== undefined && (
              <tr>
                <th scope="row">Close, now {formatPrice(close.value, decimals)}</th>
                <td>
                  {formatPrice(close.low, decimals)} to {formatPrice(close.high, decimals)}, to a
                  tick
                </td>
                <td>{flipText(close.below, (x) => formatPrice(x, decimals))}</td>
                <td>{flipText(close.above, (x) => formatPrice(x, decimals))}</td>
              </tr>
            )}
            {range !== undefined && (
              <tr>
                <th scope="row">Wicks times k, now {r(range.value)}</th>
                <td>
                  {r(range.low)} to {r(range.high)}, to {r(range.tolerance)}
                </td>
                <td>{flipText(range.below, r)}</td>
                <td>{flipText(range.above, r)}</td>
              </tr>
            )}
          </tbody>
        </table>
        <p className={styles.note}>
          {[...new Set(e.searches.flatMap((s) => s.notes))].join('; ')}. Each is searched alone.
          This is the model&apos;s what-if, not the market&apos;s: not a cause and not a
          recommendation (<LearnLink target="odds-why">how it is computed</LearnLink>).
        </p>
      </section>
    </>
  );
}

function flipText(f: { before: number; at: number } | null, show: (x: number) => string): string {
  return f === null ? 'None in the range' : `between ${show(f.before)} and ${show(f.at)}`;
}
