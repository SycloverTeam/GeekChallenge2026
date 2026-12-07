const STAGE = [
  'settled',
  'not settlement',
  'not setup',
  'mods locked',
  'settle cap',
  'bad phase',
  'mods mismatch',
  'proof mods mismatch',
  'empty plan',
  'bad proof',
  'wrong cycle',
  'wrong player',
];

const NETWORK = ['fetch', 'network', 'failed to fetch', 'timeout', 'http'];

export function friendlyError(error: unknown): string {
  const raw = error instanceof Error ? error.message : String(error);
  const text = raw.toLowerCase();
  if (text.includes('user rejected') || text.includes('user denied')) {
    return '操作已取消';
  }
  if (
    text.includes('insufficient') ||
    text.includes('exceeds balance') ||
    text.includes('allowance')
  ) {
    return '余额或授权不足';
  }
  if (STAGE.some((token) => text.includes(token))) {
    return '当前阶段无法执行该操作';
  }
  if (NETWORK.some((token) => text.includes(token))) {
    return '网络暂时不可用，请稍后重试';
  }
  return '操作未完成，请稍后重试';
}
