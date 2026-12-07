(() => {
  "use strict";

  const dialog = document.getElementById("report-dialog");
  const openReport = document.getElementById("open-report");
  const reportForm = document.getElementById("report-form");
  const reportButton = document.getElementById("submit-report");
  const composeForm = document.getElementById("compose-form");
  const composeButton = document.getElementById("seal-submit");
  const content = document.getElementById("post-content");
  const counter = document.getElementById("content-count");
  const composeError = document.getElementById("compose-error");
  const archive = document.querySelector(".post-list");
  const archiveCount = document.getElementById("archive-count");
  const toast = document.getElementById("toast");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let submitting = false;
  let toastTimer;

  function formatDate(value) {
    return new Intl.DateTimeFormat("zh-CN", {
      timeZone: "Asia/Shanghai",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).format(new Date(value));
  }

  function showToast(message) {
    if (!toast) return;
    window.clearTimeout(toastTimer);
    toast.textContent = message;
    toast.hidden = false;
    toastTimer = window.setTimeout(() => { toast.hidden = true; }, 2800);
  }

  function makePostCard(post) {
    const card = document.createElement("details");
    card.className = "post-card new-post";
    card.dataset.kind = "post";

    const summary = document.createElement("summary");
    summary.className = "post";
    const meta = document.createElement("span");
    meta.className = "post-meta";
    const id = document.createElement("span");
    id.textContent = `#${String(post.id).padStart(3, "0")} · 借宝帖`;
    const date = document.createElement("span");
    date.textContent = formatDate(post.createdAt);
    meta.append(id, date);

    const line = document.createElement("span");
    line.className = "post-line";
    const title = document.createElement("span");
    title.className = "post-title";
    title.textContent = post.title;
    const tag = document.createElement("span");
    tag.className = "tag moon";
    tag.textContent = "点击展开";
    line.append(title, tag);
    summary.append(meta, line);

    const expanded = document.createElement("div");
    expanded.className = "post-expanded";
    const excerpt = document.createElement("p");
    excerpt.className = "post-note";
    excerpt.textContent = post.contentText || "借宝帖，已封存。";
    const open = document.createElement("a");
    open.className = "post-open";
    open.href = `/view/${post.id}`;
    open.textContent = "展卷查看原帖";
    expanded.append(excerpt, open);

    card.append(summary, expanded);
    return card;
  }

  if (content && counter) {
    const updateCount = () => { counter.textContent = `${content.value.length} / 4096`; };
    content.addEventListener("input", updateCount);
    updateCount();
  }

  if (dialog && openReport) {
    openReport.addEventListener("click", () => dialog.showModal());
    dialog.querySelectorAll("[data-close]").forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  if (composeForm && composeButton && archive && archiveCount) {
    composeForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (submitting) return;
      submitting = true;
      composeError.hidden = true;
      composeButton.disabled = true;
      composeButton.querySelector("span").textContent = "正在封帖…";

      try {
        const response = await fetch(composeForm.action, {
          method: "POST",
          headers: { Accept: "application/json" },
          body: new URLSearchParams(new FormData(composeForm)),
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "借宝帖未能封存，请稍后重试。");

        archive.append(makePostCard(result));
        const total = Number(archiveCount.dataset.total || 0) + 1;
        archiveCount.dataset.total = String(total);
        const posts = archive.querySelectorAll('.post-card[data-kind="post"]');
        if (posts.length > 8) posts[0].remove();
        const visible = archive.querySelectorAll(".post-card").length;
        archiveCount.textContent = `共 ${total} 帖${total > visible ? ` · 仅列 ${visible} 帖` : ""}`;
        archive.scrollTop = archive.scrollHeight;

        composeForm.reset();
        if (counter) counter.textContent = "0 / 4096";
        showToast("借宝帖已封，可在山门旧帖中点选展开。");
        if (!reducedMotion.matches) archive.lastElementChild.scrollIntoView({ block: "nearest", behavior: "smooth" });
        window.setTimeout(() => archive.querySelector(".new-post")?.classList.remove("new-post"), 500);
      } catch (error) {
        composeError.textContent = error.message || "封帖失败，请检查网络后重试。";
        composeError.hidden = false;
      } finally {
        submitting = false;
        composeButton.disabled = false;
        composeButton.querySelector("span").textContent = "封帖 · 演法铭刻";
      }
    });
  }

  if (reportForm && reportButton) {
    reportForm.addEventListener("submit", (event) => {
      if (reportButton.disabled) {
        event.preventDefault();
        return;
      }
      reportButton.disabled = true;
      reportButton.textContent = "月镜响应中…";
    });
  }

  window.addEventListener("pageshow", () => {
    if (composeButton) composeButton.disabled = false;
    if (reportButton) {
      reportButton.disabled = false;
      reportButton.textContent = "叩请三真先辈";
    }
    if (dialog && dialog.open) dialog.close();
  });
})();
