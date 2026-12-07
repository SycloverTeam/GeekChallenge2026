import { useState } from 'react';

import type { Chain } from '../../types';
import { displayName, spec } from '../../engine/core';
import { editorApi } from '../../engine/editor';
import { useAppStore } from '../store';

function refName(value: Chain['env']): string {
  if (!value) return '';
  if (typeof value === 'string') return value;
  return value.name || value.item || '';
}

export function Subpanel() {
  const tapEdit = useAppStore((state) => state.tapEdit);
  const pending = useAppStore((state) => state.pending);
  const selMachine = useAppStore((state) => state.selMachine);
  const tool = useAppStore((state) => state.tool);
  const book = useAppStore((state) => state.book);
  const lastTap = useAppStore((state) => state.lastTap);
  const closed = useAppStore((state) => state.ui.subpanelClosed);
  const [search, setSearch] = useState('');

  if (!book) return <div className="subpanel" id="subpanel" hidden />;

  let content: React.ReactNode = null;

  if (tapEdit) {
    const quantum = book.wallRateQuantum ?? 6;
    const item = tapEdit.item ?? lastTap?.item ?? book.materials[0]?.name;
    content = (
      <>
        <h4>取料口（第 {tapEdit.y} 行）</h4>
        <div className="chips">
          {book.materials.map((material) => (
            <button
              className={`mat-chip ${material.name === item ? 'on' : ''}`}
              data-mat={material.name}
              key={material.name}
              onClick={() => editorApi.setTapItem(material.name)}
            >
              {displayName(material.name)}
            </button>
          ))}
        </div>
        <div className="row">
          速率{' '}
          <button data-rate="-1" onClick={() => editorApi.setTapRate(-1)}>
            -
          </button>
          <b>{tapEdit.rate}</b>
          <button data-rate="1" onClick={() => editorApi.setTapRate(1)}>
            ＋
          </button>{' '}
          <span className="hint">步长 {quantum}，单口上限 30</span>
        </div>
        <div className="row end">
          <button className="primary" data-ok onClick={() => editorApi.confirmTap()}>
            确认（回车）
          </button>
        </div>
      </>
    );
  } else if (pending?.t === 'split') {
    content = (
      <>
        <h4>{pending.mode === 'split' ? '分流器' : '汇流器'}预览</h4>
        <div className="hint">
          R 旋转（当前 {(pending.rot % 4) * 90}deg）；再点一次正式放置。
        </div>
      </>
    );
  } else if (selMachine && !closed) {
    const query = search.toLowerCase();
    const list = book.chains
      .map((chain, index) => ({ chain, index }))
      .filter(({ chain, index }) => {
        if (!query) return true;
        const [ins, outs] = spec(chain);
        const text = [
          ...Object.keys(ins),
          ...Object.keys(outs),
          refName(chain.env),
          refName(chain.machine),
          String(index),
        ]
          .map(displayName)
          .join(' ');
        return text.toLowerCase().includes(query);
      });
    content = (
      <>
        <h4>
          制造机配方（中心 {selMachine.x + 1},{selMachine.y + 1}）
        </h4>
        <input
          type="search"
          id="chain-search"
          placeholder="搜索产物 / 原料..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <div className="chainlist" id="chainlist">
          {list.map(({ chain, index }) => {
            const [ins, outs] = spec(chain);
            const left =
              Object.entries(ins)
                .map(([key, value]) => `${displayName(key)}x${value}`)
                .join('+') || '-';
            const right =
              Object.entries(outs)
                .map(([key, value]) => `${displayName(key)}x${value}`)
                .join('+') || '-';
            const refs = [refName(chain.machine), refName(chain.env)].filter(Boolean);
            return (
              <div
                className={`item ${index === selMachine.chain ? 'on' : ''}`}
                data-i={index}
                key={index}
                onClick={() => editorApi.selectRecipe(index)}
              >
                <span className="id">#{index}</span>
                <span>
                  {left} -&gt; {right}
                  {refs.length ? <em className="mtag">{refs.join(' · ')}</em> : null}
                </span>
              </div>
            );
          })}
        </div>
      </>
    );
  } else if (tool === 'machine') {
    content = (
      <>
        <h4>制造机</h4>
        <div className="hint">点击格 = 3x3 正中；放下后可点它挑配方，R 旋转朝向。</div>
      </>
    );
  } else if (tool === 'diverter' || tool === 'combiner') {
    content = (
      <>
        <h4>{tool === 'diverter' ? '分流器（1->n）' : '汇流器（n->1）'}</h4>
        <div className="hint">点空格放置。</div>
      </>
    );
  }

  return (
    <div className="subpanel" id="subpanel" hidden={content === null}>
      {content}
    </div>
  );
}
