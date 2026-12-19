import { render, screen } from '@testing-library/react';
import { StrictMode } from 'react';
import { beforeEach, describe, expect, it } from 'vitest';

import { useSettingsStore } from '../store/settingsStore.ts';
import { PlannerStory } from './PlannerStory.tsx';

const general = () => useSettingsStore.getState().general;

function story(assumptions: string[], warnings: string[] = ['No bars before 2010']) {
  return (
    <PlannerStory
      tab="withdraw"
      sentence="₪2,000.00 a month, net, lasted all 30 years."
      warnings={warnings}
      assumptions={assumptions}
    />
  );
}

describe('the top of a Planner result (UT7)', () => {
  beforeEach(() => {
    useSettingsStore.getState().set({ general: { ...general(), plannerSeen: [] } });
  });

  it("opens the assumptions on the tab's first run, remembers it, and folds the next", () => {
    const first = ['Taxed every year', 'By the law'];
    const { container, rerender } = render(story(first));
    expect(screen.getByText('₪2,000.00 a month, net, lasted all 30 years.')).toBeVisible();
    // This run's warning stays open, outside the fold.
    expect(screen.getByText('No bars before 2010').closest('details')).toBeNull();
    const fold = container.querySelector('details');
    expect(screen.getByText('Assumptions (2)')).toBeVisible();
    expect(fold?.open).toBe(true);
    expect(general().plannerSeen).toEqual(['withdraw']);
    rerender(story(['Taxed every year', 'By the law']));
    expect(container.querySelector('details')?.open).toBe(false);
  });

  it('starts folded on a tab already seen, and shows no fold without assumptions', () => {
    useSettingsStore.getState().set({ general: { ...general(), plannerSeen: ['withdraw'] } });
    const { container, unmount } = render(story(['Taxed every year']));
    expect(container.querySelector('details')?.open).toBe(false);
    unmount();
    useSettingsStore.getState().set({ general: { ...general(), plannerSeen: [] } });
    render(story([]));
    expect(screen.queryByText(/^Assumptions/)).not.toBeInTheDocument();
    expect(general().plannerSeen).toEqual([]);
  });

  it('opens the first result that has assumptions, and marks the tab once', () => {
    const { container, rerender } = render(story([]));
    rerender(story(['Taxed every year']));
    expect(container.querySelector('details')?.open).toBe(true);
    // StrictMode runs the effect twice, and Withdraw shows two results at once.
    render(
      <StrictMode>
        {story(['Taxed every year'])}
        {story(['By the law'])}
      </StrictMode>,
    );
    expect(general().plannerSeen).toEqual(['withdraw']);
  });
});
