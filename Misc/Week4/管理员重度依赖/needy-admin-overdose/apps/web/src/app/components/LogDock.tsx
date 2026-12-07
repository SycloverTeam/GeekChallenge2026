import { useEffect, useRef } from 'react';

import { runCommand } from '../commands';
import { useAppStore } from '../store';

const clock = (timestamp: number): string => new Date(timestamp).toTimeString().slice(0, 8);

function LogBody() {
  const logs = useAppStore((state) => state.logs);
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [logs]);

  return (
    <div className="log-body" id="log-body" ref={bodyRef}>
      {logs.slice(-200).map((entry, index) => (
        <div className="log-line" key={`${entry.t}-${index}`}>
          <time>{clock(entry.t)}</time>
          <span>{entry.text}</span>
        </div>
      ))}
    </div>
  );
}

export function LogDock() {
  const showLog = useAppStore((state) => state.ui.showLog);

  return (
    <section className="logdock" id="logdock" hidden={!showLog}>
      <div className="logdock-head">
        <span>输出</span>
        <i>LOG</i>
        <div className="logdock-actions">
          <button className="ghost" onClick={() => runCommand('clear-log')}>
            清空
          </button>
          <button className="ghost" title="关闭" onClick={() => runCommand('toggle-log')}>
            ×
          </button>
        </div>
      </div>
      {showLog ? <LogBody /> : null}
    </section>
  );
}
