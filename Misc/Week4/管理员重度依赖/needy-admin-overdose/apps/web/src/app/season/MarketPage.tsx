import { useState } from 'react';
import { formatUnits, parseUnits } from 'viem';

import { state } from '../../engine/core';
import { runCommand } from '../commands';
import { useSeason } from './useSeason';
import { V4MarketPage } from './V4MarketPage';

function units(text: string): bigint | null {
  try {
    const trimmed = text.trim();
    return trimmed ? parseUnits(trimmed, 18) : 0n;
  } catch {
    return null;
  }
}

export function LegacyMarketPage() {
  const season = useSeason();
  const snapshot = season.snapshot;
  const [amountText, setAmountText] = useState('');
  const [minOutText, setMinOutText] = useState('');

  const amountIn = units(amountText);
  const minOut = units(minOutText);
  const invalid = amountIn === null || minOut === null;

  let quote = 0n;
  if (snapshot && amountIn && amountIn > 0n && snapshot.reserveToken > 0n) {
    const withFee = amountIn * 997n;
    quote = (snapshot.reserveWeth * withFee) / (snapshot.reserveToken * 1000n + withFee);
  }

  const impact =
    snapshot && amountIn && amountIn > 0n
      ? (Number(amountIn) / Number(snapshot.reserveToken + amountIn)) * 100
      : 0;

  return (
    <div className="page defi-page">
      <div className="defi-card">
        <div className="defi-head">
          <h2>市场</h2>
          <button onClick={() => runCommand('factory')}>返回主屏</button>
        </div>
        {snapshot ? (
          <>
            <div className="defi-stats">
              <div>
                <i>池内 TOKEN</i>
                <b>{formatUnits(snapshot.reserveToken, 18)}</b>
              </div>
              <div>
                <i>池内 WETH</i>
                <b>{formatUnits(snapshot.reserveWeth, 18)}</b>
              </div>
              <div>
                <i>我的 TOKEN</i>
                <b>{formatUnits(snapshot.tokenBalance, 18)}</b>
              </div>
              <div>
                <i>我的 WETH</i>
                <b>{formatUnits(snapshot.wethBalance, 18)}</b>
              </div>
            </div>
            <div className="defi-field">
              <label htmlFor="market-amount">卖出数量</label>
              <input
                id="market-amount"
                value={amountText}
                onChange={(event) => setAmountText(event.target.value)}
                placeholder="0"
              />
              <span>TOKEN</span>
            </div>
            <div className="defi-field">
              <label htmlFor="market-min-out">最少收到</label>
              <input
                id="market-min-out"
                value={minOutText}
                onChange={(event) => setMinOutText(event.target.value)}
                placeholder="0"
              />
              <span>WETH</span>
            </div>
            {invalid ? <div className="error-banner">数量格式不正确</div> : null}
            <div className="defi-quote">
              <span>预计收到</span>
              <b>{formatUnits(quote, 18)} WETH</b>
              <i>价格冲击 {impact.toFixed(2)}%</i>
            </div>
            <button
              className="defi-primary"
              onClick={() => season.swap(amountIn ?? 0n, minOut ?? 0n)}
              disabled={
                !snapshot || invalid || !amountIn || amountIn === 0n || quote === 0n || season.loading
              }
            >
              兑换
            </button>
            <div className="note">恒定乘积 · 0.3% 手续费</div>
          </>
        ) : (
          <div className="note">市场状态读取中…</div>
        )}
        {season.error ? <div className="error-banner">{season.error}</div> : null}
      </div>
    </div>
  );
}

export function MarketPage() {
  return state.cfg?.poolManager ? <V4MarketPage /> : <LegacyMarketPage />;
}
