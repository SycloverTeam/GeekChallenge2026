import type { Machine, Tap, Vec2 } from '../../types';
import { H, W, displayName, log, state } from '../core';
import { key as ck } from '../../sim/route';
import { beltClick, splitterClick } from './belts';
import { pushHistory } from './history';
import { recalc } from './recalc';
import { placePicked } from './move';
import { events } from '../events';

export function machineContaining(c: Vec2): Machine | null {
  return (
    state.grid.machines.find(
      (m) => c.x >= m.x && c.x < m.x + 3 && c.y >= m.y && c.y < m.y + 3,
    ) ?? null
  );
}

export const tapAtRow = (y: number): Tap | null =>
  state.grid.taps.find((tap) => tap.y === y) ?? null;

export function placeTap(y: number): void {
  pushHistory();
  const quantum = state.book?.wallRateQuantum ?? 6;
  const tap: Tap = {
    id: `${Date.now()}-${y}`,
    y,
    item: null,
    rate: state.lastTap?.rate ?? quantum,
  };
  state.grid.taps.push(tap);
  state.tapEdit = tap;
  state.ui.subpanelClosed = false;
  log('取料口-放置', `第 ${y} 行`, '默认空');
  recalc();
  events.onStateChanged();
  state.dirty = true;
}

export function eraseAt(c: Vec2): void {
  log('橡皮-删除', c.x === -1 ? `墙第 ${c.y} 行` : `(${c.x},${c.y})`);
  if (c.x === -1) {
    if (!tapAtRow(c.y)) return;
    pushHistory();
    state.grid.taps = state.grid.taps.filter((tap) => tap.y !== c.y);
    if (state.tapEdit && state.tapEdit.y === c.y) state.tapEdit = null;
    return;
  }
  if (!state.grid.cells.has(ck(c.x, c.y)) && !machineContaining(c)) return;
  pushHistory();
  state.grid.cells.delete(ck(c.x, c.y));
  state.grid.machines = state.grid.machines.filter(
    (m) => !(c.x >= m.x && c.x < m.x + 3 && c.y >= m.y && c.y < m.y + 3),
  );
}

export function onClick(c: Vec2): void {
  log('点击', '工具=' + state.tool, `格=(${c.x},${c.y})`, state.sel.picked ? '（拿起中）' : '');
  if (state.sel.picked) return placePicked(c);
  // 任意一次操作先收起选择菜单（若点中机器/取料口，下面会重新打开）
  if (state.tapEdit || state.selMachine) {
    state.tapEdit = null;
    state.selMachine = null;
    events.onStateChanged();
  }
  // 墙：放置/编辑/删除取料口
  if (c.x === -1) {
    if (state.tool === 'erase') {
      eraseAt(c);
      recalc();
      state.dirty = true;
      return;
    }
    const tap = tapAtRow(c.y);
    if (tap) {
      state.tapEdit = tap;
      state.ui.subpanelClosed = false;
      log('取料口-打开编辑器', `第 ${c.y} 行`);
      return events.onStateChanged();
    }
    if (state.tool === 'getter') return placeTap(c.y);
    return;
  }
  // 已有制造机：非橡皮工具点击即开配方
  if (state.tool !== 'erase') {
    const machine = machineContaining(c);
    if (machine) {
      state.selMachine = machine;
      state.ui.subpanelClosed = false;
      log('制造机-开配方面板', `中心(${machine.x + 1},${machine.y + 1})`);
      return events.onStateChanged();
    }
  }
  if (state.tool === 'belt') return beltClick(c);
  if (state.tool === 'diverter' || state.tool === 'combiner') return splitterClick(c);
  if (state.tool === 'machine') {
    const ax = c.x - 1;
    const ay = c.y - 1; // 点击格 = 3x3 的正中格，锚点(左上)=点击格-1
    if (ax < 0 || ay < 0 || ax + 3 > W || ay + 3 > H) return;
    if (state.grid.machines.some((m) => Math.abs(m.x - ax) < 3 && Math.abs(m.y - ay) < 3)) return;
    pushHistory();
    const machine: Machine = { x: ax, y: ay, chain: null, rot: state.machineRot };
    state.grid.machines.push(machine);
    for (let dy = 0; dy < 3; dy++) {
      for (let dx = 0; dx < 3; dx++) state.grid.cells.delete(ck(ax + dx, ay + dy));
    }
    log(
      '制造机-放置',
      `中心(${c.x},${c.y}) 左上(${ax},${ay})`,
      `rot=${(state.machineRot % 4) * 90}deg`,
      '（未选配方）',
    );
    recalc();
    state.dirty = true;
  } else if (state.tool === 'erase') {
    eraseAt(c);
    recalc();
    state.dirty = true;
  }
}

export function confirmTap(): void {
  const tap = state.tapEdit;
  if (!tap) return;
  pushHistory();
  const item = tap.item ?? state.lastTap?.item ?? state.book!.materials[0]!.name;
  tap.item = item;
  const quantum = state.book?.wallRateQuantum ?? 6;
  tap.rate = Math.max(quantum, Math.min(30, tap.rate));
  state.lastTap = { item, rate: tap.rate };
  log('取料口-确认', `第 ${tap.y} 行`, displayName(item), tap.rate, '（已记住）');
  try {
    localStorage.setItem('tap', JSON.stringify(state.lastTap));
  } catch {
    /* ignore */
  }
  state.tapEdit = null;
  events.onStateChanged();
  recalc();
  state.dirty = true;
}
