const app = document.querySelector("#app");
const toast = document.querySelector("#toast");
const TOKEN_KEY = "garlic_vault_token";

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("visible"), 2400);
}

function token() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

async function api(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (token()) headers.Authorization = `Bearer ${token()}`;
  const response = await fetch(url, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.message || "服务器暂时没有响应");
  return data;
}

function renderLogin(tab = "login") {
  localStorage.removeItem(TOKEN_KEY);
  app.innerHTML = `
    <section class="login-card">
      <div class="eyebrow">GARLIC // PRIVATE SERVER</div>
      <h1>大蒜哥的<br><span>私人服务器</span></h1>
      <p class="subtitle">这里收藏着大蒜哥最喜欢的游戏。</p>
      <div class="tabs">
        <button class="tab ${tab === "login" ? "active" : ""}" data-tab="login">登录</button>
        <button class="tab ${tab === "register" ? "active" : ""}" data-tab="register">注册</button>
      </div>
      <form id="auth-form" class="pixel-form">
        <label>用户名${tab === "register" ? "（不超过10位）" : ""}<input name="username" maxlength="10" autocomplete="username" required></label>
        <label>密码<input name="password" type="password" autocomplete="current-password" required></label>
        <button class="primary" type="submit">${tab === "login" ? "进入服务器" : "创建账号"}</button>
      </form>
      <p class="hint">普通用户也能来大蒜哥的游戏库，可是你能买得起我的虚拟币吗哈哈哈</p>
    </section>`;

  app.querySelectorAll("[data-tab]").forEach((button) => {
    button.addEventListener("click", () => renderLogin(button.dataset.tab));
  });
  app.querySelector("#auth-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = Object.fromEntries(form);
    try {
      if (tab === "register") {
        const result = await api("/api/register", {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
        });
        showToast(result.message);
        return renderLogin("login");
      }
      const result = await api("/api/login", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
      });
      localStorage.setItem(TOKEN_KEY, result.token);
      return loadVault();
    } catch (error) {
      showToast(error.message);
    }
  });
}

function renderVisitor(username) {
  app.innerHTML = `
    <section class="visitor-card">
      <div class="eyebrow">VISITOR ACCESS // ${escapeHtml(username)}</div>
      <div class="coin">₿</div>
      <h1>购买大蒜哥虚拟币</h1>
      <p>想玩大蒜哥收藏的游戏？先准备一点虚拟币。</p>
      <button id="buy-button" class="primary">购买</button>
      <button id="logout" class="text-button">退出登录</button>
    </section>`;
  app.querySelector("#buy-button").addEventListener("click", () => showToast("余额不足，你根本没钱"));
  app.querySelector("#logout").addEventListener("click", () => renderLogin());
}

function escapeHtml(value) {
  const node = document.createElement("span");
  node.textContent = value;
  return node.innerHTML;
}

async function loadOwnerPanel(username, consoleScript) {
  const start = () => window.GarlicOwner.render({ app, api, username, logout: () => renderLogin() });
  if (window.GarlicOwner) return start();
  try {
    const response = await fetch(consoleScript, {
      headers: { Authorization: `Bearer ${token()}` }
    });
    if (!response.ok) throw new Error("管理员脚本不可用");
    const script = document.createElement("script");
    script.textContent = await response.text();
    document.head.appendChild(script);
    return start();
  } catch (_) {
    showToast("大蒜哥后台加载失败");
  }
}

async function loadVault() {
  try {
    const state = await api("/api/vault");
    if (state.mode === "owner") {
      await api("/api/admin/games");
      return loadOwnerPanel(state.username, state.consoleScript);
    }
    return renderVisitor(state.username);
  } catch (_) {
    return renderLogin();
  }
}

loadVault();

// OWNER PROFILE // GARLIC #001
