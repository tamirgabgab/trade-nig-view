import { describe, expect, it } from 'vitest';

import openapi from '../api/openapi.json?raw';
import {
  ALERT_KINDS,
  CHANNELS,
  channelsOf,
  NOTIFICATION_DEFAULTS,
  NOTIFICATION_RANGES,
  sanitizeNotifications,
} from './notificationSettings.ts';

interface Property {
  default?: unknown;
  minimum?: number;
  maximum?: number;
  pattern?: string;
  propertyNames?: { enum: string[] };
}
const schemas = (
  JSON.parse(openapi) as {
    components: { schemas: Record<string, { properties: Record<string, Property> }> };
  }
).components.schemas;
const property = (schema: string, field: string): Property => {
  const p = schemas[schema]?.properties[field];
  if (p === undefined) throw new Error(`${schema}.${field} is not in the API`);
  return p;
};

/** The backend's model is the one source; these copies must say the same (NT1, ADR 0161). */
describe('Notifications say what the backend says', () => {
  it('every field, default, range and kind', () => {
    expect(Object.keys(schemas['Notifications']?.properties ?? {})).toEqual(
      Object.keys(NOTIFICATION_DEFAULTS),
    );
    for (const [field, value] of Object.entries(NOTIFICATION_DEFAULTS)) {
      if (field === 'channels') continue;
      expect(property('Notifications', field).default, field).toEqual(value);
    }
    for (const [field, [lo, hi]] of Object.entries(NOTIFICATION_RANGES)) {
      const p = property('Notifications', field);
      expect([p.minimum, p.maximum], field).toEqual([lo, hi]);
    }
    expect(property('Notifications', 'channels').propertyNames?.enum).toEqual(
      ALERT_KINDS.map(([k]) => k),
    );
    expect(Object.keys(schemas['Channels']?.properties ?? {})).toEqual(CHANNELS.map(([c]) => c));
    for (const [c] of CHANNELS) expect(property('Channels', c).default).toBe(true);
  });
});

describe('sanitizeNotifications', () => {
  it('keeps a valid document and fills what is missing', () => {
    const doc = sanitizeNotifications({
      telegram: false,
      channels: { price: { app: true, sound: false, browser: true, telegram: false } },
      quiet_from: '22:30',
      daily_cap: 10,
      alive: false,
    });
    expect(doc.telegram).toBe(false);
    expect(doc.channels.price).toEqual({ app: true, sound: false, browser: true, telegram: false });
    expect(doc.channels.orb).toEqual({ app: true, sound: true, browser: true, telegram: true });
    expect([doc.quiet_from, doc.daily_cap, doc.alive]).toEqual(['22:30', 10, false]);
    expect(sanitizeNotifications(undefined)).toEqual(NOTIFICATION_DEFAULTS);
  });

  it('drops what the backend refuses', () => {
    const bad = sanitizeNotifications({
      quiet_from: '24:00',
      alive_at: '8:00',
      daily_cap: 0,
      stale_hours: 6.5,
      gap_minutes: 2000,
      quiet: 'yes',
    });
    expect(bad).toEqual(NOTIFICATION_DEFAULTS);
  });

  it('rings an old firing without a kind everywhere', () => {
    const s = sanitizeNotifications({ channels: { time: { sound: false } } });
    expect(channelsOf(s, 'time').sound).toBe(false);
    expect(channelsOf(s, null).sound).toBe(true);
  });
});
