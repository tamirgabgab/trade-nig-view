import { GENERAL_DEFAULTS } from './generalSettings.ts';
import { chime, notifyHidden } from './notify.ts';
import { useSettingsStore } from './settingsStore.ts';

const notifications: { title: string; body: string }[] = [];

class FakeNotification {
  static permission = 'granted';
  readonly title: string;
  constructor(title: string, options: { body: string }) {
    this.title = title;
    notifications.push({ title, body: options.body });
  }
}

class FakeAudio {
  static made = 0;
  currentTime = 0;
  destination = {};
  constructor() {
    FakeAudio.made += 1;
  }
  resume() {
    return Promise.resolve();
  }
  createOscillator() {
    return { frequency: { value: 0 }, connect: (n: unknown) => n, start: vi.fn(), stop: vi.fn() };
  }
  createGain() {
    const ramp = { setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn() };
    return { gain: ramp, connect: (n: unknown) => n };
  }
}

beforeEach(() => {
  notifications.length = 0;
  useSettingsStore.setState({ general: GENERAL_DEFAULTS });
  vi.stubGlobal('Notification', FakeNotification);
  vi.stubGlobal('AudioContext', FakeAudio);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('sounds and notifications (DEF3)', () => {
  it('a notification only while hidden, and only for a kind that is on', () => {
    expect(notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(false);
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    expect(notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(true);
    expect(notifyHidden('runs', 'ChartLab: Leaderboard', 'Done', 'b')).toBe(false);
    expect(notifications).toEqual([{ title: 'ChartLab alert: AAPL', body: 'Crossed 200' }]);
  });

  it('a sound only when its switch is on', () => {
    chime('alert');
    expect(FakeAudio.made).toBe(0);
    useSettingsStore.setState({
      general: { ...GENERAL_DEFAULTS, sounds: { ...GENERAL_DEFAULTS.sounds, alert: true } },
    });
    chime('alert');
    expect(FakeAudio.made).toBe(1);
  });
});
