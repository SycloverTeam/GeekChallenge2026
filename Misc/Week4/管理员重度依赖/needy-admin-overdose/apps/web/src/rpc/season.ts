import { encodeFunctionData, type Address, type Hex, type PublicClient } from 'viem';

import { getClient } from './client';
import {
  FLAG_NFT_ABI,
  FLAG_VAULT_ABI,
  MARKET_ABI,
  PRODUCT_TOKEN_ABI,
  SEASON_ABI,
  WETH_ABI,
} from './season-abi';

export interface SeasonAddresses {
  game: Address;
  market: Address;
  token: Address;
  weth: Address;
  flagNft: Address;
  flagVault: Address;
  flagTokenId?: number;
  playerId: string;
  playerAddress: Address;
}

export interface SeasonSnapshot {
  phase: number;
  cycleId: bigint;
  version: number;
  claimedBps: number;
  settlementPaid: bigint;
  settleCap: bigint;
  productionSnapshot: bigint;
  tradeSnapshot: bigint;
  cycleSettled: boolean;
  selectedMods: number;
  modsLocked: boolean;
  phaseStart: bigint;
  phaseDuration: bigint;
  tokenBalance: bigint;
  wethBalance: bigint;
  reserveToken: bigint;
  reserveWeth: bigint;
  flagOwner: string;
  flagPrice: bigint;
  playerAddress: string;
}

type Reader = Pick<PublicClient, 'readContract'>;

const ZERO = '0x0000000000000000000000000000000000000000';

export async function readSeason(
  cfg: SeasonAddresses,
  client: Reader = getClient(),
): Promise<SeasonSnapshot> {
  const pid = BigInt(cfg.playerId);
  const read = (address: Address, abi: readonly unknown[], functionName: string, args?: readonly unknown[]) =>
    client.readContract({ address, abi, functionName, args } as never) as Promise<unknown>;

  const [phase, cycleId, version, claimedBps, settlementPaid, settleCap, productionSnapshot, tradeSnapshot, selectedMods, modsLocked, phaseStart, phaseDuration, tokenBalance, wethBalance, reserveToken, reserveWeth, flagPrice] =
    await Promise.all([
      read(cfg.game, SEASON_ABI, 'phase'),
      read(cfg.game, SEASON_ABI, 'cycleId'),
      read(cfg.game, SEASON_ABI, 'version'),
      read(cfg.game, SEASON_ABI, 'claimedBps', [pid]),
      read(cfg.game, SEASON_ABI, 'settlementPaid'),
      read(cfg.game, SEASON_ABI, 'SETTLE_CAP'),
      read(cfg.game, SEASON_ABI, 'productionSnapshot'),
      read(cfg.game, SEASON_ABI, 'tradeSnapshot'),
      read(cfg.game, SEASON_ABI, 'selectedMods'),
      read(cfg.game, SEASON_ABI, 'modsLocked'),
      read(cfg.game, SEASON_ABI, 'phaseStart'),
      read(cfg.game, SEASON_ABI, 'phaseDuration'),
      read(cfg.token, PRODUCT_TOKEN_ABI, 'balanceOf', [cfg.playerAddress]),
      read(cfg.weth, WETH_ABI, 'balanceOf', [cfg.playerAddress]),
      read(cfg.market, MARKET_ABI, 'reserveToken'),
      read(cfg.market, MARKET_ABI, 'reserveWeth'),
      read(cfg.flagVault, FLAG_VAULT_ABI, 'price'),
    ]);

  const [cycleSettledRaw, flagOwnerRaw] = await Promise.all([
    read(cfg.game, SEASON_ABI, 'cycleSettled', [BigInt(cycleId as bigint)]),
    read(cfg.flagNft, FLAG_NFT_ABI, 'ownerOf', [BigInt(cfg.flagTokenId ?? 1)]).catch(() => ZERO),
  ]);
  const cycleSettled = Boolean(cycleSettledRaw);
  const flagOwner = String(flagOwnerRaw);

  return {
    phase: Number(phase),
    cycleId: BigInt(cycleId as bigint),
    version: Number(version),
    claimedBps: Number(claimedBps) === 0 ? 0 : Number(claimedBps) - 1,
    settlementPaid: BigInt(settlementPaid as bigint),
    settleCap: BigInt(settleCap as bigint),
    productionSnapshot: BigInt(productionSnapshot as bigint),
    tradeSnapshot: BigInt(tradeSnapshot as bigint),
    cycleSettled,
    selectedMods: Number(selectedMods),
    modsLocked: Boolean(modsLocked),
    phaseStart: BigInt(phaseStart as bigint),
    phaseDuration: BigInt(phaseDuration as bigint),
    tokenBalance: BigInt(tokenBalance as bigint),
    wethBalance: BigInt(wethBalance as bigint),
    reserveToken: BigInt(reserveToken as bigint),
    reserveWeth: BigInt(reserveWeth as bigint),
    flagOwner,
    flagPrice: BigInt(flagPrice as bigint),
    playerAddress: cfg.playerAddress,
  };
}

export async function postGame(target: string, data: Hex): Promise<Record<string, unknown>> {
  const res = await fetch('/game', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ target, data }),
  });
  const text = await res.text();
  let body: Record<string, unknown> = {};
  try {
    body = JSON.parse(text) as Record<string, unknown>;
  } catch {
    body = {};
  }
  if (!res.ok) throw new Error(String(body.error ?? `HTTP ${res.status}`));
  return body;
}

export async function approveToken(spender: Address, amount: bigint): Promise<void> {
  const data = encodeFunctionData({
    abi: PRODUCT_TOKEN_ABI,
    functionName: 'approve',
    args: [spender, amount],
  });
  await postGame('approveToken', data);
}

export async function approveWeth(spender: Address, amount: bigint): Promise<void> {
  const data = encodeFunctionData({
    abi: WETH_ABI,
    functionName: 'approve',
    args: [spender, amount],
  });
  await postGame('approveWeth', data);
}
