import { useEffect, useRef, useState } from 'react';

import { canRedo, canUndo } from '../../engine/editor';
import { runCommand, type CommandId } from '../commands';
import { useAppStore } from '../store';

interface MenuItem {
  id: CommandId;
  label: string;
  hint?: string;
  toggle?: 'grid' | 'flow' | 'hints' | 'log';
}

interface MenuDef {
  id: string;
  label: string;
  items: (MenuItem | 'sep')[];
}

const MENUS: MenuDef[] = [
  {
    id: 'project',
    label: '项目',
    items: [
      { id: 'new', label: '新建画布' },
      { id: 'import', label: '导入 Json…', hint: 'Ctrl+O' },
      { id: 'export', label: '导出 Json', hint: 'Ctrl+S' },
      'sep',
      { id: 'save-now', label: '立即保存' },
    ],
  },
  {
    id: 'edit',
    label: '编辑',
    items: [
      { id: 'undo', label: '撤销', hint: 'Ctrl+Z' },
      { id: 'redo', label: '重做', hint: 'Ctrl+Y' },
      'sep',
      { id: 'delete-selection', label: '删除选中', hint: 'F' },
      { id: 'rotate', label: '原地旋转', hint: 'R' },
      { id: 'cancel-select', label: '取消选择', hint: 'Esc' },
    ],
  },
  {
    id: 'view',
    label: '视图',
    items: [
      { id: 'fit', label: '适应画布' },
      { id: 'zoom-in', label: '放大' },
      { id: 'zoom-out', label: '缩小' },
      'sep',
      { id: 'toggle-grid', label: '显示网格', hint: 'G', toggle: 'grid' },
      { id: 'toggle-flow', label: '显示流量', hint: 'L', toggle: 'flow' },
      { id: 'toggle-hints', label: '快捷键提示', hint: 'H', toggle: 'hints' },
    ],
  },
  {
    id: 'sim',
    label: '仿真',
    items: [
      { id: 'eval', label: '重新评估' },
      'sep',
      { id: 'toggle-log', label: '输出日志', hint: 'Ctrl+`', toggle: 'log' },
      { id: 'clear-log', label: '清空日志' },
    ],
  },
  {
    id: 'chain',
    label: '链上',
    items: [
      { id: 'monitor', label: '链上监视器' },
      'sep',
      { id: 'factory', label: '工厂主屏' },
      { id: 'market', label: '合约' },
      { id: 'flag', label: 'flag' },
      'sep',
      { id: 'refresh', label: '刷新状态' },
      'sep',
      { id: 'submit', label: '试产 / 提交' },
      { id: 'claim', label: '领取 flag' },
    ],
  },
  {
    id: 'help',
    label: '帮助',
    items: [
      { id: 'toggle-hints', label: '快捷键', hint: 'H' },
      { id: 'about', label: '关于 / 版本' },
    ],
  },
];

export function MenuBar() {
  const [open, setOpen] = useState<string | null>(null);
  const ref = useRef<HTMLElement>(null);
  const ui = useAppStore((state) => state.ui);

  useEffect(() => {
    const close = (event: PointerEvent): void => {
      if (!ref.current?.contains(event.target as Node)) setOpen(null);
    };
    window.addEventListener('pointerdown', close);
    return () => window.removeEventListener('pointerdown', close);
  }, []);

  const toggleOn = (toggle?: MenuItem['toggle']): boolean => {
    if (toggle === 'grid') return ui.showGrid;
    if (toggle === 'flow') return ui.showFlow;
    if (toggle === 'hints') return ui.showHints;
    if (toggle === 'log') return ui.showLog;
    return false;
  };

  return (
    <nav className="menubar" id="menubar" ref={ref}>
      {MENUS.map((menu) => (
        <div className={`menu ${open === menu.id ? 'open' : ''}`} key={menu.id}>
          <button
            className="menu-btn"
            onClick={() => setOpen(open === menu.id ? null : menu.id)}
          >
            {menu.label}
          </button>
          <div className="menu-pop">
            {menu.items.map((item, index) =>
              item === 'sep' ? (
                <div className="menu-sep" key={`${menu.id}-sep-${index}`} />
              ) : (
                <button
                  className="menu-item"
                  key={item.id}
                  disabled={
                    (item.id === 'undo' && !canUndo()) ||
                    (item.id === 'redo' && !canRedo())
                  }
                  onClick={() => {
                    setOpen(null);
                    runCommand(item.id);
                  }}
                >
                  {item.toggle ? (
                    <span className={`mi-check ${toggleOn(item.toggle) ? 'on' : ''}`}>✓</span>
                  ) : null}
                  <span>{item.label}</span>
                  {item.hint ? <kbd>{item.hint}</kbd> : null}
                </button>
              ),
            )}
          </div>
        </div>
      ))}
    </nav>
  );
}
