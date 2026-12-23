import { filterCommands, MAX_RESULTS, type Command } from './commands.ts';

const command = (label: string, extra: Partial<Command> = {}): Command => ({
  id: label,
  group: 'Chart',
  label,
  run: () => undefined,
  ...extra,
});

describe('filterCommands', () => {
  const commands = [
    command('Switch to light theme'),
    command('Turn on log scale', { hint: 'log' }),
    command('Apple Inc.', { group: 'Symbols', hint: 'AAPL' }),
    command('Add Exponential Moving Average', { hint: 'EMA', keywords: 'trend' }),
    command('Logarithmic scale'),
  ];

  it('matches every word in label, hint or keywords, any case', () => {
    expect(filterCommands(commands, 'aapl').map((c) => c.label)).toEqual(['Apple Inc.']);
    expect(filterCommands(commands, 'ema trend').map((c) => c.label)).toEqual([
      'Add Exponential Moving Average',
    ]);
    expect(filterCommands(commands, 'nothing like this')).toEqual([]);
  });

  it('ranks a label that starts with the query first, then a word start', () => {
    expect(filterCommands(commands, 'log').map((c) => c.label)).toEqual([
      'Logarithmic scale',
      'Turn on log scale',
    ]);
  });

  it('caps a broad query', () => {
    const many = Array.from({ length: MAX_RESULTS + 5 }, (_, i) => command(`c${String(i)}`));
    expect(filterCommands(many, 'c')).toHaveLength(MAX_RESULTS);
  });
});

describe('the palette before anything is typed (UX5)', () => {
  it('lists the featured commands, the views first, and none of the long lists', () => {
    const commands = [
      command('Interval: 1 second', { group: 'Chart' }),
      command('Turn on log scale', { group: 'Chart', featured: true }),
      command('Go to markets', { group: 'View', featured: true }),
      command('Apple Inc.', { group: 'Symbols' }),
    ];
    expect(filterCommands(commands, '').map((c) => c.label)).toEqual([
      'Go to markets',
      'Turn on log scale',
    ]);
  });

  it('lists what ran last first, as it is now and only there (FL1)', () => {
    const commands = [
      command('Switch to dark theme', { id: 'theme', group: 'View', featured: true }),
      command('Show keyboard shortcuts', {
        id: 'shortcuts',
        group: 'View',
        hint: '?',
        featured: true,
      }),
      command('Go to markets', { id: 'go-markets', group: 'View', featured: true }),
      command('Apple Inc.', { id: 'symbol-AAPL', group: 'Symbols' }),
    ];
    // A template deleted since is dropped; the theme's label is today's.
    const recent = ['symbol-AAPL', 'template-add-Gone', 'theme', 'shortcuts'];
    expect(filterCommands(commands, ' ', recent).map((c) => [c.group, c.label, c.hint])).toEqual([
      ['Recent', 'Apple Inc.', 'Symbols'],
      ['Recent', 'Switch to dark theme', 'View'],
      ['Recent', 'Show keyboard shortcuts', '?'],
      ['View', 'Go to markets', undefined],
    ]);
    // Typed: the search as without them.
    expect(filterCommands(commands, 'go', recent)).toEqual(filterCommands(commands, 'go'));
  });
});
