import { runCommand } from '../commands';
import { useAppStore } from '../store';

const clock = (timestamp: number): string => new Date(timestamp).toTimeString().slice(0, 8);

export function StatusCluster() {
  const chain = useAppStore((state) => state.chain);
  const cfg = useAppStore((state) => state.cfg);
  const lastSaved = useAppStore((state) => state.lastSaved);

  const ledClass = chain.ok === true ? 'ok' : chain.ok === false ? 'bad' : 'idle';
  const ledTitle =
    chain.ok === true
      ? `RPC 正常 · ${clock(chain.at ?? 0)}`
      : chain.ok === false
        ? `RPC 异常：${chain.error ?? ''}`
        : 'RPC 状态未知';
  const clearance =
    chain.approved == null ? '通关状态 -' : chain.approved ? '已通关' : '未通关';
  const clearanceClass =
    chain.approved == null ? '' : chain.approved ? 'ok' : 'bad';

  return (
    <div className="statuscluster">
      <span className={`led ${ledClass}`} title={ledTitle}>
        <i />
        <b>RPC</b>
      </span>
      <span className="chip mono" id="pid" title="玩家编号">
        {cfg?.playerId ?? '—'}
      </span>
      <span className={`badge ${clearanceClass}`} id="clearance">
        {clearance}
      </span>
      <span className="autosave" id="autosave">
        {lastSaved ? `已保存 ${clock(lastSaved)}` : '未保存'}
      </span>
      <button className="primary" id="open-submit" onClick={() => runCommand('submit')}>
        试产
      </button>
    </div>
  );
}
