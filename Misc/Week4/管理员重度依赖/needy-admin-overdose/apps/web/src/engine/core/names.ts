import type { Chain } from '../../types';
import { state } from './state';

export const displayName = (item: string): string => state.names[item] ?? item;

export function spec(chain: Chain): [Record<string, number>, Record<string, number>] {
  let ins = chain.inputs;
  let outs = chain.outputs;
  if (ins === undefined && chain.input !== undefined) ins = { [chain.input]: chain.speed ?? 1 };
  if (outs === undefined && chain.output !== undefined) outs = { [chain.output]: chain.speed ?? 1 };
  return [ins ?? {}, outs ?? {}];
}

/// 把可能很长的错误（RPC 里常带一大串 0x… data）压缩成一行可读文本
export function shortErr(error: unknown): string {
  const message = (error as { message?: string } | null)?.message ?? error;
  return String(message)
    .replace(/0x[0-9a-fA-F]{40,}/g, (match) => `${match.slice(0, 18)}...(${match.length} hex)`)
    .replace(/\s+/g, ' ')
    .slice(0, 220);
}
