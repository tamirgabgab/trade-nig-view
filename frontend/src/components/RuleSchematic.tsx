import { useState } from 'react';

import type { Schematic as Drawn } from '../api/schematic.ts';
import forecast from './ForecastPanel.module.css';
import { RuleText } from './RuleText.tsx';
import { Schematic } from './Schematic.tsx';
import styles from './SchematicPanel.module.css';
import { inWords, valueOf } from './schematicText.ts';
import { symbolName } from './symbolName.ts';
import { useFolds } from './useFolds.ts';

/** The drawing, its marked block's value in words and the rule's text. */
export function RuleSchematic({
  drawn,
  at,
  decimals,
  symbol,
}: {
  drawn: Drawn;
  at: number | undefined;
  decimals: number;
  symbol: string;
}) {
  const { blocks, root, lines } = drawn;
  const folds = useFolds(blocks, root);
  const [selected, setSelected] = useState<number | null>(null);
  const block = selected === null ? undefined : blocks[selected];
  return (
    <>
      <Schematic
        blocks={blocks}
        root={root}
        folds={folds}
        at={at}
        decimals={decimals}
        selected={selected}
        onSelect={setSelected}
        label={`Schematic on ${symbolName(symbol)}`}
      />
      <p className={forecast.note}>
        1 and green: true. 0: not true. x and dashed: undecided, as a value it needs is missing.
      </p>
      <p className={styles.readout} aria-live="polite">
        {block === undefined ? (
          'Click a block, or a part of the text, to see which is which.'
        ) : (
          <>
            <code>{block.text}</code> {inWords(valueOf(block, at, decimals))}
          </>
        )}
      </p>
      <RuleText
        lines={lines}
        blocks={blocks}
        shown={folds.shown}
        selected={selected}
        onSelect={setSelected}
      />
    </>
  );
}
