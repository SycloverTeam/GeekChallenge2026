import type { Vec2 } from '../../types';
import { H, W, log, state, turnCW } from '../core';
import type { PickedGroup } from '../core/state';
import { OPP, key as ck } from '../../sim/route';
import { events } from '../events';
import { pushHistory } from './history';
import { recalc } from './recalc';
import { bboxOf, captureInRect } from './selection';

const machineAt = (c: Vec2): boolean =>
  state.grid.machines.some(
    (m) => c.x >= m.x && c.x < m.x + 3 && c.y >= m.y && c.y < m.y + 3,
  );

function canPlace(group: PickedGroup, nx0: number, ny0: number): boolean {
  const busy = (x: number, y: number): boolean =>
    state.grid.cells.has(ck(x, y)) || machineAt({ x, y });
  for (const cell of group.cells) {
    const x = nx0 + cell.dx;
    const y = ny0 + cell.dy;
    if (x < 0 || y < 0 || x >= W || y >= H || busy(x, y)) return false;
  }
  for (const machine of group.machines) {
    for (let dy = 0; dy < 3; dy++) {
      for (let dx = 0; dx < 3; dx++) {
        const x = nx0 + machine.dx + dx;
        const y = ny0 + machine.dy + dy;
        if (x < 0 || y < 0 || x >= W || y >= H || busy(x, y)) return false;
      }
    }
  }
  return true;
}

export function placePicked(cell: Vec2): void {
  const group = state.sel.picked;
  if (!group) return;
  if (!canPlace(group, cell.x, cell.y)) {
    log('放置-失败（被占）', `(${cell.x},${cell.y})`);
    events.onHint('这里放不下');
    return;
  }
  for (const entry of group.cells) {
    state.grid.cells.set(ck(cell.x + entry.dx, cell.y + entry.dy), { ...entry.c });
  }
  for (const machine of group.machines) {
    state.grid.machines.push({
      x: cell.x + machine.dx,
      y: cell.y + machine.dy,
      chain: machine.chain,
      rot: machine.rot,
    });
  }
  state.sel.picked = null;
  state.sel.rect = {
    x0: cell.x,
    y0: cell.y,
    x1: cell.x + group.w - 1,
    y1: cell.y + group.h - 1,
  };
  log(
    '放置-落地',
    `(${cell.x},${cell.y})`,
    `${group.cells.length} 格 / ${group.machines.length} 台`,
  );
  recalc();
  state.dirty = true;
  events.onStateChanged();
}

function rotateGroup(group: PickedGroup): void {
  const w = group.w;
  const h = group.h;
  for (const cell of group.cells) {
    const { dx, dy } = cell;
    cell.dx = h - 1 - dy;
    cell.dy = dx;
    if (cell.c.t === 'belt') {
      cell.c.from = turnCW(cell.c.from ?? OPP[cell.c.dir]);
      cell.c.dir = turnCW(cell.c.dir);
    } else if (cell.c.t === 'split') {
      cell.c.rot = (cell.c.rot + 1) % 4;
    }
  }
  for (const machine of group.machines) {
    const { dx, dy } = machine;
    machine.dx = h - 3 - dy;
    machine.dy = dx;
    machine.rot = (machine.rot + 1) % 4;
  }
  group.w = h;
  group.h = w;
}

export function rotatePicked(): void {
  if (!state.sel.picked) return;
  rotateGroup(state.sel.picked);
  log('R-旋转拿起组 ->', `${state.sel.picked.w}x${state.sel.picked.h}`);
  state.dirty = true;
}

export function rotateInPlace(): void {
  const rect = state.sel.rect;
  if (!rect) return;
  const cap = captureInRect(rect);
  const bb = bboxOf(cap);
  if (!bb) return;
  pushHistory();
  const group: PickedGroup = {
    ox: bb.x0,
    oy: bb.y0,
    w: bb.x1 - bb.x0 + 1,
    h: bb.y1 - bb.y0 + 1,
    cells: cap.cells.map((cell) => ({
      dx: cell.x - bb.x0,
      dy: cell.y - bb.y0,
      c: { ...cell.c },
    })),
    machines: cap.machines.map((machine) => ({
      dx: machine.x - bb.x0,
      dy: machine.y - bb.y0,
      chain: machine.chain,
      rot: machine.rot ?? 0,
    })),
  };
  for (const cell of cap.cells) state.grid.cells.delete(ck(cell.x, cell.y));
  state.grid.machines = state.grid.machines.filter((m) => !cap.machines.includes(m));
  rotateGroup(group);
  if (!canPlace(group, bb.x0, bb.y0)) {
    for (const cell of cap.cells) state.grid.cells.set(ck(cell.x, cell.y), cell.c);
    state.grid.machines.push(...cap.machines);
    events.onHint('旋转后放不下');
    return;
  }
  for (const cell of group.cells) {
    state.grid.cells.set(ck(bb.x0 + cell.dx, bb.y0 + cell.dy), cell.c);
  }
  for (const machine of group.machines) {
    state.grid.machines.push({
      x: bb.x0 + machine.dx,
      y: bb.y0 + machine.dy,
      chain: machine.chain,
      rot: machine.rot,
    });
  }
  state.sel.rect = {
    x0: bb.x0,
    y0: bb.y0,
    x1: bb.x0 + group.w - 1,
    y1: bb.y0 + group.h - 1,
  };
  log('R-原地旋转选区 ->', `${group.w}x${group.h}`);
  recalc();
  state.dirty = true;
}
