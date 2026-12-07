import { keccak_256 } from '@noble/hashes/sha3.js';

const toHex = (bytes: Uint8Array): string =>
  '0x' + Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');

export function keccak256(data: Uint8Array): Uint8Array {
  return keccak_256(data);
}

export function selector(signature: string): string {
  return toHex(keccak256(new TextEncoder().encode(signature))).slice(0, 10);
}
