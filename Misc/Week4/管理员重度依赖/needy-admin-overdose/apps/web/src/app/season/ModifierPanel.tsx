import { useEffect, useState } from 'react';

import { friendlyError } from '../errors';

import {
  describeModifier,
  loadModifiers,
  type Modifier,
  type ModifierBook,
} from '../../season/modifiers';

interface Props {
  value: number;
  onChange: (mods: number) => void;
}

export function ModifierPanel({ value, onChange }: Props) {
  const [book, setBook] = useState<ModifierBook | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loadModifiers()
      .then((loaded) => {
        if (active) setBook(loaded);
      })
      .catch((err: unknown) => {
        if (active) setError(friendlyError(err));
      });
    return () => {
      active = false;
    };
  }, []);

  const toggle = (modifier: Modifier): void => {
    onChange(value ^ (1 << modifier.id));
  };

  const selected = book?.modifiers.filter((modifier) => value & (1 << modifier.id)).length ?? 0;

  return (
    <div>
      {error ? <div className="error-banner">词条暂时不可用，请稍后重试</div> : null}
      {!book && !error ? <div className="note">正在加载词条…</div> : null}
      <div className="note">已选 {selected} 项</div>
      {book ? (
        <div className="season-mods">
          {book.modifiers.map((modifier) => (
            <label key={modifier.id} className="season-mod">
              <input
                type="checkbox"
                id={`mod-${modifier.id}`}
                checked={Boolean(value & (1 << modifier.id))}
                onChange={() => toggle(modifier)}
              />
              <span>
                <b>{modifier.name}</b>
                <span className="note"> {describeModifier(modifier).join(' · ')}</span>
              </span>
            </label>
          ))}
        </div>
      ) : null}
    </div>
  );
}
