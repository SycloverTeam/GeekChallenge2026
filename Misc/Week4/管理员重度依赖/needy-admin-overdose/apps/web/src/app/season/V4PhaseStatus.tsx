import { useState } from 'react';

import { SetupPanel } from './SetupPanel';
import { useGameV4 } from './useGameV4';

const PHASES = ['配置', '生产', '交易', '结算'];

/// 阶段状态放在底部状态栏：显示当前阶段并允许直接跳转，避开顶部帮助菜单。
export function V4PhaseStatus() {
  const season = useGameV4();
  const snapshot = season.snapshot;
  const [setup, setSetup] = useState(false);

  if (!snapshot) {
    return (
      <>
        <span className="sbsep" />
        <span className="sb">
          <i>PHASE</i>
          <b>—</b>
        </span>
      </>
    );
  }

  return (
    <>
      <span className="sbsep" />
      <span className="sb">
        <i>PHASE</i>
        <select
          className="sb-select"
          value={snapshot.phase}
          disabled={season.loading}
          onChange={(event) => void season.setPhase(Number(event.target.value))}
        >
          {PHASES.map((name, index) => (
            <option key={name} value={index}>
              {index} {name}
            </option>
          ))}
        </select>
      </span>
      <span className="sb">
        <i>CYCLE</i>
        <b>#{snapshot.cycleId.toString()}</b>
      </span>
      {snapshot.phase === 0 ? (
        <button className="sb-btn" onClick={() => setSetup(true)} disabled={season.loading}>
          配置词条
        </button>
      ) : null}
      {setup && snapshot.phase === 0 ? (
        <SetupPanel season={season} onClose={() => setSetup(false)} />
      ) : null}
    </>
  );
}
