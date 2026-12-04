"use strict";

(() => {
  const fileInput = document.querySelector("#avatar-file");
  const choose = document.querySelector("#choose-avatar");
  const clear = document.querySelector("#clear-avatar");
  const image = document.querySelector("#avatar-image");
  const initial = document.querySelector("#avatar-initial");
  const status = document.querySelector("#avatar-status");
  const endpoint = "/api/profile/avatar";
  const loginPage = "/login?next=%2Fprofile";
  const passwordForm = document.querySelector("#password-form");
  const passwordStatus = document.querySelector("#password-status");
  const savePassword = document.querySelector("#save-password");
  let imageURL = null;

  function showStatus(message = "", error = false) {
    status.textContent = message;
    status.dataset.state = error ? "error" : "";
    status.hidden = !message;
  }

  function setBusy(busy) {
    choose.disabled = clear.disabled = busy;
  }

  function showAvatar(blob) {
    if (imageURL) URL.revokeObjectURL(imageURL);
    imageURL = blob ? URL.createObjectURL(blob) : null;
    if (imageURL) image.src = imageURL;
    else image.removeAttribute("src");
    image.hidden = !imageURL;
    initial.hidden = !!imageURL;
    clear.hidden = !imageURL;
    choose.textContent = imageURL ? "更换头像" : "上传头像";
    document.dispatchEvent(new CustomEvent("wiseledger:avatar", { detail: imageURL }));
  }

  async function request(options) {
    const response = await fetch(endpoint, { cache: "no-store", ...options });
    if (response.status === 401) {
      location.replace(loginPage);
      throw new Error("请先登录。");
    }
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === "string" ? data.detail : "头像操作失败，请重试。");
    }
    if (response.status === 204) return null;
    if (response.headers.get("content-type") !== "image/png") {
      throw new Error("未能读取头像，请重试。");
    }
    return response.blob();
  }

  async function updateAvatar(options, progressMessage, successMessage) {
    setBusy(true);
    showStatus(progressMessage);
    try {
      showAvatar(await request(options));
      showStatus(successMessage);
    } catch (error) {
      showStatus(error.message, true);
    } finally {
      setBusy(false);
    }
  }

  choose.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    const [file] = fileInput.files;
    fileInput.value = "";
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      showStatus("头像文件最多 5 MB。", true);
      return;
    }
    updateAvatar({ method: "PUT", body: file }, "正在保存头像…", "头像已更新。");
  });
  clear.addEventListener("click", () =>
    updateAvatar({ method: "DELETE" }, "正在恢复默认头像…", "已恢复默认头像。"),
  );

  function showPasswordStatus(message = "") {
    passwordStatus.textContent = message;
    passwordStatus.hidden = !message;
  }

  passwordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (savePassword.disabled) return;
    const { current_password, new_password, confirm_password } = passwordForm.elements;
    showPasswordStatus();
    if (new_password.value !== confirm_password.value) {
      showPasswordStatus("两次输入的新密码不一致。");
      confirm_password.focus();
      return;
    }

    savePassword.disabled = true;
    savePassword.textContent = "正在保存…";
    try {
      const response = await fetch("/api/auth/password", {
        method: "PUT",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password: current_password.value, new_password: new_password.value }),
      });
      if (response.status === 204) {
        passwordForm.reset();
        location.replace(loginPage + "&password_changed=1");
        return;
      }
      if (response.status === 401) {
        passwordForm.reset();
        location.replace(loginPage);
        return;
      }
      const data = await response.json().catch(() => ({}));
      showPasswordStatus(typeof data.detail === "string" ? data.detail : "密码修改失败，请重试。");
      if (response.status === 400) {
        current_password.value = "";
        current_password.focus();
      }
    } catch {
      showPasswordStatus("无法连接到服务，请稍后重试。");
    } finally {
      savePassword.disabled = false;
      savePassword.textContent = "保存新密码";
    }
  });

  updateAvatar(undefined, "", "");
})();
