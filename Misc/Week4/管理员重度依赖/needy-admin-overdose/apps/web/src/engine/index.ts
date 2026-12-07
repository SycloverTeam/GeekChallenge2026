import type { Vec2 } from '../types';
import { TOOLS, fitView, log, state, toCell, toScreen } from './core';
import {
  cancelPick,
  confirmTap,
  deleteSelection,
  finalizeSelection,
  onClick,
  pickUp,
  redo,
  rotateInPlace,
  rotatePicked,
  setTool,
  undo,
} from './editor';
import { draw, setCanvas } from './render';

export interface EngineNotifier {
  notify(): void;
  setCursor(cell: Vec2 | null): void;
  setZoom(cell: number): void;
}

export interface EngineApi {
  dispose(): void;
}

export function mountEngine(canvas: HTMLCanvasElement, notifier: EngineNotifier): EngineApi {
  setCanvas(canvas);
  let down: {
    x: number;
    y: number;
    ox: number;
    oy: number;
    moved: boolean;
    button: number;
  } | null = null;
  let raf = 0;

  const onContextMenu = (event: MouseEvent): void => {
    event.preventDefault();
    if (state.sel.picked) cancelPick();
    else if (state.drawing || state.pending) {
      state.drawing = null;
      state.pending = null;
      state.dirty = true;
    } else if (state.sel.rect) {
      state.sel.rect = null;
      state.dirty = true;
    }
    notifier.notify();
  };

  const onPointerDown = (event: PointerEvent): void => {
    canvas.setPointerCapture(event.pointerId);
    const cell = toCell(event.clientX, event.clientY);
    if (state.tool === 'mouse' && !state.sel.picked && event.button === 0) {
      state.sel.drag = {
        a: cell,
        b: cell,
        moved: false,
        px: event.clientX,
        py: event.clientY,
      };
      log('开始范围选择', `(${cell.x},${cell.y})`);
    } else {
      down = {
        x: event.clientX,
        y: event.clientY,
        ox: state.view.ox,
        oy: state.view.oy,
        moved: false,
        button: event.button,
      };
    }
  };

  const onPointerMove = (event: PointerEvent): void => {
    const cell = toCell(event.clientX, event.clientY);
    notifier.setCursor(cell);
    if (state.sel.drag) {
      state.sel.drag.b = cell;
      if (
        Math.hypot(event.clientX - state.sel.drag.px, event.clientY - state.sel.drag.py) > 4
      ) {
        state.sel.drag.moved = true;
      }
      state.dirty = true;
    } else if (down) {
      const distance = Math.hypot(event.clientX - down.x, event.clientY - down.y);
      if (distance > 6) {
        down.moved = true;
        state.view.ox = down.ox + (event.clientX - down.x);
        state.view.oy = down.oy + (event.clientY - down.y);
        state.dirty = true;
      }
    }
    if (state.drawing) {
      state.drawing.hover = cell;
      state.dirty = true;
    }
    if (state.sel.picked) state.dirty = true;
  };

  const onPointerUp = (event: PointerEvent): void => {
    if (state.sel.drag) {
      const drag = state.sel.drag;
      if (drag.moved) finalizeSelection();
      else {
        state.sel.drag = null;
        onClick(drag.a);
      }
    } else if (down && !down.moved && down.button === 0) {
      onClick(toCell(event.clientX, event.clientY));
    }
    down = null;
    notifier.notify();
  };

  const onWheel = (event: WheelEvent): void => {
    event.preventDefault();
    const before = toCell(event.clientX, event.clientY);
    const factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
    state.view.cell = Math.max(8, Math.min(64, state.view.cell * factor));
    const [nx, ny] = toScreen(before.x, before.y);
    state.view.ox += event.clientX - nx;
    state.view.oy += event.clientY - ny;
    state.dirty = true;
    notifier.setZoom(state.view.cell);
  };

  const onKeyDown = (event: KeyboardEvent): void => {
    const tag = (event.target as HTMLElement | null)?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (event.ctrlKey || event.metaKey) {
      const key = event.key.toLowerCase();
      if (key === 'z') {
        event.preventDefault();
        if (event.shiftKey) redo();
        else undo();
        notifier.notify();
      } else if (key === 'y') {
        event.preventDefault();
        redo();
        notifier.notify();
      }
      return;
    }
    const tool = TOOLS.find((candidate) => candidate.key === event.key);
    if (tool) {
      setTool(tool.id);
      notifier.notify();
      return;
    }
    if (event.key === 'm' || event.key === 'M') {
      pickUp();
      notifier.notify();
      return;
    }
    if (event.key === 'f' || event.key === 'F') {
      deleteSelection();
      notifier.notify();
      return;
    }
    if (event.key === 'r' || event.key === 'R') {
      if (state.sel.picked) rotatePicked();
      else if (state.sel.rect) rotateInPlace();
      else if (state.pending?.t === 'split') {
        state.pending.rot = (state.pending.rot + 1) % 4;
      } else if (state.selMachine) {
        state.selMachine.rot = ((state.selMachine.rot ?? 0) + 1) % 4;
      } else if (state.tool === 'machine') {
        state.machineRot = (state.machineRot + 1) % 4;
      } else {
        state.prefer = state.prefer === 'H' ? 'V' : 'H';
      }
      log(
        'R-旋转',
        state.sel.picked
          ? '拿起组'
          : state.sel.rect
            ? '选区内建筑'
            : state.pending
              ? '分/汇流器预览'
              : state.tool === 'machine'
                ? '制造机模板'
                : '皮带优先方向=' + state.prefer,
      );
      state.dirty = true;
      notifier.notify();
      return;
    }
    if (event.key === 'Enter' && state.tapEdit) {
      confirmTap();
      notifier.notify();
      return;
    }
    if (event.key === 'Escape') {
      if (state.sel.picked) cancelPick();
      else if (state.sel.rect) {
        log('Esc-清空选区');
        state.sel.rect = null;
      } else {
        log('Esc-取消连线');
        state.drawing = null;
      }
      state.dirty = true;
      notifier.notify();
      return;
    }
    state.keys.add(event.key.toLowerCase());
  };

  const onKeyUp = (event: KeyboardEvent): void => {
    state.keys.delete(event.key.toLowerCase());
  };

  const onResize = (): void => {
    fitView();
    notifier.setZoom(state.view.cell);
    notifier.notify();
  };

  canvas.addEventListener('contextmenu', onContextMenu);
  canvas.addEventListener('pointerdown', onPointerDown);
  canvas.addEventListener('pointermove', onPointerMove);
  canvas.addEventListener('pointerup', onPointerUp);
  canvas.addEventListener('wheel', onWheel, { passive: false });
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);
  window.addEventListener('resize', onResize);

  const loop = (): void => {
    const speed = 6;
    let moved = false;
    if (state.keys.has('a')) {
      state.view.ox += speed;
      moved = true;
    }
    if (state.keys.has('d')) {
      state.view.ox -= speed;
      moved = true;
    }
    if (state.keys.has('w')) {
      state.view.oy += speed;
      moved = true;
    }
    if (state.keys.has('s')) {
      state.view.oy -= speed;
      moved = true;
    }
    if (moved) state.dirty = true;
    if (state.dirty) {
      draw();
      state.dirty = false;
    }
    raf = requestAnimationFrame(loop);
  };
  raf = requestAnimationFrame(loop);

  return {
    dispose(): void {
      cancelAnimationFrame(raf);
      canvas.removeEventListener('contextmenu', onContextMenu);
      canvas.removeEventListener('pointerdown', onPointerDown);
      canvas.removeEventListener('pointermove', onPointerMove);
      canvas.removeEventListener('pointerup', onPointerUp);
      canvas.removeEventListener('wheel', onWheel);
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('resize', onResize);
    },
  };
}
