import { useHindsightStore } from '../../store/hindsightStore.ts';
import own from './Hindsight.module.css';
import { CASH, paintOf } from './hindsightGraph.ts';

/** Names, each after its colour (MX3b): cash is hatched, as in the graph. */
export function HindsightNames({ names }: { names: readonly string[] }) {
  const colours = useHindsightStore((s) => s.colours);
  return names.map((name, i) => (
    <span key={name} className={own.name}>
      <i
        className={own.swatch}
        data-cash={name === CASH || undefined}
        style={{ color: paintOf(colours, name) }}
      />
      {name}
      {i < names.length - 1 && ', '}
    </span>
  ));
}
