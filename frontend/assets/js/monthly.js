"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const path = location.pathname;
  const mode = path === "/budgets" ? "budget" : path === "/statistics" ? "statistics" : "overview";
  const titles = { overview: "收支总览", budget: "预算管理", statistics: "统计分析" };
  const monthInput = byId("report-month");
  const content = byId("report-content");
  const message = byId("report-message");
  const cta = byId("report-cta");
  const dialog = byId("budget-dialog");
  const budgetForm = byId("budget-form");
  const budgetInput = byId("budget-input");
  const budgetError = byId("budget-form-error");
  const save = byId("save-budget");
  const cancel = byId("cancel-budget");
  const kindSelect = byId("chart-kind");
  const monthPattern = /^[1-9][0-9]{3}-(0[1-9]|1[0-2])$/;
  const budgetNotices = {
    unset: "本月还没有设置预算。",
    normal: "本月预算使用低于 80%。",
    warning: "预算使用已达 80%，请留意剩余额度。",
    reached: "预算使用已达 100%，仍可继续记账。",
    exceeded: "已超出本月预算，仍可继续记账。",
  };

  let report = null;
  let editingMonth = null;
  let loadCount = 0;

  function localMonth() {
    const today = new Date();
    return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;
  }

  function currency(value) {
    if (value === null) return "—";
    const negative = value.startsWith("-") && value !== "-0.00";
    const [whole, cents = ""] = value.replace(/^-/, "").split(".");
    return (negative ? "−" : "") + "¥" + whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "." + cents.padEnd(2, "0");
  }

  function decimalHundredths(value) {
    const [whole, digits = ""] = value.split(".");
    return BigInt(whole) * 100n + BigInt(digits.padEnd(2, "0").slice(0, 2));
  }

  function percentageText(value) {
    return value.replace(/\.00$/, "").replace(/(\.\d)0$/, "$1") + "%";
  }

  function showMessage(text, state = "", link = "") {
    message.textContent = text;
    message.dataset.state = state;
    message.hidden = !text;
    cta.hidden = !link;
    if (link) {
      cta.href = link;
      cta.textContent = location.protocol === "file:" ? "打开本地网站" : "去登录 →";
    }
  }

  function changeLinks(month) {
    const query = "?month=" + encodeURIComponent(month);
    byId("budget-link").href = "/budgets" + query;
    byId("statistics-link").href = "/statistics" + query;
    byId("details-link").href = "/transactions" + query;
    byId("quick-add").href = "/transactions" + query + "&add=1";
    const returnTo = mode === "overview" ? "/" : path + query;
    const next = "?next=" + encodeURIComponent(returnTo);
    byId("login-link").href = "/login" + next;
    byId("register-link").href = "/register" + next;
    return byId("login-link").getAttribute("href");
  }

  function renderBudget(budget) {
    byId("budget-amount").textContent = currency(budget.amount);
    byId("budget-spent").textContent = currency(budget.spent);
    const exceeded = budget.status === "exceeded";
    byId("budget-remaining-label").textContent = exceeded ? "超出金额" : "剩余额度";
    byId("budget-remaining").textContent = currency(exceeded ? budget.remaining.slice(1) : budget.remaining);
    byId("edit-budget").textContent = budget.amount === null ? "设置预算" : "修改预算";
    const notice = byId("budget-notice");
    notice.dataset.state = budget.status;
    notice.textContent = budgetNotices[budget.status];
    const progressRow = byId("budget-progress-row");
    progressRow.hidden = budget.used_percent === null;
    if (!progressRow.hidden) {
      const percent = decimalHundredths(budget.used_percent);
      const cap = percent > 10000n ? 10000n : percent;
      byId("budget-progress").value = Number(cap) / 100;
      byId("budget-percent").textContent = percentageText(budget.used_percent);
    }
  }

  function renderChart() {
    if (!report) return;
    const kind = mode === "statistics" ? kindSelect.value : "expense";
    const label = kind === "expense" ? "支出" : "收入";
    const groups = report.categories.filter((entry) => entry.kind === kind);
    const total = report[kind];
    const totalCents = decimalHundredths(total);
    byId("chart-title").textContent = "分类" + label;
    byId("chart-total").textContent = `合计 ${currency(total)}`;
    byId("chart-record-count").textContent = `${groups.reduce((count, group) => count + group.count, 0)} 笔`;
    const empty = byId("chart-empty");
    empty.hidden = groups.length !== 0;
    empty.textContent = `所选月份暂无${label}记录。`;
    const items = groups.map((group) => {
      const share = totalCents === 0n ? 0n : (decimalHundredths(group.amount) * 1000n / totalCents);
      const item = document.createElement("li");
      const row = document.createElement("div");
      row.className = "chart-row";
      const name = document.createElement("strong");
      name.textContent = group.name;
      const amount = document.createElement("span");
      const integerShare = share / 10n;
      const decimalShare = share % 10n;
      const shareText = decimalShare ? `${integerShare}.${decimalShare}%` : `${integerShare}%`;
      amount.textContent = `${currency(group.amount)} · ${shareText}`;
      row.append(name, amount);
      const bar = document.createElement("progress");
      bar.max = 1000;
      bar.value = Number(share);
      bar.setAttribute("aria-label", `${group.name}占比 ${shareText}`);
      item.append(row, bar);
      return item;
    });
    byId("category-chart").replaceChildren(...items);
  }

  function renderRecent(records) {
    const rows = records.map((entry) => {
      const row = document.createElement("tr");
      row.insertCell().textContent = entry.occurred_on;
      row.insertCell().textContent = entry.category_name;
      const note = row.insertCell();
      note.className = "recent-note";
      note.textContent = entry.note || "—";
      const amount = row.insertCell();
      amount.className = `recent-amount ${entry.kind}`;
      amount.textContent = (entry.kind === "expense" ? "−" : "+") + currency(entry.amount);
      return row;
    });
    if (!rows.length) {
      const row = document.createElement("tr");
      const cell = row.insertCell();
      cell.colSpan = 4;
      cell.textContent = "所选月份暂无收支记录。";
      rows.push(row);
    }
    byId("recent-rows").replaceChildren(...rows);
  }

  async function request(url, options) {
    const response = await fetch(url, { cache: "no-store", ...options });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const error = new Error(typeof body.detail === "string" ? body.detail : "请检查月份或资金金额。");
      error.httpStatus = response.status;
      throw error;
    }
    return response.json();
  }

  async function loadReport(success = "") {
    const requestNumber = ++loadCount;
    const month = monthInput.value;
    if (!monthPattern.test(month)) {
      report = null;
      content.hidden = true;
      showMessage("请选择有效月份。", "error");
      return;
    }
    const loginLink = changeLinks(month);
    showMessage("正在读取月度数据…");
    content.hidden = true;

    try {
      const data = await request("/api/statistics/" + month);
      if (requestNumber !== loadCount) return;
      report = data;
      byId("month-income").textContent = currency(data.income);
      byId("month-expense").textContent = currency(data.expense);
      byId("month-balance").textContent = currency(data.balance);
      renderBudget(data.budget);
      renderChart();
      renderRecent(data.recent);
      content.hidden = false;
      showMessage(success);
    } catch (error) {
      if (requestNumber !== loadCount) return;
      report = null;
      if (error.httpStatus === 401) {
        showMessage("登录后即可查看自己的收支和预算。", "", loginLink);
      } else {
        const text = error.httpStatus ? error.message : "无法读取本地服务，请稍后重试。";
        showMessage(text, "error");
      }
    }
  }

  byId("edit-budget").addEventListener("click", () => {
    if (!report) return;
    editingMonth = report.month;
    byId("budget-month-label").textContent = editingMonth;
    budgetInput.value = report.budget.amount || "";
    budgetError.hidden = true;
    dialog.showModal();
    budgetInput.focus();
  });
  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => { if (save.disabled) event.preventDefault(); });
  budgetForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    cancel.disabled = true;
    budgetError.hidden = true;
    try {
      await request("/api/budgets/" + editingMonth, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount: budgetInput.value }),
      });
      dialog.close();
      await loadReport("月度预算已保存。");
    } catch (error) {
      budgetError.textContent = error.httpStatus ? error.message : "无法保存预算，请检查本地服务。";
      budgetError.dataset.state = "error";
      budgetError.hidden = false;
    } finally {
      save.disabled = false;
      cancel.disabled = false;
    }
  });

  document.body.dataset.page = mode;
  document.title = titles[mode] + " · 智账";
  byId("page-title").textContent = titles[mode];
  const current = document.querySelector(`[data-nav="${mode}"]`);
  current.classList.add("nav-current");
  current.setAttribute("aria-current", "page");

  if (location.protocol === "file:") {
    showMessage("请通过 FastAPI 本地地址访问智账。", "", "http://127.0.0.1:8000/");
    return;
  }
  const requestedMonth = new URLSearchParams(location.search).get("month") || "";
  monthInput.value = monthPattern.test(requestedMonth) ? requestedMonth : localMonth();
  monthInput.addEventListener("change", () => {
    const url = new URL(location.href);
    if (monthPattern.test(monthInput.value)) url.searchParams.set("month", monthInput.value);
    else url.searchParams.delete("month");
    history.replaceState(null, "", url);
    loadReport();
  });
  kindSelect.addEventListener("change", renderChart);
  loadReport();
})();
