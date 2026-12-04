"use strict";

(() => {
  const root = document.documentElement;
  const form = document.querySelector("#theme-form");
  const options = form.querySelector("fieldset");
  const save = document.querySelector("#theme-save");
  const status = document.querySelector("#theme-status");
  const choice = form.elements.theme;
  let savedTheme = root.dataset.theme || "teal";

  function showStatus(message = "", error = false) {
    status.textContent = message;
    status.dataset.error = error;
    status.hidden = !message;
  }

  choice.value = savedTheme;
  options.disabled = false;
  form.addEventListener("change", () => {
    root.dataset.theme = choice.value;
    save.disabled = choice.value === savedTheme;
    showStatus(save.disabled ? "" : "正在预览新配色，保存后应用到各页面。");
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (save.disabled) return;
    const theme = choice.value;
    options.disabled = true;
    save.disabled = true;
    showStatus("正在保存主题…");
    try {
      const response = await fetch("/api/profile/theme", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ theme }),
      });
      if (response.status === 401) {
        location.replace("/login?next=%2Fprofile");
        return;
      }
      if (!response.ok) throw new Error("主题保存失败，请重试。");
      const preference = await response.json();
      savedTheme = preference.theme;
      root.dataset.theme = savedTheme;
      showStatus("主题已保存。");
    } catch {
      showStatus("主题保存失败，请重试。", true);
    } finally {
      options.disabled = false;
      save.disabled = choice.value === savedTheme;
    }
  });
})();
