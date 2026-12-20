"use strict";

const root = document.documentElement;
const toggle = document.getElementById("theme-toggle");
const status = document.getElementById("status");
const preferred = window.matchMedia("(prefers-color-scheme: light)");
let userSelected = false;
let statusTimeout;

function setTheme(light) {
  root.dataset.theme = light ? "light" : "dark";
  toggle.textContent = light ? "Dark mode" : "Light mode";
  toggle.setAttribute("aria-label", `Switch to ${light ? "dark" : "light"} theme`);
}

setTheme(preferred.matches);
toggle.hidden = false;
toggle.addEventListener("click", () => {
  userSelected = true;
  setTheme(root.dataset.theme !== "light");
});
preferred.addEventListener("change", (event) => {
  if (!userSelected) setTheme(event.matches);
});

function notify(message) {
  window.clearTimeout(statusTimeout);
  status.textContent = message;
  statusTimeout = window.setTimeout(() => { status.textContent = ""; }, 6000);
}

if (navigator.clipboard && window.isSecureContext) {
  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(
          document.getElementById(button.dataset.copy).textContent
        );
        notify("Copied. Review the installer before running it.");
      } catch (error) {
        notify(`Could not copy: ${error.message}. Select the command manually.`);
      }
    });
  });
}
