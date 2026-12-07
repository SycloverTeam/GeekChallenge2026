import { readFile } from 'node:fs/promises';
import path from 'node:path';

import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

const REPO = path.resolve(process.cwd(), '../..');
const GATE = process.env.VITE_GATE_ORIGIN ?? 'http://127.0.0.1:8080';
const SNARKJS = path.resolve(process.cwd(), 'node_modules/snarkjs/build/snarkjs.min.js');

function artifacts(): Plugin {
  return {
    name: 'needy-artifacts',
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        const url = (req.url ?? '').split('?')[0] ?? '';
        if (url === '/vendor/snarkjs.min.js') {
          try {
            res.setHeader('content-type', 'text/javascript');
            res.end(await readFile(SNARKJS));
          } catch {
            res.statusCode = 404;
            res.end();
          }
          return;
        }
        if (url === '/modifiers.json') {
          try {
            res.setHeader('content-type', 'application/json');
            res.end(await readFile(path.join(REPO, 'data', 'modifiers.json')));
          } catch {
            res.statusCode = 404;
            res.end();
          }
          return;
        }
        if (url === '/recipe.json') {
          try {
            res.setHeader('content-type', 'application/json');
            res.end(await readFile(path.join(REPO, 'data', 'recipe.json')));
          } catch {
            res.statusCode = 404;
            res.end();
          }
          return;
        }
        if (url.startsWith('/zk/')) {
          const rel = url.slice('/zk/'.length);
          if (rel.includes('..')) {
            res.statusCode = 400;
            res.end();
            return;
          }
          try {
            const file = await readFile(path.join(REPO, 'packages', 'zk', 'artifacts', rel));
            res.setHeader(
              'content-type',
              rel.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream',
            );
            res.end(file);
          } catch {
            res.statusCode = 404;
            res.end();
          }
          return;
        }
        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), artifacts()],
  server: {
    proxy: {
      '/rpc': GATE,
      '/nonce': GATE,
      '/sign': GATE,
      '/flag': GATE,
      '/submit': GATE,
      '/game': GATE,
      '/config.json': GATE,
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
});
