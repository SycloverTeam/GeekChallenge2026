import type {
  Book,
  Cell,
  ChainState,
  Config,
  Dir,
  Grid,
  Machine,
  Rect,
  Tap,
  ToolId,
  Vec2,
} from '../../types';
import type { EvalResult, WitnessResult } from '../../sim/model';
import { H, W } from './constants';

export interface DrawingState {
  head: { x: number; y: number; dir: Dir | null };
  hover: Vec2;
}

export interface PendingState {
  t: 'split';
  mode: 'split' | 'merge';
  rot: number;
  pos: [number, number];
}

export interface PickedGroup {
  ox: number;
  oy: number;
  w: number;
  h: number;
  cells: { dx: number; dy: number; c: Cell }[];
  machines: { dx: number; dy: number; chain: number | null; rot: number }[];
}

export interface DragState {
  a: Vec2;
  b: Vec2;
  moved: boolean;
  px: number;
  py: number;
}

export interface SelectionState {
  rect: Rect | null;
  drag: DragState | null;
  picked: PickedGroup | null;
}

export interface UiState {
  showGrid: boolean;
  showFlow: boolean;
  showHints: boolean;
  showLog: boolean;
  overlay: 'chain' | 'submit' | 'about' | null;
  page: 'factory' | 'market' | 'flag';
  subpanelClosed: boolean;
}

export interface ViewState {
  cell: number;
  ox: number;
  oy: number;
}

export interface LogEntry {
  t: number;
  text: string;
}

export interface Hooks {
  onStatus: (() => void) | null;
  onLog: (() => void) | null;
  onCursor: (() => void) | null;
}

export interface AppState {
  cfg: Config | null;
  book: Book | null;
  names: Record<string, string>;
  witnessOk: WitnessResult;
  tool: ToolId;
  prefer: 'H' | 'V' | null;
  machineRot: number;
  view: ViewState;
  grid: Grid;
  drawing: DrawingState | null;
  pending: PendingState | null;
  tapItem: string | null;
  tapEdit: Tap | null;
  lastTap: { item: string; rate: number } | null;
  selMachine: Machine | null;
  sel: SelectionState;
  mouse: Vec2 | null;
  keys: Set<string>;
  dirty: boolean;
  lastEval: EvalResult;
  ui: UiState;
  chain: ChainState;
  hint: { text: string; until: number } | null;
  logs: LogEntry[];
  lastSaved: number;
  evalMs: number;
}

export const state: AppState = {
  cfg: null,
  book: null,
  names: {},
  witnessOk: { ok: true },
  tool: 'belt',
  prefer: null,
  machineRot: 0,
  view: { cell: 22, ox: 40, oy: 70 },
  grid: { w: W, h: H, taps: [], cells: new Map(), machines: [] },
  drawing: null,
  pending: null,
  tapItem: null,
  tapEdit: null,
  lastTap: null,
  selMachine: null,
  sel: { rect: null, drag: null, picked: null },
  mouse: null,
  keys: new Set(),
  dirty: true,
  lastEval: { lambda: [], finalProducts: {}, flow: new Map(), machines: [] },
  ui: {
    showGrid: true,
    showFlow: false,
    showHints: true,
    showLog: false,
    overlay: null,
    page: 'factory',
    subpanelClosed: false,
  },
  chain: { ok: null, at: 0 },
  hint: null,
  logs: [],
  lastSaved: 0,
  evalMs: 0,
};
