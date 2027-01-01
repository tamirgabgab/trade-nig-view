import { act, fireEvent, screen, within } from '@testing-library/react';

import type { PhoneState } from '../api/phone.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PhoneSettings } from './PhoneSettings.tsx';

const ADDRESS = 'desk.tail0000.ts.net';
const OPEN: PhoneState = { address: ADDRESS, open: true, code: null, phones: [] };
const ANDROID = { id: 'a1', name: 'Android', paired: 1_798_790_400, seen: 1_798_794_000 };

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('Settings › Phone (PH1)', () => {
  it('before the setup script ran, gives its command and no code to show', async () => {
    stubApi({ '/api/phone': { body: { ...OPEN, address: null, open: false } } });
    renderWithQuery(<PhoneSettings />);
    expect(await screen.findByText('.\\scripts\\phone-setup.ps1')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show a code' })).toBeNull();
    expect(screen.getByText('No phone is paired.')).toBeInTheDocument();
  });

  it('set up since ChartLab started, says to open it again', async () => {
    stubApi({ '/api/phone': { body: { ...OPEN, open: false } } });
    renderWithQuery(<PhoneSettings />);
    expect(await screen.findByText(/Close ChartLab and open it again/)).toHaveTextContent(ADDRESS);
    expect(screen.queryByRole('button', { name: 'Show a code' })).toBeNull();
  });

  it('shows a code beside the address, and says when the phone used it', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let state = OPEN;
    stubApi({
      '/api/phone': () => jsonResponse(state),
      '/api/phone/code': () => {
        state = { ...OPEN, code: { digits: '01234567', expires: 1_798_794_300 } };
        return jsonResponse(state);
      },
    });
    renderWithQuery(<PhoneSettings />);
    fireEvent.click(await screen.findByRole('button', { name: 'Show a code' }));
    expect(await screen.findByText('0123 4567')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'The address as a QR code' })).toBeInTheDocument();
    expect(screen.getByText(`https://${ADDRESS}/`)).toBeInTheDocument();
    state = { ...OPEN, phones: [ANDROID] };
    await act(() => vi.advanceTimersByTimeAsync(1600));
    expect(await screen.findByText('The phone is paired.')).toBeInTheDocument();
    expect(screen.queryByText('0123 4567')).toBeNull();
  });

  it('a code that no phone used has ended', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let state: PhoneState = {
      ...OPEN,
      phones: [ANDROID],
      code: { digits: '01234567', expires: 1_798_794_300 },
    };
    stubApi({ '/api/phone': () => jsonResponse(state) });
    renderWithQuery(<PhoneSettings />);
    await screen.findByText('0123 4567');
    state = { ...state, code: null };
    await act(() => vi.advanceTimersByTimeAsync(1600));
    expect(await screen.findByText(/The code has ended/)).toBeInTheDocument();
  });

  it('disconnects a phone', async () => {
    const asked: string[] = [];
    stubApi({
      '/api/phone': { body: { ...OPEN, phones: [ANDROID] } },
      '/api/phone/paired/a1': (_, init) => {
        asked.push(init?.method ?? 'GET');
        return jsonResponse(OPEN);
      },
    });
    renderWithQuery(<PhoneSettings />);
    const list = await screen.findByRole('list', { name: 'Paired phones' });
    fireEvent.click(within(list).getByRole('button', { name: /Disconnect Android/ }));
    expect(await screen.findByText('No phone is paired.')).toBeInTheDocument();
    expect(asked).toEqual(['DELETE']);
  });

  it('says why a code could not be shown', async () => {
    stubApi({
      '/api/phone': { body: OPEN },
      '/api/phone/code': {
        status: 409,
        body: { title: 'Conflict', status: 409, detail: 'The phone’s door is closed', code: 'x' },
      },
    });
    renderWithQuery(<PhoneSettings />);
    fireEvent.click(await screen.findByRole('button', { name: 'Show a code' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The phone’s door is closed');
  });
});
