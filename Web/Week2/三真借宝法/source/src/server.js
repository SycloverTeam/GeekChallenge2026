const fs = require("fs");
const express = require("express");
const cookieParser = require("cookie-parser");
const puppeteer = require("puppeteer-core");

const app = express();

const PORT = Number(process.env.PORT || 10082);
const BOT_BASE_URL = process.env.BOT_BASE_URL || `http://127.0.0.1:${PORT}`;
const FLAG = process.env.FLAG || "SYC{San_Zhen_Jie_Bao_CSP_JSONP}";

const posts = new Map();
let nextId = 1;

// 山门旧帖：开局就挂一篇先辈遗留的帖子，作为线索。
// 正文只给"概念"——只有同源有效、且存在一个"唤其名则应"的接口；**不给接口路径**。
// 末尾那条 HTML 注释渲染出来看不见，只在页面源码里，给的是"方法"而不是"门牌"。
// 位置也不是随手挑的：想搞清 content 为什么能原样落地，本来就必须看 /view/:id 的源码。
// kind="ancestor" 把它标成线索帖：列表里永远置顶、不参与"最近 N 帖"的淘汰。
// 否则选手多投几篇测试帖就会把它挤出首页，整条线索链直接断掉。
(function seedAncestorPost() {
  const id = nextId++;
  posts.set(String(id), {
    id,
    kind: "ancestor",
    title: "月镜旧帖",
    content: [
      '<p class="muted">—— 三真旧帖，后人抄录</p>',
      "<p>月出东山，镜悬西阁。</p>",
      "<p>同源之响，方入此镜；异域之声，皆没于风。</p>",
      "<p>月镜无眼，唤其名则应。</p>",
      "<p>阁中旧例，唯于纸背可见。</p>",
      "<!-- 先辈批注：直书术式者，为庙祝所划；外引他山者，为法阵所阻。唯同源之响可入。 -->",
    ].join(""),
    createdAt: new Date().toISOString(),
  });
})();

const CSP = [
  "default-src 'none'",
  "script-src 'self'",
  "connect-src 'self'",
  "img-src * data:",
  "style-src 'self' 'unsafe-inline'",
  "base-uri 'none'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
].join("; ");

app.use((req, res, next) => {
  res.setHeader("Content-Security-Policy", CSP);
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});
app.use(express.urlencoded({ extended: false, limit: "32kb" }));
app.use(cookieParser());

// Only presentation assets are added to the existing public surface.
app.use("/assets", express.static(`${__dirname}/../public/assets`, { index: false, dotfiles: "deny" }));

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function filterUserHtml(value) {
  let s = String(value || "").slice(0, 4096);

  // Intentionally weak blacklist: it catches normal tags, but not malformed variants.
  s = s.replace(/<\s*\/?\s*(script|img)(?=[\s>])/gi, "[blocked-$1");
  return s;
}

const { layout, postListItem, homePage, postPage, resultPage } = require("./views")(escapeHtml);

const RECENT_LIMIT = 8;

// 线索帖固定置顶，其余只列最近 RECENT_LIMIT 篇。
// 淘汰绝不能作用在线索帖上 —— 它是整道题唯一的入口。
function getArchive() {
  const all = Array.from(posts.values());
  const ancestors = all.filter((post) => post.kind === "ancestor");
  const recent = all
    .filter((post) => post.kind !== "ancestor")
    .slice(-RECENT_LIMIT)
    .reverse();
  const listed = [...ancestors, ...recent];

  return {
    items: listed.map(postListItem).join("") || "<li class=\"post-row muted\">还没有借宝帖。</li>",
    listed: listed.length,
    total: all.length,
  };
}

// 列表上显示的编号补过零（01），手抄下来也得能打开
function normalizePostId(raw) {
  const s = String(raw);
  return /^\d+$/.test(s) ? String(Number(s)) : s;
}

function ancestorPost() {
  return Array.from(posts.values()).find((post) => post.kind === "ancestor");
}

function resolveBotTarget(input) {
  const parsed = new URL(String(input || "/"), BOT_BASE_URL);
  if (!/^\/view\/\d+$/.test(parsed.pathname)) {
    throw new Error("三真先辈只阅读 /view/:id 下的借宝帖。");
  }
  return new URL(parsed.pathname + parsed.search + parsed.hash, BOT_BASE_URL).toString();
}

function findChrome() {
  const candidates = [
    process.env.PUPPETEER_EXECUTABLE_PATH,
    process.env.CHROME_BIN,
    "/usr/bin/chromium-browser",
    "/usr/bin/chromium",
    "/usr/bin/google-chrome-stable",
  ].filter(Boolean);

  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return candidates[0];
}

async function visitAsAncestor(targetUrl) {
  const browser = await puppeteer.launch({
    executablePath: findChrome(),
    headless: true,
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-dev-shm-usage",
      "--ignore-certificate-errors",
    ],
  });

  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(8000);
    page.setDefaultNavigationTimeout(8000);

    await page.setCookie({
      name: "flag",
      value: FLAG,
      url: BOT_BASE_URL,
      path: "/",
      httpOnly: false,
      secure: false,
      sameSite: "Lax",
    });

    await page.goto(targetUrl, { waitUntil: "domcontentloaded", timeout: 8000 });
    await new Promise((resolve) => setTimeout(resolve, 2500));
  } finally {
    await browser.close();
  }
}

app.get("/", (req, res) => {
  const archive = getArchive();
  res.send(layout(
    "日月同错 · 三真借宝法",
    homePage(archive.items, archive.total, archive.listed, ancestorPost()?.id || 1),
    { home: true }
  ));
});

app.post("/submit", (req, res) => {
  const id = nextId++;
  const title = filterUserHtml(req.body.title || `无名借宝帖 ${id}`).slice(0, 80);
  const content = filterUserHtml(req.body.content || "");

  const post = {
    id,
    title,
    content,
    createdAt: new Date().toISOString(),
  };
  posts.set(String(id), post);

  if (req.accepts("json")) {
    const contentText = content
      .replace(/<!--[\s\S]*?-->/g, " ")
      .replace(/<[^>]*>/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    res.status(201).json({ id, title, contentText, createdAt: post.createdAt });
    return;
  }

  res.redirect("/#archive");
});

app.get("/view/:id", (req, res) => {
  const post = posts.get(normalizePostId(req.params.id));
  if (!post) {
    res.status(404).send(layout("未见此帖", resultPage("未见此帖", "")));
    return;
  }

  res.send(layout(
    post.title,
    postPage(post),
    { breadcrumb: `山门 / 借宝帖 / ${String(post.id).padStart(3, "0")}` }
  ));
});

app.post("/report", async (req, res) => {
  let targetUrl;
  try {
    targetUrl = resolveBotTarget(req.body.target);
  } catch (err) {
    res.status(400).send(layout("先辈不阅", resultPage("先辈不阅", `<p class="danger">${escapeHtml(err.message)}</p>`)));
    return;
  }

  try {
    await visitAsAncestor(targetUrl);
    res.send(layout(
      "三真先辈已阅",
      resultPage("三真先辈已阅", "<p>先辈已携月令读过此帖。若借宝法成，<br>回响应已抵达你的月镜。</p>", {
        seal: true,
        href: new URL(targetUrl).pathname,
        link: "返回借宝帖",
      }),
      { breadcrumb: "山门 / 先辈回执" }
    ));
  } catch (err) {
    console.error("[bot] visit failed:", err);
    res.status(500).send(layout(
      "先辈闭关",
      resultPage("先辈闭关", `<p class="danger">admin bot 未能完成阅帖，请稍后再试。</p><pre>${escapeHtml(err.message)}</pre>`)
    ));
  }
});

app.get("/jsonp", (req, res) => {
  const callback = String(req.query.callback || "callback");
  res.type("application/javascript");
  res.send(`${callback}({"ok":true,"method":"三真借宝法"});`);
});

app.get("/flag", (req, res) => {
  if (req.cookies.flag === FLAG) {
    res.type("text/plain").send(FLAG);
    return;
  }
  res.status(403).type("text/plain").send("只有三真先辈的月令可以翻阅万法宝箓。");
});

app.get("/health", (req, res) => {
  res.type("text/plain").send("ok");
});

// 未匹配的路由：换成山门风格的 404，把只会硬撞的人引回旧帖。
// 这里给的是直达链接而不是光提一句"阁中旧帖" —— 列表会被后来的帖子刷下去，
// 404 是唯一一个任何时刻都能把人领到线索帖的入口。
app.use((req, res) => {
  const ancestor = ancestorPost();
  const hint = ancestor
    ? `<p class="muted">月镜之响，非外域可闻。<a href="/view/${ancestor.id}">阁中旧帖</a>，或载其法。</p>`
    : `<p class="muted">月镜之响，非外域可闻。</p>`;

  res.status(404).send(layout("山门无此路", resultPage("山门无此路", hint)));
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`三真借宝法 listening on http://0.0.0.0:${PORT}`);
  console.log(`admin bot base: ${BOT_BASE_URL}`);
});
