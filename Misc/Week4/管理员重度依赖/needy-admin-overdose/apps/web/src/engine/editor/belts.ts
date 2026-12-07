import type { Dir, Vec2 } from '../../types';
import { H, W, log, state, validateBeltPath } from '../core';
import { rotateSide } from '../../sim/model';
import { OPP, key as ck, orderCells, runCells } from '../../sim/route';
import { DIRCN } from './constants';
import { pushHistory } from './history';
import { recalc } from './recalc';
import { events } from '../events';

const sideCN = (sides: Dir[]): string => sides.map((side) => DIRCN[side]).join('/');

const machineAt = (c: Vec2): boolean =>
  state.grid.machines.some(
    (m) => c.x >= m.x && c.x < m.x + 3 && c.y >= m.y && c.y < m.y + 3,
  );

export function splitterPorts(
  mode: 'split' | 'merge',
  rot: number,
): { in: Dir[]; out: Dir[] } {
  const sides: Dir[] = ['N', 'E', 'S', 'W'];
  if (mode === 'split') {
    const inSide = rotateSide('N', rot);
    return { in: [inSide], out: sides.filter((side) => side !== inSide) };
  }
  const outSide = rotateSide('S', rot);
  return { in: sides.filter((side) => side !== outSide), out: [outSide] };
}

export function beltClick(c: Vec2): void {
  if (c.x < 0 || c.y < 0 || c.x >= W || c.y >= H) return;
  if (!state.drawing) {
    let head: { x: number; y: number; dir: Dir | null } = { x: c.x, y: c.y, dir: null };
    const existing = state.grid.cells.get(ck(c.x, c.y));
    if (existing?.t === 'belt') head = { x: c.x, y: c.y, dir: existing.dir };
    state.drawing = { head, hover: { ...c } };
    log('传送带-定头', `(${head.x},${head.y})`, head.dir ? '接续朝向 ' + head.dir : '新起');
  } else {
    const head = state.drawing.head;
    if (head.x === c.x && head.y === c.y) {
      // 头=尾：放单格传送带（默认朝右 E）；该格已是设备则不动
      if (!state.grid.cells.has(ck(head.x, head.y))) {
        pushHistory();
        state.grid.cells.set(ck(head.x, head.y), { t: 'belt', dir: 'E', from: 'W' });
        log('传送带-单格落地', `(${head.x},${head.y})E`);
      } else {
        log('传送带-同一格已是设备，未改动');
      }
      state.drawing = null;
      state.dirty = true;
      recalc();
      return events.onHintsChanged();
    }
    const ordered = orderCells(head, c, state.prefer);
    const err = validateBeltPath(head, c, ordered);
    if (err) {
      log('传送带-非法', err, ordered);
      events.onHint(err);
      return;
    }
    const prevHead = state.grid.cells.get(ck(head.x, head.y)); // 接续旧带时保留它的进料侧
    const cells = runCells(ordered, prevHead ?? null);
    pushHistory();
    for (const cell of cells) {
      state.grid.cells.set(ck(cell.x, cell.y), {
        t: 'belt',
        dir: cell.dir,
        from: cell.from,
      });
    }
    log(
      '传送带-落地',
      `${cells.length} 格`,
      cells.map((cell) => `(${cell.x},${cell.y})${cell.dir}`).join(' '),
    );
    state.drawing = null;
  }
  state.dirty = true;
  recalc();
  events.onHintsChanged();
}

/// 分/汇流器：首点在地图上放预览（可 R 旋转），次点正式放置。
export function splitterClick(c: Vec2): void {
  if (state.pending?.t === 'split') {
    const pending = state.pending;
    pushHistory();
    state.grid.cells.set(ck(pending.pos[0], pending.pos[1]), {
      t: 'split',
      mode: pending.mode,
      rot: pending.rot,
      pos: [pending.pos[0], pending.pos[1]],
    });
    const ports = splitterPorts(pending.mode, pending.rot);
    log(
      '分/汇流器-落地',
      pending.mode === 'split' ? '分流器' : '汇流器',
      `(${pending.pos[0]},${pending.pos[1]})`,
      `进=${sideCN(ports.in)} 出=${sideCN(ports.out)}`,
      `${(pending.rot % 4) * 90}deg`,
    );
    state.pending = null;
    recalc();
    state.dirty = true;
    events.onStateChanged();
    return;
  }
  if (c.x < 0 || c.y < 0 || c.x >= W || c.y >= H) return;
  if (state.grid.cells.has(ck(c.x, c.y)) || machineAt(c)) return;
  state.pending = {
    t: 'split',
    mode: state.tool === 'diverter' ? 'split' : 'merge',
    rot: 0,
    pos: [c.x, c.y],
  };
  const preview = splitterPorts(state.pending.mode, 0);
  log(
    '分/汇流器-预览',
    state.pending.mode === 'split' ? '分流器' : '汇流器',
    `(${c.x},${c.y})`,
    `进=${sideCN(preview.in)} 出=${sideCN(preview.out)}`,
    'R 旋转，再点一次落地',
  );
  state.dirty = true;
  events.onStateChanged();
}
