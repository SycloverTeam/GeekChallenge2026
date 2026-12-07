import { state } from './state';

const IMG: Record<string, HTMLImageElement> = {};

export function img(src: string): HTMLImageElement {
  if (!IMG[src]) {
    const image = new Image();
    image.onload = () => {
      state.dirty = true;
    };
    image.onerror = () => {
      state.dirty = true;
    };
    image.src = src;
    IMG[src] = image;
  }
  return IMG[src]!;
}
