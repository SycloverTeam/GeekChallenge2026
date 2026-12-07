// 画布渲染：只把 state 画到 <canvas>，不改状态、不碰 DOM 面板。
import type { Dir, Rect } from '../types';
import {
  BELT_IMG,
  H,
  MAIN_IMG,
  PRODUCT_IMG,
  W,
  displayName,
  img,
  rectOf,
  spec,
  state,
  toScreen,
  validateBeltPath,
} from './core/index.ts';
import { OPP, key as ck, orderCells, runCells } from '../sim/route.ts';

let canvasEl: HTMLCanvasElement | null = null;

export function setCanvas(cv: HTMLCanvasElement | null): void {
  canvasEl = cv;
}

export function draw(): void {
  const cv = canvasEl;
  if (!cv) return;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== innerWidth * dpr || cv.height !== innerHeight * dpr) {
    cv.width = innerWidth * dpr;
    cv.height = innerHeight * dpr;
  }
  const g = cv.getContext('2d');
  if (!g) return;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, innerWidth, innerHeight);
  const s = state.view.cell;
  const [wx, wy] = toScreen(-1, 0);
  g.fillStyle = '#e6e9f0';
  g.fillRect(wx, wy, s, H * s);
  g.strokeStyle = '#c8cede';
  g.strokeRect(wx, wy, s, H * s);
  if (state.ui.showGrid) {
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const [sx, sy] = toScreen(x, y);
        g.fillStyle = '#f7f9fc';
        g.fillRect(sx + 1, sy + 1, s - 2, s - 2);
      }
    }
  }
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.font = `${Math.max(9, s * 0.42)}px ui-monospace, monospace`;
  g.font = `${Math.max(8, s * 0.38)}px ui-monospace, monospace`;
  const labelX = state.view.ox - state.view.cell - 8;
  for (const tap of state.grid.taps) {
    const [sx, sy] = toScreen(-1, tap.y);
    drawSprite(g, MAIN_IMG + 'getter.png', sx, sy, s, 0);
    g.save();
    g.textAlign = 'right';
    g.fillStyle = '#12805c';
    g.fillText(tap.item ? displayName(tap.item) : '空', labelX, sy + s * 0.38);
    g.fillText(String(tap.rate), labelX, sy + s * 0.72);
    g.restore();
  }
  for (const [key, cell] of state.grid.cells) {
    const [x, y] = key.split(',').map(Number) as [number, number];
    const [sx, sy] = toScreen(x, y);
    if (cell.t === 'belt') {
      // 进料侧在放置时已固定在 cell.from；相邻新带不会影响既有弯带
      drawBelt(g, sx, sy, s, cell.from ?? OPP[cell.dir], cell.dir, 1);
    } else if (cell.t === 'split') {
      drawSprite(
        g,
        MAIN_IMG + (cell.mode === 'split' ? 'deverter.png' : 'combiner.png'),
        sx,
        sy,
        s,
        ((cell.rot ?? 0) % 4) * 90,
      );
    }
  }
  for (const machine of state.grid.machines) {
    const [sx, sy] = toScreen(machine.x, machine.y);
    drawSprite(g, MAIN_IMG + 'machine.png', sx, sy, 3 * s, ((machine.rot ?? 0) % 4) * 90);
    if (machine.chain != null) {
      const chain = state.book?.chains[machine.chain];
      if (!chain) continue;
      const outItem = Object.keys(spec(chain)[1])[0];
      if (outItem) {
        fillCellBg(g, sx + s, sy + s, s);
        const ok = drawProductImage(g, PRODUCT_IMG + outItem + '.png', sx + s, sy + s, s);
        if (!ok) {
          g.fillStyle = '#2f4a86';
          g.fillText(String(displayName(outItem)).slice(0, 6), sx + 1.5 * s, sy + 1.5 * s);
        }
      }
    }
  }
  if (state.ui.showFlow) {
    const flow = state.lastEval?.flow;
    g.save();
    g.font = `${Math.max(8, s * 0.34)}px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.lineWidth = 2;
    g.strokeStyle = 'rgba(255,255,255,0.8)';
    for (const [key, cell] of state.grid.cells) {
      if (cell.t !== 'belt') continue;
      const [x, y] = key.split(',').map(Number) as [number, number];
      const [sx, sy] = toScreen(x, y);
      const f = flow?.get(key);
      g.fillStyle = f ? '#243b36' : '#9aa3ad';
      const label = f ? String(f.rate) : '';
      if (!label) continue;
      g.strokeText(label, sx + s / 2, sy + s / 2);
      g.fillText(label, sx + s / 2, sy + s / 2);
    }
    g.restore();
  }
  if (state.drawing?.hover) {
    const ordered = orderCells(state.drawing.head, state.drawing.hover, state.prefer);
    const err = validateBeltPath(state.drawing.head, state.drawing.hover, ordered);
    const prevHead = state.grid.cells.get(ck(state.drawing.head.x, state.drawing.head.y));
    const cells = runCells(ordered, prevHead ?? null);
    for (let i = 0; i < cells.length; i++) {
      const cell = cells[i]!;
      const [sx, sy] = toScreen(cell.x, cell.y);
      if (err) {
        g.fillStyle = 'rgba(192,57,43,0.45)';
        g.fillRect(sx + 1, sy + 1, s - 2, s - 2);
        continue;
      }
      drawBelt(g, sx, sy, s, cell.from ?? OPP[cell.dir], cell.dir, 0.7);
      if (i === cells.length - 1) {
        g.fillStyle = 'rgba(240,190,40,0.4)';
        g.fillRect(sx + 1, sy + 1, s - 2, s - 2);
      }
    }
  }
  if (state.pending?.t === 'split') {
    const [sx, sy] = toScreen(state.pending.pos[0], state.pending.pos[1]);
    drawSprite(
      g,
      MAIN_IMG + (state.pending.mode === 'split' ? 'deverter.png' : 'combiner.png'),
      sx,
      sy,
      s,
      (state.pending.rot % 4) * 90,
      false,
      0.75,
    );
  }
  // 选区（淡蓝底 + 蓝框）
  const drawSel = (rect: Rect): void => {
    const [x, y] = toScreen(rect.x0, rect.y0);
    const w = (rect.x1 - rect.x0 + 1) * s;
    const h = (rect.y1 - rect.y0 + 1) * s;
    g.fillStyle = 'rgba(90,150,255,0.15)';
    g.fillRect(x, y, w, h);
    g.strokeStyle = '#2f6fed';
    g.lineWidth = 2;
    g.strokeRect(x, y, w, h);
  };
  if (state.sel.drag) drawSel(rectOf(state.sel.drag.a, state.sel.drag.b));
  else if (state.sel.rect && !state.sel.picked) drawSel(state.sel.rect);
  if (state.sel.picked && state.mouse) {
    const group = state.sel.picked;
    for (const cell of group.cells) {
      const [sx, sy] = toScreen(state.mouse.x + cell.dx, state.mouse.y + cell.dy);
      if (cell.c.t === 'belt') {
        drawBelt(g, sx, sy, s, cell.c.from ?? OPP[cell.c.dir], cell.c.dir, 0.85);
      } else {
        drawSprite(
          g,
          MAIN_IMG + (cell.c.mode === 'split' ? 'deverter.png' : 'combiner.png'),
          sx,
          sy,
          s,
          ((cell.c.rot ?? 0) % 4) * 90,
          false,
          0.85,
        );
      }
    }
    for (const machine of group.machines) {
      const [sx, sy] = toScreen(state.mouse.x + machine.dx, state.mouse.y + machine.dy);
      drawSprite(g, MAIN_IMG + 'machine.png', sx, sy, 3 * s, (machine.rot % 4) * 90, false, 0.85);
    }
    drawSel({
      x0: state.mouse.x,
      y0: state.mouse.y,
      x1: state.mouse.x + group.w - 1,
      y1: state.mouse.y + group.h - 1,
    });
  }
}

function drawSprite(
  g: CanvasRenderingContext2D,
  src: string,
  sx: number,
  sy: number,
  size: number,
  angleDeg: number,
  flip = false,
  alpha = 1,
): void {
  const im = img(src);
  if (!im.complete || !im.naturalWidth) {
    g.fillStyle = '#dfe4ee';
    g.fillRect(sx + 1, sy + 1, size - 2, size - 2);
    return;
  }
  g.save();
  g.globalAlpha = alpha;
  g.translate(sx + size / 2, sy + size / 2);
  g.rotate((angleDeg * Math.PI) / 180);
  if (flip) g.scale(-1, 1);
  const k = Math.min(size / im.naturalWidth, size / im.naturalHeight);
  const w = im.naturalWidth * k;
  const h = im.naturalHeight * k;
  g.drawImage(im, -w / 2, -h / 2, w, h);
  g.restore();
}

const NAME_OF: Record<Dir, string> = { W: 'left', E: 'right', N: 'up', S: 'down' };
const spriteName = (inDir: Dir, outDir: Dir): string =>
  `${NAME_OF[inDir]}_to_${NAME_OF[outDir]}`;

function drawBelt(
  g: CanvasRenderingContext2D,
  sx: number,
  sy: number,
  size: number,
  inDir: Dir,
  outDir: Dir,
  alpha = 1,
): void {
  const im = img(BELT_IMG + spriteName(inDir, outDir) + '.png');
  if (!im.complete || !im.naturalWidth) {
    g.fillStyle = '#dfe4ee';
    g.fillRect(sx + 1, sy + 1, size - 2, size - 2);
    return;
  }
  g.save();
  g.globalAlpha = alpha;
  g.drawImage(im, sx, sy, size, size);
  g.restore();
}

/// 把产物图等比放进 size×size 的方块；图没加载好（或 404）返回 false，交给调用方回退文字。
function drawProductImage(
  g: CanvasRenderingContext2D,
  src: string,
  sx: number,
  sy: number,
  size: number,
): boolean {
  const im = img(src);
  if (!im.complete || !im.naturalWidth) return false;
  const k = Math.min(size / im.naturalWidth, size / im.naturalHeight);
  const w = im.naturalWidth * k;
  const h = im.naturalHeight * k;
  g.drawImage(im, sx + (size - w) / 2, sy + (size - h) / 2, w, h);
  return true;
}

/// 给一格垫一块浅灰圆角底（放在图片下面）。
function fillCellBg(
  g: CanvasRenderingContext2D,
  sx: number,
  sy: number,
  size: number,
  color = '#e6e4e4',
): void {
  g.save();
  g.fillStyle = color;
  const r = Math.min(6, size * 0.18);
  if (typeof g.roundRect === 'function') {
    g.beginPath();
    g.roundRect(sx + 1, sy + 1, size - 2, size - 2, r);
    g.fill();
  } else {
    g.fillRect(sx + 1, sy + 1, size - 2, size - 2);
  }
  g.restore();
}
