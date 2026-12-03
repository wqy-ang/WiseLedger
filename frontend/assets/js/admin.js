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
  const activeUsers = byId("active-users");
  const deletedUsers = byId("deleted-users");
  let page = 1;
  let selected = null;
  let showDeleted = false;
  let requestVersion = 0;
  const actions = {
    softDelete: {
      label: "软删除", className: "cancel-user", danger: true, method: "DELETE", suffix: "",
      detail: (username) => `软删除「${username}」后，该账号将退出登录。其收支和预算会保留，可随后恢复账号。`,
      success: "账号已软删除，收支和预算已保留。",
    },
    restore: {
      label: "恢复", className: "restore-user", danger: false, method: "POST", suffix: "/restore",
      detail: (username) => `恢复「${username}」后，该用户可以重新登录并查看原来的账目和预算。`,
      success: "账号已恢复，可以重新登录。",
    },
    permanentDelete: {
      label: "永久删除", className: "purge-user", danger: true, method: "DELETE", suffix: "/permanent",
      detail: (username) => `将永久删除「${username}」的账号、全部收支和预算。此操作无法撤销。`,
      success: "账号及其收支和预算已永久删除。",
    },
  };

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

  function chooseUser(user, action) {
    selected = { id: user.id, action };
    byId("cancel-title").textContent = action.label + "用户";
    byId("cancel-detail").textContent = action.detail(user.username);
    confirm.textContent = "确认" + action.label;
    confirm.classList.toggle("button-danger", action.danger);
    error.hidden = true;
    dialog.showModal();
    cancel.focus();
  }

  function render(users) {
    rows.replaceChildren();
    if (!users.length) {
      tableMessage(showDeleted ? "暂无软删除用户。" : "暂无正常用户。");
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
      const availableActions = user.is_deleted ? [actions.restore, actions.permanentDelete] : [actions.softDelete];
      for (const action of availableActions) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = action.className;
        button.textContent = action.label;
        button.setAttribute("aria-label", `${action.label} ${user.username}`);
        button.addEventListener("click", () => chooseUser(user, action));
        controls.append(button);
      }
    }
  }

  async function loadPage(requested, success = "") {
    const version = ++requestVersion;
    prev.disabled = true;
    next.disabled = true;
    rows.replaceChildren();
    tableMessage("正在读取用户…");
    showFeedback("");
    try {
      const query = new URLSearchParams({ page: String(requested), is_deleted: String(showDeleted) });
      const data = await request("/api/admin/users?" + query);
      if (version !== requestVersion) return;
      const last = Math.max(1, Math.ceil(data.total / data.page_size));
      if (requested > last) return loadPage(last, success);
      page = requested;
      byId("user-total").textContent = `共 ${data.total} 个${showDeleted ? "软删除" : "正常"}账号`;
      byId("admin-page").textContent = `第 ${requested} / ${last} 页`;
      render(data.items);
      prev.disabled = requested <= 1;
      next.disabled = requested >= last;
      showFeedback(success);
    } catch (failure) {
      if (version !== requestVersion) return;
      rows.replaceChildren();
      tableMessage("未能读取用户列表。");
      showFeedback(failure.message, "error");
    }
  }

  function selectStatus(isDeleted) {
    showDeleted = isDeleted;
    activeUsers.classList.toggle("button-muted", isDeleted);
    deletedUsers.classList.toggle("button-muted", !isDeleted);
    activeUsers.setAttribute("aria-pressed", String(!isDeleted));
    deletedUsers.setAttribute("aria-pressed", String(isDeleted));
    loadPage(1);
  }

  activeUsers.addEventListener("click", () => selectStatus(false));
  deletedUsers.addEventListener("click", () => selectStatus(true));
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
      const { id, action } = selected;
      const path = "/api/admin/users/" + encodeURIComponent(id) + action.suffix;
      await request(path, { method: action.method });
      dialog.close();
      await loadPage(page, action.success);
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
