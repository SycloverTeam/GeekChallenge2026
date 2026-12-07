import type { Address } from 'viem';

import { batchCall } from './batch';
import {
  FLAG_NFT_ABI,
  FLAG_VAULT_ABI,
  HOUSE_HOOK_ABI,
  PRODUCT_TOKEN_ABI,
  GAME_V4_ABI,
  WETH_ABI,
} from './season-abi';

export interface GameV4Addresses {
  game: Address;
  hook: Address;
  playerBot: Address;
  botDriver: Address;
  phaseDriver: Address;
  token: Address;
  weth: Address;
  flagNft: Address;
  flagVault: Address;
  flagTokenId?: number;
  playerId: string;
  playerAddress: Address;
}

export interface GameV4Snapshot {
  phase: number;
  cycleId: bigint;
  phaseStart: bigint;
  phaseDuration: bigint;
  selectedMods: number;
  modsLocked: boolean;
  entryValue: bigint;
  finalValue: bigint;
  profitWeth: bigint;
  settlementNonce: bigint;
  cycleSettled: boolean;
  tokenBalance: bigint;
  wethBalance: bigint;
  botToken: bigint;
  botWeth: bigint;
  tradingOpen: boolean;
  hookSwaps: bigint;
  flagPrice: bigint;
  flagOwner: string;
  production: bigint;
  produced: boolean;
  playerAddress: string;
}

const ZERO = '0x0000000000000000000000000000000000000000';

export async function readGameV4(cfg: GameV4Addresses): Promise<GameV4Snapshot> {
  const first = await batchCall([
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'phase' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'cycleId' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'phaseStart' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'phaseDuration' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'selectedMods' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'modsLocked' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'entryValue' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'finalValue' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'profitWeth' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'settlementNonce' },
    { address: cfg.token, abi: PRODUCT_TOKEN_ABI, functionName: 'balanceOf', args: [cfg.playerAddress] },
    { address: cfg.weth, abi: WETH_ABI, functionName: 'balanceOf', args: [cfg.playerAddress] },
    { address: cfg.token, abi: PRODUCT_TOKEN_ABI, functionName: 'balanceOf', args: [cfg.playerBot] },
    { address: cfg.weth, abi: WETH_ABI, functionName: 'balanceOf', args: [cfg.playerBot] },
    { address: cfg.hook, abi: HOUSE_HOOK_ABI, functionName: 'tradingOpen' },
    { address: cfg.hook, abi: HOUSE_HOOK_ABI, functionName: 'swaps' },
    { address: cfg.flagVault, abi: FLAG_VAULT_ABI, functionName: 'price' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'productionBase' },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'claimedBps', args: [cfg.playerAddress] },
  ]);
  const [
    phase,
    cycleId,
    phaseStart,
    phaseDuration,
    selectedMods,
    modsLocked,
    entryValue,
    finalValue,
    profitWeth,
    settlementNonce,
    tokenBalance,
    wethBalance,
    botToken,
    botWeth,
    tradingOpen,
    hookSwaps,
    flagPrice,
    production,
    claimedBpsRaw,
  ] = first;

  const cycle = BigInt(cycleId as bigint);
  const second = await batchCall([
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'rewardBps', args: [Number(selectedMods)] },
    { address: cfg.game, abi: GAME_V4_ABI, functionName: 'cycleSettled', args: [cycle] },
    {
      address: cfg.flagNft,
      abi: FLAG_NFT_ABI,
      functionName: 'ownerOf',
      args: [BigInt(cfg.flagTokenId ?? 1)],
      allowFailure: true,
      fallback: ZERO,
    },
  ]);
  const [rewardBpsRaw, cycleSettledRaw, flagOwnerRaw] = second;
  const claimedBps = Number(claimedBpsRaw);
  const selectedRewardBps = Number(rewardBpsRaw);

  return {
    phase: Number(phase),
    cycleId: cycle,
    phaseStart: BigInt(phaseStart as bigint),
    phaseDuration: BigInt(phaseDuration as bigint),
    selectedMods: Number(selectedMods),
    modsLocked: Boolean(modsLocked),
    entryValue: BigInt(entryValue as bigint),
    finalValue: BigInt(finalValue as bigint),
    profitWeth: BigInt(profitWeth as bigint),
    settlementNonce: BigInt(settlementNonce as bigint),
    cycleSettled: Boolean(cycleSettledRaw),
    tokenBalance: BigInt(tokenBalance as bigint),
    wethBalance: BigInt(wethBalance as bigint),
    botToken: BigInt(botToken as bigint),
    botWeth: BigInt(botWeth as bigint),
    tradingOpen: Boolean(tradingOpen),
    hookSwaps: BigInt(hookSwaps as bigint),
    flagPrice: BigInt(flagPrice as bigint),
    flagOwner: String(flagOwnerRaw),
    production: BigInt(production as bigint),
    produced: claimedBps > 0 && claimedBps - 1 >= selectedRewardBps,
    playerAddress: cfg.playerAddress,
  };
}
