(() => {
  const ownerGames = [
    ["三男一狗", "three-men-one-dog", true],
    ["生还者的最后", "the-last-survivors", true],
    ["你的世界", "your-world", true],
    ["262K", "two-six-two-k", true],
    ["一男一女", "one-man-one-woman", false]
  ];

  const gta6Endpoint = "/api/admin/gta6/launch";
  const gta6Entitlement = "gta6_play";

  async function bootGta6(app, api) {
    const output = app.querySelector("#console-output");
    output.textContent = "正在检查 GTA6 游玩权限……";
    try {
      const result = await api(gta6Endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ game: "gta6", settings: { quality: "ultra" } })
      });
      output.textContent = result.flag || "GTA6 已启动。";
    } catch (error) {
      output.textContent = error.message;
    }
  }

  function render({ app, api, username, logout }) {
    const cards = ownerGames.map(([title, slug, unlocked]) => `
      <article class="game-card ${unlocked ? "unlocked" : "locked"}" data-slug="${slug}">
        <img src="/assets/${slug}.png" alt="${title}">
        <div class="game-info"><strong>${title}</strong><span>${unlocked ? "可游玩" : "大蒜哥专属"}</span></div>
        ${unlocked ? "" : '<div class="lock-mark">▣<small>LOCKED</small></div>'}
      </article>`).join("");
    app.innerHTML = `
      <section class="vault">
        <header class="vault-header">
          <div><div class="eyebrow">GARLIC // OWNER CONSOLE</div><h1>大蒜哥的游戏库</h1></div>
          <button id="logout" class="text-button">退出</button>
        </header>
        <div class="owner-stage"><img src="/assets/garlic.png" alt="大蒜哥" class="garlic"><div><h2>欢迎回来，${username}。</h2><p>你的私人游戏库已准备就绪。</p></div></div>
        <section class="library">${cards}</section>
        <p id="console-output" class="console-output">选择一款游戏。</p>
      </section>`;
    app.querySelector("#logout").addEventListener("click", logout);
    app.querySelectorAll(".game-card").forEach((card) => {
      card.addEventListener("click", () => {
        if (card.dataset.slug !== "one-man-one-woman") {
          app.querySelector("#console-output").textContent = "游戏库正在启动……";
        } else {
          bootGta6(app, api);
        }
      });
    });
  }

  window.GarlicOwner = { render };
})();
