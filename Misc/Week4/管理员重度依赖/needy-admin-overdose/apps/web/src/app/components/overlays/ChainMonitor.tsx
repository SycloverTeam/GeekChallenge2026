import { state } from '../../../engine/core';
import { runCommand } from '../../commands';
import { store, useAppStore } from '../../store';

export function ChainMonitor() {
  const overlay = useAppStore((value) => value.ui.overlay);
  const chain = useAppStore((value) => value.chain);
  if (overlay !== 'chain') return null;

  const close = (): void => {
    state.ui.overlay = null;
    store.notify();
  };

  const approvedText = chain.approved == null ? '-' : String(chain.approved);
  const receiptText =
    chain.receiptApproved == null ? '-' : String(chain.receiptApproved);

  return (
    <div className="overlay" id="chain-overlay">
      <div className="sheet">
        <div className="sheet-head">
          <h2>
            链上监视器 <i>ON-CHAIN MONITOR</i>
          </h2>
          <button className="x" title="关闭" onClick={close}>
            ×
          </button>
        </div>
        <div className="sheet-body">
          <table className="kv" id="chain-table">
            <tbody>
              <tr>
                <td>通关标记</td>
                <td className={chain.approved ? 'ok' : chain.approved === false ? 'bad' : ''}>
                  {approvedText}
                </td>
              </tr>
              <tr>
                <td>最新收据</td>
                <td>#{chain.latestToken ?? '-'}</td>
              </tr>
              <tr>
                <td>持有人</td>
                <td>{chain.owner ?? '-'}</td>
              </tr>
              <tr>
                <td>该收据标记</td>
                <td className={chain.receiptApproved ? 'ok' : 'bad'}>{receiptText}</td>
              </tr>
              {chain.error ? (
                <tr>
                  <td colSpan={2} className="bad">
                    读取失败：{chain.error}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
          <div className="row">
            <button onClick={() => runCommand('refresh')}>刷新</button>
            <button className="primary" onClick={() => runCommand('claim')}>
              尝试获取 flag
            </button>
          </div>
          <div
            className={`note ${chain.flag?.status === 'ok' ? 'ok' : chain.flag?.status === 'error' ? 'bad' : ''}`}
            id="flag-status"
          >
            {chain.flag?.text ?? '通关标记为真时可领取 flag。'}
          </div>
        </div>
      </div>
    </div>
  );
}
