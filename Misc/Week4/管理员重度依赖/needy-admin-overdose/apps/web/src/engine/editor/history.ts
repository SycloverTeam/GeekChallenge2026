import type { Cell, Machine, Tap } from '../../types';
import { state } from '../core';
import { HISTORY_LIMIT } from './constants';
import { recalc } from './recalc';
import { events } from '../events';

// 只记录网格结构快照（cells/machines/taps）；工具切换、镜头、选区临时拿起不入栈。
let history: string[] = [];
let future: string[] = [];

export const snapshot = (): string =>
  JSON.stringify({
    cells: [...state.grid.cells],
    machines: state.grid.machines,
    taps: state.grid.taps,
  });

export function pushHistory(): void {
  history.push(snapshot());
  if (history.length > HISTORY_LIMIT) history.shift();
  future = [];
}

export function dropHistory(): void {
  history.pop();
}

export const canUndo = (): boolean => history.length > 0;
export const canRedo = (): boolean => future.length > 0;

export function resetHistory(): void {
  history = [];
  future = [];
}

export function resetTransient(): void {
  state.drawing = null;
  state.pending = null;
  state.tapEdit = null;
  state.selMachine = null;
  state.sel = { rect: null, drag: null, picked: null };
}

function restoreSnapshot(raw: string): void {
  const data = JSON.parse(raw) as {
    cells?: [string, Cell][];
    machines?: Machine[];
    taps?: Tap[];
  };
  state.grid.cells = new Map(data.cells ?? []);
  state.grid.machines = data.machines ?? [];
  state.grid.taps = data.taps ?? [];
  resetTransient();
  state.dirty = true;
  recalc();
  events.onStateChanged();
}

export function undo(): void {
  if (!history.length) return;
  future.push(snapshot());
  restoreSnapshot(history.pop()!);
}

export function redo(): void {
  if (!future.length) return;
  history.push(snapshot());
  restoreSnapshot(future.pop()!);
}
