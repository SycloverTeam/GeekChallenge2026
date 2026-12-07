import type { Vec2 } from '../../types';
import { dirBetween, key as ck, OPP } from '../../sim/route';
import { MAX_RUN } from './constants';
import { state } from './state';

/// 规则：起点/终点必须是空格或传送带；中间路径必须都是空格。
export function validateBeltPath(head: Vec2, tail: Vec2, ordered: Vec2[]): string | null {
  if (ordered.length > MAX_RUN) return `一笔最多 ${MAX_RUN} 格`;
  const machineAt = (p: Vec2): boolean =>
    state.grid.machines.some(
      (m) => p.x >= m.x && p.x < m.x + 3 && p.y >= m.y && p.y < m.y + 3,
    );
  const okEnd = (p: Vec2): boolean => {
    const cell = state.grid.cells.get(ck(p.x, p.y));
    return !machineAt(p) && (!cell || cell.t === 'belt');
  };
  if (!okEnd(head)) return '起点必须是空格或传送带';
  if (!okEnd(tail)) return '终点必须是空格或传送带';

  // 接续已有传送带时，若第一步朝它的进料侧走，头格会得到 from == dir
  // （不存在的贴图方向），必须拒绝这种临格反向覆盖。
  const headCell = state.grid.cells.get(ck(head.x, head.y));
  if (ordered.length > 1 && headCell?.t === 'belt') {
    const feed = headCell.from ?? OPP[headCell.dir];
    if (dirBetween(head, ordered[1]!) === feed) return '不能从进料侧反向覆盖';
  }

  for (let i = 1; i < ordered.length - 1; i++) {
    const p = ordered[i]!;
    if (machineAt(p) || state.grid.cells.has(ck(p.x, p.y))) return '中间路径必须都是空格';
  }
  return null;
}
