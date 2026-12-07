import { formatUnits } from 'viem';

import { state } from '../../engine/core';
import { runCommand } from '../commands';
import { useSeason } from './useSeason';
import { V4FlagPage } from './V4FlagPage';

export function LegacyFlagPage() {
  const season = useSeason();
  const snapshot = season.snapshot;
  const owns = Boolean(
    snapshot &&
      snapshot.flagOwner !== '0x0000000000000000000000000000000000000000' &&
      snapshot.flagOwner.toLowerCase() === snapshot.playerAddress.toLowerCase(),
  );
  const affordable = Boolean(snapshot && snapshot.wethBalance >= snapshot.flagPrice);

  return (
    <div className="page defi-page">
      <div className="defi-card">
        <div className="defi-head">
          <h2>flag</h2>
          <button onClick={() => runCommand('factory')}>返回主屏</button>
        </div>
        {snapshot ? (
          <>
            <div className="flag-art">GEEK2026</div>
            <div className="defi-stats">
              <div>
                <i>价格</i>
                <b>{formatUnits(snapshot.flagPrice, 18)} WETH</b>
              </div>
              <div>
                <i>我的 WETH</i>
                <b>{formatUnits(snapshot.wethBalance, 18)}</b>
              </div>
              <div>
                <i>持有状态</i>
                <b>{owns ? '已持有' : '未持有'}</b>
              </div>
            </div>
            <button
              className="defi-primary"
              onClick={() => void season.buyFlag()}
              disabled={!snapshot || owns || !affordable || season.loading}
            >
              购买 flag
            </button>
          </>
        ) : (
          <div className="note">flag 状态读取中…</div>
        )}
        {season.error ? <div className="error-banner">{season.error}</div> : null}
      </div>
    </div>
  );
}

export function FlagPage() {
  return state.cfg?.poolManager ? <V4FlagPage /> : <LegacyFlagPage />;
}
