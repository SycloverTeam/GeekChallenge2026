import { encodeFunctionData, type Address, type PublicClient } from 'viem';

import { hooks, log, shortErr, state } from '../engine/core';
import { events } from '../engine/events';
import { recalc } from '../engine/editor';
import { RECEIPT_ABI } from './abi';
import { refreshStatus } from './chain';
import { getClient } from './client';

type Reader = Pick<PublicClient, 'readContract'>;

let submitting = false;

function notify(): void {
  hooks.onStatus?.();
}

function setSubmitResult(text: string, status: 'running' | 'ok' | 'error' = 'running'): void {
  state.chain.submit = { ...(state.chain.submit ?? { text: '' }), status, text };
  notify();
}

interface JsonResponse {
  error?: string;
  message?: string;
  status?: string;
  transactionHash?: string;
  tx?: string;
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

export async function openSubmit(client: Reader = getClient()): Promise<void> {
  if (submitting) return;
  recalc();
  if (!state.witnessOk.ok) {
    log('试产-中止（见证不合法）', state.witnessOk.why);
    events.onHint(state.witnessOk.why ?? '见证不合法');
    return;
  }
  const lam = state.lastEval.lambda ?? [];
  const used: number[] = [];
  lam.forEach((value, index) => {
    if (value > 0) used.push(index);
  });
  if (!used.length) {
    log('试产-中止（计划为空）');
    events.onHint('产线没有可提交的计划');
    return;
  }

  state.chain.submit = { status: 'running', text: '提交中…' };
  state.ui.overlay = 'submit';
  notify();
  log('试产-提交', `链路=${used.join(',')}`);
  await doSubmit(client);
}

async function doSubmit(client: Reader): Promise<void> {
  if (submitting) return;
  submitting = true;
  try {
    events.onHint('出证明中...');
    log('提交-出证明...');
    const { proof, publicSignals } = await snarkjs.groth16.fullProve(
      { l: state.lastEval.lambda.map(String) },
      'zk/production.wasm',
      'zk/prod_final.zkey',
    );
    const [a, b, c, sigs] = JSON.parse(
      '[' + (await snarkjs.groth16.exportSolidityCallData(proof, publicSignals)) + ']',
    ) as [string[], string[][], string[], string[]];
    log('提交-公开信号', sigs.map(String));

    const data = encodeFunctionData({
      abi: RECEIPT_ABI,
      functionName: 'submit',
      args: [
        a.map((value) => BigInt(value)) as [bigint, bigint],
        b.map((row) => row.map((value) => BigInt(value))) as [
          [bigint, bigint],
          [bigint, bigint],
        ],
        c.map((value) => BigInt(value)) as [bigint, bigint],
        sigs.map((value) => BigInt(value)) as [
          bigint,
          bigint,
          bigint,
          bigint,
          bigint,
          bigint,
        ],
        BigInt(state.cfg?.playerId ?? '0'),
      ],
    });

    events.onHint('上链中...');
    log('提交-POST /submit', data.length, '字符');
    const res = await postJson('submit', { data });
    if (res.error) throw new Error(res.error);
    const tx = res.transactionHash ?? res.tx;
    setSubmitResult(
      '请求成功' +
        (res.status ? ` · status ${res.status}` : '') +
        (tx ? ` · tx ${String(tx).slice(0, 20)}…` : ''),
      'ok',
    );
    log('提交-响应', res);
    events.onHint('已受理。');
    try {
      await showReceipt(client);
    } catch (err) {
      log('收据-读取失败', shortErr(err));
    }
    await refreshStatus(client);
  } catch (err) {
    console.error('%c[产线] 提交失败', 'color:#c0392b;font-weight:600', err);
    setSubmitResult('请求失败：' + shortErr(err), 'error');
    events.onHint('提交失败：' + shortErr(err));
  } finally {
    submitting = false;
  }
}

async function showReceipt(client: Reader): Promise<void> {
  const address = state.cfg?.contract as Address;
  const pid = BigInt(state.cfg?.playerId ?? '0');
  const token = await client.readContract({
    address,
    abi: RECEIPT_ABI,
    functionName: 'latestToken',
    args: [pid],
  });
  if (token === 0n) return;
  const [player, receiptOk, holder] = await Promise.all([
    client.readContract({
      address,
      abi: RECEIPT_ABI,
      functionName: 'receiptPlayer',
      args: [token],
    }),
    client.readContract({
      address,
      abi: RECEIPT_ABI,
      functionName: 'receiptApproved',
      args: [token],
    }),
    client.readContract({
      address,
      abi: RECEIPT_ABI,
      functionName: 'ownerOf',
      args: [token],
    }),
  ]);
  const outs = Object.entries(state.lastEval.finalProducts).filter(([, value]) => value > 0);
  log('收据', {
    token: token.toString(),
    持有人: holder,
    该收据标记: receiptOk,
    记录产出: outs,
  });
  state.chain.submit = {
    ...(state.chain.submit ?? { status: 'ok', text: '' }),
    receipt: {
      token: token.toString(),
      holder,
      player: player.toString(),
      approved: receiptOk,
      outputs: Object.fromEntries(outs),
    },
  };
  notify();
}
