import type { Notify, Sounds } from './generalSettings.ts';
import { useSettingsStore } from './settingsStore.ts';

/**
 * Settings › General's sounds and browser notifications (DEF3, ADR 0122). A sound is a few short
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

/** The event's sound, when its switch is on. */
export function chime(event: SoundEvent): void {
  const sounds = useSettingsStore.getState().general.sounds;
  if (sounds[event]) playSound(event, sounds.volume);
}

/** A browser notification of `kind` while the tab is hidden; whether one was shown. */
export function notifyHidden(
  kind: keyof Notify,
  title: string,
  body: string,
  tag: string,
): boolean {
  if (!document.hidden || !('Notification' in window) || Notification.permission !== 'granted')
    return false;
  if (!useSettingsStore.getState().general.notify[kind]) return false;
  new Notification(title, { body, tag });
  return true;
}
