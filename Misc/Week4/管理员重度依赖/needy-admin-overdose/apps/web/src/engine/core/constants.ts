import type { ToolId } from '../../types';

export const W = 50;
export const H = 50;
export const MAX_RUN = 64;
export const APP_VERSION = 'app-32';

export const SIDE_IMG = 'images/sidebar/';
export const MAIN_IMG = 'images/main/';
export const BELT_IMG = 'images/belt/';
export const PRODUCT_IMG = 'images/main/products/';

export interface ToolDef {
  id: ToolId;
  key: string;
  name: string;
  attr: string;
  group: 'edit' | 'logistics' | 'equipment';
  desc: string;
  img?: string;
}

export const TOOLS: ToolDef[] = [
  { id: 'mouse', key: '0', name: '选择', attr: '空选', group: 'edit', desc: '空选：用选择点制造机会弹出配方选择；点其它没有副作用。' },
  { id: 'erase', key: '6', name: '橡皮', attr: '删除', group: 'edit', desc: '点一下删掉设备或取料口。' },
  { id: 'belt', key: '1', name: '传送带', attr: '无损瞬时', group: 'logistics', img: SIDE_IMG + 'conveyor belt.png', desc: '首点定头、次点定尾，自动走直线或 L 型；中间路径必须为空，起点/终点可为空或传送带。R 翻转拐弯优先方向。' },
  { id: 'diverter', key: '2', name: '分流器', attr: '1->n', group: 'logistics', img: SIDE_IMG + 'diverter.png', desc: '把一股料按整数份额分给多路。' },
  { id: 'combiner', key: '3', name: '汇流器', attr: 'n->1', group: 'logistics', img: SIDE_IMG + 'combiner.png', desc: '把多路料汇成一股（速率求和）。' },
  { id: 'getter', key: '4', name: '取料口', attr: '6 的倍数', group: 'equipment', img: SIDE_IMG + 'getter.png', desc: '贴在左侧墙上：先在二级面板选原料，再点墙上的一行放下；速率按 6 的倍数调。' },
  { id: 'machine', key: '5', name: '制造机', attr: '3x3', group: 'equipment', img: SIDE_IMG + 'machine.png', desc: '占 3x3，只能对侧输入输出（默认左进右出，R 旋转）；放下后用选择点它挑配方。' },
];
