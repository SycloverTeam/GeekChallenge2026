const puppeteer = require('puppeteer-core');

const BASE = process.env.BASE_DOMAIN || '127.0.0.1.sslip.io';
const APP = process.env.APP_URL || `http://app.${BASE}`;
const ADMIN_PASS = process.env.ADMIN_PASS || 'admin_secret_pw';
const WEB = process.env.WEB_URL || 'http://web';
const CHROME = process.env.CHROME_PATH || '/usr/bin/chromium';

const LOGIN_TRIES = parseInt(process.env.BOT_LOGIN_TRIES || '3', 10);
const VERIFY_TIMEOUT = parseInt(process.env.BOT_VERIFY_TIMEOUT || '10000', 10);
const VISIT_WAIT = parseInt(process.env.BOT_VISIT_WAIT || '5000', 10);

// 默认静默：任何能看到容器日志的途径（docker logs / platform log viewer）
// 都不应泄漏 bot 的登录行为与目标 URL。排查问题时用 -e BOT_DEBUG=1 打开。
const DEBUG = process.env.BOT_DEBUG === '1' || !!process.env.LOCAL_DEBUG;

const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const log = (...a) => { if (DEBUG) console.log('[bot]', ...a); };

// ─────────────────────────────────────────────────────────────
// 登录：不碰 DOM，走同源 fetch；每次都用 /api/me 回读验证
//   · page.type 依赖元素渲染时机会在低内存容器里静默失败
//   · 这里每次尝试都重新确认会话真的落地了
// ─────────────────────────────────────────────────────────────
async function login(page) {
  for (let i = 0; i < LOGIN_TRIES; i++) {
    try {
      await page.goto(`${APP}/`, { waitUntil: 'domcontentloaded', timeout: VERIFY_TIMEOUT });
      const who = await page.evaluate(async (pw) => {
        await fetch('/login', {
          method: 'POST', credentials: 'include',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: 'username=admin&password=' + encodeURIComponent(pw),
        });
        const me = await fetch('/api/me', { credentials: 'include' });
        const ct = me.headers.get('content-type') || '';
        if (ct.indexOf('json') < 0) return 'NOT_JSON_' + me.status;
        const d = await me.json();
        return d.user || 'null';
      }, ADMIN_PASS);

      if (who === 'admin') { log(`login ok (attempt ${i + 1})`); return true; }
      log(`login attempt ${i + 1} -> ${who}`);
      await sleep(600);
    } catch (e) {
      log(`login attempt ${i + 1} error: ${e.message}`);
      await sleep(600);
    }
  }
  return false;
}

async function newPage() {
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage',
           '--disable-gpu', '--single-process', '--no-zygote',
           '--disable-extensions', '--disable-background-networking',
           '--disable-default-apps', '--mute-audio'],
  });
  const page = await browser.newPage();
  page.setDefaultTimeout(VERIFY_TIMEOUT);
  page.setDefaultNavigationTimeout(VERIFY_TIMEOUT);
  return { browser, page };
}

async function visit(url) {
  const t0 = Date.now();
  let browser = null;
  try {
    const r = await newPage();
    browser = r.browser;
    const page = r.page;

    if (!await login(page)) {
      log('login FAILED -> skip visit');
      return { ok: false, reason: 'login_failed', ms: Date.now() - t0 };
    }

    await page.goto(url, { timeout: VERIFY_TIMEOUT });
    await sleep(VISIT_WAIT);

    log(`visit done ${Date.now() - t0}ms`);
    return { ok: true, ms: Date.now() - t0 };
  } catch (e) {
    log('visit error:', e.message);
    return { ok: false, reason: e.message, ms: Date.now() - t0 };
  } finally {
    if (browser) { try { await browser.close(); } catch (e) {} }
  }
}

async function main() {
  log(`启动 APP=${APP} WEB=${WEB} tries=${LOGIN_TRIES} wait=${VISIT_WAIT}ms`);
  let n = 0;
  while (true) {
    try {
      const resp = await fetch(`${WEB}/internal/pending`);
      if (resp.status === 200) {
        const url = (await resp.text()).trim();
        if (url) {
          n++;
          log(`#${n} 收到任务`);                 // 不打印 URL
          const r = await visit(url);
          log(`#${n} ${r.ok ? 'OK' : 'FAIL'} ${r.ms}ms`);
        }
      }
    } catch (e) {
      log('poll error:', e.message);
    }
    await sleep(1500);
  }
}

main();
