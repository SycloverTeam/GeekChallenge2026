import { useCallback } from 'react';

import { APP_VERSION, TOOLS } from '../../engine/core';
import { MODEL_VERSION } from '../../sim/model';
import { bindCursor, bindZoom, useAppStore } from '../store';
import { V4PhaseStatus } from '../season/V4PhaseStatus';

const clock = (timestamp: number): string => new Date(timestamp).toTimeString().slice(0, 8);

export function StatusBar() {
  const grid = useAppStore((state) => state.grid);
  const tool = useAppStore((state) => state.tool);
  const evalMs = useAppStore((state) => state.evalMs);
  const witnessOk = useAppStore((state) => state.witnessOk);
  const lastSaved = useAppStore((state) => state.lastSaved);
  const cfg = useAppStore((state) => state.cfg);
  const cursorRef = useCallback(bindCursor, []);
  const zoomRef = useCallback(bindZoom, []);

  const toolName = TOOLS.find((candidate) => candidate.id === tool)?.name ?? tool;

  return (
    <footer className="statusbar" id="statusbar">
      <span className="sb">
        <i>XY</i>
        <b id="sb-cursor" ref={cursorRef} />
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>GRID</i>
        <b id="sb-grid">
          {grid.w}×{grid.h}
        </b>
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>ZOOM</i>
        <b id="sb-zoom" ref={zoomRef} />
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>TOOL</i>
        <b id="sb-tool">{toolName}</b>
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>EVAL</i>
        <b id="sb-eval">{evalMs ? `${evalMs.toFixed(1)} ms` : '—'}</b>
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>SIGNAL</i>
        <b className={`sbv ${witnessOk.ok ? 'ok' : 'bad'}`} id="sb-witness">
          {witnessOk.ok ? '见证 OK' : '见证异常'}
        </b>
      </span>
      <span className="sbsep" />
      <span className="sb">
        <i>SAVED</i>
        <b id="sb-saved">{lastSaved ? clock(lastSaved) : '未保存'}</b>
      </span>
      <span className="sbfill" />
      {cfg?.poolManager ? <V4PhaseStatus /> : null}
      <span className="sbsep" />
      <span className="sb">
        <i>VER</i>
        <b id="sb-version">
          {APP_VERSION} / {MODEL_VERSION}
        </b>
      </span>
    </footer>
  );
}
