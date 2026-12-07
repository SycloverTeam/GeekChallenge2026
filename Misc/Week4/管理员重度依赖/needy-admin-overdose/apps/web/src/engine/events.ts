// 引擎 → React 的通知总线。editor 只调用这些回调，不依赖组件。
export interface EngineEvents {
  onStateChanged: () => void;
  onHintsChanged: () => void;
  onHint: (message: string) => void;
  onRecalc: () => void;
  closeSubpanel: () => void;
}

export const events: EngineEvents = {
  onStateChanged: () => {},
  onHintsChanged: () => {},
  onHint: () => {},
  onRecalc: () => {},
  closeSubpanel: () => {},
};
