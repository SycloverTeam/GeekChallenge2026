import { MenuBar } from './MenuBar';
import { StatusCluster } from './StatusCluster';
import { ToolStrip } from './ToolStrip';

export function TopBar() {
  return (
    <header className="topbar" id="topbar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
        <div className="brand-txt">
          <b>产线调度台</b>
          <i>DISPATCH CONSOLE</i>
        </div>
      </div>
      <MenuBar />
      <ToolStrip />
      <StatusCluster />
    </header>
  );
}
