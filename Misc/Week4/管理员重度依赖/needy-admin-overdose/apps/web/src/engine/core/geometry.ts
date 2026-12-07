import type { Dir, Rect, Vec2 } from '../../types';
import { H, W } from './constants';
import { state } from './state';

export function fitView(): void {
  const vw = innerWidth;
  const vh = innerHeight;
  const gutter = 96; // 左侧留给取料口信息
  const top = 72; // 顶部命令栏
  const bottom = 140; // 底部设备托盘 + 状态栏
  const cell = Math.max(
    10,
    Math.min((vw - gutter - 24) / (W + 1), (vh - top - bottom) / H),
  );
  state.view = { cell, ox: gutter + cell, oy: top + (vh - top - bottom - H * cell) / 2 };
  state.dirty = true;
}

export const toScreen = (x: number, y: number): [number, number] => [
  state.view.ox + x * state.view.cell,
  state.view.oy + y * state.view.cell,
];

export function toCell(sx: number, sy: number): Vec2 {
  const { cell, ox, oy } = state.view;
  return { x: Math.floor((sx - ox) / cell), y: Math.floor((sy - oy) / cell) };
}

export const turnCW = (dir: Dir): Dir => ({ E: 'S', S: 'W', W: 'N', N: 'E' }[dir] as Dir);

export const inRect = (x: number, y: number, rect: Rect): boolean =>
  x >= rect.x0 && x <= rect.x1 && y >= rect.y0 && y <= rect.y1;

export const rectOf = (a: Vec2, b: Vec2): Rect => ({
  x0: Math.min(a.x, b.x),
  y0: Math.min(a.y, b.y),
  x1: Math.max(a.x, b.x),
  y1: Math.max(a.y, b.y),
});
