import { TOOLS } from '../../engine/core';
import { editorApi } from '../../engine/editor';
import { useAppStore } from '../store';

const GROUPS = [
  ['edit', '编辑', 'EDIT'],
  ['logistics', '物流', 'LOGISTICS'],
  ['equipment', '设备', 'EQUIPMENT'],
] as const;

export function BuildBar() {
  const tool = useAppStore((state) => state.tool);

  return (
    <div className="buildbar" id="buildbar">
      {GROUPS.map(([id, cn, en]) => {
        const tools = TOOLS.filter((candidate) => candidate.group === id);
        if (!tools.length) return null;
        return (
          <div className="palette-group" key={id}>
            <div className="pg-label">
              <span>{cn}</span>
              <i>{en}</i>
            </div>
            <div className="pg-tools">
              {tools.map((candidate) => (
                <button
                  className={`card ${candidate.id === tool ? 'on' : ''}`}
                  data-tool={candidate.id}
                  key={candidate.id}
                  title={`${candidate.name}（${candidate.key}）`}
                  onClick={() => editorApi.setTool(candidate.id)}
                >
                  <span className="thumb">
                    {candidate.img ? (
                      <img src={candidate.img} alt="" />
                    ) : (
                      <i>{candidate.id === 'erase' ? '⌫' : '🖱'}</i>
                    )}
                  </span>
                  <span className="nm">{candidate.name}</span>
                  <span className="k">{candidate.key}</span>
                  <span className="tip">{candidate.desc ?? ''}</span>
                </button>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
