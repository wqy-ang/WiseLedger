"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const rows = byId("user-rows");
  const feedback = byId("admin-feedback");
  const prev = byId("previous-page");
  const next = byId("next-page");
  const dialog = byId("user-dialog");
  const cancel = byId("cancel-action");
  const confirm = byId("confirm-action");
  const error = byId("cancel-error");
  let page = 1;
  let selected = null;

  async function request(path, options) {
    const response = await fetch(path, { cache: "no-store", ...options });
    if (response.status === 401) {
      location.replace("/login");
      throw new Error("请重新登录。");
    }
    if (response.status === 403 && !options) {
      location.replace("/");
      throw new Error("当前账号无管理员权限。");
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(typeof payload.detail === "string" ? payload.detail : "操作失败，请重试。");
    }
    return response.status === 204 ? null : response.json();
  }

  function showFeedback(message, state = "") {
    feedback.textContent = message;
    feedback.dataset.state = state;
    feedback.hidden = !message;
  }

  function tableMessage(message) {
    const row = rows.insertRow();
    const cell = row.insertCell();
    cell.colSpan = 4;
    cell.className = "table-message";
    cell.textContent = message;
  }

  function chooseUser(user) {
    selected = user;
    byId("cancel-detail").textContent =
      `确认注销「${user.username}」？该用户的账号、全部收支及预算记录将永久删除。`;
    error.hidden = true;
    dialog.showModal();
    cancel.focus();
  }

  function render(users) {
    rows.replaceChildren();
    if (!users.length) {
      tableMessage("暂无注册用户。");
      return;
    }
    for (const user of users) {
      const row = rows.insertRow();
      row.insertCell().textContent = user.id;
      const name = row.insertCell();
      name.className = "user-name";
      name.textContent = user.username;
      row.insertCell().textContent = user.created_at.replace("T", " ").slice(0, 19);
      const controls = row.insertCell();
      controls.className = "admin-actions";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "cancel-user";
      button.textContent = "注销";
      button.setAttribute("aria-label", `注销 ${user.username}`);
      button.addEventListener("click", () => chooseUser(user));
      controls.append(button);
    }
  }

  async function loadPage(requested, success = "") {
    prev.disabled = true;
    next.disabled = true;
    rows.replaceChildren();
    tableMessage("正在读取用户…");
    showFeedback("");
    try {
      const data = await request("/api/admin/users?page=" + requested);
      const last = Math.max(1, Math.ceil(data.total / data.page_size));
      if (requested > last) return loadPage(last, success);
      page = requested;
      byId("user-total").textContent = `共 ${data.total} 个普通账号`;
      byId("admin-page").textContent = `第 ${requested} / ${last} 页`;
      render(data.items);
      prev.disabled = requested <= 1;
      next.disabled = requested >= last;
      showFeedback(success);
    } catch (failure) {
      rows.replaceChildren();
      tableMessage("未能读取用户列表。");
      showFeedback(failure.message, "error");
    }
  }

  prev.addEventListener("click", () => loadPage(page - 1));
  next.addEventListener("click", () => loadPage(page + 1));
  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => { if (confirm.disabled) event.preventDefault(); });
  confirm.addEventListener("click", async () => {
    if (!selected) return;
    confirm.disabled = true;
    cancel.disabled = true;
    error.hidden = true;
    try {
      await request("/api/admin/users/" + encodeURIComponent(selected.id), { method: "DELETE" });
      dialog.close();
      await loadPage(page, "该账号及其收支和预算记录已注销。");
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
    } finally {
      confirm.disabled = false;
      cancel.disabled = false;
    }
  });

  const logout = byId("admin-logout");
  logout.addEventListener("click", async () => {
    logout.disabled = true;
    try {
      await request("/api/auth/logout", { method: "POST" });
      rows.replaceChildren();
      location.replace("/login");
    } catch (failure) {
      showFeedback(failure.message, "error");
    } finally {
      logout.disabled = false;
    }
  });
  window.addEventListener("pageshow", (event) => { if (event.persisted) location.reload(); });
  loadPage(1);
})();
