import { displayName } from '../../engine/core';
import { useAppStore } from '../store';

export function TargetsPanel() {
  const book = useAppStore((state) => state.book);
  const lastEval = useAppStore((state) => state.lastEval);
  const current = lastEval.finalProducts ?? {};
  const requirements = book?.requirements ?? [];
  const rows = Object.entries(current)
    .filter(([, value]) => value > 0)
    .sort((a, b) => b[1] - a[1]);

  return (
    <div className="targets" id="targets">
      <div className="panel-head">
        <span>任务</span>
        <i>REQUIREMENTS</i>
      </div>
      <div className="panel-body">
        <div className="panel-subhead">
          <span>要求表</span>
          <i>TARGET</i>
        </div>
        <div className="reqlist" id="reqlist">
          {requirements.length ? (
            requirements.map((requirement) => {
              const now = current[requirement.item] ?? 0;
              const ok = now === requirement.rate;
              const pct =
                requirement.rate > 0 ? Math.min(100, (now / requirement.rate) * 100) : 100;
              return (
                <div
                  className={`req ${ok ? 'ok' : ''}${requirement.rate > 0 ? '' : ' zero'}`}
                  key={requirement.item}
                >
                  <div className="req-top">
                    <span className="req-name">{displayName(requirement.item)}</span>
                    <span className="req-val mono">= {requirement.rate}</span>
                  </div>
                  <div className="req-meta">
                    <span>当前 {now}</span>
                    <span className="mono">
                      {requirement.rate > 0 ? `${pct.toFixed(0)}%` : ok ? '✓' : '≠ 0'}
                    </span>
                  </div>
                  {requirement.rate > 0 ? (
                    <div className="bar">
                      <i style={{ width: `${pct}%` }} />
                    </div>
                  ) : null}
                </div>
              );
            })
          ) : (
            <div className="empty">无要求</div>
          )}
        </div>
        <div className="panel-subhead">
          <span>当前产出</span>
          <i>OUTPUT</i>
        </div>
        <div className="outlist" id="achieved">
          {rows.length ? (
            rows.map(([item, value]) => (
              <div className="out-row" key={item}>
                <span>{displayName(item)}</span>
                <b className="mono">{value}</b>
              </div>
            ))
          ) : (
            <div className="empty">暂无产出</div>
          )}
        </div>
      </div>
    </div>
  );
}
