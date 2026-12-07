import type { BeltCell, Book, Cell, Chain, Dir, FlowItem, Grid, Machine } from '../types';

export const DIRS: Record<Dir, readonly [number, number]> = {
  E: [1, 0],
  N: [0, -1],
  W: [-1, 0],
  S: [0, 1],
};
export const MODEL_VERSION = 'model-5';
const OPP: Record<Dir, Dir> = { E: 'W', N: 'S', W: 'E', S: 'N' };
const SIDES: Dir[] = ['N', 'E', 'S', 'W'];
const key = (x: number, y: number): string => `${x},${y}`;

const CW_SIDES: Dir[] = ['W', 'N', 'E', 'S'];
export function sidesOf(rot: number): [Dir, Dir] {
  const inSide = CW_SIDES[((rot % 4) + 4) % 4]!;
  return [inSide, OPP[inSide]];
}

const CW_ROT: Dir[] = ['N', 'E', 'S', 'W'];
export function rotateSide(side: Dir, rot: number): Dir {
  return CW_ROT[((CW_ROT.indexOf(side) + rot) % 4 + 4) % 4]!;
}

function onSide(x: number, y: number, m: Machine, side: Dir): boolean {
  const mid = (a: number, b: number): boolean => a >= b && a < b + 3;
  if (side === 'W') return x === m.x - 1 && mid(y, m.y);
  if (side === 'E') return x === m.x + 3 && mid(y, m.y);
  if (side === 'N') return y === m.y - 1 && mid(x, m.x);
  return y === m.y + 3 && mid(x, m.x);
}

export interface MachineInfo {
  x: number;
  y: number;
  chain: number | null;
  rot: number;
  inSide: Dir;
  outSide: Dir;
  ins: Record<string, number>;
  run: number;
}

export interface EvalResult {
  flow: Map<string, FlowItem>;
  lambda: number[];
  finalProducts: Record<string, number>;
  machines: MachineInfo[];
}

export function evaluate(grid: Grid, book: Book): EvalResult {
  const { w, h } = grid;
  const chains = book.chains;
  const cellAt = (x: number, y: number): Cell | undefined => grid.cells.get(key(x, y));
  const inBounds = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < w && y < h;
  const step = (x: number, y: number, d: Dir): [number, number] => [
    x + DIRS[d][0],
    y + DIRS[d][1],
  ];

  let flow = new Map<string, FlowItem>();
  const lambda = new Array<number>(chains.length).fill(0);
  let lastInfo: MachineInfo[] = [];

  function feed(
    x: number,
    y: number,
    cell: BeltCell,
    prev: Map<string, FlowItem>,
  ): FlowItem | null {
    const [bx, by] = step(x, y, cell.from ?? OPP[cell.dir]);
    if (!inBounds(bx, by)) {
      const tap = grid.taps.find((t) => t.y === y && t.item && t.rate > 0);
      return tap ? { item: tap.item!, rate: tap.rate } : null;
    }
    return prev.get(key(bx, by)) ?? null;
  }

  const T = Math.min(400, 4 * w * h);
  for (let iter = 0; iter < T; iter++) {
    const next = new Map<string, FlowItem>();
    const lam = new Array<number>(chains.length).fill(0);
    const info: MachineInfo[] = [];

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const cell = cellAt(x, y);
        if (!cell || cell.t !== 'belt') continue;
        const got = feed(x, y, cell, flow);
        if (got) next.set(key(x, y), got);
      }
    }

    for (const m of grid.machines) {
      const [inSide, outSide] = sidesOf(m.rot ?? 0);
      const ins: Record<string, number> = {};
      const outs: [number, number, Dir][] = [];
      const chainIdx = m.chain;
      if (chainIdx == null) {
        info.push({ x: m.x, y: m.y, chain: null, rot: m.rot ?? 0, inSide, outSide, ins, run: 0 });
        continue;
      }
      const chain = chains[chainIdx];
      if (!chain) {
        info.push({ x: m.x, y: m.y, chain: chainIdx, rot: m.rot ?? 0, inSide, outSide, ins, run: 0 });
        continue;
      }
      for (let dy = -1; dy <= 3; dy++) {
        for (let dx = -1; dx <= 3; dx++) {
          const x = m.x + dx;
          const y = m.y + dy;
          if (!inBounds(x, y)) continue;
          const cell = cellAt(x, y);
          if (!cell || cell.t !== 'belt') continue;
          const [nx, ny] = step(x, y, cell.dir);
          const targetInside = nx >= m.x && nx < m.x + 3 && ny >= m.y && ny < m.y + 3;
          const [bx, by] = step(x, y, OPP[cell.dir]);
          const behindInside = bx >= m.x && bx < m.x + 3 && by >= m.y && by < m.y + 3;
          if (targetInside && onSide(x, y, m, inSide)) {
            const f = flow.get(key(x, y));
            if (f) ins[f.item] = (ins[f.item] ?? 0) + f.rate;
          } else if (behindInside && onSide(x, y, m, outSide)) {
            outs.push([x, y, cell.dir]);
          }
        }
      }

      const [inSpec, outSpec] = chainSpec(chain);
      let run: number | null = null;
      for (const [item, speed] of Object.entries(inSpec)) {
        const have = ins[item] ?? 0;
        const r = Math.floor(have / speed);
        run = run === null ? r : Math.min(run, r);
      }
      run = run ?? 0;
      if (run > 0) {
        lam[chainIdx] = (lam[chainIdx] ?? 0) + run;
        const items = Object.entries(outSpec);
        for (let i = 0; i < items.length; i++) {
          const [item, speed] = items[i]!;
          const rate = run * speed;
          const port = outs[i];
          if (port) next.set(key(port[0], port[1]), { item, rate });
        }
      }
      info.push({
        x: m.x,
        y: m.y,
        chain: chainIdx,
        rot: m.rot ?? 0,
        inSide,
        outSide,
        ins,
        run,
      });
    }

    for (const cell of grid.cells.values()) {
      if (cell.t !== 'split') continue;
      const [sx, sy] = cell.pos;
      const single = rotateSide(cell.mode === 'split' ? 'N' : 'S', cell.rot ?? 0);
      const arriving: Record<string, FlowItem> = {};
      for (const side of SIDES) {
        const [nx, ny] = step(sx, sy, side);
        const neighbor = cellAt(nx, ny);
        const f = flow.get(key(nx, ny));
        if (neighbor && neighbor.t === 'belt' && neighbor.dir === OPP[side] && f) {
          arriving[side] = f;
        }
      }
      if (cell.mode === 'split') {
        const inFlow = arriving[single];
        if (!inFlow) continue;
        const outputs = SIDES.filter((side) => side !== single);
        for (const side of outputs) {
          const [nx, ny] = step(sx, sy, side);
          if (inBounds(nx, ny)) {
            next.set(key(nx, ny), {
              item: inFlow.item,
              rate: Math.floor(inFlow.rate / outputs.length),
            });
          }
        }
      } else {
        let total = 0;
        let item: string | null = null;
        for (const side of SIDES) {
          if (side === single) continue;
          const f = arriving[side];
          if (!f) continue;
          total += f.rate;
          item = item ?? f.item;
        }
        if (total > 0) {
          const [nx, ny] = step(sx, sy, single);
          if (inBounds(nx, ny)) next.set(key(nx, ny), { item: item!, rate: total });
        }
      }
    }

    flow = next;
    lastInfo = info;
    for (let i = 0; i < lam.length; i++) {
      lambda[i] = Math.max(lambda[i] ?? 0, lam[i] ?? 0);
    }
  }

  const materials = new Set((book.materials ?? []).map((m) => m.name));
  const net: Record<string, number> = {};
  chains.forEach((chain, j) => {
    const l = lambda[j] ?? 0;
    if (!l) return;
    const [ins, outs] = chainSpec(chain);
    for (const [item, s] of Object.entries(outs)) net[item] = (net[item] ?? 0) + s * l;
    for (const [item, s] of Object.entries(ins)) net[item] = (net[item] ?? 0) - s * l;
  });
  const finalProducts: Record<string, number> = {};
  for (const [item, value] of Object.entries(net)) {
    if (!materials.has(item) && value > 0) finalProducts[item] = value;
  }

  return { flow, lambda, finalProducts, machines: lastInfo };
}

function chainSpec(chain: Chain): [Record<string, number>, Record<string, number>] {
  let ins = chain.inputs;
  let outs = chain.outputs;
  if (ins === undefined && chain.input !== undefined) ins = { [chain.input]: chain.speed ?? 1 };
  if (outs === undefined && chain.output !== undefined) outs = { [chain.output]: chain.speed ?? 1 };
  return [ins ?? {}, outs ?? {}];
}

export interface WitnessResult {
  ok: boolean;
  why?: string;
}

export function checkWitness(lambda: number[], book: Book): WitnessResult {
  const materials: Record<string, number> = Object.fromEntries(
    book.materials.map((m) => [m.name, m.rate]),
  );
  const used: Record<string, number> = {};
  const net: Record<string, number> = {};
  for (let j = 0; j < book.chains.length; j++) {
    const chain = book.chains[j]!;
    const lam = lambda[j] ?? 0;
    if (!Number.isInteger(lam) || lam < 0 || lam >= 8) {
      return { ok: false, why: `链 ${j} 倍率非法：${lam}` };
    }
    const [ins, outs] = chainSpec(chain);
    for (const [item, s] of Object.entries(ins)) {
      if (item in materials) used[item] = (used[item] ?? 0) + s * lam;
      net[item] = (net[item] ?? 0) - s * lam;
    }
    for (const [item, s] of Object.entries(outs)) {
      net[item] = (net[item] ?? 0) + s * lam;
    }
  }
  for (const [item, cap] of Object.entries(materials)) {
    if ((used[item] ?? 0) > cap) {
      return { ok: false, why: `原料「${item}」超采：${used[item]} > ${cap}` };
    }
  }
  for (const [item, value] of Object.entries(net)) {
    if (!(item in materials) && value < 0) {
      return { ok: false, why: `中间品「${item}」净收支为负：${value}` };
    }
  }
  return { ok: true };
}
