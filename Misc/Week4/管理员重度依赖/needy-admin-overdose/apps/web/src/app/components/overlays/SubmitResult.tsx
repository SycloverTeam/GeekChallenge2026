import { displayName, state } from '../../../engine/core';
import { store, useAppStore } from '../../store';

export function SubmitResult() {
  const overlay = useAppStore((value) => value.ui.overlay);
  const submit = useAppStore((value) => value.chain.submit);
  if (overlay !== 'submit') return null;

  const close = (): void => {
    state.ui.overlay = null;
    store.notify();
  };

  const receipt = submit?.receipt;
  const outputs = Object.entries(receipt?.outputs ?? {}).filter(([, value]) => value > 0);

  return (
    <div className="overlay" id="submit-overlay">
      <div className="sheet">
        <div className="sheet-head">
          <h2>
            试产 / 提交 <i>SUBMIT RESULT</i>
          </h2>
          <button className="x" title="关闭" onClick={close}>
            ×
          </button>
        </div>
        <div className="sheet-body">
          <div
            className={`note ${submit?.status === 'ok' ? 'ok' : submit?.status === 'error' ? 'bad' : ''}`}
            id="submit-result"
          >
            {submit?.text ?? '提交中…'}
          </div>
          {receipt ? (
            <table className="kv" id="receipt">
              <tbody>
                <tr>
                  <td>收据编号</td>
                  <td>#{receipt.token ?? '-'}</td>
                </tr>
                <tr>
                  <td>持有人</td>
                  <td>{receipt.holder ?? '-'}</td>
                </tr>
                <tr>
                  <td>玩家编号</td>
                  <td>{receipt.player ?? '-'}</td>
                </tr>
                <tr>
                  <td>该收据标记</td>
                  <td className={receipt.approved ? 'ok' : 'bad'}>
                    {receipt.approved == null ? '-' : String(receipt.approved)}
                  </td>
                </tr>
                <tr>
                  <td>记录产出</td>
                  <td>
                    {outputs.map(([item, value]) => `${displayName(item)} ${value}/分`).join('、') ||
                      '-'}
                  </td>
                </tr>
                <tr>
                  <td colSpan={2} className="note">
                    你名下最新一张就是它。
                  </td>
                </tr>
              </tbody>
            </table>
          ) : null}
        </div>
      </div>
    </div>
  );
}
