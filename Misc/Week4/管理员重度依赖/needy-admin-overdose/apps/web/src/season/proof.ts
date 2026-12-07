export interface RewardProof {
  a: string[];
  b: string[][];
  c: string[];
  signals: string[];
}

interface SnarkjsLike {
  groth16: {
    fullProve(
      input: { l: string[]; mods: string; playerId: string },
      wasm: string,
      zkey: string,
    ): Promise<{ proof: unknown; publicSignals: string[] }>;
    exportSolidityCallData(proof: unknown, publicSignals: string[]): Promise<string>;
  };
}

const WASM = 'zk/reward.wasm';
const ZKEY = 'zk/reward_final.zkey';

export async function proveReward(
  lambda: number[],
  mods: number,
  playerId: bigint,
): Promise<RewardProof> {
  if (lambda.length !== 53) throw new Error(`reward proof 需要 53 条链路，得到 ${lambda.length}`);
  if (mods < 0 || mods > 255) throw new Error(`mods 越界：${mods}`);

  const snarkjs = (globalThis as { snarkjs?: SnarkjsLike }).snarkjs;
  if (!snarkjs) throw new Error('snarkjs 未加载');

  const { proof, publicSignals } = await snarkjs.groth16.fullProve(
    { l: lambda.map(String), mods: String(mods), playerId: playerId.toString() },
    WASM,
    ZKEY,
  );
  const [a, b, c, signals] = JSON.parse(
    '[' + (await snarkjs.groth16.exportSolidityCallData(proof, publicSignals)) + ']',
  ) as [string[], string[][], string[], string[]];

  if (signals.length !== 8) throw new Error(`reward proof 公开信号数应为 8，得到 ${signals.length}`);
  const normalized = signals.map(String);
  if (BigInt(normalized[6] ?? 0) !== BigInt(mods)) throw new Error('proof 的 mods 与请求不一致');
  if (BigInt(normalized[7] ?? 0) !== playerId) throw new Error('proof 的 playerId 与请求不一致');

  return { a, b, c, signals: normalized };
}
