import { useEffect } from 'react';

import { store, useAppStore } from '../store';

interface HintRow {
  key: string;
  node: React.ReactNode;
}

export function HintsPanel() {
  const hint = useAppStore((state) => state.hint);
  const tool = useAppStore((state) => state.tool);
  const drawing = useAppStore((state) => state.drawing);
  const selMachine = useAppStore((state) => state.selMachine);
  const prefer = useAppStore((state) => state.prefer);
  const showHints = useAppStore((state) => state.ui.showHints);

  useEffect(() => {
    if (!hint) return undefined;
    const remaining = hint.until - Date.now();
    if (remaining <= 0) {
      store.clearHint();
      return undefined;
    }
    const timer = setTimeout(() => store.clearHint(), remaining);
    return () => clearTimeout(timer);
  }, [hint]);

  const k = (key: string, label: string): React.ReactNode => (
    <>
      <kbd>{key}</kbd> {label}
    </>
  );

  const rows: HintRow[] = [];
  if (hint) rows.push({ key: 'flash', node: <>[!] {hint.text}</> });
  if (tool === 'belt') {
    rows.push({
      key: 'belt',
      node: k(drawing ? '再点' : '点击', drawing ? '定尾（右键 / Esc 取消）' : '定头（落在已有带上则接续）'),
    });
  }
  if (tool === 'mouse') {
    rows.push({
      key: 'mouse',
      node: (
        <>
          {k('拖动', '范围选择')} {k('M', '拿起')} {k('F', '收回=删除选中')} {k('R', '旋转')}{' '}
          {k('Esc', '取消')}
        </>
      ),
    });
  }
  if (tool === 'machine') {
    rows.push({ key: 'machine', node: k('R', '旋转朝向') });
  }
  if (selMachine) {
    rows.push({
      key: 'selMachine',
      node: k('R', `旋转这台制造机（当前 ${((selMachine.rot ?? 0) % 4) * 90}deg）`),
    });
  }
  if (tool === 'belt') {
    rows.push({ key: 'prefer', node: k('R', `翻转优先方向 ${prefer ?? '自动'}`) });
  }
  rows.push({ key: 'move', node: k('W A S D', '移动镜头') });
  rows.push({ key: 'zoom', node: k('滚轮', '缩放') });

  return (
    <aside className="hints" id="hints" hidden={!showHints}>
      {rows.map((row) => (
        <div className="h" key={row.key}>
          {row.node}
        </div>
      ))}
    </aside>
  );
}
