import type { Hooks } from './state';
import { state } from './state';

export const hooks: Hooks = { onStatus: null, onLog: null, onCursor: null };

export function log(...args: unknown[]): void {
  console.log('%c[产线]', 'color:#2f6fed;font-weight:600', ...args);
  const raw = args
    .map((value) =>
      typeof value === 'string'
        ? value
        : JSON.stringify(value, (_key, item) =>
            typeof item === 'bigint' ? item.toString() : item,
          ),
    )
    .join(' ')
    .replace(/\s+/g, ' ');
  const text = raw.length > 220 ? `${raw.slice(0, 217)}…` : raw;
  state.logs.push({ t: Date.now(), text });
  if (state.logs.length > 300) state.logs.splice(0, state.logs.length - 300);
  hooks.onLog?.();
}
