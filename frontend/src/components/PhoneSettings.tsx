import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { usePhone, usePhoneActions, type PhoneState } from '../api/phone.ts';
import { Button } from './Button.tsx';
import { formatBarTime } from './formatClock.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './PhoneSettings.module.css';
import { QrCode } from './QrCode.tsx';
import dialog from './SettingsDialog.module.css';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/**
 * Settings › Phone (PH1, ADR 0320): the way in for a phone. Before the setup script ran, what it
 * does and its command; then a code for five minutes beside the address as a QR code, and the
 * paired phones, each with Disconnect.
 */
export function PhoneSettings() {
  const state = usePhone();
  const { showCode, disconnect } = usePhoneActions();
  const data = state.data;
  if (data === undefined) {
    return (
      <p className={dialog.hint} role="status">
        {state.isError ? errorText(state.error) : 'Reading the phone’s settings…'}
      </p>
    );
  }
  const failed = showCode.error ?? disconnect.error;
  return (
    <>
      <fieldset className={dialog.group}>
        <legend className={panel.label}>ChartLab on the phone</legend>
        <p className={dialog.hint}>
          A phone you pair here reads ChartLab from anywhere, over a private network of your own
          devices. It changes nothing: no trade, no setting, no run. The computer has to be on, with
          ChartLab running.
        </p>
        {data.address === null ? (
          <p>
            Not set up. Run <code>.\scripts\phone-setup.ps1</code>: it checks the private network
            (Tailscale, with an account of your own), opens the way in and says what is missing.
          </p>
        ) : !data.open ? (
          <p>
            Set up as <code>{data.address}</code>. Close ChartLab and open it again: the phone’s way
            in opens when it starts.
          </p>
        ) : (
          <Pairing
            state={data}
            busy={showCode.isPending}
            onShow={() => {
              showCode.mutate();
            }}
          />
        )}
        {failed !== null && (
          <p className={panel.error} role="alert">
            {errorText(failed)}
          </p>
        )}
      </fieldset>
      <fieldset className={dialog.group}>
        <legend className={panel.label}>Paired phones</legend>
        <Phones
          phones={data.phones}
          busy={disconnect.isPending}
          onDisconnect={(id) => {
            disconnect.mutate(id);
          }}
        />
      </fieldset>
    </>
  );
}

function Pairing({
  state: { address, code, phones },
  busy,
  onShow,
}: {
  state: PhoneState;
  busy: boolean;
  onShow: () => void;
}) {
  const zone = useDisplayTimeZone();
  // The phones there were when the code on the screen was shown: a new one is the one it paired.
  const [known, setKnown] = useState(code === null ? null : phones.map((p) => p.id));
  const ended =
    code !== null || busy || known === null
      ? null
      : phones.some((p) => !known.includes(p.id))
        ? 'The phone is paired.'
        : 'The code has ended. Show another one.';
  const url = `https://${address ?? ''}/`;
  return (
    <>
      {code !== null && (
        <div className={styles.pairing}>
          <QrCode text={url} label="The address as a QR code" />
          <ol className={styles.steps}>
            <li>
              With Tailscale on, point the phone’s camera at the square, or type <code>{url}</code>{' '}
              in Chrome.
            </li>
            <li>
              Type this code there:{' '}
              <strong className={styles.code}>
                {code.digits.slice(0, 4)} {code.digits.slice(4)}
              </strong>
            </li>
            <li>It works once, until {formatBarTime(Math.floor(code.expires / 60) * 60, zone)}.</li>
          </ol>
        </div>
      )}
      <p role="status">{ended}</p>
      <div>
        <Button
          disabled={busy}
          onClick={() => {
            setKnown(phones.map((p) => p.id));
            onShow();
          }}
        >
          {code === null ? 'Show a code' : 'Show another code'}
        </Button>
      </div>
    </>
  );
}

function Phones({
  phones,
  busy,
  onDisconnect,
}: {
  phones: PhoneState['phones'];
  busy: boolean;
  onDisconnect: (id: string) => void;
}) {
  const zone = useDisplayTimeZone();
  const at = (time: number) => formatBarTime(Math.floor(time / 60) * 60, zone);
  if (phones.length === 0) return <p className={dialog.hint}>No phone is paired.</p>;
  return (
    <>
      <ul className={dialog.facts} aria-label="Paired phones">
        {phones.map((p) => (
          <li key={p.id}>
            <strong>{p.name}</strong>
            <span>
              Paired {at(p.paired)}, last seen {at(p.seen)}
            </span>
            <div>
              <Button
                disabled={busy}
                aria-label={`Disconnect ${p.name}, paired ${at(p.paired)}`}
                onClick={() => {
                  onDisconnect(p.id);
                }}
              >
                Disconnect
              </Button>
            </div>
          </li>
        ))}
      </ul>
      <p className={dialog.hint}>
        Disconnect works at once. A phone is also forgotten after 90 days without a visit. A lost
        phone: disconnect it here, and remove it from your private network.
      </p>
    </>
  );
}
