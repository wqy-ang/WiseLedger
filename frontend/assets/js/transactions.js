"use strict";

(() => {
  const filters = document.querySelector("#record-filters");
  const table = document.querySelector("#record-rows");
  const feedback = document.querySelector("#ledger-status");
  const totalLabel = document.querySelector("#record-total");
  const pageLabel = document.querySelector("#page-number");
  const prev = document.querySelector("#page-prev");
  const next = document.querySelector("#page-next");
  const add = document.querySelector("#add-record");
  const dialog = document.querySelector("#record-dialog");
  const form = document.querySelector("#record-form");
  const formFeedback = document.querySelector("#form-status");
  const save = document.querySelector("#save-record");
  const cancel = document.querySelector("#cancel-record");
  const close = document.querySelector("#close-dialog");
  const kindLabels = { income: "收入", expense: "支出" };
  const query = new URLSearchParams(location.search);
  const selectedMonth = query.get("month") || "";
  const askedToAdd = query.get("add") === "1";
  const signin = "/login?next=" + encodeURIComponent(location.pathname + location.search);

  let categories = [];
  let applied = new URLSearchParams();
  let currentPage = 1;
  let editingId = null;
  let latestRequest = 0;

  function localDate() {
    const today = new Date();
    const month = String(today.getMonth() + 1).padStart(2, "0");
    const day = String(today.getDate()).padStart(2, "0");
    return `${today.getFullYear()}-${month}-${day}`;
  }

  async function request(url, options) {
    let response;
    try {
      response = await fetch(url, { cache: "no-store", ...options });
    } catch {
      throw new Error("无法访问本地服务，请稍后重试。");
    }
    if (response.status === 401) {
      location.assign(signin);
      throw new Error("请先登录。");
    }
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(typeof body.detail === "string" ? body.detail : "请检查金额、日期和分类。");
    }
    return response.status === 204 ? null : response.json();
  }

  function showStatus(message, state = "") {
    feedback.textContent = message;
    feedback.dataset.state = state;
    feedback.hidden = !message;
  }

  function showFormError(message) {
    formFeedback.textContent = message;
    formFeedback.hidden = !message;
  }

  function setSaving(saving) {
    for (const button of [save, cancel, close]) {
      button.disabled = saving;
    }
  }

  function fillCategories(select, kind, previousValue, firstLabel) {
    select.replaceChildren(new Option(firstLabel, ""));
    for (const category of categories) {
      if (!kind || category.kind === kind) {
        select.append(new Option(category.name, String(category.id)));
      }
    }
    select.value = Array.from(select.options).some((option) => option.value === previousValue)
      ? previousValue
      : "";
  }

  function formatAmount(amount, kind) {
    const [whole, cents = ""] = amount.split(".");
    const formatted = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return `${kind === "expense" ? "−" : "+"}${formatted}.${cents.padEnd(2, "0")}`;
  }

  function renderMessage(message) {
    const row = document.createElement("tr");
    const cell = row.insertCell();
    cell.colSpan = 6;
    cell.className = "table-message";
    cell.textContent = message;
    table.replaceChildren(row);
  }

  function action(label, className, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.textContent = label;
    button.addEventListener("click", handler);
    return button;
  }

  function renderRows(records) {
    if (!records.length) {
      renderMessage("没有符合条件的记录。");
      return;
    }
    const rows = records.map((record) => {
      const row = document.createElement("tr");
      row.insertCell().textContent = record.occurred_on;
      row.insertCell().textContent = kindLabels[record.kind];
      row.insertCell().textContent = record.category_name;
      const note = row.insertCell();
      note.className = "note-cell";
      note.textContent = record.note || "—";
      const amount = row.insertCell();
      amount.className = `amount ${record.kind}`;
      amount.textContent = formatAmount(record.amount, record.kind);
      const actions = row.insertCell();
      actions.className = "actions";
      actions.append(
        action("编辑", "edit-action", () => openDialog(record)),
        action("删除", "delete-action", (event) => removeRecord(record, event.currentTarget)),
      );
      return row;
    });
    table.replaceChildren(...rows);
  }

  function applyFilters() {
    applied = new URLSearchParams();
    if (filters.elements.month.value) applied.set("month", filters.elements.month.value);
    if (filters.elements.kind.value) applied.set("kind", filters.elements.kind.value);
    if (filters.elements.category.value) applied.set("category_id", filters.elements.category.value);
  }

  async function loadRecords(page, successMessage = "") {
    const requestNumber = ++latestRequest;
    const params = new URLSearchParams(applied);
    params.set("page", String(page));
    prev.disabled = true;
    next.disabled = true;
    renderMessage("正在读取…");
    showStatus("");
    try {
      const data = await request(`/api/transactions?${params}`);
      if (requestNumber !== latestRequest) return false;
      const lastPage = Math.max(1, Math.ceil(data.total / data.page_size));
      if (page > lastPage) return loadRecords(lastPage, successMessage);
      currentPage = page;
      renderRows(data.items);
      totalLabel.textContent = `共 ${data.total} 条记录`;
      pageLabel.textContent = `第 ${page} / ${lastPage} 页`;
      prev.disabled = page <= 1;
      next.disabled = page >= lastPage;
      showStatus(successMessage);
      return true;
    } catch (error) {
      if (requestNumber !== latestRequest) return false;
      renderMessage("暂时无法读取记录。");
      totalLabel.textContent = "";
      showStatus(error.message, "error");
      return false;
    }
  }

  function openDialog(record = null) {
    editingId = record?.id ?? null;
    form.reset();
    form.elements.kind.value = record?.kind ?? "expense";
    form.elements.amount.value = record?.amount ?? "";
    const today = localDate();
    const month = filters.elements.month.value;
    form.elements.date.value = record?.occurred_on ?? (month && !today.startsWith(month) ? month + "-01" : today);
    form.elements.note.value = record?.note ?? "";
    fillCategories(form.elements.category, form.elements.kind.value, String(record?.category_id ?? ""), "选择分类");
    document.querySelector("#dialog-title").textContent = record ? "编辑收支" : "记一笔";
    showFormError("");
    dialog.showModal();
    form.elements.amount.focus();
  }

  async function removeRecord(record, button) {
    if (!confirm(`删除 ${record.occurred_on} 的「${record.category_name}」记录？`)) return;
    button.disabled = true;
    try {
      await request(`/api/transactions/${encodeURIComponent(record.id)}`, { method: "DELETE" });
      await loadRecords(currentPage, "已删除这笔记录。");
    } catch (error) {
      showStatus(error.message, "error");
      button.disabled = false;
    }
  }

  filters.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilters();
    loadRecords(1);
  });
  filters.elements.kind.addEventListener("change", () => {
    fillCategories(filters.elements.category, filters.elements.kind.value, filters.elements.category.value, "全部");
  });
  document.querySelector("#clear-filters").addEventListener("click", () => {
    filters.reset();
    fillCategories(filters.elements.category, "", "", "全部");
    applyFilters();
    loadRecords(1);
  });
  prev.addEventListener("click", () => loadRecords(currentPage - 1));
  next.addEventListener("click", () => loadRecords(currentPage + 1));
  add.addEventListener("click", () => openDialog());
  for (const button of [cancel, close]) {
    button.addEventListener("click", () => dialog.close());
  }
  dialog.addEventListener("cancel", (event) => {
    if (save.disabled) event.preventDefault();
  });
  form.addEventListener("change", (event) => {
    if (event.target.name === "kind") {
      fillCategories(form.elements.category, form.elements.kind.value, form.elements.category.value, "选择分类");
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    setSaving(true);
    showFormError("");
    try {
      const payload = {
        kind: form.elements.kind.value,
        amount: form.elements.amount.value,
        category_id: form.elements.category.value,
        occurred_on: form.elements.date.value,
        note: form.elements.note.value,
      };
      const url = editingId ? `/api/transactions/${encodeURIComponent(editingId)}` : "/api/transactions";
      const record = await request(url, {
        method: editingId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      dialog.close();
      if (filters.elements.month.value) filters.elements.month.value = record.occurred_on.slice(0, 7);
      if (filters.elements.kind.value && filters.elements.kind.value !== record.kind) {
        filters.elements.kind.value = "";
      }
      const previousCategory = filters.elements.category.value;
      const matchingCategory = previousCategory === String(record.category_id) ? previousCategory : "";
      fillCategories(filters.elements.category, filters.elements.kind.value, matchingCategory, "全部");
      applyFilters();
      await loadRecords(1, "记录已保存。");
    } catch (error) {
      showFormError(error.message);
    } finally {
      setSaving(false);
    }
  });

  async function initialize() {
    filters.elements.month.value = /^[1-9][0-9]{3}-(0[1-9]|1[0-2])$/.test(selectedMonth)
      ? selectedMonth
      : localDate().slice(0, 7);
    applyFilters();
    const listed = await loadRecords(1);
    if (!listed) return;
    try {
      categories = await request("/api/categories");
      fillCategories(filters.elements.category, "", "", "全部");
      add.disabled = categories.length === 0;
      if (askedToAdd && categories.length > 0) {
        const url = new URL(location.href);
        url.searchParams.delete("add");
        history.replaceState(null, "", url);
        openDialog();
      }
      if (!categories.length) showStatus("数据库里还没有可用的收支分类。", "error");
    } catch (error) {
      showStatus(error.message, "error");
    }
  }

  initialize();
})();
