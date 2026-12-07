import { useMemo, useState } from 'react';
import {
  createWalletClient,
  decodeFunctionResult,
  defineChain,
  encodeFunctionData,
  http,
  parseAbi,
  type Address,
  type Hex,
} from 'viem';
import { privateKeyToAccount } from 'viem/accounts';

import { runCommand } from '../commands';
import { useAppStore } from '../store';
import {
  BOT_DRIVER_ABI,
  FLAG_NFT_ABI,
  FLAG_VAULT_ABI,
  GAME_V4_ABI,
  HOUSE_HOOK_ABI,
  PHASE_DRIVER_ABI,
  PLAYER_BOT_ABI,
  POOL_MANAGER_ABI,
  PRODUCT_TOKEN_ABI,
  WETH_ABI,
} from '../../rpc/season-abi';
import type { Config } from '../../types';

interface AbiInput {
  name?: string;
  type: string;
}

interface AbiFunction {
  name: string;
  inputs: readonly AbiInput[];
  outputs?: readonly AbiInput[];
  stateMutability?: string;
}

const ABI_BY_KEY: { key: keyof Config; abi: readonly unknown[] }[] = [
  { key: 'game', abi: GAME_V4_ABI },
  { key: 'poolManager', abi: POOL_MANAGER_ABI },
  { key: 'playerBot', abi: PLAYER_BOT_ABI },
  { key: 'hook', abi: HOUSE_HOOK_ABI },
  { key: 'token', abi: PRODUCT_TOKEN_ABI },
  { key: 'weth', abi: WETH_ABI },
  { key: 'flagVault', abi: FLAG_VAULT_ABI },
  { key: 'flagNft', abi: FLAG_NFT_ABI },
  { key: 'botDriver', abi: BOT_DRIVER_ABI },
  { key: 'phaseDriver', abi: PHASE_DRIVER_ABI },
];

function functionsOf(abi: readonly unknown[]): AbiFunction[] {
  return abi.filter(
    (item): item is AbiFunction =>
      typeof item === 'object' &&
      item !== null &&
      (item as { type?: string }).type === 'function' &&
      typeof (item as { name?: string }).name === 'string',
  );
}

const signatureOf = (fn: AbiFunction): string =>
  `${fn.name}(${fn.inputs.map((input) => input.type).join(',')})`;

const isRead = (fn: AbiFunction): boolean =>
  fn.stateMutability === 'view' || fn.stateMutability === 'pure';

function parseArg(type: string, raw: string): unknown {
  const value = raw.trim();
  if (type.startsWith('(') || type.endsWith(']')) {
    try {
      return JSON.parse(value);
    } catch {
      throw new Error(`${type} 参数需要 JSON 数组/对象`);
    }
  }
  if (type.startsWith('uint') || type.startsWith('int')) return BigInt(value || '0');
  if (type === 'bool') return value === 'true' || value === '1';
  const clean = type.replace(/\[.*\]$/, '');
  if (clean.startsWith('bytes')) return (value || '0x') as Hex;
  return value;
}

function functionName(signature: string): string {
  const match = signature.trim().match(/^(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(/);
  if (!match) throw new Error('函数签名不合法，例如 balanceOf(address)');
  return match[1] ?? '';
}

function formatValue(value: unknown): string {
  try {
    return JSON.stringify(value, (_key, item) => (typeof item === 'bigint' ? item.toString() : item));
  } catch {
    return String(value);
  }
}

/// 区块浏览器式合约交互：输入地址；已知地址直接平铺全部函数。
export function V4MarketPage() {
  const cfg = useAppStore((value) => value.cfg);
  const [address, setAddress] = useState('');
  const [values, setValues] = useState<Record<string, string[]>>({});
  const [manualSig, setManualSig] = useState('');
  const [manualArgs, setManualArgs] = useState('');
  const [result, setResult] = useState<{ key: string; text: string } | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const known = useMemo(() => {
    const map = new Map<string, { abi: readonly unknown[] }>();
    for (const item of ABI_BY_KEY) {
      const value = cfg?.[item.key];
      if (typeof value === 'string' && value) map.set(value.toLowerCase(), { abi: item.abi });
    }
    return map;
  }, [cfg]);

  const entry = known.get(address.trim().toLowerCase());
  const functions = entry ? functionsOf(entry.abi) : [];
  const unknown = Boolean(address.trim()) && !entry;

  const setValue = (signature: string, index: number, next: string): void => {
    setValues((current) => {
      const row = [...(current[signature] ?? [])];
      row[index] = next;
      return { ...current, [signature]: row };
    });
  };

  const prepare = (fn?: AbiFunction): { to: Address; data: Hex; abi: readonly unknown[]; name: string } => {
    if (!/^0x[0-9a-fA-F]{40}$/.test(address.trim())) throw new Error('地址格式不正确');
    const to = address.trim() as Address;
    if (fn) {
      if (!entry) throw new Error('未加载合约 ABI');
      const signature = signatureOf(fn);
      return {
        to,
        abi: entry.abi,
        name: fn.name,
        data: encodeFunctionData({
          abi: entry.abi,
          functionName: fn.name,
          args: fn.inputs.map((input, index) => parseArg(input.type, values[signature]?.[index] ?? '')),
        } as never),
      };
    }
    const sig = manualSig.trim();
    if (!sig) throw new Error('请输入函数签名');
    const abi = parseAbi([sig.startsWith('function ') ? sig : `function ${sig}`]);
    const name = functionName(sig);
    const args = manualArgs.trim() ? manualArgs.split(',').map((item) => item.trim()) : [];
    return { to, abi, name, data: encodeFunctionData({ abi, functionName: name, args } as never) };
  };

  const call = async (fn: AbiFunction | undefined, write: boolean): Promise<void> => {
    const key = fn ? signatureOf(fn) : 'manual';
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const { to, data, abi, name } = prepare(fn);
      if (!write) {
        const response = await fetch('/rpc', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({
            jsonrpc: '2.0',
            id: 1,
            method: 'eth_call',
            params: [{ to, data }, 'latest'],
          }),
        });
        const payload = (await response.json()) as { result?: string; error?: { message?: string } };
        if (payload.error) throw new Error(payload.error.message ?? 'eth_call failed');
        const raw = String(payload.result ?? '');
        let text = raw || '(空)';
        try {
          const decoded = decodeFunctionResult({ abi, functionName: name, data: raw as Hex } as never);
          text = `${formatValue(decoded)}\n${raw}`;
        } catch {
          // 没有返回值 / 无法解码时保留原始 hex
        }
        setResult({ key, text });
        return;
      }
      const privateKey = cfg?.playerPrivateKey;
      if (!privateKey || !/^0x[0-9a-fA-F]{64}$/.test(privateKey)) throw new Error('未配置玩家私钥');
      const account = privateKeyToAccount(privateKey as Hex);
      const chain = defineChain({
        id: cfg?.chainId ?? 31337,
        name: 'challenge',
        nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 },
        rpcUrls: { default: { http: ['/rpc'] } },
      });
      const wallet = createWalletClient({ account, chain, transport: http('/rpc') });
      setResult({ key, text: await wallet.sendTransaction({ account, to, data }) });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page defi-page">
      <div className="defi-card contract-card">
        <div className="defi-head">
          <h2>合约交互</h2>
          <button onClick={() => runCommand('factory')}>返回主屏</button>
        </div>
        <div className="defi-field">
          <label htmlFor="contract-address">合约地址</label>
          <input
            id="contract-address"
            value={address}
            onChange={(event) => setAddress(event.target.value)}
            placeholder="0x…"
          />
        </div>
        {error ? <div className="error-banner">{error}</div> : null}
        {entry ? (
          <div className="fn-list">
            {functions.map((fn) => {
              const signature = signatureOf(fn);
              return (
                <div className="fn-item" key={signature}>
                  <div className="fn-row">
                    <div className="fn-sig">
                      {signature}
                      <i>{isRead(fn) ? '读' : '写'}</i>
                    </div>
                    <div className="fn-args">
                      {fn.inputs.map((input, index) => (
                        <input
                          key={`${signature}-${index}`}
                          value={values[signature]?.[index] ?? ''}
                          onChange={(event) => setValue(signature, index, event.target.value)}
                          placeholder={
                            input.type.startsWith('(') || input.type.endsWith(']')
                              ? `${input.type} ${input.name ?? ''}（JSON）`
                              : `${input.type} ${input.name ?? ''}`
                          }
                        />
                      ))}
                    </div>
                    <button onClick={() => void call(fn, !isRead(fn))} disabled={busy}>
                      {isRead(fn) ? '读取' : '发送'}
                    </button>
                  </div>
                  {result?.key === signature ? <pre className="fn-out">{result.text}</pre> : null}
                </div>
              );
            })}
          </div>
        ) : null}
        {unknown ? (
          <>
            <div className="defi-field">
              <label htmlFor="contract-signature">函数签名</label>
              <input
                id="contract-signature"
                value={manualSig}
                onChange={(event) => setManualSig(event.target.value)}
                placeholder="balanceOf(address)"
              />
            </div>
            <div className="defi-field">
              <label htmlFor="contract-args">参数</label>
              <input
                id="contract-args"
                value={manualArgs}
                onChange={(event) => setManualArgs(event.target.value)}
                placeholder="0x…, 123"
              />
            </div>
            <div className="defi-actions">
              <button onClick={() => void call(undefined, false)} disabled={busy}>
                读取
              </button>
              <button onClick={() => void call(undefined, true)} disabled={busy}>
                发送
              </button>
            </div>
            {result?.key === 'manual' ? <pre className="fn-out">{result.text}</pre> : null}
          </>
        ) : null}
        {!address.trim() ? <div className="note">输入合约地址；已知地址会直接平铺全部函数。</div> : null}
        <div className="note">读取走 /rpc 的 eth_call；发送用配置里的玩家私钥签名。</div>
      </div>
    </div>
  );
}
