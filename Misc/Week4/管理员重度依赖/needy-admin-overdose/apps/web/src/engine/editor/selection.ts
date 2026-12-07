import type { Cell, Machine, Rect } from '../../types';
import { inRect, log, rectOf, state } from '../core';
import type { PickedGroup } from '../core/state';
import { key as ck } from '../../sim/route';
import { dropHistory, pushHistory } from './history';
import { recalc } from './recalc';
import { events } from '../events';

export interface Capture {
  cells: { x: number; y: number; c: Cell }[];
  machines: Machine[];
}

export function captureInRect(rect: Rect): Capture {
  const cells: Capture['cells'] = [];
  for (const [key, cell] of state.grid.cells) {
    const [x, y] = key.split(',').map(Number) as [number, number];
    if (x >= 0 && inRect(x, y, rect)) cells.push({ x, y, c: cell });
  }
  const machines = state.grid.machines.filter((m) => {
    const corners: [number, number][] = [
      [m.x, m.y],
      [m.x + 2, m.y],
      [m.x, m.y + 2],
      [m.x + 2, m.y + 2],
    ];
    return corners.some(([x, y]) => inRect(x, y, rect));
  });
  return { cells, machines };
}

export function bboxOf(capture: Capture): Rect | null {
  let x0 = Infinity;
  let y0 = Infinity;
  let x1 = -Infinity;
  let y1 = -Infinity;
  const up = (x: number, y: number): void => {
    x0 = Math.min(x0, x);
    y0 = Math.min(y0, y);
    x1 = Math.max(x1, x);
    y1 = Math.max(y1, y);
  };
  for (const cell of capture.cells) up(cell.x, cell.y);
  for (const machine of capture.machines) {
    up(machine.x, machine.y);
    up(machine.x + 2, machine.y + 2);
  }
  return x0 === Infinity ? null : { x0, y0, x1, y1 };
}

export function finalizeSelection(): void {
  const drag = state.sel.drag;
  state.sel.drag = null;
  if (!drag) return;
  const r0 = rectOf(drag.a, drag.b);
  const cap = captureInRect(r0);
  // 取料口在墙上（x=-1）：只有拖拽矩形**覆盖到墙那一列**才选中这些行上的取料口
  const taps = state.grid.taps.filter(
    (tap) => r0.x0 <= -1 && -1 <= r0.x1 && tap.y >= r0.y0 && tap.y <= r0.y1,
  );
  let rect = bboxOf(cap); // 建筑的最小矩形
  if (taps.length) {
    const ys = taps.map((tap) => tap.y);
    const tapBox: Rect = { x0: -1, y0: Math.min(...ys), x1: -1, y1: Math.max(...ys) };
    rect = rect
      ? {
          x0: Math.min(rect.x0, tapBox.x0),
          y0: Math.min(rect.y0, tapBox.y0),
          x1: Math.max(rect.x1, tapBox.x1),
          y1: Math.max(rect.y1, tapBox.y1),
        }
      : tapBox;
  }
  state.sel.rect = rect ?? r0; // 都没有就保留原始拖拽矩形（点击时为 1x1）
  const rr = state.sel.rect!;
  log(
    '范围选择',
    `(${rr.x0},${rr.y0})-(${rr.x1},${rr.y1})`,
    `建筑 ${cap.cells.length} 格 / ${cap.machines.length} 台 / ${taps.length} 取料口`,
  );
  state.dirty = true;
}

export function pickUp(): void {
  const rect = state.sel.rect;
  if (!rect || state.sel.picked) return;
  const cap = captureInRect(rect);
  if (!cap.cells.length && !cap.machines.length) {
    log('M-拿起：选区内没有网格建筑（取料口不参与移动）');
    return;
  }
  pushHistory();
  const group: PickedGroup = {
    ox: rect.x0,
    oy: rect.y0,
    w: rect.x1 - rect.x0 + 1,
    h: rect.y1 - rect.y0 + 1,
    cells: [],
    machines: [],
  };
  for (const cell of cap.cells) {
    group.cells.push({ dx: cell.x - rect.x0, dy: cell.y - rect.y0, c: { ...cell.c } });
  }
  for (const machine of cap.machines) {
    group.machines.push({
      dx: machine.x - rect.x0,
      dy: machine.y - rect.y0,
      chain: machine.chain,
      rot: machine.rot ?? 0,
    });
  }
  for (const cell of cap.cells) state.grid.cells.delete(ck(cell.x, cell.y));
  state.grid.machines = state.grid.machines.filter((m) => !cap.machines.includes(m));
  state.sel.picked = group;
  log(
    'M-拿起',
    `(${group.ox},${group.oy}) ${group.w}x${group.h}`,
    `${group.cells.length} 格 / ${group.machines.length} 台`,
  );
  recalc();
  state.dirty = true;
  events.onStateChanged();
}

export function cancelPick(): void {
  const group = state.sel.picked;
  if (!group) return;
  dropHistory(); // 拿起又取消 = 没有发生编辑，撤掉拿起时压入的快照
  for (const cell of group.cells) {
    state.grid.cells.set(ck(group.ox + cell.dx, group.oy + cell.dy), { ...cell.c });
  }
  for (const machine of group.machines) {
    state.grid.machines.push({
      x: group.ox + machine.dx,
      y: group.oy + machine.dy,
      chain: machine.chain,
      rot: machine.rot,
    });
  }
  state.sel.picked = null;
  log('收回-恢复原状', `(${group.ox},${group.oy}) ${group.w}x${group.h}`);
  recalc();
  state.dirty = true;
  events.onStateChanged();
}

/// F（收回）= 用橡皮删掉选中的建筑（拿起中则丢弃拿起组）。与 Esc/右键的"取消并复原"不同。
export function deleteSelection(): void {
  if (state.sel.picked) {
    const group = state.sel.picked;
    log('F-收回（删除拿起组）', `${group.cells.length} 格 / ${group.machines.length} 台`);
    state.sel.picked = null; // 拿起时已从网格移除，直接丢弃
    state.sel.rect = null;
  } else if (state.sel.rect) {
    const rect = state.sel.rect;
    const cap = captureInRect(rect);
    // 取料口在墙上（x=-1）：只有选区**覆盖到墙那一列**才算选中
    const taps = state.grid.taps.filter(
      (tap) => rect.x0 <= -1 && -1 <= rect.x1 && tap.y >= rect.y0 && tap.y <= rect.y1,
    );
    log(
      'F-收回（删除选中建筑）',
      `${cap.cells.length} 格 / ${cap.machines.length} 台 / ${taps.length} 取料口`,
    );
    if (cap.cells.length || cap.machines.length || taps.length) pushHistory();
    for (const cell of cap.cells) state.grid.cells.delete(ck(cell.x, cell.y));
    state.grid.machines = state.grid.machines.filter((m) => !cap.machines.includes(m));
    state.grid.taps = state.grid.taps.filter((tap) => !taps.includes(tap));
    state.sel.rect = null;
  } else {
    return;
  }
  recalc();
  state.dirty = true;
  events.onStateChanged();
}
