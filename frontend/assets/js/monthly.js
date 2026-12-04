"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const path = location.pathname;
  const mode = path === "/budgets" ? "budget" : path === "/statistics" ? "statistics" : "overview";
  const titles = { overview: "收支总览", budget: "预算管理", statistics: "统计分析" };
  const monthInput = byId("report-month");
  const yearInput = byId("report-year");
  const periodSelect = byId("report-period");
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
  const yearPattern = /^[1-9][0-9]{3}$/;
  const trendChart = byId("trend-chart");
  const zoomOut = byId("trend-zoom-out");
  const zoomIn = byId("trend-zoom-in");
  const resetForm = byId("trend-reset-form");
  const resetLimit = byId("trend-reset-limit");
  const maxTrendCeiling = 10_000_000_000; // ¥100,000,000 in cents.
  const trendColors = { income: "#087565", expense: "#b45128" };
  const pieColors = ["#087565", "#d17a4e", "#4e73ab", "#8a5690", "#9b751c", "#288498", "#bd5580", "#688245"];
  const axisNumber = new Intl.NumberFormat("zh-CN", { notation: "compact", maximumFractionDigits: 2 });
  const axisCurrency = new Intl.NumberFormat("zh-CN", { style: "currency", currency: "CNY" });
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
  let trendIndex = 0;
  let trendBounds = null;
  let trendCeiling = null;
  let autoTrendCeiling = null;
  let resetTrendCeiling = null;

  function localMonth() {
    const today = new Date();
    return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;
  }

  function isAnnual() {
    return mode === "statistics" && periodSelect.value === "annual";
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
    const reportQuery = isAnnual() ? "?period=annual&year=" + encodeURIComponent(yearInput.value) : query;
    const returnTo = mode === "overview" ? "/" : path + reportQuery;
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
    empty.textContent = `所选${isAnnual() ? "年份" : "月份"}暂无${label}记录。`;
    const withPie = mode === "statistics" && groups.length > 0;
    const pie = byId("category-pie");
    pie.hidden = !withPie;
    byId("category-composition").classList.toggle("has-pie", withPie);
    const stops = [];
    let cumulative = 0n;
    const items = groups.map((group, index) => {
      const groupCents = decimalHundredths(group.amount);
      const share = groupCents * 1000n / totalCents;
      const item = document.createElement("li");
      const row = document.createElement("div");
      row.className = "chart-row";
      const name = document.createElement("strong");
      if (withPie) {
        const color = pieColors[index % pieColors.length];
        const start = Number(cumulative * 100000n / totalCents) / 1000;
        cumulative += groupCents;
        const end = Number(cumulative * 100000n / totalCents) / 1000;
        stops.push(`${color} ${start}% ${end}%`);
        const swatch = document.createElement("i");
        swatch.className = "category-swatch";
        swatch.style.backgroundColor = color;
        swatch.setAttribute("aria-hidden", "true");
        name.append(swatch, document.createTextNode(group.name));
      } else {
        name.textContent = group.name;
      }
      const amount = document.createElement("span");
      const integerShare = share / 10n;
      const decimalShare = share % 10n;
      const shareText = share === 0n ? "<0.1%" : decimalShare
        ? `${integerShare}.${decimalShare}%` : `${integerShare}%`;
      amount.textContent = `${currency(group.amount)}（${shareText}）`;
      row.append(name, amount);
      const bar = document.createElement("progress");
      bar.max = 1000;
      bar.value = Number(share);
      bar.setAttribute("aria-label", `${group.name}占比 ${shareText}`);
      item.append(row);
      if (!withPie) item.append(bar);
      return item;
    });
    if (withPie) {
      pie.style.background = `conic-gradient(${stops.join(", ")})`;
      pie.setAttribute("aria-label", `分类${label}饼图，共 ${groups.length} 个分类，详细金额见图例`);
    }
    byId("category-chart").replaceChildren(...items);
  }

  function renderTrend() {
    const points = report.trend;
    const hasRecords = report.record_count > 0;
    trendBounds = null;
    trendCeiling = null;
    byId("trend-plot").hidden = !hasRecords;
    byId("trend-zoom-controls").hidden = !hasRecords;
    byId("trend-details").hidden = !hasRecords;
    byId("trend-empty").hidden = hasRecords;
    byId("trend-title").textContent = isAnnual() ? "收支趋势（按月）" : "收支趋势（按日）";
    byId("trend-period-heading").textContent = isAnnual() ? "月份" : "日期";
    trendIndex = Math.max(0, points.findLastIndex(point => point.income !== "0.00" || point.expense !== "0.00"));
    const rows = points.map(point => {
      const row = document.createElement("tr");
      for (const text of [point.period, currency(point.income), currency(point.expense)]) {
        row.insertCell().textContent = text;
      }
      return row;
    });
    byId("trend-rows").replaceChildren(...rows);
    if (hasRecords) {
      const peak = Math.max(1, ...points.flatMap(({ income, expense }) =>
        [Number(decimalHundredths(income)), Number(decimalHundredths(expense))]));
      const targetStep = Math.min(peak, maxTrendCeiling) / 4;
      const power = 10 ** Math.floor(Math.log10(targetStep));
      const niceStep = [1, 2, 5, 10].find(n => n * power >= targetStep) * power;
      autoTrendCeiling = Math.min(maxTrendCeiling, Math.max(4, 4 * niceStep));
      setTrendCeiling(resetTrendCeiling ?? autoTrendCeiling);
    }
  }

  function drawTrend() {
    const points = report?.trend;
    const width = trendChart.clientWidth;
    const height = trendChart.clientHeight;
    if (!points || !trendCeiling || !width || !height) return;
    const ctx = trendChart.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const pixelWidth = Math.round(width * dpr);
    const pixelHeight = Math.round(height * dpr);
    if (trendChart.width !== pixelWidth) trendChart.width = pixelWidth;
    if (trendChart.height !== pixelHeight) trendChart.height = pixelHeight;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.font = "12px system-ui, sans-serif";
    const series = Object.keys(trendColors).map(kind => ({
      kind, values: points.map(point => Number(decimalHundredths(point[kind]))),
    }));
    const ceiling = trendCeiling;
    const top = 14;
    const bottom = height - 28;
    const right = width - 16;
    const ticks = [...new Set(Array.from({ length: 5 }, (_, tick) => Math.round(tick * ceiling / 4)))];
    const axisLabels = ticks.map(value => "¥" + axisNumber.format(value / 100));
    const left = Math.ceil(Math.max(...axisLabels.map(label => ctx.measureText(label).width))) + 12;
    const spacing = (right - left) / (points.length - 1);
    trendBounds = { left, spacing };
    zoomOut.disabled = ceiling === maxTrendCeiling;
    zoomIn.disabled = ceiling === 1;
    byId("trend-clipped").hidden = series.every(({ values }) => values.every(value => value <= ceiling));
    trendChart.setAttribute("aria-label",
      `收支趋势折线图，金额轴从 ¥0 到 ${axisCurrency.format(ceiling / 100)}，完整数据见下方趋势明细`);
    const x = (index) => left + spacing * index;
    const y = (value) => bottom - (value / ceiling) * (bottom - top);

    ctx.fillStyle = "#4a6170";
    ctx.strokeStyle = "#dae6ea";
    ctx.textBaseline = "middle";
    ctx.textAlign = "right";
    for (let tick = 0; tick < axisLabels.length; tick++) {
      const line = y(ticks[tick]);
      ctx.beginPath();
      ctx.moveTo(left, line);
      ctx.lineTo(right, line);
      ctx.stroke();
      ctx.fillText(axisLabels[tick], left - 7, line);
    }
    ctx.textAlign = "center";
    const unit = isAnnual() ? "月" : "日";
    const last = points.length - 1;
    const labelWidth = ctx.measureText(points.length + unit).width + 8;
    const stride = Math.max(1, Math.ceil(labelWidth / spacing));
    for (let index = 0; index <= last - stride; index += stride) {
      ctx.fillText((index + 1) + unit, x(index), bottom + 16);
    }
    ctx.fillText(points.length + unit, x(last), bottom + 16);

    ctx.save();
    ctx.beginPath();
    ctx.rect(left - 4, top, right - left + 8, bottom - top + 4);
    ctx.clip();
    ctx.strokeStyle = "#a8bec8";
    ctx.beginPath();
    ctx.moveTo(x(trendIndex), top);
    ctx.lineTo(x(trendIndex), bottom);
    ctx.stroke();
    for (const { kind, values } of series) {
      ctx.strokeStyle = ctx.fillStyle = trendColors[kind];
      ctx.lineWidth = 2;
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(x(0), y(values[0]));
      for (let index = 1; index < values.length; index++) ctx.lineTo(x(index), y(values[index]));
      ctx.stroke();
      if (values[trendIndex] <= ceiling) {
        ctx.beginPath();
        ctx.arc(x(trendIndex), y(values[trendIndex]), 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.restore();
    const point = points[trendIndex];
    const readout = `${point.period}　收入 ${currency(point.income)}　支出 ${currency(point.expense)}`;
    if (byId("trend-point").textContent !== readout) byId("trend-point").textContent = readout;
  }

  function setTrendCeiling(ceiling) {
    if (content.hidden || !report?.record_count) return false;
    const next = Math.min(maxTrendCeiling, Math.max(1, ceiling));
    if (next === trendCeiling) return false;
    trendCeiling = next;
    drawTrend();
    return true;
  }

  function zoomTrend(factor) {
    const scaled = trendCeiling * factor;
    return setTrendCeiling(factor < 1 ? Math.floor(scaled) : Math.ceil(scaled));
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
    const annual = isAnnual();
    const selection = annual ? yearInput.value : month;
    if (!(annual ? yearPattern : monthPattern).test(selection)) {
      report = null;
      content.hidden = true;
      showMessage(annual ? "请输入 1000 至 9999 之间的年份。" : "请选择有效月份。", "error");
      return;
    }
    const loginLink = changeLinks(month);
    showMessage(annual ? "正在读取年度数据…" : "正在读取月度数据…");
    content.hidden = true;

    try {
      const url = mode === "statistics"
        ? `/api/reports/${annual ? "annual" : "monthly"}/${selection}`
        : "/api/statistics/" + month;
      const data = await request(url);
      if (requestNumber !== loadCount) return;
      report = data;
      byId("month-income").textContent = currency(data.income);
      byId("month-expense").textContent = currency(data.expense);
      byId("month-balance").textContent = currency(data.balance);
      byId("income-label").textContent = annual ? "全年收入" : "本月收入";
      byId("expense-label").textContent = annual ? "全年支出" : "本月支出";
      byId("balance-label").textContent = annual ? "全年结余" : "本月结余";
      renderChart();
      if (mode !== "statistics") {
        renderBudget(data.budget);
        renderRecent(data.recent);
      }
      content.hidden = false;
      if (mode === "statistics") renderTrend();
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

  if (location.protocol === "file:") {
    showMessage("请通过 FastAPI 本地地址访问智账。", "", "http://127.0.0.1:8000/");
    return;
  }
  const query = new URLSearchParams(location.search);
  const requestedMonth = query.get("month") || "";
  monthInput.value = monthPattern.test(requestedMonth) ? requestedMonth : localMonth();
  const requestedYear = query.get("year") || "";
  yearInput.value = yearPattern.test(requestedYear) ? requestedYear : monthInput.value.slice(0, 4);
  periodSelect.value = query.get("period") === "annual" ? "annual" : "monthly";

  function updatePeriodControls() {
    byId("report-month-control").hidden = isAnnual();
    byId("report-year-control").hidden = !isAnnual();
  }

  function changePeriod() {
    updatePeriodControls();
    const url = new URL(location.href);
    if (isAnnual()) {
      url.searchParams.delete("month");
      url.searchParams.set("period", "annual");
      if (yearPattern.test(yearInput.value)) url.searchParams.set("year", yearInput.value);
      else url.searchParams.delete("year");
    } else {
      url.searchParams.delete("period");
      url.searchParams.delete("year");
      if (monthPattern.test(monthInput.value)) url.searchParams.set("month", monthInput.value);
      else url.searchParams.delete("month");
    }
    history.replaceState(null, "", url);
    loadReport();
  }

  monthInput.addEventListener("change", () => {
    if (mode === "statistics" && monthPattern.test(monthInput.value)) yearInput.value = monthInput.value.slice(0, 4);
    changePeriod();
  });
  periodSelect.addEventListener("change", changePeriod);
  yearInput.addEventListener("change", changePeriod);
  kindSelect.addEventListener("change", renderChart);
  if (mode === "statistics") {
    new ResizeObserver(drawTrend).observe(trendChart);
    const zoomFactor = 1.5;
    zoomOut.addEventListener("click", () => zoomTrend(zoomFactor));
    zoomIn.addEventListener("click", () => zoomTrend(1 / zoomFactor));
    resetForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!resetLimit.reportValidity()) return;
      resetTrendCeiling = resetLimit.value === "" ? null : Math.round(resetLimit.valueAsNumber * 100);
      setTrendCeiling(resetTrendCeiling ?? autoTrendCeiling);
    });
    trendChart.addEventListener("wheel", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || !event.deltaY) return;
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? trendChart.clientHeight : 1;
      const delta = Math.max(-200, Math.min(200, event.deltaY * unit));
      if (zoomTrend(Math.exp(delta * 0.004)) && event.cancelable) event.preventDefault();
    }, { passive: false });
    trendChart.addEventListener("pointermove", (event) => {
      if (!report || !trendBounds) return;
      const index = Math.round((event.offsetX - trendBounds.left) / trendBounds.spacing);
      const next = Math.max(0, Math.min(report.trend.length - 1, index));
      if (next !== trendIndex) {
        trendIndex = next;
        drawTrend();
      }
    });
  }
  updatePeriodControls();
  loadReport();
})();
