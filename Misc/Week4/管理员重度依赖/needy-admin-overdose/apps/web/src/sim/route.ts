import type { Cell, Dir, Vec2 } from '../types';

export const DIRS: Record<Dir, readonly [number, number]> = {
  E: [1, 0],
  N: [0, -1],
  W: [-1, 0],
  S: [0, 1],
};
export const OPP: Record<Dir, Dir> = { E: 'W', N: 'S', W: 'E', S: 'N' };
export const key = (x: number, y: number): string => `${x},${y}`;

const sign = (a: number, b: number): number => (a === b ? 0 : a < b ? 1 : -1);

export const dirBetween = (a: Vec2, b: Vec2): Dir | null => {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  if (dx === 1 && dy === 0) return 'E';
  if (dx === -1 && dy === 0) return 'W';
  if (dx === 0 && dy === 1) return 'S';
  if (dx === 0 && dy === -1) return 'N';
  return null;
};

export interface Head extends Vec2 {
  dir?: Dir | null;
}

export interface RoutedCell extends Vec2 {
  dir: Dir;
  from: Dir;
}

export function withDirs(cells: Vec2[]): RoutedCell[] {
  if (!cells.length) return [];
  const out = cells.map((cell) => ({ ...cell, dir: null as Dir | null, from: null as Dir | null }));
  for (let i = 0; i + 1 < out.length; i++) {
    out[i]!.dir = dirBetween(out[i]!, out[i + 1]!);
  }
  out[out.length - 1]!.dir = out.length > 1 ? out[out.length - 2]!.dir : 'E';
  for (let i = 0; i < out.length; i++) {
    out[i]!.from = i === 0 ? OPP[out[i]!.dir!] : OPP[out[i - 1]!.dir!];
  }
  return out.map((cell) => ({ x: cell.x, y: cell.y, dir: cell.dir!, from: cell.from! }));
}

export function runCells(cells: Vec2[], prevHead: Cell | null = null): RoutedCell[] {
  const out = withDirs(cells);
  if (prevHead?.t === 'belt' && out.length) {
    out[0]!.from = prevHead.from ?? OPP[prevHead.dir];
  }
  return out;
}

function lPaths(head: Vec2, tail: Vec2): { hFirst: Vec2[]; vFirst: Vec2[] } {
  const hFirst: Vec2[] = [];
  const sx = sign(head.x, tail.x);
  for (let x = head.x; x !== tail.x + sx; x += sx) hFirst.push({ x, y: head.y });
  const sy = sign(head.y, tail.y);
  for (let y = head.y + sy; y !== tail.y + sy; y += sy) hFirst.push({ x: tail.x, y });

  const vFirst: Vec2[] = [];
  for (let y = head.y; y !== tail.y + sy; y += sy) vFirst.push({ x: head.x, y });
  for (let x = head.x + sx; x !== tail.x + sx; x += sx) vFirst.push({ x, y: tail.y });
  return { hFirst, vFirst };
}

export function orderCells(head: Head, tail: Vec2, prefer: 'H' | 'V' | null = null): Vec2[] {
  if (head.x === tail.x && head.y === tail.y) return [{ x: head.x, y: head.y }];
  if (head.y === tail.y) {
    const sx = sign(head.x, tail.x);
    const cells: Vec2[] = [];
    for (let x = head.x; x !== tail.x + sx; x += sx) cells.push({ x, y: head.y });
    return cells;
  }
  if (head.x === tail.x) {
    const sy = sign(head.y, tail.y);
    const cells: Vec2[] = [];
    for (let y = head.y; y !== tail.y + sy; y += sy) cells.push({ x: head.x, y });
    return cells;
  }
  const { hFirst, vFirst } = lPaths(head, tail);
  let useH = true;
  if (prefer === 'H') useH = true;
  else if (prefer === 'V') useH = false;
  else if (head.dir === 'N' || head.dir === 'S') useH = false;
  return useH ? hFirst : vFirst;
}

export interface RouteOptions {
  prefer?: 'H' | 'V' | null;
  blocked?: Set<string>;
  allow?: Set<string>;
  maxLen?: number;
}

export function route(
  head: Head,
  tail: Vec2,
  {
    prefer = null,
    blocked = new Set<string>(),
    allow = new Set<string>(),
    maxLen = 64,
  }: RouteOptions = {},
): { cells: RoutedCell[]; truncated: boolean } {
  const ordered = orderCells(head, tail, prefer);
  const kept: Vec2[] = [];
  let truncated = false;
  for (const cell of ordered) {
    const cellKey = key(cell.x, cell.y);
    if (kept.length && blocked.has(cellKey) && !allow.has(cellKey)) {
      truncated = true;
      break;
    }
    kept.push(cell);
    if (kept.length >= maxLen) {
      truncated = kept.length < ordered.length;
      break;
    }
  }
  return { cells: withDirs(kept), truncated };
}

interface CellInfo {
  dir: Dir;
  from: Dir | null;
}

function info(value: Cell | string | undefined): CellInfo | null {
  if (!value) return null;
  if (typeof value === 'string') return { dir: value as Dir, from: null };
  if (value.t === 'belt' && DIRS[value.dir]) return { dir: value.dir, from: value.from ?? null };
  return null;
}

export function runEnd(
  cells: Map<string, Cell | string>,
  startKey: string,
): { x: number; y: number; dir: Dir } | null {
  if (!startKey || !cells.has(startKey)) return null;
  if (!info(cells.get(startKey))) return null;
  let current = startKey;
  const seen = new Set<string>();
  while (true) {
    seen.add(current);
    const [x, y] = current.split(',').map(Number) as [number, number];
    const currentInfo = info(cells.get(current))!;
    const nextKey = key(x + DIRS[currentInfo.dir][0], y + DIRS[currentInfo.dir][1]);
    if (!cells.has(nextKey) || seen.has(nextKey)) break;
    const nextInfo = info(cells.get(nextKey));
    if (!nextInfo) break;
    if (
      currentInfo.from != null &&
      nextInfo.from != null &&
      nextInfo.from !== OPP[currentInfo.dir]
    ) {
      break;
    }
    current = nextKey;
  }
  const [ex, ey] = current.split(',').map(Number) as [number, number];
  const endInfo = info(cells.get(current))!;
  return { x: ex, y: ey, dir: endInfo.dir };
}
