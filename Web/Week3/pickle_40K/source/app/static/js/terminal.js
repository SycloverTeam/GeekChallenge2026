(() => {
  const $ = selector => document.querySelector(selector);
  let toastTimer;
  let apiResponse = "";
  let apiLoading = false;

  function toast(message) {
    const notice = $("#toast");
    notice.textContent = message;
    notice.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => notice.classList.remove("show"), 2200);
  }

  async function copy(text) {
    try {
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(text);
      } else {
        const field = document.createElement("textarea");
        field.value = text;
        field.style.position = "fixed";
        field.style.opacity = "0";
        document.body.append(field);
        field.select();
        const copied = document.execCommand("copy");
        field.remove();
        if (!copied) throw new Error("clipboard unavailable");
      }
      toast("已复制到剪贴板");
    } catch {
      toast("无法访问剪贴板，请手动选择并复制");
    }
  }

  async function fetchOrder() {
    const response = await fetch("/api/export", {
      credentials: "same-origin",
      cache: "no-store"
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }

  async function loadApi() {
    if (apiLoading || apiResponse) return;
    apiLoading = true;
    const status = $("#api-status");
    status.textContent = "CONNECTING...";
    status.classList.remove("error");
    try {
      apiResponse = JSON.stringify(await fetchOrder(), null, 2);
      $("#api-code").textContent = apiResponse;
      status.textContent = "APPLICATION / JSON";
      $("#copy-api").disabled = false;
    } catch (error) {
      $("#api-code").textContent = `调度终端连接失败：${error.message}\n可通过原始接口查看服务状态。`;
      status.textContent = "CONNECTION FAILED";
      status.classList.add("error");
    } finally {
      apiLoading = false;
    }
  }

  const breadcrumb = $("#breadcrumb-current");
  const initialBreadcrumb = breadcrumb.textContent;
  function showPage() {
    const interfaceOpen = location.hash === "#api";
    $("#page-content").hidden = interfaceOpen;
    const interfaceView = $("#api-view");
    interfaceView.hidden = !interfaceOpen;
    interfaceView.classList.toggle("active", interfaceOpen);
    breadcrumb.textContent = interfaceOpen ? "INTERFACE" : initialBreadcrumb;
    const currentPage = interfaceOpen ? "api" : document.body.dataset.page;
    document.querySelectorAll("[data-page-link]").forEach(link => {
      if (link.dataset.pageLink === currentPage) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    if (interfaceOpen) loadApi();
  }
  window.addEventListener("hashchange", showPage);
  showPage();
  $("#copy-api").addEventListener("click", () => copy(apiResponse));
  $("#copy-token")?.addEventListener("click", () => copy($("#export-token").value));

  document.querySelectorAll("[data-sector]").forEach(button => {
    button.addEventListener("click", () => {
      document.querySelectorAll("[data-sector]").forEach(other => {
        other.setAttribute("aria-pressed", String(other === button));
      });
      $("#active-sector").textContent = `/ ${button.dataset.sector}`;
    });
  });

  const motion = $("#motion-toggle");
  function setMotion(paused) {
    document.body.classList.toggle("paused", paused);
    motion.setAttribute("aria-pressed", String(paused));
    motion.textContent = paused ? "恢复动效" : "暂停动效";
  }
  try {
    setMotion(sessionStorage.getItem("pickle40k-motion-paused") === "true");
  } catch {
    setMotion(false);
  }
  motion.addEventListener("click", () => {
    const paused = !document.body.classList.contains("paused");
    setMotion(paused);
    try {
      sessionStorage.setItem("pickle40k-motion-paused", String(paused));
    } catch {
      // The animation toggle still works when browser storage is unavailable.
    }
  });

  const form = $("#import-form");
  if (!form) return;
  const input = $("#import-token");
  const submit = $("#verify-token");
  const sample = $("#load-sample");
  const clear = $("#clear-token");
  const status = $("#input-status");
  let submitting = false;

  input.addEventListener("input", () => {
    status.textContent = input.value.trim() ? "SEQUENCE READY" : "AWAITING INPUT";
  });
  sample.addEventListener("click", async () => {
    sample.disabled = true;
    sample.textContent = "正在签发…";
    try {
      const data = await fetchOrder();
      if (typeof data.sealed_dispatch !== "string") throw new Error("invalid response");
      if (submitting) return;
      input.value = data.sealed_dispatch;
      status.textContent = "SEQUENCE READY";
      $("#result-panel")?.setAttribute("hidden", "");
      toast("已载入服务端签发的调度令");
    } catch (error) {
      toast(`调度令领取失败：${error.message}`);
    } finally {
      if (!submitting) sample.disabled = false;
      sample.textContent = "载入示例";
    }
  });
  clear.addEventListener("click", () => {
    input.value = "";
    status.textContent = "AWAITING INPUT";
    $("#result-panel")?.setAttribute("hidden", "");
    input.focus();
  });

  form.addEventListener("submit", event => {
    event.preventDefault();
    if (submitting) return;
    submitting = true;
    submit.disabled = true;
    sample.disabled = true;
    clear.disabled = true;
    input.readOnly = true;
    $("#import-panel").classList.add("verifying");
    status.textContent = "VERIFYING...";
    submit.textContent = "机仆核验中…";
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    // Submit the original form bytes to Flask; the textarea must not be disabled.
    setTimeout(() => HTMLFormElement.prototype.submit.call(form), reducedMotion ? 0 : 450);
  });

  window.addEventListener("pageshow", () => {
    submitting = false;
    submit.disabled = false;
    sample.disabled = false;
    clear.disabled = false;
    input.readOnly = false;
    submit.textContent = "提交核验";
    $("#import-panel").classList.remove("verifying");
    if (status.textContent === "VERIFYING...") {
      status.textContent = input.value.trim() ? "SEQUENCE READY" : "AWAITING INPUT";
    }
  });
})();
