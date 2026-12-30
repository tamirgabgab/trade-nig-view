import {
  Activity,
  ArrowLeftRight,
  Bell,
  BookOpen,
  CalendarRange,
  ChartColumnBig,
  ChartScatter,
  ChartSpline,
  CircuitBoard,
  Database,
  FlaskConical,
  HeartPulse,
  LayoutGrid,
  List,
  ListFilter,
  ListTree,
  MessageSquare,
  MonitorDot,
  Sunrise,
  WalletCards,
  Newspaper,
  Radar,
  Route,
  ShieldAlert,
  Sigma,
  TableProperties,
  Target,
  Waves,
  type LucideIcon,
} from 'lucide-react';

import type { RailItem } from '../store/generalSettings.ts';

/** The rail's groups in its order (G1); Learn and the pages last. */
export const RAIL_GROUPS = [
  'Market',
  'Analysis',
  'Strategy',
  'Data',
  'Claude',
  'Learn',
  'Pages',
] as const;
export type RailGroup = (typeof RAIL_GROUPS)[number];

export interface RailEntry {
  id: RailItem;
  /** Its name: the side panel's title, the name beside the icon and in More tabs. */
  title: string;
  icon: LucideIcon;
  group: RailGroup;
  /** Its section of the user guide, for the side panel header's `?`. */
  guide?: string;
  /** A page's longer tooltip. */
  tooltip?: string;
}

/** Every rail button (UT2, ADR 0182), in the order of its groups. */
export const RAIL_ENTRIES: readonly RailEntry[] = [
  {
    id: 'watchlist',
    title: 'Watchlist',
    icon: List,
    group: 'Market',
    guide: 'guide-chart#the-watchlist',
  },
  {
    id: 'data',
    title: 'Data window',
    icon: TableProperties,
    group: 'Market',
    guide: 'guide-chart#data-window',
  },
  {
    id: 'objects',
    title: 'Object tree',
    icon: ListTree,
    group: 'Market',
    guide: 'guide-chart#object-tree',
  },
  { id: 'alerts', title: 'Alerts', icon: Bell, group: 'Market', guide: 'guide-chart#alerts' },
  { id: 'scan', title: 'Scan', icon: Radar, group: 'Market', guide: 'guide-chart#scan' },
  { id: 'desk', title: 'Desk', icon: Route, group: 'Market', guide: 'guide-desk' },
  {
    id: 'stats',
    title: 'Statistics',
    icon: Sigma,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#statistics',
  },
  {
    id: 'forecast',
    title: 'Forecast',
    icon: ChartSpline,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#forecast',
  },
  {
    id: 'volatility',
    title: 'Volatility',
    icon: Activity,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#volatility',
  },
  {
    id: 'regime',
    title: 'Regime',
    icon: Waves,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#regime',
  },
  {
    id: 'risk',
    title: 'Risk',
    icon: ShieldAlert,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#risk',
  },
  {
    id: 'tradeplan',
    title: 'Trade plan',
    icon: Target,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#trade-plan',
  },
  {
    id: 'equity',
    title: 'Equity compare',
    icon: ArrowLeftRight,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#equity-compare',
  },
  {
    id: 'plane',
    title: 'Phase plane',
    icon: ChartScatter,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#phase-plane',
  },
  {
    id: 'schematic',
    title: 'Schematic',
    icon: CircuitBoard,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#schematic',
  },
  {
    id: 'news',
    title: 'News',
    icon: Newspaper,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#news',
  },
  {
    id: 'strategy',
    title: 'Strategy',
    icon: FlaskConical,
    group: 'Strategy',
    guide: 'guide-strategies#the-strategy-tab',
  },
  {
    id: 'quality',
    title: 'Data quality',
    icon: Database,
    group: 'Data',
    guide: 'guide-data#data-quality',
  },
  { id: 'gaps', title: 'Gaps', icon: ChartColumnBig, group: 'Data', guide: 'guide-data#gaps' },
  {
    id: 'chat',
    title: 'Claude chat',
    icon: MessageSquare,
    group: 'Claude',
    guide: 'guide-skills#the-chat-panel',
  },
  { id: 'learn', title: 'Learn pages', icon: BookOpen, group: 'Learn' },
  {
    id: 'today',
    title: 'Today',
    icon: Sunrise,
    group: 'Pages',
    tooltip: 'Open Today: what changed in your own things since the last look',
  },
  {
    id: 'calendar',
    title: 'Calendar',
    icon: CalendarRange,
    group: 'Pages',
    tooltip: 'Open the calendar: earnings, dividends, splits, holidays, BoI decisions',
  },
  {
    id: 'screener',
    title: 'Screener',
    icon: ListFilter,
    group: 'Pages',
    tooltip: 'Open the screener: filter a watchlist or the universe on its last closed day',
  },
  {
    id: 'board',
    title: 'Watch board',
    icon: MonitorDot,
    group: 'Pages',
    tooltip: 'Open the watch board: every watcher × symbol, its state and distance to firing',
  },
  {
    id: 'portfolio',
    title: 'Portfolio',
    icon: WalletCards,
    group: 'Pages',
    tooltip: 'Open your real portfolio: accounts, transactions, holdings at their cost',
  },
  {
    id: 'wall',
    title: 'Wall',
    icon: LayoutGrid,
    group: 'Pages',
    tooltip: 'Open the wall: every symbol of a list as a small chart',
  },
  {
    id: 'status',
    title: 'Status',
    icon: HeartPulse,
    group: 'Pages',
    tooltip: 'Open the status: what works in the background, and what needs attention',
  },
];

/** The rail's pages (Today, Calendar, Screener, Watch board, Portfolio, Wall, Status). */
export const RAIL_PAGES = RAIL_ENTRIES.filter((e) => e.group === 'Pages');

/** The pinned entries in the rail's order: by group, and inside a group as pinned. */
export function railOrder(pinned: readonly RailItem[]): RailEntry[] {
  return RAIL_GROUPS.flatMap((group) =>
    RAIL_ENTRIES.filter((e) => e.group === group && pinned.includes(e.id)).sort(
      (a, b) => pinned.indexOf(a.id) - pinned.indexOf(b.id),
    ),
  );
}

/** `pinned` with `id` swapped with the pinned button of its group just before (-1) or after (+1)
 *  it; unchanged at the group's end. */
export function movePinned(pinned: readonly RailItem[], id: RailItem, by: -1 | 1): RailItem[] {
  const group = RAIL_ENTRIES.find((e) => e.id === id)?.group;
  const mates = railOrder(pinned).filter((e) => e.group === group);
  const at = mates.findIndex((e) => e.id === id);
  const other = mates[at + by];
  if (at === -1 || other === undefined) return [...pinned];
  return pinned.map((p) => (p === id ? other.id : p === other.id ? id : p));
}
