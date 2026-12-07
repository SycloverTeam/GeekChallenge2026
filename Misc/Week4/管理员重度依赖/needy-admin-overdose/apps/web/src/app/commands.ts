import { claimFlag, refreshChain } from '../rpc/chain';
import { openSubmit } from '../rpc/submit';
import { fitView, log, saveCanvas, state, toCell } from '../engine/core';
import { editorApi } from '../engine/editor';
import { store } from './store';

export type CommandId =
  | 'new'
  | 'import'
  | 'export'
  | 'save-now'
  | 'undo'
  | 'redo'
  | 'delete-selection'
  | 'rotate'
  | 'cancel-select'
  | 'fit'
  | 'zoom-in'
  | 'zoom-out'
  | 'toggle-grid'
  | 'toggle-flow'
  | 'toggle-hints'
  | 'eval'
  | 'toggle-log'
  | 'clear-log'
  | 'monitor'
  | 'factory'
  | 'market'
  | 'flag'
  | 'refresh'
  | 'submit'
  | 'claim'
  | 'about'
  | 'close-about';

let fileInput: HTMLInputElement | null = null;

export function registerFileInput(element: HTMLInputElement | null): void {
  fileInput = element;
}

const clamp = (value: number, min: number, max: number): number =>
  Math.min(max, Math.max(min, value));

function zoomBy(factor: number): void {
  const cx = innerWidth / 2;
  const cy = innerHeight / 2;
  const before = toCell(cx, cy);
  state.view.cell = clamp(state.view.cell * factor, 8, 64);
  state.view.ox += cx - (state.view.ox + before.x * state.view.cell + state.view.cell / 2);
  state.view.oy += cy - (state.view.oy + before.y * state.view.cell + state.view.cell / 2);
  state.dirty = true;
}

function downloadJSON(): void {
  const data = editorApi.exportCanvas();
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const anchor = document.createElement('a');
  anchor.href = URL.createObjectURL(blob);
  anchor.download = `needy-grid-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.json`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
  log('画布-导出', `${data.cells.length} 格`);
}

async function importFile(file: File): Promise<void> {
  try {
    const data = JSON.parse(await file.text());
    editorApi.validateCanvas(data);
    if (!confirm('导入会覆盖当前画布，继续？')) return;
    editorApi.importCanvas(data);
    log('画布-导入', `${data.cells?.length ?? 0} 格`);
    store.notify();
  } catch (err) {
    const message =
      err instanceof SyntaxError ? `JSON 语法错误：${err.message}` : String((err as Error)?.message ?? err);
    log('画布-导入失败', message);
    store.setHint(`导入失败：${message}`);
  }
}

export function onFileInputChange(event: React.ChangeEvent<HTMLInputElement>): void {
  const file = event.target.files?.[0];
  if (file) void importFile(file);
  event.target.value = '';
}

export function runCommand(id: CommandId): void {
  switch (id) {
    case 'new': {
      const empty =
        !state.grid.cells.size && !state.grid.machines.length && !state.grid.taps.length;
      if (empty) return;
      if (!confirm('新建画布会清空当前内容，继续？')) return;
      editorApi.newCanvas();
      log('画布-新建');
      break;
    }
    case 'import':
      fileInput?.click();
      return;
    case 'export':
      downloadJSON();
      break;
    case 'save-now':
      saveCanvas();
      log('画布-保存到本地缓存');
      break;
    case 'undo':
      editorApi.undo();
      break;
    case 'redo':
      editorApi.redo();
      break;
    case 'delete-selection':
      editorApi.deleteSelection();
      break;
    case 'rotate':
      if (state.sel.picked) editorApi.rotatePicked();
      else editorApi.rotateInPlace();
      state.dirty = true;
      break;
    case 'cancel-select':
      if (state.sel.picked) editorApi.cancelPick();
      state.sel.rect = null;
      state.sel.drag = null;
      state.dirty = true;
      break;
    case 'fit':
      fitView();
      break;
    case 'zoom-in':
      zoomBy(1.15);
      break;
    case 'zoom-out':
      zoomBy(1 / 1.15);
      break;
    case 'toggle-grid':
      state.ui.showGrid = !state.ui.showGrid;
      state.dirty = true;
      break;
    case 'toggle-flow':
      state.ui.showFlow = !state.ui.showFlow;
      state.dirty = true;
      break;
    case 'toggle-hints':
      state.ui.showHints = !state.ui.showHints;
      break;
    case 'eval':
      editorApi.recalc();
      break;
    case 'toggle-log':
      state.ui.showLog = !state.ui.showLog;
      break;
    case 'clear-log':
      state.logs.length = 0;
      break;
    case 'monitor':
      state.ui.overlay = 'chain';
      void refreshChain();
      break;
    case 'factory':
      state.ui.page = 'factory';
      state.ui.overlay = null;
      break;
    case 'market':
      state.ui.page = 'market';
      state.ui.overlay = null;
      break;
    case 'flag':
      state.ui.page = 'flag';
      state.ui.overlay = null;
      break;
    case 'refresh':
      void refreshChain();
      break;
    case 'submit':
      void openSubmit();
      break;
    case 'claim':
      state.ui.overlay = 'chain';
      void refreshChain();
      void claimFlag();
      break;
    case 'about':
      state.ui.overlay = 'about';
      break;
    case 'close-about':
      state.ui.overlay = null;
      break;
  }
  store.notify();
}
