import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useDrawingStore } from '../store/drawingStore.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { EmptyState } from './EmptyState.tsx';
import { Skeleton } from './Skeleton.tsx';
import { StatisticsPanel } from './StatisticsPanel.tsx';

describe('EmptyState', () => {
  it('says what to do and offers the button that does it', async () => {
    const onClick = vi.fn();
    render(
      <EmptyState icon={<svg />} action={{ label: 'Pick the tool', onClick }}>
        Nothing yet.
      </EmptyState>,
    );
    expect(screen.getByText('Nothing yet.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Pick the tool' }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it('has no button without an action', () => {
    render(<EmptyState icon={<svg />}>Nothing yet.</EmptyState>);
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('the Statistics tab picks the Statistics tool from its empty state', async () => {
    stubFetchJson(200, { symbols: [] });
    useDrawingStore.getState().setTool(null);
    renderWithQuery(<StatisticsPanel />);
    await userEvent.click(screen.getByRole('button', { name: 'Pick the Statistics tool' }));
    expect(useDrawingStore.getState().tool).toBe('stats_range');
    expect(useDrawingStore.getState().lastTool['measure-tools']).toBe('stats_range');
    useDrawingStore.getState().setTool(null);
  });
});

describe('Skeleton', () => {
  it('is a late status with its label and the rows asked for', () => {
    const { container } = render(<Skeleton label="Loading the table" rows={3} />);
    const status = screen.getByRole('status');
    expect(status).toHaveAttribute('data-late');
    expect(status).toHaveTextContent('Loading the table');
    expect(container.querySelectorAll('[aria-hidden="true"]')).toHaveLength(3);
  });
});
