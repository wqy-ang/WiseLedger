"use strict";

(() => {
  const status = document.querySelector("#load-status");
  const banner = status.closest(".connection");
  const reload = document.querySelector("#reload");
  const openLocal = document.querySelector("#open-local");
  const total = document.querySelector("#total-count");
  const add = document.querySelector("#add-category");
  const dialog = document.querySelector("#category-dialog");
  const form = document.querySelector("#category-form");
  const save = document.querySelector("#save-category");
  const cancel = document.querySelector("#cancel-category");
  const formError = document.querySelector("#category-form-error");
  const groups = {
    income: { list: document.querySelector("#income-list"), count: document.querySelector("#income-count") },
    expense: { list: document.querySelector("#expense-list"), count: document.querySelector("#expense-count") },
  };
  let editing = null;
  let requestNumber = 0;

  function showStatus(message, state) {
    status.textContent = message;
    banner.dataset.state = state;
  }

  async function request(path, options) {
    const response = await fetch(path, { cache: "no-store", ...options });
    if (response.status === 401) {
      location.assign("/login?next=%2Fcategories");
      throw new Error("请先登录。");
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(typeof error.detail === "string" ? error.detail : "请检查分类名称后重试。");
    }
    return response.status === 204 ? null : response.json();
  }

  function openEditor(category = null) {
    editing = category;
    form.reset();
    form.elements.name.value = category?.name ?? "";
    form.elements.kind.value = category?.kind ?? "expense";
    document.querySelector("#category-kind-field").hidden = category !== null;
    document.querySelector("#category-dialog-title").textContent = category ? "修改分类名称" : "新增分类";
    formError.hidden = true;
    dialog.showModal();
    form.elements.name.focus();
  }

  async function removeCategory(category, button) {
    if (!confirm(`删除自定义分类「${category.name}」？`)) return;
    button.disabled = true;
    try {
      await request("/api/categories/" + encodeURIComponent(category.id), { method: "DELETE" });
      await loadCategories("分类已删除。");
    } catch (error) {
      showStatus(error.message, "error");
      button.disabled = false;
    }
  }

  function makeButton(label, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "category-secondary";
    button.textContent = label;
    button.addEventListener("click", handler);
    return button;
  }

  function renderItems(list, items, emptyMessage) {
    if (!items.length) {
      const placeholder = document.createElement("li");
      placeholder.className = "empty";
      placeholder.textContent = emptyMessage;
      list.replaceChildren(placeholder);
      return;
    }
    list.replaceChildren(...items.map((category) => {
      const item = document.createElement("li");
      item.className = "category-row";
      const name = document.createElement("span");
      name.textContent = category.name;
      item.append(name);
      if (category.is_custom) {
        const controls = document.createElement("div");
        controls.className = "category-actions";
        const rename = makeButton("改名", () => openEditor(category));
        rename.setAttribute("aria-label", "改名 " + category.name);
        const remove = makeButton("删除", (event) => removeCategory(category, event.currentTarget));
        remove.setAttribute("aria-label", "删除 " + category.name);
        remove.classList.add("category-delete");
        controls.append(rename, remove);
        item.append(controls);
      }
      return item;
    }));
  }

  function showUnavailable(message) {
    total.textContent = "—";
    for (const { list, count } of Object.values(groups)) {
      count.textContent = "—";
      renderItems(list, [], "等待数据库连接");
    }
    showStatus(message, "error");
  }

  async function loadCategories(successMessage = "") {
    const current = ++requestNumber;
    reload.disabled = true;
    showStatus("正在读取分类…", "loading");
    try {
      const categories = await request("/api/categories");
      if (current !== requestNumber) return;
      total.textContent = String(categories.length);
      for (const [kind, { list, count }] of Object.entries(groups)) {
        const items = categories.filter((category) => category.kind === kind);
        count.textContent = String(items.length);
        renderItems(list, items, "暂无分类");
      }
      showStatus(successMessage || `已读取 ${categories.length} 个分类`, "success");
    } catch (error) {
      if (current === requestNumber) showUnavailable(error.message);
    } finally {
      if (current === requestNumber) reload.disabled = false;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = cancel.disabled = true;
    formError.hidden = true;
    try {
      const path = editing ? "/api/categories/" + encodeURIComponent(editing.id) : "/api/categories";
      const payload = { name: form.elements.name.value.trim() };
      if (!editing) payload.kind = form.elements.kind.value;
      await request(path, {
        method: editing ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      dialog.close();
      await loadCategories("分类已保存。");
    } catch (error) {
      formError.textContent = error.message;
      formError.hidden = false;
    } finally {
      save.disabled = cancel.disabled = false;
    }
  });
  add.addEventListener("click", () => openEditor());
  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => { if (save.disabled) event.preventDefault(); });

  if (location.protocol === "file:") {
    document.querySelector("#home-link").href = openLocal.href;
    reload.hidden = true;
    openLocal.hidden = false;
    showUnavailable("你正在打开本地文件。请启动 FastAPI 后，通过本地网站查看数据库分类。");
  } else {
    reload.addEventListener("click", () => loadCategories());
    loadCategories();
    fetch("/api/auth/me", { cache: "no-store" }).then(async (response) => {
      if (response.ok && (await response.json()).role === "user") add.hidden = false;
    }).catch(() => {});
  }
})();
