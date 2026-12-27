import { Button } from '../../components/Button.tsx';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import own from './Hindsight.module.css';
import { HindsightNames } from './HindsightName.tsx';
import { CASH } from './hindsightGraph.ts';

/** The graph's key (MX3b): its lines, and every name with its colour, which the user can change.
 *  The names past the twelfth have none of their own. */
export function HindsightLegend({
  lines,
  names,
}: {
  lines: readonly { name: string; key: string | undefined }[];
  names: readonly string[];
}) {
  const { colours, colour, unpaint } = useHindsightStore();
  const stocks = names.filter((name) => name !== CASH);
  const painted = stocks.filter((name) => colours[name] !== undefined);
  const others = stocks.filter((name) => colours[name] === undefined);
  const css = getComputedStyle(document.documentElement);
  /** The picker opens at the colour shown: it takes a hex only. */
  const hex = (name: string) => {
    const now = colours[name] ?? '';
    return now.startsWith('#')
      ? now
      : css.getPropertyValue(`--color-series-${now}`).trim() || '#000000';
  };
  return (
    <div className={own.legend}>
      {lines.map(({ name, key }) => (
        <span key={name}>
          <svg width={22} height={8} aria-hidden>
            <path className={key} d="M0,4H22" />
          </svg>
          {name}
        </span>
      ))}
      {painted.map((name) => (
        <label key={name} title={`Change the colour of ${name}`}>
          <input
            type="color"
            aria-label={`Colour of ${name}`}
            value={hex(name)}
            onChange={(event) => {
              colour(name, event.target.value);
            }}
          />
          <HindsightNames names={[name]} />
        </label>
      ))}
      {names.includes(CASH) && (
        <span>
          <HindsightNames names={[CASH]} />
        </span>
      )}
      {others.length > 0 && (
        <span>
          <HindsightNames names={others} />
        </span>
      )}
      {stocks.some((name) => colours[name]?.startsWith('#')) && (
        <Button
          size="sm"
          onClick={() => {
            unpaint(stocks);
          }}
        >
          Reset colours
        </Button>
      )}
    </div>
  );
}
