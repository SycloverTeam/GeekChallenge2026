import { APP_VERSION } from '../../../engine/core';
import { MODEL_VERSION } from '../../../sim/model';
import { runCommand } from '../../commands';
import { useAppStore } from '../../store';

export function AboutDialog() {
  const overlay = useAppStore((value) => value.ui.overlay);
  const cfg = useAppStore((value) => value.cfg);
  const grid = useAppStore((value) => value.grid);
  if (overlay !== 'about') return null;

  return (
    <div className="overlay" id="about-overlay">
      <div className="sheet sheet-sm">
        <div className="sheet-head">
          <h2>
            调度终端 <i>DISPATCH TERMINAL</i>
          </h2>
          <button className="x" title="关闭" onClick={() => runCommand('close-about')}>
            ×
          </button>
        </div>
        <div className="sheet-body">
          <div className="about-grid">
            <div>
              <i>应用版本</i>
              <b className="mono">{APP_VERSION}</b>
            </div>
            <div>
              <i>生产模型</i>
              <b className="mono">{MODEL_VERSION}</b>
            </div>
            <div>
              <i>网格规模</i>
              <b className="mono">
                {grid.w} × {grid.h}
              </b>
            </div>
            <div>
              <i>玩家编号</i>
              <b className="mono">{cfg?.playerId ?? '—'}</b>
            </div>
          </div>
          <p className="hint">
            快捷键：1–6 切换工具 · 0 选择 · R 旋转/翻转 · F 删除选中 · M 拿起 · Esc 取消 ·
            Ctrl+Z/Y 撤销/重做 · G 网格 · L 流量 · H 快捷键
          </p>
        </div>
      </div>
    </div>
  );
}
