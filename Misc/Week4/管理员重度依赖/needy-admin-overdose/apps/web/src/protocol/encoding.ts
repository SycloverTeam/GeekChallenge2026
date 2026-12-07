import { hexToBytes, numberToHex, toHex, type Hex } from 'viem';

import { selector } from './keccak';

export { selector };

export const utf8 = (value: string): Uint8Array => new TextEncoder().encode(value);

export function u32(n: number): Uint8Array {
  const bytes = new Uint8Array(4);
  new DataView(bytes.buffer).setUint32(0, Number(n) >>> 0);
  return bytes;
}

export function u64(n: number | bigint | string): Uint8Array {
  const bytes = new Uint8Array(8);
  new DataView(bytes.buffer).setBigUint64(0, BigInt(n));
  return bytes;
}

export function concat(...parts: Uint8Array[]): Uint8Array {
  const length = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(length);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

export const hex = (bytes: Uint8Array): string => toHex(bytes);
export const fromHex = (value: string): Uint8Array => hexToBytes(value as Hex);

export const encUint = (value: number | bigint | string): string =>
  numberToHex(BigInt(value), { size: 32 }).slice(2);
export const word = encUint;

export function pad32(bytes: Uint8Array): Uint8Array {
  const remainder = bytes.length % 32;
  return remainder === 0 ? bytes : concat(bytes, new Uint8Array(32 - remainder));
}

export async function rpc(url: string, method: string, params: unknown[] = []): Promise<unknown> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
  });
  const body = (await response.json()) as {
    result?: unknown;
    error?: { message?: string };
  };
  if (body.error) throw new Error(body.error.message ?? JSON.stringify(body.error));
  return body.result;
}

export const decUint = (value: string | null | undefined): string =>
  BigInt(value && value !== '0x' ? value : '0x0').toString();
export const decBool = (value: string | null | undefined): boolean => decUint(value) === '1';
export const decAddr = (value: string | null | undefined): string =>
  '0x' + (value ?? '').replace(/^0x/, '').slice(-40).padStart(40, '0');

export function readCall(
  cfg: { rpcUrl?: string; contract?: string },
  signature: string,
  args: (number | bigint | string)[] = [],
): Promise<unknown> {
  const data = selector(signature) + args.map(encUint).join('');
  return rpc(cfg.rpcUrl || '/rpc', 'eth_call', [{ to: cfg.contract, data }, 'latest']);
}
