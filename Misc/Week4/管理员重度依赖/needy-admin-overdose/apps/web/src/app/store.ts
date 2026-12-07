import { useSyncExternalStore } from 'react';

import type { Vec2 } from '../types';
import { hooks } from '../engine/core/log';
import type { AppState } from '../engine/core/state';
import { state } from '../engine/core/state';
import { events } from '../engine/events';

const listeners = new Set<() => void>();
let revision = 0;

// pointermove / wheel 只更新这两个文本节点：不进入 React 订阅，避免每帧重渲染外壳。
let cursorEl: HTMLElement | null = null;
let zoomEl: HTMLElement | null = null;

function writeCursor(): void {
  if (cursorEl) {
    cursorEl.textContent = state.mouse ? `X ${state.mouse.x}  Y ${state.mouse.y}` : '—';
  }
}

function writeZoom(): void {
  if (zoomEl) zoomEl.textContent = `${state.view.cell.toFixed(1)} px/格`;
}

export function bindCursor(element: HTMLElement | null): void {
  cursorEl = element;
  writeCursor();
}

export function bindZoom(element: HTMLElement | null): void {
  zoomEl = element;
  writeZoom();
}

const subscribe = (listener: () => void): (() => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

export const store = {
  state,
  get revision(): number {
    return revision;
  },
  subscribe,
  notify(): void {
    revision += 1;
    listeners.forEach((listener) => listener());
  },
  setCursor(cell: Vec2 | null): void {
    state.mouse = cell;
    writeCursor();
  },
  setZoom(cell: number): void {
    state.view.cell = cell;
    writeZoom();
  },
  setHint(message: string): void {
    state.hint = { text: message, until: Date.now() + 2200 };
    store.notify();
  },
  clearHint(): void {
    state.hint = null;
    store.notify();
  },
};

events.onStateChanged = () => store.notify();
events.onHintsChanged = () => store.notify();
events.onHint = (message) => store.setHint(message);
events.onRecalc = () => store.notify();
events.closeSubpanel = () => {
  state.ui.subpanelClosed = true;
  store.notify();
};
hooks.onStatus = () => store.notify();

// 一次编辑会连续写多条日志；合并到一次微任务通知，避免每行都重渲染。
let logQueued = false;
hooks.onLog = () => {
  if (logQueued) return;
  logQueued = true;
  queueMicrotask(() => {
    logQueued = false;
    store.notify();
  });
};

export function useAppStore<T>(selector: (value: AppState) => T): T {
  useSyncExternalStore(
    subscribe,
    () => revision,
    () => revision,
  );
  return selector(store.state);
}
