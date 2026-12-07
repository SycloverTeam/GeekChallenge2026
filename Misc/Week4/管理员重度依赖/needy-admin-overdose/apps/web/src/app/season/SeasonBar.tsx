import { useEffect, useState } from 'react';

import { state } from '../../engine/core';
import { SetupPanel } from './SetupPanel';
import { useSeason } from './useSeason';

const PHASES = [
  [0, '配置'],
  [1, '生产'],
  [2, '交易'],
  [3, '结算'],
] as const;

export function LegacySeasonBar() {
  const season = useSeason();
  const snapshot = season.snapshot;
  const [setup, setSetup] = useState(false);
  const [now, setNow] = useState(() => Math.floor(Date.now() / 1000));

  useEffect(() => {
    const timer = setInterval(() => setNow(Math.floor(Date.now() / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (snapshot?.phase !== 0) setSetup(false);
  }, [snapshot?.phase]);

  const left = snapshot
    ? Math.max(0, Number(snapshot.phaseStart + snapshot.phaseDuration) - now)
    : 0;

  return (
    <>
      <div className="season-bar" id="season-bar">
        {snapshot ? (
          <>
            <div className="season-meta">
              <b>周期 #{snapshot.cycleId.toString()}</b>
              <span>{left > 0 ? `剩余 ${left} 秒` : '可以切换'}</span>
            </div>
            <div className="season-phases">
              {PHASES.map(([value, label]) => (
                <button
                  key={value}
                  className={snapshot.phase === value ? 'on' : ''}
                  onClick={() => {
                    setSetup(false);
                    void season.setPhase(value);
                  }}
                  disabled={season.loading}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="season-actions">
              {snapshot.phase === 0 ? (
                <button onClick={() => setSetup(true)}>配置词条</button>
              ) : null}
              {snapshot.phase === 3 ? (
                <button
                  onClick={() => void season.settle()}
                  disabled={season.loading || snapshot.cycleSettled}
                >
                  {snapshot.cycleSettled ? '本轮已结算' : '结算并发放奖励'}
                </button>
              ) : null}
            </div>
          </>
        ) : (
          <span className="note">阶段状态读取中…</span>
        )}
      </div>
      {setup && snapshot?.phase === 0 ? (
        <SetupPanel season={season} onClose={() => setSetup(false)} />
      ) : null}
      {season.error ? <div className="error-banner season-error">{season.error}</div> : null}
    </>
  );
}

export function SeasonBar() {
  // V4 的阶段状态在底部 StatusBar 里，顶部不再放浮层。
  return state.cfg?.poolManager ? null : <LegacySeasonBar />;
}
