import { useState } from 'react';

import { ModifierPanel } from './ModifierPanel';

interface SetupSeason {
  snapshot: { selectedMods: number } | null;
  error: string | null;
  setMods: (mods: number) => Promise<void>;
  setPhase: (phase: number) => Promise<void>;
}

export function SetupPanel({ season, onClose }: { season: SetupSeason; onClose: () => void }) {
  const [mods, setMods] = useState(season.snapshot?.selectedMods ?? 0);
  const [busy, setBusy] = useState(false);

  const save = async (): Promise<void> => {
    setBusy(true);
    await season.setMods(mods);
    setBusy(false);
    onClose();
  };

  const enterProduction = async (): Promise<void> => {
    setBusy(true);
    await season.setMods(mods);
    await season.setPhase(1);
    setBusy(false);
    onClose();
  };

  return (
    <div className="overlay" id="setup-panel">
      <div className="sheet">
        <div className="sheet-head">
          <h2>
            配置词条 <i>SETUP</i>
          </h2>
          <button className="x" title="关闭" onClick={onClose}>
            ×
          </button>
        </div>
        <div className="sheet-body">
          <ModifierPanel value={mods} onChange={setMods} />
          {season.error ? <div className="error-banner">{season.error}</div> : null}
          <div className="row">
            <button onClick={() => void save()} disabled={busy}>
              保存词条
            </button>
            <button onClick={() => void enterProduction()} disabled={busy}>
              进入生产
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
