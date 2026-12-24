import { amountsIn } from '../components/formatNumber.ts';
import type { Notify, Sounds } from './generalSettings.ts';
import { useSettingsStore } from './settingsStore.ts';

/**
 * Settings › General's sounds and browser notifications (DEF3, ADR 0123). A sound is a few short
 * Web Audio tones, a different pattern per event; a notification is shown only while the tab is
 * hidden, when the browser allows it and its kind is on.
 */

export type SoundEvent = keyof Omit<Sounds, 'volume'>;

/** Hz of each tone: an alert rises, a finished run falls, new recommendations are one tone. */
const TONES: Record<SoundEvent, readonly number[]> = {
  alert: [660, 880],
  run: [880, 660],
  board: [740],
};
const TONE_S = 0.14;
const GAP_S = 0.04;

let context: AudioContext | null = null;

/** Play `event`'s tones at `volume` (0-100); silent where Web Audio is missing (jsdom). */
export function playSound(event: SoundEvent, volume: number): void {
  if (volume <= 0 || typeof window.AudioContext !== 'function') return;
  context ??= new AudioContext();
  const ctx = context;
  void ctx.resume();
  const peak = 0.3 * (volume / 100);
  TONES[event].forEach((hz, i) => {
    const start = ctx.currentTime + i * (TONE_S + GAP_S);
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = hz;
    // A soft attack and release, so the tone does not click.
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(peak, start + 0.01);
    gain.gain.linearRampToValueAtTime(0, start + TONE_S);
    osc.connect(gain).connect(ctx.destination);
    osc.start(start);
    osc.stop(start + TONE_S);
  });
}

/** The window that rang keeps the event's name this long: a hidden one may look three minutes later
 *  (Settings › Agents' two minutes, and its timers run once a minute). */
const RANG_MS = 5 * 60_000;

/**
 * The event's sound, when its switch is on. With the `id` every window knows the event by, only the
 * first of them rings: it holds a Web Lock of that name, which goes with it if it closes (FL1,
 * ADR 0245). A window nobody clicked yet is kept silent by the browser, so it takes no lock.
 */
export function chime(event: SoundEvent, id?: number): void {
  const sounds = useSettingsStore.getState().general.sounds;
  if (!sounds[event]) return;
  const ring = () => {
    playSound(event, sounds.volume);
  };
  if (id === undefined || !('locks' in navigator) || !navigator.userActivation.hasBeenActive) {
    ring();
    return;
  }
  const name = `chartlab-${event}-${String(id)}`;
  void navigator.locks.request(name, { ifAvailable: true }, async (lock) => {
    if (lock === null) return;
    ring();
    await new Promise((done) => setTimeout(done, RANG_MS));
  });
}

const VISIBLE = 'chartlab-visible';

/** Hold a Web Lock while this window is visible, so a hidden one knows the user is looking at
 *  ChartLab in another (FL1, ADR 0245). Returns the stop function. */
export function holdWhileVisible(): () => void {
  if (!('locks' in navigator)) return () => undefined;
  let release: (() => void) | null = null;
  let asked = 0;
  const update = () => {
    release?.();
    release = null;
    const ask = ++asked;
    if (document.hidden) return;
    void navigator.locks.request(VISIBLE, { mode: 'shared' }, () =>
      // Granted a moment later: only the last asked for is kept, else none would give it back.
      ask === asked
        ? new Promise<void>((done) => {
            release = done;
          })
        : undefined,
    );
  };
  update();
  document.addEventListener('visibilitychange', update);
  return () => {
    document.removeEventListener('visibilitychange', update);
    asked += 1;
    release?.();
  };
}

/** A browser notification of `kind` while every ChartLab window is hidden; whether one was shown. */
export async function notifyHidden(
  kind: keyof Notify,
  title: string,
  body: string,
  tag: string,
): Promise<boolean> {
  if (!document.hidden || !('Notification' in window) || Notification.permission !== 'granted')
    return false;
  if (!useSettingsStore.getState().general.notify[kind]) return false;
  if ('locks' in navigator) {
    const { held } = await navigator.locks.query();
    if (held?.some((lock) => lock.name === VISIBLE)) return false;
  }
  new Notification(amountsIn(title), { body: amountsIn(body), tag });
  return true;
}
