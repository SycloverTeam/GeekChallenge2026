import { displayName } from '../engine/core';

export interface CoefChange {
  material: string;
  chain: number;
  delta: number;
}

export interface Modifier {
  id: number;
  name: string;
  risk: number;
  xi: number;
  supply?: Record<string, number>;
  coef?: CoefChange[];
  minRate?: Record<string, number>;
  maxLambda?: number;
  maxChains?: number;
}

export interface ModifierBook {
  version: number;
  bits: number;
  modifiers: Modifier[];
}

export async function loadModifiers(): Promise<ModifierBook> {
  const response = await fetch('/modifiers.json');
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const book = (await response.json()) as ModifierBook;
  if (!Array.isArray(book.modifiers)) throw new Error('modifiers 字段缺失');
  return book;
}

/** 与 SeasonV2.rewardBps 相同的按位求和。 */
export function rewardBps(mods: number, book: ModifierBook): number {
  return book.modifiers.reduce(
    (total, modifier) => (mods & (1 << modifier.id) ? total + modifier.xi : total),
    0,
  );
}

const signed = (value: number): string => `${value > 0 ? '+' : ''}${value}`;

export function describeModifier(modifier: Modifier): string[] {
  const reward = Math.round((1000 * (10000 + modifier.xi)) / 10000);
  const lines: string[] = [`风险 ${modifier.risk}`, `单条奖励 ${reward} 枚`];
  for (const [material, delta] of Object.entries(modifier.supply ?? {})) {
    lines.push(`原料 ${displayName(material)} ${signed(delta)}`);
  }
  for (const change of modifier.coef ?? []) {
    lines.push(`链 ${change.chain} ${displayName(change.material)} ${signed(change.delta)}`);
  }
  for (const [material, rate] of Object.entries(modifier.minRate ?? {})) {
    lines.push(`最低产量 ${displayName(material)} ${rate}`);
  }
  if (modifier.maxLambda !== undefined) lines.push(`单链上限 ${modifier.maxLambda}`);
  if (modifier.maxChains !== undefined) lines.push(`链数上限 ${modifier.maxChains}`);
  return lines;
}
