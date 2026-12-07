module.exports = function createViews(escapeHtml) {
  const dateFormat = new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

  function formatDate(value) {
    return escapeHtml(dateFormat.format(new Date(value)));
  }

  function layout(title, body, { home = false, breadcrumb = "山门" } = {}) {
    return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f5f7fb">
  <title>${escapeHtml(title)}</title>
  <link rel="stylesheet" href="/assets/sanzhen.css">
  <script src="/assets/sanzhen.js" defer></script>
</head>
<body>
  <main class="page ${home ? "home-page" : "content-page"}">
    <header class="masthead">
      <a class="emblem" href="/" aria-label="日月同错，返回山门">
        <svg viewBox="0 0 48 48" fill="none" aria-hidden="true"><circle cx="24" cy="24" r="18" stroke="#e9a51a" stroke-width="2" stroke-dasharray="3.7 3.2"/><path d="M24 10a14 14 0 1 1-14 14A14 14 0 0 0 24 10Z" fill="#5147c8"/><circle cx="24" cy="24" r="4" fill="#e9a51a"/></svg>
      </a>
      <h1>日月同错 <span class="brand-tag">三真借宝法</span></h1>
      <p class="motto">借天 · 借地 · 借人 — 借演万法，显化微旨</p>
    </header>
    ${home ? "" : `<p class="breadcrumb">${escapeHtml(breadcrumb)} · <a href="/">返回山门</a></p>`}
    ${body}
    ${home ? `<div class="side-gallery" aria-label="三真借宝法插画">
      <div class="side-column left" aria-label="借宝题字与月镜法器">
        <figure class="side-art"><img src="/assets/borrow-calligraphy.jpg" width="1184" height="1768" alt="绿色光晕中的竖排借宝题字" decoding="async"></figure>
        <figure class="side-art"><img src="/assets/moon-mirror-artifact.jpg" width="1176" height="1920" alt="绿色法力缠绕的月镜法器" decoding="async"></figure>
      </div>
      <div class="side-column right" aria-label="月镜借宝漫画">
        <figure class="side-art"><img src="/assets/moon-mirror-response.jpg" alt="各处月镜中涌出法力，汇成光束" decoding="async"></figure>
        <figure class="side-art"><img src="/assets/borrow-all-methods.jpg" alt="月镜法力交织，显化借宝法" decoding="async"></figure>
      </div>
    </div>` : ""}
    <footer class="footer"><span>三真法门</span><span class="separator">/</span><span>月镜照见来帖，先辈静候借演</span></footer>
  </main>
</body>
</html>`;
  }

  function postListItem(post) {
    const ancestor = post.kind === "ancestor";
    const summary = String(post.content || "")
      .replace(/<!--[\s\S]*?-->/g, " ")
      .replace(/<[^>]*>/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    return `<details class="post-card" data-kind="${ancestor ? "ancestor" : "post"}">
      <summary class="post">
        <span class="post-meta"><span>#${String(post.id).padStart(3, "0")} · ${ancestor ? "三真旧帖" : "借宝帖"}</span><span>${formatDate(post.createdAt)}</span></span>
        <span class="post-line"><span class="post-title">${escapeHtml(post.title)}</span><span class="tag${ancestor ? "" : " moon"}">点击展开</span></span>
      </summary>
      <div class="post-expanded"><p class="post-note">${escapeHtml(summary || (ancestor ? "同源之响，方入此镜；异域之声，皆没于风。" : "借宝帖，已封存。"))}</p><a class="post-open" href="/view/${post.id}">展卷查看原帖</a></div>
    </details>`;
  }

  function homePage(items, total, listed, ancestorId) {
    return `<div class="shell">
      <section class="truths" aria-label="三真法门">
        <div class="truth sun"><div class="truth-title"><span class="dot" aria-hidden="true"></span>天真 · 符验</div><small>护宝法阵</small></div>
        <div class="truth moon"><div class="truth-title"><span class="dot" aria-hidden="true"></span>地真 · 灵境</div><small>山门留帖</small></div>
        <div class="truth rose"><div class="truth-title"><span class="dot" aria-hidden="true"></span>人真 · 法身</div><small>先辈静候</small></div>
      </section>
      <section aria-labelledby="compose-title">
        <div class="section-heading">
          <h2 id="compose-title"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M11 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-5M16 4l4 4M9 15l1-4 9-9 4 4-9 9Z" stroke-linejoin="round" stroke-linecap="round"/></svg>递交借宝帖</h2>
          <button class="report-shortcut" id="open-report" type="button"><span class="dot" aria-hidden="true"></span>叩请先辈阅帖</button>
        </div>
        <form id="compose-form" method="post" action="/submit">
          <label class="field-label" for="post-title">题名</label>
          <input class="input title-input" id="post-title" name="title" maxlength="80" autocomplete="off" placeholder="例如：借万法宝箓一观" required>
          <label class="field-label" for="post-content">正文</label>
          <textarea class="input" id="post-content" name="content" maxlength="4096" spellcheck="false" placeholder="把你的借宝法，写在这张纸上。" required></textarea>
          <div class="editor-bottom"><span>山门设有护宝法阵，粗陋术式会被庙祝划去。</span><span class="counter" id="content-count">0 / 4096</span></div>
          <button class="primary" id="seal-submit" type="submit"><span>封帖 · 演法铭刻</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
          <p class="form-error" id="compose-error" role="alert" hidden></p>
        </form>
      </section>
      <section class="archive" id="archive" aria-labelledby="archive-title">
        <div class="archive-head"><h2 id="archive-title">山门旧帖 <span>MOON MIRROR ARCHIVE</span></h2><span class="archive-count" id="archive-count" data-total="${total}">共 ${total} 帖${listed < total ? ` · 仅列 ${listed} 帖` : ""}</span></div>
        <div class="post-list">${items || '<p class="archive-tip">还没有借宝帖。</p>'}</div>
        <p class="archive-tip">月出东山，镜悬西阁。点选旧帖，展卷一观。</p>
      </section>
    </div>
    <dialog id="report-dialog" aria-labelledby="report-title" aria-describedby="report-description">
      <div class="modal-head"><div><h2 id="report-title"><span class="dot" aria-hidden="true"></span>叩请三真先辈</h2><p class="modal-sub" id="report-description">递上借宝帖，借月镜响应，请先辈前来一观。</p></div><button class="close" type="button" data-close aria-label="关闭阅帖窗口">×</button></div>
      <form id="report-form" method="post" action="/report">
        <label class="field-label" for="report-target">借宝帖路径</label>
        <input class="input report-input" id="report-target" name="target" placeholder="/view/1" value="/view/${ancestorId}" autocomplete="off" required>
        <p class="preview-note">仅受理 /view/:id 下的借宝帖。</p>
        <div class="modal-actions"><button class="secondary" type="button" data-close>返回</button><button class="red-button" id="submit-report" type="submit">叩请阅帖</button></div>
      </form>
    </dialog>
    <div class="toast" id="toast" role="status" aria-live="polite" hidden></div>`;
  }

  function postPage(post) {
    return `<div class="shell detail-shell">
      <article class="letter">
        <div class="letter-meta">/view/${post.id} · ${formatDate(post.createdAt)} · ${post.kind === "ancestor" ? "三真旧帖，后人抄录" : "借宝帖，已封"}</div>
        <h2 class="letter-title">${escapeHtml(post.title)}</h2>
        <article class="letter-content">${post.content}</article>
        <div class="letter-bottom">
          <small>先辈阅帖时，会携带<br>万法宝箓的月令。</small>
          <form id="report-form" method="post" action="/report"><input type="hidden" name="target" value="/view/${post.id}"><button class="red-button" id="submit-report" type="submit">叩请三真先辈</button></form>
        </div>
      </article>
    </div>`;
  }

  function resultPage(title, content, { seal = false, href = "/", link = "返回山门" } = {}) {
    return `<div class="shell"><section class="receipt">
      ${seal ? '<div class="receipt-seal" aria-hidden="true">先辈<br>已阅</div>' : ""}
      <h2>${escapeHtml(title)}</h2>
      ${content}
      <a class="back-link" href="${escapeHtml(href)}">${escapeHtml(link)}</a>
    </section></div>`;
  }

  return { layout, postListItem, homePage, postPage, resultPage };
};
