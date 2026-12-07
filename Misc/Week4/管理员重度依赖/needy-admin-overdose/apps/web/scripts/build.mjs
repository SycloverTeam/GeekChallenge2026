#!/usr/bin/env node
// 把 apps/web 的可读源码构建成给玩家看的运行副本 apps/web/dist/。
//
// 行为对齐迁移前的 minify_web.py：
// - 全部业务源码由 esbuild 打成一个入口 bundle，再做强混淆；
// - 入口文件名 x_<sha256(name)[:10]>.js，HTML 里的 script 同步改写；
// - CSS/HTML 去注释压行；运行时资源从 data/、packages/zk/artifacts/、node_modules/ 拷贝。
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import {
  cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync,
} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url)); // apps/web/scripts
const WEB = path.dirname(HERE);                            // apps/web
const REPO = path.dirname(path.dirname(WEB));              // repo root
const SRC = path.join(WEB, 'src');
const DIST = path.join(WEB, 'dist');
const BIN = path.join(WEB, 'node_modules', '.bin');

const OBFUSCATOR_ARGS = [
  '--compact', 'true',
  '--target', 'browser',
  '--seed', '0x2026C7F',
  '--simplify', 'true',
  '--control-flow-flattening', 'true',
  '--control-flow-flattening-threshold', '1',
  '--dead-code-injection', 'true',
  '--dead-code-injection-threshold', '0.4',
  '--identifier-names-generator', 'hexadecimal',
  '--random-identifiers-prefix', 'true',
  '--rename-globals', 'false',
  '--string-array', 'true',
  '--string-array-threshold', '1',
  '--string-array-encoding', 'rc4',
  '--string-array-index-shift', 'true',
  '--string-array-rotate', 'true',
  '--string-array-shuffle', 'true',
  '--string-array-wrappers-count', '3',
  '--string-array-wrappers-type', 'variable',
  '--string-array-calls-transform', 'true',
  '--string-array-calls-transform-threshold', '0.75',
  '--split-strings', 'true',
  '--split-strings-chunk-length', '6',
  '--numbers-to-expressions', 'true',
  '--unicode-escape-sequence', 'true',
  '--self-defending', 'true',
  '--source-map', 'false',
];

const hashedJs = (content) =>
  'x_' + createHash('sha256').update(content).digest('hex').slice(0, 10) + '.js';

function run(bin, args) {
  execFileSync(bin, args, { stdio: 'inherit' });
}

function minifyJs(src, dst) {
  if (existsSync(path.join(BIN, 'javascript-obfuscator'))) {
    run(path.join(BIN, 'javascript-obfuscator'), [src, '--output', dst, ...OBFUSCATOR_ARGS]);
  } else {
    run(path.join(BIN, 'terser'), [src, '-c', '-m', '--module', '--comments', 'false', '-o', dst]);
  }
}

function minifyCss(text) {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\s+/g, ' ')
    .replace(/\s*([{}:;,>])\s*/g, '$1')
    .trim();
}

function minifyHtml(text) {
  return text
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/>\s+</g, '><')
    .replace(/\s+/g, ' ')
    .trim();
}

function copyFile(from, to) {
  mkdirSync(path.dirname(to), { recursive: true });
  cpSync(from, to);
}

function main() {
  const obfuscator = path.join(BIN, 'javascript-obfuscator');
  const terser = path.join(BIN, 'terser');
  const esbuild = path.join(BIN, 'esbuild');
  if (!existsSync(obfuscator) && !existsSync(terser)) {
    throw new Error('[build] 缺混淆器：先 pnpm install');
  }
  if (!existsSync(esbuild)) throw new Error('[build] 缺 esbuild：先 pnpm install');

  // 部署后运行中的实例会在 dist 里写 config.json；重建前端时保留它。
  const configPath = path.join(DIST, 'config.json');
  const existingConfig = existsSync(configPath) ? readFileSync(configPath) : null;
  rmSync(DIST, { recursive: true, force: true });
  mkdirSync(DIST, { recursive: true });

  // 1) 应用入口（含 TS 模块）打成一个 bundle 并混淆
  const tmp = mkdtempSync(path.join(os.tmpdir(), 'needy-web-'));
  let appName = '';
  try {
    const bundle = path.join(tmp, 'app.bundle.js');
    const obfuscated = path.join(tmp, 'app.obf.js');
    run(esbuild, [
      path.join(SRC, 'main.tsx'),
      '--bundle', '--format=esm', '--platform=browser', '--minify',
      '--loader:.tsx=tsx', '--jsx=automatic',
      '--define:process.env.NODE_ENV="production"',
      `--outfile=${bundle}`,
    ]);
    minifyJs(bundle, obfuscated);
    // 用产物内容做文件名：重建后 URL 变化，浏览器不会拿旧 bundle。
    appName = hashedJs(readFileSync(obfuscated));
    copyFile(obfuscated, path.join(DIST, appName));
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
  if (existingConfig) writeFileSync(configPath, existingConfig);

  // 4) CSS / HTML
  writeFileSync(path.join(DIST, 'style.css'), minifyCss(readFileSync(path.join(WEB, 'style.css'), 'utf8')));
  const html = readFileSync(path.join(WEB, 'index.html'), 'utf8')
    .replace('src="/src/main.tsx"', `src="${appName}"`);
  writeFileSync(path.join(DIST, 'index.html'), minifyHtml(html));

  // 5) 运行时资源
  cpSync(path.join(WEB, 'public', 'images'), path.join(DIST, 'images'), { recursive: true });
  copyFile(path.join(REPO, 'data', 'recipe.json'), path.join(DIST, 'recipe.json'));
  copyFile(path.join(REPO, 'data', 'modifiers.json'), path.join(DIST, 'modifiers.json'));
  copyFile(path.join(REPO, 'packages', 'zk', 'artifacts', 'production.wasm'), path.join(DIST, 'zk', 'production.wasm'));
  copyFile(path.join(REPO, 'packages', 'zk', 'artifacts', 'prod_final.zkey'), path.join(DIST, 'zk', 'prod_final.zkey'));
  copyFile(path.join(REPO, 'packages', 'zk', 'artifacts', 'reward.wasm'), path.join(DIST, 'zk', 'reward.wasm'));
  copyFile(path.join(REPO, 'packages', 'zk', 'artifacts', 'reward_final.zkey'), path.join(DIST, 'zk', 'reward_final.zkey'));
  copyFile(
    path.join(WEB, 'node_modules', 'snarkjs', 'build', 'snarkjs.min.js'),
    path.join(DIST, 'vendor', 'snarkjs.min.js'),
  );

  console.log(`[build] 已生成 ${DIST}（全部业务代码打包为 ${appName} 并混淆）`);
}

main();
