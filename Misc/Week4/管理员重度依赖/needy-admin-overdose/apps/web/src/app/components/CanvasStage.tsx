import { useEffect, useRef } from 'react';

import { mountEngine } from '../../engine';
import { store } from '../store';

export function CanvasStage() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return undefined;
    const engine = mountEngine(canvas, store);
    return () => engine.dispose();
  }, []);

  return <canvas id="board" ref={ref} />;
}
