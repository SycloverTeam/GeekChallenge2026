import { hooks, log, saveCanvas, state } from '../core';
import { checkWitness, evaluate } from '../../sim/model';
import { events } from '../events';

export function recalc(): void {
  const started = performance.now();
  log(
    '状态',
    'cells=' + JSON.stringify([...state.grid.cells]),
    'machines=' + JSON.stringify(state.grid.machines),
    'taps=' + JSON.stringify(state.grid.taps),
  );
  const { lambda, finalProducts, machines, flow } = evaluate(state.grid, state.book!);
  state.lastEval = { lambda, finalProducts, machines, flow };
  state.witnessOk = checkWitness(lambda, state.book!);
  log(
    '评估 -> 产出',
    finalProducts,
    '链路倍率非零=' +
      JSON.stringify(
        lambda.map((value, index) => (value ? `${index}:${value}` : null)).filter(Boolean),
      ),
    state.witnessOk.ok ? '（见证合法）' : '（' + state.witnessOk.why + '）',
  );
  for (const machine of machines ?? []) {
    log(
      `  制造机 (${machine.x},${machine.y}) 链#${machine.chain} 进=${machine.inSide} 出=${machine.outSide} 输入=${JSON.stringify(machine.ins)} 倍率=${machine.run}`,
    );
  }
  saveCanvas();
  events.onRecalc();
  state.evalMs = performance.now() - started;
  hooks.onStatus?.();
}
