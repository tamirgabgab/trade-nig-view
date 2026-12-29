import { Button } from '../components/Button.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { MoveButtons } from '../components/MoveButtons.tsx';
import settings from '../components/SettingsDialog.module.css';
import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { CARD_TITLES, useTodayLayout } from './cards.ts';
import styles from './Today.module.css';

/** Which of Today's cards show, and in what order (DH6). Each change is kept at once. */
export function CustomizeDialog({ onClose }: { onClose: () => void }) {
  const [{ order, hidden }, change] = useTodayLayout();
  return (
    <ModalShell
      title="Customize Today"
      onClose={onClose}
      guide="guide-chart#today"
      className={styles.customize}
    >
      <div className={styles.choices}>
        <p className={settings.hint}>
          Today shows the ticked cards, in this order. A hidden card’s alerts still reach you, and a
          data problem still has its line on the page.
        </p>
        {order.map((card, at) => {
          const title = CARD_TITLES[card];
          return (
            <div key={card} className={settings.railRow}>
              <label className={panel.check}>
                <input
                  type="checkbox"
                  checked={!hidden.includes(card)}
                  onChange={(event) => {
                    change({
                      hidden: event.target.checked
                        ? hidden.filter((c) => c !== card)
                        : [...hidden, card],
                    });
                  }}
                />
                {title}
              </label>
              <MoveButtons
                name={title}
                at={at}
                count={order.length}
                onMove={(by) => {
                  change({ order: order.toSpliced(at, 1).toSpliced(at + by, 0, card) });
                }}
              />
            </div>
          );
        })}
        <div className={styles.foot}>
          <Button
            onClick={() => {
              change({ order: GENERAL_DEFAULTS.today.order, hidden: [] });
            }}
          >
            Reset the cards
          </Button>
          <Button variant="primary" onClick={onClose}>
            Done
          </Button>
        </div>
      </div>
    </ModalShell>
  );
}
