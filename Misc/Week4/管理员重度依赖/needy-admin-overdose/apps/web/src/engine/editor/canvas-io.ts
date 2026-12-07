import type { Cell, Dir, Machine, Tap } from '../../types';
import { saveCanvas, state } from '../core';
import { DIR4, FORMAT } from './constants';
import { resetHistory, resetTransient, snapshot } from './history';
import { recalc } from './recalc';
import type { CanvasFile, ParsedCanvas } from './types';
import { events } from '../events';

const isInt = (value: unknown): value is number => Number.isInteger(value);

const parseCellKey = (key: string): [number, number] => {
  const match = /^(-?\d+),(-?\d+)$/.exec(String(key));
  if (!match) throw new Error(`非法格子坐标：${key}`);
  return [Number(match[1]), Number(match[2])];
};

const deriveFrom = (
  beltDirs: Map<string, Dir>,
  x: number,
  y: number,
  dir: Dir,
): Dir => {
  for (const candidate of ['E', 'S', 'W', 'N'] as Dir[]) {
    const bx = x - (candidate === 'E' ? 1 : candidate === 'W' ? -1 : 0);
    const by = y - (candidate === 'S' ? 1 : candidate === 'N' ? -1 : 0);
    if (beltDirs.get(`${bx},${by}`) === candidate && candidate !== dir) return candidate;
  }
  return { E: 'W', N: 'S', W: 'E', S: 'N' }[dir] as Dir;
};

export function exportCanvas(): CanvasFile {
  return {
    format: FORMAT,
    savedAt: new Date().toISOString(),
    w: state.grid.w,
    h: state.grid.h,
    taps: state.grid.taps,
    machines: state.grid.machines,
    cells: [...state.grid.cells],
  };
}

/// 严格校验并将外部画布 JSON 归一化成内部结构；任何不合法都抛错，不碰当前画布。
export function validateCanvas(data: unknown): ParsedCanvas {
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('不是画布对象');
  const file = data as Record<string, unknown>;
  if (file.format !== FORMAT) throw new Error(`格式标记不匹配（需要 ${FORMAT}）`);
  const { w, h } = state.grid;
  if (file.w != null && file.w !== w) throw new Error(`网格宽度不匹配：${String(file.w)} ≠ ${w}`);
  if (file.h != null && file.h !== h) throw new Error(`网格高度不匹配：${String(file.h)} ≠ ${h}`);
  if (!Array.isArray(file.cells) || !Array.isArray(file.machines) || !Array.isArray(file.taps)) {
    throw new Error('缺少 cells / machines / taps 数组');
  }

  // 1) 格子
  const cells = new Map<string, Cell>();
  for (const entry of file.cells) {
    if (!Array.isArray(entry) || entry.length !== 2) throw new Error('cells 条目必须是 [ "x,y", cell ]');
    const key = String(entry[0]);
    const [x, y] = parseCellKey(key);
    if (x < 0 || y < 0 || x >= w || y >= h) throw new Error(`格子坐标越界：${key}`);
    const raw = entry[1] as Record<string, unknown> | null;
    if (!raw || typeof raw !== 'object') throw new Error(`格子 ${key} 内容不是对象`);
    if (cells.has(`${x},${y}`)) throw new Error(`格子重复：${x},${y}`);
    if (raw.t === 'belt') {
      const dir = raw.dir as Dir;
      if (!DIR4.includes(dir)) throw new Error(`格子 ${key} 的传送带方向非法`);
      const from = raw.from as Dir | null | undefined;
      if (from != null && !DIR4.includes(from)) throw new Error(`格子 ${key} 的传送带进料侧非法`);
      if (from != null && from === dir) throw new Error(`格子 ${key} 的进料侧与送出方向相同`);
      cells.set(`${x},${y}`, { t: 'belt', dir, from: from ?? null });
    } else if (raw.t === 'split') {
      const mode = raw.mode;
      if (mode !== 'split' && mode !== 'merge') throw new Error(`格子 ${key} 的分汇流器模式非法`);
      const rot = raw.rot;
      if (!isInt(rot)) throw new Error(`格子 ${key} 的分汇流器朝向非法`);
      cells.set(`${x},${y}`, { t: 'split', mode, rot: ((rot % 4) + 4) % 4, pos: [x, y] });
    } else {
      throw new Error(`格子 ${key} 的类型非法：${String(raw.t)}`);
    }
  }

  // 旧文件没有 from 时，按相邻带子的旧规则补一次
  const beltDirs = new Map<string, Dir>();
  for (const [key, cell] of cells) if (cell.t === 'belt') beltDirs.set(key, cell.dir);
  for (const [key, cell] of cells) {
    if (cell.t !== 'belt' || cell.from) continue;
    const [x, y] = key.split(',').map(Number) as [number, number];
    cell.from = deriveFrom(beltDirs, x, y, cell.dir);
  }

  // 2) 制造机（3x3 越界、配方索引、与已有格子/其它机器重叠）
  const machines: Machine[] = [];
  const occupied = new Map<string, 'cell' | 'machine'>();
  for (const key of cells.keys()) occupied.set(key, 'cell');
  for (const rawMachine of file.machines) {
    if (!rawMachine || typeof rawMachine !== 'object') throw new Error('machines 条目不是对象');
    const raw = rawMachine as Record<string, unknown>;
    const x = Number(raw.x);
    const y = Number(raw.y);
    if (!isInt(x) || !isInt(y)) throw new Error('制造机坐标必须是整数');
    if (x < 0 || y < 0 || x + 3 > w || y + 3 > h) throw new Error(`制造机越界：(${x},${y})`);
    let chain: number | null = null;
    if (raw.chain != null) {
      const rawChain = Number(raw.chain);
      if (!isInt(rawChain) || rawChain < 0 || rawChain >= (state.book?.chains.length ?? 0)) {
        throw new Error(`制造机配方索引非法：${String(raw.chain)}`);
      }
      chain = rawChain;
    }
    const rawRot = raw.rot;
    const rot = isInt(rawRot) ? ((rawRot % 4) + 4) % 4 : 0;
    for (let dy = 0; dy < 3; dy++) {
      for (let dx = 0; dx < 3; dx++) {
        const key = `${x + dx},${y + dy}`;
        if (occupied.has(key)) throw new Error(`制造机与已有内容重叠：${key}`);
        occupied.set(key, 'machine');
      }
    }
    machines.push({ x, y, chain, rot });
  }

  // 3) 取料口（行号、原料、速率、行重复）
  const materials = new Set((state.book?.materials ?? []).map((material) => material.name));
  const taps: Tap[] = [];
  const rows = new Set<number>();
  for (const rawTap of file.taps) {
    if (!rawTap || typeof rawTap !== 'object') throw new Error('taps 条目不是对象');
    const raw = rawTap as Record<string, unknown>;
    const y = Number(raw.y);
    if (!isInt(y) || y < 0 || y >= h) throw new Error(`取料口行号越界：${String(raw.y)}`);
    if (rows.has(y)) throw new Error(`取料口行重复：${y}`);
    rows.add(y);
    const item = raw.item == null ? null : String(raw.item);
    if (item != null && !materials.has(item)) throw new Error(`未知原料：${item}`);
    const rawRate = raw.rate == null ? 0 : Number(raw.rate);
    if (!isInt(rawRate) || rawRate < 0 || rawRate > 100000) {
      throw new Error(`取料速率非法：${String(raw.rate)}`);
    }
    taps.push({
      id: typeof raw.id === 'string' ? raw.id : `${Date.now()}-${y}`,
      y,
      item,
      rate: rawRate,
    });
  }

  return { cells, machines, taps };
}

/// 原子导入：先严格校验，全部通过后再替换；重算异常会回滚到导入前。
export function importCanvas(data: unknown): void {
  const parsed = validateCanvas(data);
  const backup = snapshot();
  try {
    state.grid.cells = parsed.cells;
    state.grid.machines = parsed.machines;
    state.grid.taps = parsed.taps;
    resetTransient();
    resetHistory();
    state.dirty = true;
    recalc();
    events.onStateChanged();
    saveCanvas();
  } catch (err) {
    const backupData = JSON.parse(backup) as {
      cells?: [string, Cell][];
      machines?: Machine[];
      taps?: Tap[];
    };
    state.grid.cells = new Map(backupData.cells ?? []);
    state.grid.machines = backupData.machines ?? [];
    state.grid.taps = backupData.taps ?? [];
    resetTransient();
    state.dirty = true;
    recalc();
    throw err;
  }
}

export function newCanvas(): void {
  state.grid.cells = new Map();
  state.grid.machines = [];
  state.grid.taps = [];
  resetTransient();
  resetHistory();
  state.dirty = true;
  recalc();
  events.onStateChanged();
  saveCanvas();
}
