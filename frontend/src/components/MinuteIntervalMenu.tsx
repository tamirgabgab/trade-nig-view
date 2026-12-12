import { useSymbols } from '../api/market.ts';
import { hasMinuteBars } from '../api/synthetic.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import styles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { MINUTE_INTERVALS, SECOND_INTERVALS } from './intervals.ts';
import { useMenuButton } from './useMenuButton.ts';

/**
 * The minute intervals (1m … 90m) in a menu left of the interval buttons; each item says how many
 * days of history the provider keeps. A symbol with bars to the second lists 1s … 30s first. The
 * button shows the second or minute interval in use, pressed.
 */
export function MinuteIntervalMenu() {
  const interval = useChartStore((s) => s.interval);
  const setInterval = useChartStore((s) => s.setInterval);
  const locked = useReplayStore((s) => s.mode !== 'off');
  const symbol = useChartStore((s) => s.symbol);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const synthetic = info !== undefined && !hasMinuteBars(info);
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const options = [
    ...(info?.hasSeconds === true
      ? SECOND_INTERVALS.map((s) => ({ ...s, hint: 'SIP trades' }))
      : []),
    ...MINUTE_INTERVALS.map((m) => ({ ...m, hint: `~${String(m.keepsDays)} days` })),
  ];
  const current = options.find((m) => m.interval === interval);

  return (
    <div ref={wrapperRef} className={styles.wrapper}>
      <IconButton
        label={current === undefined ? 'Minute intervals' : `Minute intervals: ${current.label}`}
        text={`${current?.text ?? 'min'} ▾`}
        pressed={current !== undefined}
        disabled={locked || synthetic}
        title={
          locked
            ? 'Locked during bar replay'
            : synthetic
              ? 'A synthetic symbol has 1h bars at the finest'
              : undefined
        }
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Minute intervals"
          attrs={menu.attrs}
          anchor={wrapperRef}
          initialActive={Math.max(
            options.findIndex((m) => m.interval === interval),
            0,
          )}
          onClose={close}
          items={options.map((m) => ({
            label: m.label,
            radio: true,
            checked: m.interval === interval,
            hint: m.hint,
            onSelect: () => {
              setInterval(m.interval);
            },
          }))}
        />
      )}
    </div>
  );
}
