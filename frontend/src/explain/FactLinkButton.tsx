import { ArrowUpRight } from 'lucide-react';

import type { Fact } from '../api/explain.ts';
import { formatDay } from '../components/calendar.ts';
import { IconButton } from '../components/IconButton.tsx';
import { closeExplain } from '../store/explainStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { showOnChart } from '../components/showOnChart.ts';

type Link = NonNullable<Fact['link']>;

const NAMES: Record<Link['to'], (id: string) => string> = {
  day: (id) => `Open the page of ${formatDay(id)}`,
  chart: (id) => `Open ${id} on the chart`,
  settings: () => 'Open its setting',
  portfolio: () => 'Open it in the Portfolio',
};

/** Where a fact is seen or changed. */
export function FactLinkButton({ link }: { link: Link }) {
  return (
    <IconButton
      label={NAMES[link.to](link.id)}
      icon={<ArrowUpRight size={14} />}
      tooltipSide="left"
      onClick={() => {
        const ui = useUiStore.getState();
        closeExplain();
        if (link.to === 'chart') showOnChart(link.id);
        else if (link.to === 'settings') ui.openSettingsSection(link.id);
        else ui.openPage(link.to, link.id);
      }}
    />
  );
}
