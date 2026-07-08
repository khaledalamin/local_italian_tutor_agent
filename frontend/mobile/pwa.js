(function () {
  function isStandaloneMode() {
    return window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
  }

  function createInstallHint() {
    if (isStandaloneMode()) return;
    if (document.getElementById("installHint")) return;

    const hint = document.createElement("div");
    hint.id = "installHint";
    hint.innerHTML = `
      <div style="
        position: fixed; left: 14px; right: 14px; bottom: 14px; z-index: 9999;
        padding: 12px 14px; border-radius: 18px; background: rgba(15, 23, 42, 0.96);
        color: #f8fafc; border: 1px solid rgba(255,255,255,0.15);
        box-shadow: 0 16px 50px rgba(0,0,0,0.45);
        font-family: system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif;
      ">
        <div style="font-weight: 800; margin-bottom: 4px;">Install on your phone</div>
        <div style="font-size: 0.9rem; color: #cbd5e1; line-height: 1.35;">
          On iPhone: Safari → Share → Add to Home Screen.
        </div>
        <button id="closeInstallHint" style="
          margin-top: 9px; border: 1px solid rgba(255,255,255,0.16); border-radius: 12px;
          background: rgba(255,255,255,0.10); color: white; padding: 8px 10px; font-weight: 700;
        ">Got it</button>
      </div>
    `;

    document.body.appendChild(hint);
    document.getElementById("closeInstallHint").addEventListener("click", () => {
      localStorage.setItem("ITALIAN_TUTOR_INSTALL_HINT_CLOSED", "1");
      hint.remove();
    });
  }

  async function registerServiceWorker() {
    if (!("serviceWorker" in navigator)) return;
    try {
      await navigator.serviceWorker.register("/app/service-worker.js", { scope: "/app/" });
      console.log("Local Italian Tutor service worker registered.");
    } catch (error) {
      console.warn("Service worker registration failed:", error);
    }
  }

  window.addEventListener("load", () => {
    registerServiceWorker();
    if (!localStorage.getItem("ITALIAN_TUTOR_INSTALL_HINT_CLOSED")) {
      setTimeout(createInstallHint, 1200);
    }
  });
})();
