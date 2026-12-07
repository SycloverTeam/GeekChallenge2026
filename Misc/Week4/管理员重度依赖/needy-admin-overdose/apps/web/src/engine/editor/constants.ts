import type { Dir } from '../../types';

export const HISTORY_LIMIT = 80;
export const FORMAT = 'needy-admin-overdose/grid@1';
export const DIR4: Dir[] = ['N', 'E', 'S', 'W'];
export const DIRCN: Record<Dir, string> = { N: '上', E: '右', S: '下', W: '左' };
