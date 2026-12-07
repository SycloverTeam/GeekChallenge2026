import type { Cell, Machine, Tap, ToolId, Vec2 } from '../../types';

export interface CanvasFile {
  format: string;
  savedAt?: string;
  w: number;
  h: number;
  taps: Tap[];
  machines: Machine[];
  cells: [string, Cell][];
}

export interface ParsedCanvas {
  cells: Map<string, Cell>;
  machines: Machine[];
  taps: Tap[];
}

export interface EditorApi {
  onClick(cell: Vec2): void;
  finalizeSelection(): void;
  pickUp(): void;
  cancelPick(): void;
  deleteSelection(): void;
  rotatePicked(): void;
  rotateInPlace(): void;
  confirmTap(): void;
  setTapItem(item: string): void;
  setTapRate(delta: number): void;
  selectRecipe(index: number): void;
  recalc(): void;
  undo(): void;
  redo(): void;
  canUndo(): boolean;
  canRedo(): boolean;
  newCanvas(): void;
  exportCanvas(): CanvasFile;
  validateCanvas(data: unknown): ParsedCanvas;
  importCanvas(data: unknown): void;
  setTool(id: ToolId): void;
}
