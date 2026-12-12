import type { RelationsMap } from '../api/relations.ts';
import { format } from '../components/formatNumber.ts';
import { sectorColour } from '../components/sectorColour.ts';
import styles from './Research.module.css';

const SIZE = 640;
const MARGIN = 48;
/** An SVG coordinate to a tenth of a pixel (not a displayed number). */
const tenth = (v: number) => String(Math.round(v * 10) / 10);

interface Placed {
  x: number;
  y: number;
}

/**
 * Where each node goes: a radial tree from the node with the most edges (ties: the first), each
 * ring a step further from it, each subtree on an arc as wide as its share of the leaves.
 */
function layout(n: number, edges: readonly { a: number; b: number }[]): Placed[] {
  if (n === 0) return [];
  const near: number[][] = Array.from({ length: n }, () => []);
  for (const { a, b } of edges) {
    near[a]?.push(b);
    near[b]?.push(a);
  }
  let root = 0;
  for (let i = 1; i < n; i++) if ((near[i]?.length ?? 0) > (near[root]?.length ?? 0)) root = i;
  const parent = new Array<number>(n).fill(-1);
  const depth = new Array<number>(n).fill(-1);
  const order = [root];
  depth[root] = 0;
  for (let k = 0; k < order.length; k++) {
    const u = order[k] ?? root;
    for (const v of near[u] ?? []) {
      if (depth[v] === -1) {
        depth[v] = (depth[u] ?? 0) + 1;
        parent[v] = u;
        order.push(v);
      }
    }
  }
  for (let i = 0; i < n; i++) if (depth[i] === -1) order.push(i); // not in the tree: the rim
  const children: number[][] = Array.from({ length: n }, () => []);
  for (const v of order) if ((parent[v] ?? -1) >= 0) children[parent[v] ?? 0]?.push(v);
  const leaves = new Array<number>(n).fill(0);
  for (let k = order.length - 1; k >= 0; k--) {
    const u = order[k] ?? 0;
    const kids = children[u] ?? [];
    leaves[u] = kids.length === 0 ? 1 : kids.reduce((s, c) => s + (leaves[c] ?? 0), 0);
  }
  const deepest = Math.max(1, ...depth);
  const ring = (SIZE / 2 - MARGIN) / deepest;
  const placed: Placed[] = new Array<Placed>(n);
  const place = (u: number, from: number, to: number) => {
    const angle = (from + to) / 2;
    const r = Math.max(depth[u] ?? deepest, 0) * ring;
    placed[u] = { x: SIZE / 2 + r * Math.cos(angle), y: SIZE / 2 + r * Math.sin(angle) };
    let at = from;
    for (const c of children[u] ?? []) {
      const span = ((to - from) * (leaves[c] ?? 1)) / Math.max(leaves[u] ?? 1, 1);
      place(c, at, at + span);
      at += span;
    }
  };
  place(root, 0, 2 * Math.PI);
  order
    .filter((i) => depth[i] === -1)
    .forEach((i, k, rest) => {
      const angle = (2 * Math.PI * k) / rest.length;
      const r = SIZE / 2 - MARGIN / 2;
      placed[i] = { x: SIZE / 2 + r * Math.cos(angle), y: SIZE / 2 + r * Math.sin(angle) };
    });
  return placed;
}

/**
 * A group's minimum spanning tree (Mantegna): each stock a dot in its sector's colour, each edge
 * the shortest distance that joins the tree, its width growing with the correlation. A click on a
 * stock selects it.
 */
export function TreeMap({
  map,
  selected,
  onSelect,
}: {
  map: RelationsMap;
  selected: string | null;
  onSelect: (symbol: string) => void;
}) {
  const at = layout(map.nodes.length, map.edges);
  return (
    <svg
      className={styles.treeMap}
      viewBox={`0 0 ${String(SIZE)} ${String(SIZE)}`}
      role="img"
      aria-label={`${map.label}: the minimum spanning tree of ${format(map.nodes.length, 'count')} stocks`}
    >
      {map.edges.map((e) => {
        const p = at[e.a];
        const q = at[e.b];
        if (p === undefined || q === undefined) return null;
        return (
          <line
            key={`${String(e.a)}-${String(e.b)}`}
            x1={tenth(p.x)}
            y1={tenth(p.y)}
            x2={tenth(q.x)}
            y2={tenth(q.y)}
            className={styles.treeEdge}
            strokeWidth={tenth(0.5 + 3 * Math.max(e.rho, 0))}
          >
            <title>{`${map.nodes[e.a]?.symbol ?? ''} – ${map.nodes[e.b]?.symbol ?? ''}: ρ ${format(e.rho, 'ratio')}`}</title>
          </line>
        );
      })}
      {map.nodes.map((node, i) => {
        const p = at[i];
        if (p === undefined) return null;
        const chosen = node.symbol === selected;
        return (
          <g
            key={node.symbol}
            className={styles.treeNode}
            data-selected={chosen || undefined}
            onClick={() => {
              onSelect(node.symbol);
            }}
          >
            <title>{`${node.symbol}: ${node.sector ?? 'No sector'}, cluster ${format(node.cluster + 1, 'count')}`}</title>
            <circle
              cx={tenth(p.x)}
              cy={tenth(p.y)}
              r={chosen ? 8 : 6}
              fill={sectorColour(node.sector)}
            />
            <text x={tenth(p.x + 9)} y={tenth(p.y + 4)}>
              {node.symbol}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
