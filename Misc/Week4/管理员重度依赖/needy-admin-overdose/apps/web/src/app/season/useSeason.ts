import { useCallback, useEffect, useState } from 'react';
import { encodeFunctionData, toHex, type Address } from 'viem';

import { log, state } from '../../engine/core';
import { friendlyError } from '../errors';
import {
  approveToken,
  approveWeth,
  postGame,
  readSeason,
  type SeasonAddresses,
  type SeasonSnapshot,
} from '../../rpc/season';
import { FLAG_VAULT_ABI, MARKET_ABI, SEASON_ABI } from '../../rpc/season-abi';
import { buildSeasonPayload } from '../../season/payload';
import { proveReward } from '../../season/proof';
import type { Config } from '../../types';

export interface SeasonApi {
  snapshot: SeasonSnapshot | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  setPhase: (phase: number) => Promise<void>;
  setMods: (mods: number) => Promise<void>;
  settle: () => Promise<void>;
  swap: (amount: bigint, minOut?: bigint) => Promise<void>;
  buyFlag: () => Promise<void>;
}

function addresses(cfg: Config | null): SeasonAddresses {
  if (
    !cfg?.game ||
    !cfg.market ||
    !cfg.token ||
    !cfg.weth ||
    !cfg.flagNft ||
    !cfg.flagVault ||
    !cfg.playerId ||
    !cfg.playerAddress
  ) {
    throw new Error('阶段未配置');
  }
  return {
    game: cfg.game as Address,
    market: cfg.market as Address,
    token: cfg.token as Address,
    weth: cfg.weth as Address,
    flagNft: cfg.flagNft as Address,
    flagVault: cfg.flagVault as Address,
    flagTokenId: cfg.flagTokenId ?? 1,
    playerId: cfg.playerId,
    playerAddress: cfg.playerAddress as Address,
  };
}

const describe = (err: unknown): string => friendlyError(err);

export function useSeason(): SeasonApi {
  const [snapshot, setSnapshot] = useState<SeasonSnapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!state.cfg) return;
    setLoading(true);
    try {
      setSnapshot(await readSeason(addresses(state.cfg)));
      setError(null);
    } catch (err) {
      setError(describe(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const run = useCallback(
    async (label: string, action: () => Promise<void>) => {
      setLoading(true);
      setError(null);
      try {
        await action();
        await refresh();
      } catch (err) {
        console.error(err);
        const message = describe(err);
        setError(message);
        log('阶段-失败', label, message);
      } finally {
        setLoading(false);
      }
    },
    [refresh],
  );

  const setPhase = useCallback(
    (phase: number) =>
      run('setPhase', async () => {
        await postGame(
          'setPhase',
          encodeFunctionData({ abi: SEASON_ABI, functionName: 'setPhase', args: [phase] }),
        );
      }),
    [run],
  );

  const setMods = useCallback(
    (mods: number) =>
      run('setMods', async () => {
        await postGame(
          'setMods',
          encodeFunctionData({ abi: SEASON_ABI, functionName: 'setMods', args: [mods] }),
        );
      }),
    [run],
  );

  const settle = useCallback(
    () =>
      run('settle', async () => {
        if (!snapshot) throw new Error('阶段状态未加载');
        const cfg = addresses(state.cfg);
        const playerId = BigInt(cfg.playerId);
        const mods = snapshot.selectedMods;
        const proof = await proveReward(state.lastEval.lambda ?? [], mods, playerId);
        const payload = buildSeasonPayload({
          playerId,
          cycleId: Number(snapshot.cycleId),
          mods,
        });
        const data = encodeFunctionData({
          abi: SEASON_ABI,
          functionName: 'settle',
          args: [
            toHex(payload),
            proof.a.map((value) => BigInt(value)) as [bigint, bigint],
            proof.b.map((row) => row.map((value) => BigInt(value))) as [
              [bigint, bigint],
              [bigint, bigint],
            ],
            proof.c.map((value) => BigInt(value)) as [bigint, bigint],
            proof.signals.map((value) => BigInt(value)) as [
              bigint,
              bigint,
              bigint,
              bigint,
              bigint,
              bigint,
              bigint,
              bigint,
            ],
          ],
        });
        await postGame('settle', data);
      }),
    [run, snapshot],
  );

  const swap = useCallback(
    (amount: bigint, minOut = 0n) =>
      run('swap', async () => {
        const cfg = addresses(state.cfg);
        await approveToken(cfg.market, amount);
        await postGame(
          'swap',
          encodeFunctionData({
            abi: MARKET_ABI,
            functionName: 'swap',
            args: [amount, minOut],
          }),
        );
      }),
    [run],
  );

  const buyFlag = useCallback(
    () =>
      run('buyFlag', async () => {
        if (!snapshot) throw new Error('阶段状态未加载');
        const cfg = addresses(state.cfg);
        await approveWeth(cfg.flagVault, snapshot.flagPrice);
        await postGame(
          'buyFlag',
          encodeFunctionData({ abi: FLAG_VAULT_ABI, functionName: 'buyFlag' }),
        );
      }),
    [run, snapshot],
  );

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = (): void => {
      if (!active) return;
      if (!state.cfg) {
        timer = setTimeout(tick, 50);
        return;
      }
      void refresh();
    };
    tick();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [refresh]);

  return {
    snapshot,
    loading,
    error,
    refresh,
    setPhase,
    setMods,
    settle,
    swap,
    buyFlag,
  };
}
