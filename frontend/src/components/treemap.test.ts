import { squarify, type Tile } from './treemap.ts';

const BOX: Tile = { x: 10, y: 20, w: 300, h: 200 };
const area = (t: Tile) => t.w * t.h;
const overlap = (a: Tile, b: Tile) =>
  Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) *
  Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

/** A seeded generator of positive values, so a failure can be read again. */
function values(seed: number, n: number): number[] {
  let s = seed;
  return Array.from({ length: n }, () => {
    s = (s * 1_103_515_245 + 12_345) % 2_147_483_648;
    return 1 + (s / 2_147_483_648) * 99;
  });
}

function checkLayout(input: readonly number[], box: Tile) {
  const tiles = squarify(input, box);
  const total = input.reduce((sum, v) => sum + v, 0);
  expect(tiles).toHaveLength(input.length);
  tiles.forEach((tile, i) => {
    // Each area in proportion to its value, the order kept.
    expect(area(tile)).toBeCloseTo(((input[i] ?? 0) / total) * area(box), 6);
    expect(tile.x).toBeGreaterThanOrEqual(box.x - 1e-9);
    expect(tile.y).toBeGreaterThanOrEqual(box.y - 1e-9);
    expect(tile.x + tile.w).toBeLessThanOrEqual(box.x + box.w + 1e-9);
    expect(tile.y + tile.h).toBeLessThanOrEqual(box.y + box.h + 1e-9);
  });
  for (let i = 0; i < tiles.length; i++) {
    for (let j = i + 1; j < tiles.length; j++) {
      expect(overlap(tiles[i] as Tile, tiles[j] as Tile)).toBeLessThan(1e-6);
    }
  }
  return tiles;
}

describe('squarify', () => {
  it('fills the box with tiles in proportion to their values, in bounds and apart', () => {
    for (let seed = 1; seed <= 30; seed++) checkLayout(values(seed, 1 + (seed % 17)), BOX);
    checkLayout(values(7, 12), { x: 0, y: 0, w: 120, h: 900 });
  });

  it('keeps equal tiles near square', () => {
    const tiles = checkLayout(
      Array.from({ length: 12 }, () => 1),
      BOX,
    );
    for (const t of tiles) expect(Math.max(t.w / t.h, t.h / t.w)).toBeLessThan(2);
  });

  it('gives one value the whole box, and none an empty list', () => {
    expect(squarify([5], BOX)).toEqual([BOX]);
    expect(squarify([], BOX)).toEqual([]);
  });

  it('gives a value of zero or less, or an empty box, an empty tile', () => {
    const tiles = squarify([0, 3, -1, 1], BOX);
    expect([tiles[0], tiles[2]].map((t) => t && area(t))).toEqual([0, 0]);
    expect(area(tiles[1] as Tile) + area(tiles[3] as Tile)).toBeCloseTo(area(BOX), 6);
    expect(squarify([1, 2], { ...BOX, w: 0 }).map(area)).toEqual([0, 0]);
  });

  it('places the largest first, at the corner', () => {
    const tiles = squarify([1, 6, 2], BOX);
    expect(tiles[1]).toMatchObject({ x: BOX.x, y: BOX.y });
  });
});
