import { GENERAL_DEFAULTS } from './generalSettings.ts';
import { chime, holdWhileVisible, notifyHidden } from './notify.ts';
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

/** The sounds played: each resumes the audio once. */
let rings = 0;

class FakeAudio {
  currentTime = 0;
  destination = {};
  resume() {
    rings += 1;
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
  rings = 0;
  useSettingsStore.setState({ general: GENERAL_DEFAULTS });
  vi.stubGlobal('Notification', FakeNotification);
  vi.stubGlobal('AudioContext', FakeAudio);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('sounds and notifications (DEF3)', () => {
  it('a notification only while hidden, and only for a kind that is on', async () => {
    expect(await notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(false);
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    expect(await notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(true);
    expect(await notifyHidden('runs', 'ChartLab: Leaderboard', 'Done', 'b')).toBe(false);
    expect(notifications).toEqual([{ title: 'ChartLab alert: AAPL', body: 'Crossed 200' }]);
  });

  it('a sound only when its switch is on', () => {
    chime('alert');
    expect(rings).toBe(0);
    useSettingsStore.setState({
      general: { ...GENERAL_DEFAULTS, sounds: { ...GENERAL_DEFAULTS.sounds, alert: true } },
    });
    chime('alert');
    expect(rings).toBe(1);
  });
});

describe('one window rings (FL1)', () => {
  /** The browser's Web Locks, shared by its windows: who holds each name, until when. A second
   *  `chime` with the same number is another window that hears of the same event. */
  const held = new Map<string, Promise<void>>();
  const locks = {
    request: async (
      name: string,
      { ifAvailable = false }: LockOptions,
      granted: (lock: object | null) => Promise<void> | undefined,
    ) => {
      const holder = held.get(name);
      if (holder !== undefined && ifAvailable) return granted(null);
      const mine = (async () => {
        await holder; // else it waits for its turn
        await granted({ name });
      })();
      held.set(name, mine);
      await mine;
      if (held.get(name) === mine) held.delete(name);
    },
    query: () => Promise.resolve({ held: [...held.keys()].map((name) => ({ name })) }),
  };
  const inWindow = (hasBeenActive: boolean) => {
    vi.stubGlobal('navigator', { locks, userActivation: { hasBeenActive } });
  };
  const after = (seconds: number) => vi.advanceTimersByTimeAsync(seconds * 1000);

  beforeEach(() => {
    vi.useFakeTimers();
    held.clear();
    useSettingsStore.setState({
      general: { ...GENERAL_DEFAULTS, sounds: { alert: true, run: true, board: true, volume: 60 } },
    });
    inWindow(true);
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('one alert rings once, however late a hidden window looks', async () => {
    chime('alert', 7);
    await after(180); // two minutes between looks, and a minute more while it is hidden
    chime('alert', 7);
    await after(120);
    expect(held.size).toBe(0); // given back in the end, and nobody was waiting for it
    expect(rings).toBe(1);
  });

  it('two alerts a second apart ring twice', async () => {
    chime('alert', 7);
    await after(1);
    chime('alert', 8);
    chime('alert', 8);
    await after(0);
    expect(rings).toBe(2);
  });

  it('a window that rang and closed does not keep the next one silent', async () => {
    chime('alert', 7);
    await after(0);
    held.clear(); // the browser gives back a closed window's locks
    chime('alert', 7);
    await after(0);
    expect(rings).toBe(2);
  });

  it('a window nobody clicked, silent in the browser, leaves the ring to another', async () => {
    inWindow(false);
    chime('alert', 7);
    await after(0);
    expect(held.size).toBe(0);
    inWindow(true);
    chime('alert', 7);
    await after(0);
    expect([...held.keys()]).toEqual(['chartlab-alert-7']);
  });

  it('a hidden window says nothing while another one is visible', async () => {
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
    const stop = holdWhileVisible(); // the main window, on screen
    await after(0);
    hidden.mockReturnValue(true); // asked in the minimised one
    expect(await notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(false);
    document.dispatchEvent(new Event('visibilitychange')); // the main one minimised too
    await after(0);
    expect(await notifyHidden('alerts', 'ChartLab alert: AAPL', 'Crossed 200', 'a')).toBe(true);
    stop();
  });

  it('a window hidden, shown and closed before its lock is granted leaves none behind', async () => {
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
    // The browser grants a moment after it is asked.
    const granted: Promise<void>[] = [];
    vi.stubGlobal('navigator', {
      locks: {
        request: (
          _name: string,
          _options: LockOptions,
          callback: () => Promise<void> | undefined,
        ) =>
          Promise.resolve().then(() => {
            const held = callback();
            if (held !== undefined) granted.push(held);
          }),
      },
    });
    const show = (on: boolean) => {
      hidden.mockReturnValue(!on);
      document.dispatchEvent(new Event('visibilitychange'));
    };
    const stop = holdWhileVisible();
    show(false);
    show(true);
    await after(0);
    expect(granted).toHaveLength(1); // the last one asked for
    show(false);
    await granted[0]; // given back
    show(true);
    stop(); // before the grant
    await after(0);
    expect(granted).toHaveLength(1);
  });

  it('a window’s own run always rings, and so does an alert without Web Locks', () => {
    chime('run');
    chime('run');
    expect(rings).toBe(2);
    vi.stubGlobal('navigator', {});
    chime('alert', 7);
    expect(rings).toBe(3);
  });
});
