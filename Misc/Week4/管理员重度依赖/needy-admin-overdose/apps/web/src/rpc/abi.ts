import { parseAbi } from 'viem';

export const RECEIPT_ABI = parseAbi([
  'function latestToken(uint64) view returns (uint256)',
  'function approved(uint64) view returns (bool)',
  'function ownerOf(uint256) view returns (address)',
  'function receiptApproved(uint256) view returns (bool)',
  'function receiptPlayer(uint256) view returns (uint64)',
  'function submit(uint256[2],uint256[2][2],uint256[2],uint256[6],uint64) returns (bool)',
]);
