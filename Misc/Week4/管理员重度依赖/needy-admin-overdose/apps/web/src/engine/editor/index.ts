import type { ToolId } from '../../types';
import { hooks, log, state } from '../core';
import { exportCanvas, importCanvas, newCanvas, validateCanvas } from './canvas-io';
import { canRedo, canUndo, pushHistory, redo, undo } from './history';
import { confirmTap, onClick } from './placement';
import { recalc } from './recalc';
import {
  cancelPick,
  deleteSelection,
  finalizeSelection,
  pickUp,
} from './selection';
import { rotateInPlace, rotatePicked } from './move';
import type { EditorApi } from './types';
import { events } from '../events';

export function setTapItem(item: string): void {
  if (!state.tapEdit) return;
  state.tapEdit.item = item;
  events.onStateChanged();
}

export function setTapRate(delta: number): void {
  const tap = state.tapEdit;
  if (!tap) return;
  const quantum = state.book?.wallRateQuantum ?? 6;
  tap.rate = Math.max(quantum, Math.min(30, tap.rate + delta * quantum));
  events.onStateChanged();
}

export function selectRecipe(index: number): void {
  const machine = state.selMachine;
  if (!machine) return;
  pushHistory();
  machine.chain = index;
  log('制造机-选配方', '#' + index);
  recalc();
  state.dirty = true;
  events.closeSubpanel();
}

export function setTool(id: ToolId): void {
  log('选择工具 ->', id);
  if (id !== 'mouse') {
    if (state.sel.picked) cancelPick();
    if (state.sel.rect || state.sel.drag) {
      state.sel.rect = null;
      state.sel.drag = null;
      log('离开选择 -> 取消选区');
    }
  }
  state.tool = id;
  state.drawing = null;
  state.selMachine = null;
  state.tapEdit = null;
  state.dirty = true;
  events.onStateChanged();
  hooks.onStatus?.();
}

export const editorApi: EditorApi = {
  onClick,
  finalizeSelection,
  pickUp,
  cancelPick,
  deleteSelection,
  rotatePicked,
  rotateInPlace,
  confirmTap,
  setTapItem,
  setTapRate,
  selectRecipe,
  recalc,
  undo,
  redo,
  canUndo,
  canRedo,
  newCanvas,
  exportCanvas,
  validateCanvas,
  importCanvas,
  setTool,
};

export {
  cancelPick,
  canRedo,
  canUndo,
  confirmTap,
  deleteSelection,
  exportCanvas,
  finalizeSelection,
  importCanvas,
  newCanvas,
  onClick,
  pickUp,
  recalc,
  redo,
  rotateInPlace,
  rotatePicked,
  undo,
  validateCanvas,
};
export { events };
