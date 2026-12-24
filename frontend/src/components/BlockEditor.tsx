import type { Block, SchematicEdit } from '../api/schematic.ts';
import styles from './BlockEditor.module.css';
import { BlockParam } from './BlockParam.tsx';
import { Button } from './Button.tsx';
import { isEmpty } from './schematicLayout.ts';

/**
 * The marked block of an edited drawing (LK13): what it can be changed to, its inputs and its
 * parameters, each in the text's order. All that the mouse does in the drawing is here from the
 * keyboard.
 */
export function BlockEditor({
  id,
  blocks,
  settled,
  onPin,
  onEdit,
}: {
  id: number;
  blocks: readonly Block[];
  /** The drawing is of the last change: none is on its way. */
  settled: boolean;
  /** Open an input's list. */
  onPin: (pin: number) => void;
  /** Whether it was made. */
  onEdit: (edit: SchematicEdit) => Promise<boolean>;
}) {
  const block = blocks[id];
  if (block === undefined) return null;
  const { edit, op, pins, text } = block;
  if (edit == null)
    return (
      <p className={styles.note}>
        <code>{text}</code> is a part of a saved expression. Write that one out to change it.
      </p>
    );
  const saved = op.startsWith('$');
  const result = op === 'result';
  const more = edit.more.map((pin, i) => ({ pin, at: pins.length + i }));
  const inputs = pins.filter((p) => p.read);
  const all = [...pins.map((pin, at) => ({ pin, at })), ...more];
  /** A parameter's field goes with its name: a value given to one that was left out moves it. */
  const keyOf = ({ role, read }: Block['pins'][number], at: number) =>
    read || role == null
      ? at
      : `${role} ${String(all.slice(0, at).filter((x) => x.pin.role === role).length)}`;
  const name = (p: Block['pins'][number]) =>
    p.role ??
    (p.read ? (result ? 'Expression' : `Input ${String(inputs.indexOf(p) + 1)}`) : 'Value');
  return (
    <div className={styles.block} role="group" aria-label={`Block ${text}`}>
      <div className={styles.head}>
        <code>{text}</code>
        {edit.ops.length > 1 && (
          <label>
            Change to
            <select
              value={op}
              onChange={(e) => {
                void onEdit({ do: 'change', block: id, op: e.target.value });
              }}
            >
              {edit.ops.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </label>
        )}
        {saved && (
          <Button
            size="sm"
            onClick={() => {
              void onEdit({ do: 'write_out', block: id });
            }}
          >
            Write it out
          </Button>
        )}
        {!result && (
          <Button
            size="sm"
            variant="danger"
            onClick={() => {
              void onEdit({ do: 'remove', block: id });
            }}
          >
            Remove block
          </Button>
        )}
      </div>
      {!saved && (
        <div className={styles.pins}>
          {all.map(({ pin, at }) => (
            <div key={keyOf(pin, at)} className={styles.pin}>
              <span aria-hidden="true">{name(pin)}</span>
              {!pin.read ? (
                <BlockParam
                  pin={pin}
                  label={name(pin)}
                  settled={settled}
                  onSet={(value) =>
                    onEdit({ do: 'give', block: id, pin: at, role: pin.role ?? null, text: value })
                  }
                />
              ) : at >= pins.length ? (
                <Button
                  size="sm"
                  onClick={() => {
                    void onEdit({ do: 'give', block: id, pin: at, text: '' });
                  }}
                >
                  Add {name(pin)}
                </Button>
              ) : (
                <>
                  <Button
                    size="sm"
                    className={styles.input}
                    aria-label={`${name(pin)}: ${isEmpty(pin) ? 'empty' : textOf(pin, blocks)}`}
                    onClick={() => {
                      onPin(at);
                    }}
                  >
                    {isEmpty(pin) ? 'Empty: add…' : textOf(pin, blocks)}
                  </Button>
                  {edit.spare.includes(at) && (
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Remove ${name(pin)}`}
                      onClick={() => {
                        void onEdit({ do: 'spare', block: id, pin: at });
                      }}
                    >
                      Remove
                    </Button>
                  )}
                </>
              )}
            </div>
          ))}
          {edit.grows && (
            <Button
              size="sm"
              onClick={() => {
                void onEdit({ do: 'grow', block: id });
              }}
            >
              Add input
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

const textOf = (pin: Block['pins'][number], blocks: readonly Block[]) =>
  pin.block == null ? (pin.text ?? '') : (blocks[pin.block]?.text ?? '');
