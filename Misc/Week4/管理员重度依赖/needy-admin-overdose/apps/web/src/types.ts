export type Dir = 'N' | 'E' | 'S' | 'W';
export type ToolId = 'mouse' | 'erase' | 'belt' | 'diverter' | 'combiner' | 'getter' | 'machine';

export interface Vec2 {
  x: number;
  y: number;
}

export interface Rect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Material {
  name: string;
  rate: number;
}

export interface Product {
  item: string;
  name?: string;
  targetRate?: number;
}

export interface Chain {
  inputs?: Record<string, number>;
  outputs?: Record<string, number>;
  input?: string;
  output?: string;
  speed?: number;
  env?: string | { item?: string; name?: string };
  machine?: string | { item?: string; name?: string };
}

export interface Requirement {
  product: number;
  item: string;
  rate: number;
}

export interface Book {
  name?: string;
  materials: Material[];
  chains: Chain[];
  products: Product[];
  requirements?: Requirement[];
  wallRateQuantum?: number;
}

export interface Config {
  rpcUrl?: string;
  chainId?: number;
  contract?: string;
  game?: string;
  market?: string;
  poolManager?: string;
  hook?: string;
  playerBot?: string;
  botDriver?: string;
  phaseDriver?: string;
  flagPrice?: string;
  production?: string;
  token?: string;
  weth?: string;
  flagNft?: string;
  flagVault?: string;
  flagTokenId?: number;
  prize?: string;
  playerId?: string;
  playerAddress?: string;
  playerPrivateKey?: string;
}

export interface BeltCell {
  t: 'belt';
  dir: Dir;
  from?: Dir | null;
}

export interface SplitCell {
  t: 'split';
  mode: 'split' | 'merge';
  rot: number;
  pos: [number, number];
}

export type Cell = BeltCell | SplitCell;

export interface Machine {
  x: number;
  y: number;
  chain: number | null;
  rot?: number;
}

export interface Tap {
  id?: string;
  y: number;
  item: string | null;
  rate: number;
}

export interface Grid {
  w: number;
  h: number;
  taps: Tap[];
  cells: Map<string, Cell>;
  machines: Machine[];
}

export interface FlowItem {
  item: string;
  rate: number;
}

export interface ReceiptView {
  token?: string;
  holder?: string;
  player?: string;
  approved?: boolean;
  outputs?: Record<string, number>;
}

export interface ChainState {
  ok?: boolean | null;
  at?: number;
  error?: string;
  approved?: boolean;
  latestToken?: string;
  owner?: string;
  receiptApproved?: boolean;
  receiptPlayer?: string;
  receiptOutputs?: Record<string, number>;
  flag?: { status: 'idle' | 'loading' | 'ok' | 'error'; text: string; flag?: string };
  submit?: { status: 'idle' | 'running' | 'ok' | 'error'; text: string; receipt?: ReceiptView };
}
