"use strict";

(() => {
  const endpoint = "/api/profile/savings-goal";
  const money = new Intl.NumberFormat("zh-CN", { style: "currency", currency: "CNY" });
  const percentFormat = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });
  const summary = document.querySelector("#savings-summary");
  const editor = document.querySelector("#savings-editor");
  const editorLabel = document.querySelector("#savings-editor-label");
  const form = document.querySelector("#savings-form");
  const save = document.querySelector("#savings-save");
  const retry = document.querySelector("#savings-retry");
  const status = document.querySelector("#savings-status");
  const state = document.querySelector("#savings-state");
  const progress = document.querySelector("#savings-progress");
  const deadline = document.querySelector("#savings-deadline-value");

  function showStatus(message = "", error = false) {
    status.textContent = message;
    status.dataset.error = error;
    status.hidden = !message;
  }

  function renderGoal(goal) {
    editor.hidden = false;
    editor.open = !goal;
    summary.hidden = !goal;
    if (!goal) return;

    editorLabel.textContent = "编辑目标与进度";
    form.elements.target_amount.value = goal.target_amount;
    form.elements.saved_amount.value = goal.saved_amount;
    form.elements.deadline.value = goal.deadline;
    document.querySelector("#savings-target-value").textContent = money.format(goal.target_amount);
    document.querySelector("#savings-saved-value").textContent = money.format(goal.saved_amount);
    document.querySelector("#savings-remaining").textContent = money.format(goal.remaining_amount);
    deadline.dateTime = goal.deadline;
    deadline.textContent = goal.deadline;
    progress.value = Number(goal.progress_percent);
    document.querySelector("#savings-percent").textContent = percentFormat.format(progress.value) + "%";

    const date = new Date();
    const today = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
      .map(value => String(value).padStart(2, "0")).join("-");
    const reached = Number(goal.remaining_amount) === 0;
    const overdue = !reached && goal.deadline < today;
    state.textContent = reached ? "已达成目标" : overdue ? "已超过截止日期，仍可更新进度" : "";
    state.dataset.overdue = overdue;
    state.hidden = !state.textContent;
  }

  async function requestGoal(options) {
    const response = await fetch(endpoint, { cache: "no-store", ...options });
    if (response.status === 401) {
      location.replace("/login?next=%2Fprofile");
      throw new Error("请先登录。");
    }
    if (response.status === 422) {
      throw new Error("请检查金额和截止日期。金额最多保留两位小数。");
    }
    if (!response.ok) throw new Error("存钱目标暂时无法保存或读取，请稍后重试。");
    return response.json();
  }

  async function loadGoal() {
    retry.hidden = true;
    showStatus("正在读取存钱目标…");
    try {
      renderGoal(await requestGoal());
      showStatus();
    } catch (error) {
      showStatus(error instanceof TypeError ? "无法连接服务，请重试。" : error.message, true);
      retry.hidden = false;
    }
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (save.disabled) return;
    save.disabled = true;
    showStatus("正在保存目标…");
    try {
      const goal = await requestGoal({
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      renderGoal(goal);
      showStatus("存钱目标已保存。");
    } catch (error) {
      showStatus(error instanceof TypeError ? "无法连接服务，请重试。" : error.message, true);
    } finally {
      save.disabled = false;
    }
  });

  retry.addEventListener("click", loadGoal);
  loadGoal();
})();
