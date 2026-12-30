(() => {
  const root = document.querySelector(".ac-root");
  if (!root) return;
  root.classList.add("ac-js");
  const theme = root.querySelector("[data-ac-theme]");
  if (theme) {
    const html = document.documentElement;
    const sync = () => {
      const label = html.dataset.mode === "dark" ? "الوضع الفاتح" : "الوضع الداكن";
      theme.title = label;
      theme.setAttribute("aria-label", label);
    };
    sync();
    theme.addEventListener("click", () => {
      html.dataset.mode = html.dataset.mode === "dark" ? "light" : "dark";
      try { localStorage.setItem("insiyab-mode", html.dataset.mode); } catch {}
      sync();
    });
  }
  for (const btn of root.querySelectorAll("[data-reveal]")) {
    const input = document.getElementById(btn.getAttribute("aria-controls"));
    btn.addEventListener("click", () => {
      const visible = input.type === "password";
      input.type = visible ? "text" : "password";
      btn.title = visible ? "إخفاء كلمة المرور" : "إظهار كلمة المرور";
      btn.setAttribute("aria-label", btn.title);
      btn.setAttribute("aria-pressed", String(visible));
    });
  }
  const copy = root.querySelector("[data-copy]");
  if (copy) {
    copy.addEventListener("click", async () => {
      const input = document.getElementById(copy.dataset.copy);
      try {
        await navigator.clipboard.writeText(input.value);
        copy.textContent = "نُسخ الرابط";
      } catch {
        input.focus();
        input.select();
        copy.textContent = "انسخ النص المحدد";
      }
    });
  }
})();
