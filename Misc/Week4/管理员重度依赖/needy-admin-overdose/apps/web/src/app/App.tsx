import { useEffect, useRef } from 'react';

import type { Book, Config } from '../types';
import { refreshStatus } from '../rpc/chain';
import { APP_VERSION, fitView, loadCanvas, log, state } from '../engine/core';
import { recalc } from '../engine/editor';
import { MODEL_VERSION } from '../sim/model';
import { onFileInputChange, registerFileInput, runCommand } from './commands';
import { BuildBar } from './components/BuildBar';
import { CanvasStage } from './components/CanvasStage';
import { HintsPanel } from './components/HintsPanel';
import { LogDock } from './components/LogDock';
import { StatusBar } from './components/StatusBar';
import { Subpanel } from './components/Subpanel';
import { TargetsPanel } from './components/TargetsPanel';
import { TopBar } from './components/TopBar';
import { AboutDialog } from './components/overlays/AboutDialog';
import { ChainMonitor } from './components/overlays/ChainMonitor';
import { SubmitResult } from './components/overlays/SubmitResult';
import { FlagPage } from './season/FlagPage';
import { MarketPage } from './season/MarketPage';
import { SeasonBar } from './season/SeasonBar';
import { store, useAppStore } from './store';

export function App() {
  const fileRef = useRef<HTMLInputElement>(null);
  const page = useAppStore((value) => value.ui.page);

  useEffect(() => {
    registerFileInput(fileRef.current);
    return () => registerFileInput(null);
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      state.cfg = (await fetch('config.json')
        .then((response) => response.json())
        .catch(() => ({}))) as Config;
      const book = (await fetch('recipe.json').then((response) => response.json())) as Book;
      if (!active) return;

      state.book = {
        ...book,
        requirements: (book.products ?? [])
          .map((product, index) => ({
            product: index,
            item: product.item,
            rate: Number(product.targetRate),
          }))
          .filter((requirement) => Number.isFinite(requirement.rate)),
        wallRateQuantum: 6,
      };
      log('boot', {
        playerId: state.cfg.playerId,
        contract: state.cfg.contract,
        chains: book.chains.length,
        materials: book.materials.length,
      });
      log('版本', APP_VERSION, MODEL_VERSION);

      for (const product of book.products ?? []) {
        if (product.name) state.names[product.item] = product.name;
      }
      state.tapItem = book.materials[0]?.name ?? null;
      try {
        state.lastTap = JSON.parse(localStorage.getItem('tap') || 'null');
      } catch {
        state.lastTap = null;
      }
      if (state.lastTap) state.tapItem = state.lastTap.item;

      loadCanvas();
      fitView();
      store.setZoom(state.view.cell);
      recalc();
      store.notify();
      void refreshStatus();
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent): void => {
      const tag = (event.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (event.key === 'Escape') {
        if (state.ui.overlay) {
          state.ui.overlay = null;
          store.notify();
        }
        return;
      }
      if (event.ctrlKey || event.metaKey) {
        const key = event.key.toLowerCase();
        if (key === 's') {
          event.preventDefault();
          runCommand('export');
        } else if (key === 'o') {
          event.preventDefault();
          runCommand('import');
        } else if (event.key === '`') {
          event.preventDefault();
          runCommand('toggle-log');
        }
        return;
      }
      const key = event.key.toLowerCase();
      if (key === 'g') {
        event.preventDefault();
        runCommand('toggle-grid');
      } else if (key === 'l') {
        event.preventDefault();
        runCommand('toggle-flow');
      } else if (key === 'h') {
        event.preventDefault();
        runCommand('toggle-hints');
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  return (
    <>
      <TopBar />
      {page === 'factory' ? (
        <>
          <CanvasStage />
          <HintsPanel />
          <TargetsPanel />
          <Subpanel />
          <BuildBar />
          <SeasonBar />
        </>
      ) : page === 'market' ? (
        <MarketPage />
      ) : (
        <FlagPage />
      )}
      <LogDock />
      <StatusBar />
      <input
        type="file"
        id="file-import"
        accept="application/json,.json"
        hidden
        ref={fileRef}
        onChange={onFileInputChange}
      />
      <ChainMonitor />
      <SubmitResult />
      <AboutDialog />
    </>
  );
}
