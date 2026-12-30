import { useEquityStore } from './equityStore.ts';
import { usePlannerStore } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

/** What another window keeps in this browser: `change` over what this one stored. */
function typedElsewhere(name: string, change: Record<string, unknown>): void {
  const kept = JSON.parse(localStorage.getItem(name) ?? '{}') as { state: object; version: number };
  localStorage.setItem(name, JSON.stringify({ ...kept, state: { ...kept.state, ...change } }));
}
const kept = (name: string) =>
  (JSON.parse(localStorage.getItem(name) ?? '{}') as { state: Record<string, unknown> }).state;

/** DH9: another window's save brings the whole document here, each section a new object. */
test('a plan typed in another window is not written over when the settings come from there', () => {
  useEquityStore.setState({ salary: 10_000 });
  usePlannerStore.setState({ slot: 'a' });
  typedElsewhere('chartlab.equity', { salary: 43_210 });
  typedElsewhere('chartlab.planner', { slot: 'b' });
  const { equity, planner } = useSettingsStore.getState();
  useSettingsStore.setState({ equity: { ...equity }, planner: { ...planner } });
  expect(kept('chartlab.equity')['salary']).toBe(43_210);
  expect(kept('chartlab.planner')['slot']).toBe('b');
  // A setting that did change moves what follows it, on top of the newest plan.
  useSettingsStore.setState({ equity: { ...equity, points: 3.5 } });
  expect(kept('chartlab.equity')['salary']).toBe(43_210);
  expect(useEquityStore.getState().salary).toBe(43_210);
  useSettingsStore.setState({ equity });
});

test('with no other window, a plan never stored apart goes on following its start (DH9)', () => {
  const { equity } = useSettingsStore.getState();
  useEquityStore.setState(useEquityStore.getInitialState());
  useSettingsStore.setState({ equity: { ...equity, start_month: 7 } });
  expect(useEquityStore.getState().esppPlan.startMonth).toBe(7);
  useSettingsStore.setState({ equity });
});
