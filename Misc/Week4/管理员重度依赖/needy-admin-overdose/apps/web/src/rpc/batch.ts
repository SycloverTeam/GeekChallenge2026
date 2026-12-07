import { decodeFunctionResult, encodeFunctionData, type Abi, type Address, type Hex } from 'viem';

export interface BatchCall {
  address: Address;
  abi: Abi | readonly unknown[];
  functionName: string;
  args?: readonly unknown[];
  /** 单个读失败时是否允许回退（例如 flag NFT 尚未铸造）。 */
  allowFailure?: boolean;
  fallback?: unknown;
}

interface RpcItem {
  id: number;
  result?: Hex;
  error?: { message?: string };
}

/// 把一组 eth_call 打包成一个 JSON-RPC batch，只发一次 /rpc。
export async function batchCall(calls: BatchCall[]): Promise<unknown[]> {
  const body = calls.map((call, index) => ({
    jsonrpc: '2.0',
    id: index,
    method: 'eth_call',
    params: [{ to: call.address, data: encodeFunctionData(call as never) }, 'latest'],
  }));
  const response = await fetch('/rpc', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  const payload = (await response.json()) as RpcItem[] | { error?: { message?: string } };
  if (!Array.isArray(payload)) {
    throw new Error(payload.error?.message ?? 'batch failed');
  }
  const byId = new Map(payload.map((item) => [item.id, item]));
  return calls.map((call, index) => {
    const item = byId.get(index);
    if (item?.error || !item || item.result === undefined) {
      if (call.allowFailure) return call.fallback;
      throw new Error(item?.error?.message ?? `batch item ${index} failed`);
    }
    return decodeFunctionResult({
      abi: call.abi,
      functionName: call.functionName,
      data: item.result,
    } as never);
  });
}
