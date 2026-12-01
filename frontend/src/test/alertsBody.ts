/** `/api/alerts` bodies for the tests. */
export const PRICE_ALERT = {
  id: 'a1',
  symbol: 'AAPL',
  title: 'AAPL crossing up 200',
  trigger: 'once',
  rule: { kind: 'price', direction: 'crossing_up', level: 200 },
  active: true,
  created_at: 1_795_500_000,
  fired: 0,
  fired_at: null,
  side: 'below',
  checked: null,
};

export const FIRING = {
  seq: 1,
  alert_id: 'a0',
  symbol: 'MSFT',
  title: 'MSFT 1D: RSI 14 crosses above 70',
  time: 1_795_532_400,
  price: 431.50000000000006, // float noise the log hides
  bar: '2026-11-20',
  earlier: 2,
};

export const alertsBody = (
  seq: number,
  log: unknown[] = [FIRING],
  alerts: unknown[] = [PRICE_ALERT],
) => ({
  alerts,
  log,
  seq,
});
