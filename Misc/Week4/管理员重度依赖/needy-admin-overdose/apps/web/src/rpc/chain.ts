import type { Address } from 'viem';

import { hooks, log, shortErr, state } from '../engine/core';
import { RECEIPT_ABI } from './abi';
import { getClient } from './client';
import { FLAG_NFT_ABI } from './season-abi';

type Reader = Pick<ReturnType<typeof getClient>, 'readContract'>;

const contract = (): Address => state.cfg?.contract as Address;
const playerId = (): bigint => BigInt(state.cfg?.playerId ?? '0');

export async function refreshStatus(client: Reader = getClient()): Promise<void> {
  try {
    const cfg = state.cfg;
    let approved: boolean;
    if (cfg?.poolManager && cfg.flagNft && cfg.playerAddress) {
      // V4：通关标记看 FlagNFT 持有人，不再读旧 receipt 的 approved。
      const owner = (await client.readContract({
        address: cfg.flagNft as Address,
        abi: FLAG_NFT_ABI,
        functionName: 'ownerOf',
        args: [BigInt(cfg.flagTokenId ?? 1)],
      }).catch(() => null)) as string | null;
      approved = Boolean(owner && owner.toLowerCase() === cfg.playerAddress.toLowerCase());
    } else {
      approved = (await client.readContract({
        address: contract(),
        abi: RECEIPT_ABI,
        functionName: 'approved',
        args: [playerId()],
      })) as boolean;
    }
    state.chain = { ...state.chain, ok: true, at: Date.now(), approved };
    log('通关状态', approved);
  } catch (err) {
    state.chain = { ...state.chain, ok: false, at: Date.now(), error: shortErr(err) };
  } finally {
    hooks.onStatus?.();
  }
}

export async function refreshChain(client: Reader = getClient()): Promise<void> {
  try {
    const pid = playerId();
    const [approved, token] = await Promise.all([
      client.readContract({
        address: contract(),
        abi: RECEIPT_ABI,
        functionName: 'approved',
        args: [pid],
      }),
      client.readContract({
        address: contract(),
        abi: RECEIPT_ABI,
        functionName: 'latestToken',
        args: [pid],
      }),
    ]);
    let holder = '-';
    let receiptOk = false;
    if (token !== 0n) {
      [holder, receiptOk] = await Promise.all([
        client.readContract({
          address: contract(),
          abi: RECEIPT_ABI,
          functionName: 'ownerOf',
          args: [token],
        }),
        client.readContract({
          address: contract(),
          abi: RECEIPT_ABI,
          functionName: 'receiptApproved',
          args: [token],
        }),
      ]);
    }
    state.chain = {
      ...state.chain,
      ok: true,
      at: Date.now(),
      approved,
      latestToken: token.toString(),
      owner: holder,
      receiptApproved: receiptOk,
    };
    log('链上', {
      approved,
      最新收据: token.toString(),
      持有人: holder,
      该收据标记: receiptOk,
    });
    await refreshStatus(client);
  } catch (err) {
    state.chain = { ...state.chain, ok: false, at: Date.now(), error: shortErr(err) };
    hooks.onStatus?.();
  }
}

interface JsonResponse {
  error?: string;
  message?: string;
  flag?: string;
  [key: string]: unknown;
}

async function postJson(path: string, obj: unknown): Promise<JsonResponse> {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(obj),
  });
  const text = await res.text();
  let data: JsonResponse | null = null;
  try {
    data = JSON.parse(text) as JsonResponse;
  } catch {
    /* 非 JSON 响应 */
  }
  if (!res.ok) {
    throw new Error(data?.error ?? data?.message ?? `HTTP ${res.status} ${res.statusText}`);
  }
  if (data == null) throw new Error('响应不是 JSON');
  return data;
}

export async function claimFlag(): Promise<void> {
  state.chain.flag = { status: 'loading', text: '领取中...' };
  hooks.onStatus?.();
  try {
    const nonce = (await fetch('nonce').then((response) => response.json())) as {
      message: string;
      nonce: string;
    };
    const { signature } = (await postJson('sign', { message: nonce.message })) as {
      signature: string;
    };
    const res = await postJson('flag', {
      playerId: state.cfg?.playerId,
      nonce: nonce.nonce,
      signature,
    });
    log('领 flag ->', res);
    state.chain.flag = {
      status: res.flag ? 'ok' : 'error',
      text: res.flag ? `flag：${res.flag}` : `未通关：${res.error ?? JSON.stringify(res)}`,
      flag: res.flag,
    };
  } catch (err) {
    state.chain.flag = { status: 'error', text: '领取失败：' + shortErr(err) };
  } finally {
    hooks.onStatus?.();
  }
}
