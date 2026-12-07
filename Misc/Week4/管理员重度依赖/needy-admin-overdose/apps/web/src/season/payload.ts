import { concat } from '../protocol/encoding';
import { keccak256 } from '../protocol/keccak';

export interface SeasonPayloadInput {
  playerId: bigint | string | number;
  cycleId: number;
  mods: number;
  declared?: number;
  settle?: number;
}

function tlv(tag: number, value: Uint8Array): Uint8Array {
  return new Uint8Array([tag, value.length, ...value]);
}

/// NX 载荷：header(24) | TLV | checksum(4)。与 NxPayload.sol 逐字节一致。
export function buildSeasonPayload({
  playerId,
  cycleId,
  mods,
  declared = 1,
  settle = 0,
}: SeasonPayloadInput): Uint8Array {
  const header = new Uint8Array(24);
  header[0] = 0x4e; // N
  header[1] = 0x58; // X
  header[2] = 3; // version
  header[3] = declared;
  header[4] = 0; // flags
  header[5] = 3; // section count
  header[6] = 0;
  header[7] = 0;

  let pid = BigInt(playerId);
  for (let i = 15; i >= 8; i--) {
    header[i] = Number(pid & 0xffn);
    pid >>= 8n;
  }

  let cycle = Number(cycleId) >>> 0;
  for (let i = 0; i < 4; i++) {
    header[16 + i] = cycle & 0xff;
    cycle >>>= 8;
  }

  const modsByte = Number(mods) & 0xff;
  header[20] = 0;
  header[21] = 0;
  header[22] = 0;
  header[23] = modsByte;

  const modsTlv = tlv(0x01, new Uint8Array([modsByte]));
  const settleTlv = tlv(0x02, new Uint8Array([settle & 0xff]));
  const padLen = declared * 32 - 8;
  const padTlv = tlv(0x04, new Uint8Array(padLen));
  const body = concat(header, modsTlv, settleTlv, padTlv);
  return concat(body, keccak256(body).slice(0, 4));
}
