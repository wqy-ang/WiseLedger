"use strict";

const accountNav = document.querySelector("#account-nav");
const guestLinks = document.querySelector("#guest-links");
const signedIn = document.querySelector("#signed-in");
const username = document.querySelector("#signed-in-user");
const accountStatus = document.querySelector("#account-status");
const logout = document.querySelector("#logout");
const profileInitial = document.querySelector("[data-profile-initial]");

const identity = document.createElement("div");
identity.className = "account-identity";
const avatar = document.createElement("span");
avatar.className = "account-avatar";
avatar.setAttribute("aria-hidden", "true");
const avatarInitial = document.createElement("b");
const avatarImage = document.createElement("img");
avatarImage.alt = "";
avatarImage.hidden = true;
avatar.append(avatarInitial, avatarImage);
username.before(identity);
identity.append(avatar, username);

function showSidebarAvatar(url) {
  avatarImage.hidden = !url;
  avatarInitial.hidden = !!url;
  if (url) avatarImage.src = url;
  else avatarImage.removeAttribute("src");
}

document.addEventListener("wiseledger:avatar", (event) => showSidebarAvatar(event.detail));

async function loadAccount() {
  accountNav.hidden = false;
  try {
    const response = await fetch("/api/auth/me", { cache: "no-store" });
    if (!response.ok) {
      return;
    }
    const account = await response.json();
    if (account.role === "admin") {
      location.replace("/admin");
      return;
    }
    username.textContent = account.username;
    const profileName = document.querySelector("[data-profile-name]");
    const initial = Array.from(account.username)[0].toLocaleUpperCase();
    avatarInitial.textContent = initial;
    if (profileName) profileName.textContent = account.username;
    if (profileInitial) profileInitial.textContent = initial;
    guestLinks.hidden = true;
    signedIn.hidden = false;
    if (!profileInitial) {
      const photo = await fetch("/api/profile/avatar", { cache: "no-store" });
      if (photo.status === 200 && photo.headers.get("content-type") === "image/png") {
        showSidebarAvatar(URL.createObjectURL(await photo.blob()));
      }
    }
  } catch {
    // Keep the guest links or account initial visible when data cannot be loaded.
  }
}

logout.addEventListener("click", async () => {
  logout.disabled = true;
  accountStatus.hidden = true;
  try {
    const response = await fetch("/api/auth/logout", { method: "POST" });
    if (!response.ok) {
      throw new Error("Logout failed");
    }
    location.assign("/login");
  } catch {
    accountStatus.textContent = "退出登录未完成，请重试。";
    accountStatus.hidden = false;
  } finally {
    logout.disabled = false;
  }
});

window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});

if (location.protocol !== "file:") {
  loadAccount();
}
