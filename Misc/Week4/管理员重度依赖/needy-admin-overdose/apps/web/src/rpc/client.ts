import { createPublicClient, http, type PublicClient } from 'viem';

let client: PublicClient | null = null;

/**
 * 单例 + HTTP batch：readSeason 会并发发起十余个 eth_call，
 * viem 会把同一轮请求合并成一个 JSON-RPC batch POST。
 */
export function getClient(): PublicClient {
  client ??= createPublicClient({ transport: http('/rpc', { batch: true }) });
  return client;
}
