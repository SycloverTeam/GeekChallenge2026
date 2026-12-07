import type { Cell, Dir, Machine, Tap } from '../../types';
import { OPP } from '../../sim/route';
import { log } from './log';
import { state } from './state';

export function saveCanvas(): void {
  try {
    localStorage.setItem(
      'canvas',
      JSON.stringify({
        cells: [...state.grid.cells],
        machines: state.grid.machines,
        taps: state.grid.taps,
      }),
    );
    state.lastSaved = Date.now();
  } catch {
    /* ignore */
  }
}

export function loadCanvas(): void {
  try {
    const raw = localStorage.getItem('canvas');
    if (!raw) return;
    const data = JSON.parse(raw) as {
      cells?: [string, Cell][];
      machines?: Machine[];
      taps?: Tap[];
    };
    state.grid.cells = new Map(data.cells ?? []);
    state.grid.machines = data.machines ?? [];
    state.grid.taps = data.taps ?? [];

    // 旧存档的传送带没有 from：按旧渲染规则补一次，之后方向就固定下来。
    const beltDirs = new Map<string, Dir>();
    for (const [key, cell] of state.grid.cells) {
      if (cell.t === 'belt') beltDirs.set(key, cell.dir);
    }
    for (const [key, cell] of state.grid.cells) {
      if (cell.t !== 'belt' || cell.from) continue;
      const [x, y] = key.split(',').map(Number) as [number, number];
      let from: Dir | null = null;
      for (const dir of ['E', 'S', 'W', 'N'] as Dir[]) {
        const bx = x - (dir === 'E' ? 1 : dir === 'W' ? -1 : 0);
        const by = y - (dir === 'S' ? 1 : dir === 'N' ? -1 : 0);
        if (beltDirs.get(`${bx},${by}`) === dir && dir !== cell.dir) {
          from = dir;
          break;
        }
      }
      cell.from = from ?? OPP[cell.dir];
    }
    log(
      '恢复本地画布',
      `${state.grid.cells.size} 格 / ${state.grid.machines.length} 台 / ${state.grid.taps.length} 取料口`,
    );
  } catch {
    /* ignore */
  }
}
