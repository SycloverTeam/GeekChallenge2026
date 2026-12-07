import { useCallback, useEffect, useState } from 'react';
import { encodeFunctionData, toHex, type Address } from 'viem';

import { log, state } from '../../engine/core';
import { friendlyError } from '../errors';
import { approveToken, approveWeth, postGame } from '../../rpc/season';
import { buildSeasonPayload } from '../../season/payload';
import { proveReward } from '../../season/proof';
import { readGameV4, type GameV4Addresses, type GameV4Snapshot } from '../../rpc/gameV4';
import {
  BOT_DRIVER_ABI,
  FLAG_VAULT_ABI,
  PLAYER_BOT_ABI,
  PHASE_DRIVER_ABI,
  GAME_V4_ABI,
} from '../../rpc/season-abi';
import type { Config } from '../../types';

export interface GameV4Api {
  snapshot: GameV4Snapshot | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  advance: () => Promise<void>;
  produce: () => Promise<void>;
  setPhase: (phase: number) => Promise<void>;
  stepBots: () => Promise<void>;
  setMods: (mods: number) => Promise<void>;
  sell: (amount: bigint, minOut?: bigint) => Promise<void>;
  withdrawBot: () => Promise<void>;
  settle: () => Promise<void>;
  buyFlag: () => Promise<void>;
}

function addresses(cfg: Config | null): GameV4Addresses {
  if (
    !cfg?.game ||
    !cfg.hook ||
    !cfg.playerBot ||
    !cfg.botDriver ||
    !cfg.phaseDriver ||
    !cfg.token ||
    !cfg.weth ||
    !cfg.flagNft ||
    !cfg.flagVault ||
    !cfg.playerId ||
    !cfg.playerAddress
  ) {
    throw new Error('v4 阶段未配置');
  }
  return {
    game: cfg.game as Address,
    hook: cfg.hook as Address,
    playerBot: cfg.playerBot as Address,
    botDriver: cfg.botDriver as Address,
    phaseDriver: cfg.phaseDriver as Address,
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

export function useGameV4(): GameV4Api {
  const [snapshot, setSnapshot] = useState<GameV4Snapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!state.cfg) return;
    setLoading(true);
    try {
      setSnapshot(await readGameV4(addresses(state.cfg)));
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
        log('v4-失败', label, message);
      } finally {
        setLoading(false);
      }
    },
    [refresh],
  );

  const advance = useCallback(
    () =>
      run('advance', async () => {
        await postGame(
          'phaseStep',
          encodeFunctionData({ abi: PHASE_DRIVER_ABI, functionName: 'advance' }),
        );
      }),
    [run],
  );

  const produce = useCallback(
    () =>
      run('produce', async () => {
        if (!snapshot) throw new Error('v4 阶段状态未加载');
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
          abi: GAME_V4_ABI,
          functionName: 'produce',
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
        await postGame('phaseProduce', data);
      }),
    [run, snapshot],
  );

  const setPhase = useCallback(
    (phase: number) =>
      run('setPhase', async () => {
        await postGame(
          'setPhase',
          encodeFunctionData({ abi: GAME_V4_ABI, functionName: 'setPhase', args: [phase] }),
        );
      }),
    [run],
  );

  const stepBots = useCallback(
    () =>
      run('stepBots', async () => {
        await postGame(
          'stepBots',
          encodeFunctionData({ abi: BOT_DRIVER_ABI, functionName: 'step' }),
        );
      }),
    [run],
  );

  const setMods = useCallback(
    (mods: number) =>
      run('setMods', async () => {
        await postGame(
          'setMods',
          encodeFunctionData({ abi: GAME_V4_ABI, functionName: 'setMods', args: [mods] }),
        );
      }),
    [run],
  );

  const sell = useCallback(
    (amount: bigint, minOut = 0n) =>
      run('sell', async () => {
        const cfg = addresses(state.cfg);
        await approveToken(cfg.playerBot, amount);
        await postGame(
          'playerBot',
          encodeFunctionData({
            abi: PLAYER_BOT_ABI,
            functionName: 'deposit',
            args: [cfg.token, amount],
          }),
        );
        await postGame(
          'playerBot',
          encodeFunctionData({
            abi: PLAYER_BOT_ABI,
            functionName: 'sell',
            args: [amount, minOut],
          }),
        );
        await postGame(
          'playerBot',
          encodeFunctionData({
            abi: PLAYER_BOT_ABI,
            functionName: 'withdraw',
            args: [cfg.weth],
          }),
        );
      }),
    [run],
  );

  const withdrawBot = useCallback(
    () =>
      run('withdrawBot', async () => {
        const cfg = addresses(state.cfg);
        await postGame(
          'playerBot',
          encodeFunctionData({ abi: PLAYER_BOT_ABI, functionName: 'withdraw', args: [cfg.weth] }),
        );
      }),
    [run],
  );

  const settle = useCallback(
    () =>
      run('settle', async () => {
        await postGame(
          'settle',
          encodeFunctionData({ abi: GAME_V4_ABI, functionName: 'settle' }),
        );
      }),
    [run],
  );

  const buyFlag = useCallback(
    () =>
      run('buyFlag', async () => {
        if (!snapshot) throw new Error('v4 阶段状态未加载');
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
    advance,
    produce,
    setPhase,
    stepBots,
    setMods,
    sell,
    withdrawBot,
    settle,
    buyFlag,
  };
}
