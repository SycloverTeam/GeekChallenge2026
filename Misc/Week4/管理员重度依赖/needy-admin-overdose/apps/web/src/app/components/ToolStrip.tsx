import { canRedo, canUndo } from '../../engine/editor';
import { runCommand, type CommandId } from '../commands';
import { useAppStore } from '../store';

interface IconButton {
  id: CommandId;
  title: string;
  toggle?: 'grid' | 'flow' | 'log';
  path: string;
}

const BUTTONS: IconButton[] = [
  { id: 'undo', title: '撤销 (Ctrl+Z)', path: 'M6 3 3 6l3 3M3 6h6a4 4 0 0 1 0 8H6' },
  { id: 'redo', title: '重做 (Ctrl+Y)', path: 'M10 3l3 3-3 3M13 6H7a4 4 0 0 0 0 8h3' },
  { id: 'fit', title: '适应画布', path: 'M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4' },
  { id: 'zoom-out', title: '缩小', path: 'M2 7h10' },
  { id: 'zoom-in', title: '放大', path: 'M2 7h10M7 2v10' },
  { id: 'toggle-grid', title: '显示/隐藏网格 (G)', toggle: 'grid', path: 'M2 2h12v12H2zM6 2v12M10 2v12M2 6h12M2 10h12' },
  { id: 'toggle-flow', title: '显示/隐藏流量 (L)', toggle: 'flow', path: 'M2 8h4l2-3 2 6 2-3h2' },
  { id: 'toggle-log', title: '输出日志 (Ctrl+`)', toggle: 'log', path: 'M3 3h10v10H3zM5 6h6M5 8h6M5 10h4' },
];

export function ToolStrip() {
  const ui = useAppStore((state) => state.ui);
  const isOn = (toggle?: IconButton['toggle']): boolean => {
    if (toggle === 'grid') return ui.showGrid;
    if (toggle === 'flow') return ui.showFlow;
    if (toggle === 'log') return ui.showLog;
    return false;
  };

  return (
    <div className="toolstrip" id="toolstrip">
      {BUTTONS.map((button) => (
        <button
          className={`icon-btn ${isOn(button.toggle) ? 'on' : ''}`}
          data-act={button.id}
          data-toggle={button.toggle}
          disabled={
            (button.id === 'undo' && !canUndo()) || (button.id === 'redo' && !canRedo())
          }
          key={button.id}
          title={button.title}
          aria-label={button.title}
          onClick={() => runCommand(button.id)}
        >
          <svg className="ico" viewBox="0 0 16 16">
            <path d={button.path} />
          </svg>
        </button>
      ))}
    </div>
  );
}
