import { parseAbi } from 'viem';

export const SEASON_ABI = parseAbi([
  'function phase() view returns (uint8)',
  'function cycleId() view returns (uint64)',
  'function version() view returns (uint8)',
  'function claimedBps(uint64) view returns (uint16)',
  'function settlementPaid() view returns (uint256)',
  'function SETTLE_CAP() view returns (uint256)',
  'function phaseStart() view returns (uint64)',
  'function phaseDuration() view returns (uint64)',
  'function productionSnapshot() view returns (uint256)',
  'function tradeSnapshot() view returns (uint256)',
  'function claimedBps(address) view returns (uint16)',
  'function rewardBps(uint8) view returns (uint256)',
  'function cycleSettled(uint64) view returns (bool)',
  'function playerId() view returns (uint64)',
  'function selectedMods() view returns (uint8)',
  'function modsLocked() view returns (bool)',
  'function setPhase(uint8)',
  'function setMods(uint8)',
  'function setPhase(uint8)',
  'function settle(bytes,uint256[2],uint256[2][2],uint256[2],uint256[8])',
]);

export const MARKET_ABI = parseAbi([
  'function reserveToken() view returns (uint256)',
  'function reserveWeth() view returns (uint256)',
  'function swap(uint256,uint256) returns (uint256)',
]);

export const FLAG_VAULT_ABI = parseAbi([
  'function price() view returns (uint256)',
  'function buyFlag()',
]);

export const FLAG_NFT_ABI = parseAbi([
  'function ownerOf(uint256) view returns (address)',
  'function balanceOf(address) view returns (uint256)',
]);

export const PRODUCT_TOKEN_ABI = parseAbi([
  'function balanceOf(address) view returns (uint256)',
  'function approve(address,uint256) returns (bool)',
]);

export const WETH_ABI = parseAbi([
  'function balanceOf(address) view returns (uint256)',
  'function approve(address,uint256) returns (bool)',
]);

export const GAME_V4_ABI = parseAbi([
  'function phase() view returns (uint8)',
  'function cycleId() view returns (uint64)',
  'function phaseStart() view returns (uint64)',
  'function phaseDuration() view returns (uint64)',
  'function selectedMods() view returns (uint8)',
  'function modsLocked() view returns (bool)',
  'function entryValue() view returns (uint256)',
  'function finalValue() view returns (uint256)',
  'function profitWeth() view returns (uint256)',
  'function settlementNonce() view returns (uint256)',
  'function productionBase() view returns (uint256)',
  'function claimedBps(address) view returns (uint16)',
  'function rewardBps(uint8) view returns (uint256)',
  'function cycleSettled(uint64) view returns (bool)',
  'function player() view returns (address)',
  'function setMods(uint8)',
  'function setPhase(uint8)',
  'function produce(bytes,uint256[2],uint256[2][2],uint256[2],uint256[8])',
  'function settle()',
]);

export const PHASE_DRIVER_ABI = parseAbi([
  'function advance()',
]);

export const BOT_DRIVER_ABI = parseAbi([
  'function step()',
  'function stepArb()',
  'function stepSandwich()',
  'function stepLp()',
]);

export const POOL_MANAGER_ABI = parseAbi([
  'function extsload(bytes32) view returns (bytes32)',
  'function exttload(bytes32) view returns (bytes32)',
  'function unlock(bytes) returns (bytes)',
  'function sync(address)',
  'function settle() returns (uint256)',
  'function settleFor(address) returns (uint256)',
  'function take(address,address,uint256)',
  'function clear(address,uint256)',
  'function mint(address,uint256,uint256)',
  'function burn(address,uint256,uint256)',
  'function initialize((address,address,uint24,int24,address),uint160) returns (int24)',
  'function swap((address,address,uint24,int24,address),(bool,int256,uint160),bytes) returns (int256)',
  'function modifyLiquidity((address,address,uint24,int24,address),(int24,int24,int256,bytes32),bytes) returns (int256,int256)',
  'function donate((address,address,uint24,int24,address),uint256,uint256,bytes) returns (int256)',
]);

export const HOUSE_HOOK_ABI = parseAbi([
  'function tradingOpen() view returns (bool)',
  'function swaps() view returns (uint256)',
]);

export const PLAYER_BOT_ABI = parseAbi([
  'function deposit(address,uint256)',
  'function withdraw(address)',
  'function sell(uint256,uint256) returns (uint256)',
  'function buy(uint256,uint256) returns (uint256)',
  'function lp(uint256)',
  'function removeLp(uint256)',
  'function owner() view returns (address)',
]);
