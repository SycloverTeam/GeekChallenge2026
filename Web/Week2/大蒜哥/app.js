const express = require("express");
const jwt = require("jsonwebtoken");
const path = require("path");

const app = express();
const PORT = Number(process.env.PORT || 3000);
const JWT_SECRET = "123123";
const FLAG = process.env.FLAG || "SYC{local_development_flag}";
const OWNER_CONSOLE = path.join(__dirname, "admin", "owner-console.js");

// This small in-memory account store is sufficient for a per-player CTF container.
const accounts = new Map();
let nextUid = 2333;

app.disable("x-powered-by");
app.use(express.json({ limit: "8kb", strict: true }));
app.use(express.static(path.join(__dirname, "public"), {
  index: "index.html",
  etag: false,
  maxAge: 0
}));

function cleanUsername(value) {
  return typeof value === "string" && value.length >= 1 && value.length <= 10;
}

function cleanPassword(value) {
  return typeof value === "string";
}

function issueToken(account) {
  return jwt.sign(
    { username: account.username, uid: account.uid },
    JWT_SECRET,
    { algorithm: "HS256", issuer: "garlic-private-server", expiresIn: "2h" }
  );
}

function auth(req, res, next) {
  const authorization = req.get("authorization") || "";
  const match = /^Bearer ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)$/.exec(authorization);
  if (!match) {
    return res.status(401).json({ message: "登录状态无效" });
  }

  try {
    const user = jwt.verify(match[1], JWT_SECRET, {
      algorithms: ["HS256"],
      issuer: "garlic-private-server"
    });
    if (!Number.isInteger(user.uid) || typeof user.username !== "string") {
      return res.status(401).json({ message: "登录状态无效" });
    }
    req.user = user;
    return next();
  } catch (_) {
    return res.status(401).json({ message: "登录状态无效" });
  }
}

function garlicOnly(req, res, next) {
  if (req.user.uid !== 1) {
    return res.status(403).json({ message: "这里只对大蒜哥开放" });
  }
  return next();
}

app.post("/api/register", (req, res) => {
  const { username, password } = req.body || {};
  if (!cleanUsername(username) || !cleanPassword(password)) {
    return res.status(400).json({ message: "用户名长度不正确" });
  }
  if (!/^[\w-]+$/.test(username)) {
    return res.status(400).json({ message: "用户名只能包含字母、数字、下划线或横线" });
  }
  if (accounts.has(username)) {
    return res.status(409).json({ message: "这个用户名已经被占用了" });
  }

  accounts.set(username, { username, password, uid: nextUid++ });
  return res.json({ message: "注册成功，请登录大蒜哥的私人服务器" });
});

app.post("/api/login", (req, res) => {
  const { username, password } = req.body || {};
  const account = accounts.get(username);
  if (!account || account.password !== password) {
    return res.status(401).json({ message: "用户名或密码不正确" });
  }
  return res.json({ token: issueToken(account) });
});

app.get("/api/vault", auth, (req, res) => {
  if (req.user.uid === 1) {
    return res.json({
      mode: "owner",
      username: "大蒜哥",
      consoleScript: "/api/admin/console-script"
    });
  }
  return res.json({ mode: "visitor", username: req.user.username });
});

app.get("/api/admin/games", auth, garlicOnly, (_req, res) => {
  return res.json({
    games: [
      { title: "三男一狗", slug: "three-men-one-dog", unlocked: true },
      { title: "生还者的最后", slug: "the-last-survivors", unlocked: true },
      { title: "你的世界", slug: "your-world", unlocked: true },
      { title: "262K", slug: "two-six-two-k", unlocked: true },
      { title: "一男一女", slug: "one-man-one-woman", unlocked: false }
    ]
  });
});

app.get("/api/admin/console-script", auth, garlicOnly, (_req, res) => {
  res.set("Cache-Control", "no-store");
  return res.type("application/javascript").sendFile(OWNER_CONSOLE);
});

app.post("/api/admin/gta6/launch", auth, garlicOnly, (req, res) => {
  const body = req.body;
  if (!body || Array.isArray(body) || body.game !== "gta6" || !body.settings ||
      typeof body.settings !== "object" || Array.isArray(body.settings)) {
    return res.status(400).json({ message: "游戏配置格式错误" });
  }

  // The entitlement belongs to the server, so normal clients are not allowed to set it.
  if (Object.hasOwn(body.settings, "gta6_play")) {
    return res.status(403).json({ message: "GTA6 专属游玩权限只能由大蒜哥的服务器签发" });
  }

  const launchConfig = {
    game: "gta6",
    settings: { quality: "ultra", language: "zh-CN" }
  };

  // Intentional challenge sink: a parsed JSON __proto__ key reaches this assignment.
  for (const key of Object.keys(body.settings)) {
    launchConfig.settings[key] = body.settings[key];
  }

  if (launchConfig.settings.gta6_play === true) {
    return res.json({
      unlocked: true,
      title: "一男一女 / GTA6",
      flag: FLAG
    });
  }
  return res.status(403).json({ message: "GTA6 仍处于锁定状态" });
});

app.use("/api", (_req, res) => res.status(404).json({ message: "接口不存在" }));
app.use((error, _req, res, _next) => {
  if (error instanceof SyntaxError && Object.hasOwn(error, "body")) {
    return res.status(400).json({ message: "请求内容不是有效 JSON" });
  }
  return res.status(400).json({ message: "请求无法处理" });
});
app.listen(PORT, "0.0.0.0", () => console.log(`Garlic private server listening on ${PORT}`));
