// Makes the technician tablet installable (Add to home screen / Install app in Chrome or Samsung Internet).
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/tablet/sw.js", { scope: "/tablet/" }).catch(() => {});

let installPrompt = null;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  installPrompt = e;
  const b = document.getElementById("install");
  if (b) b.hidden = false;
});
document.getElementById("install")?.addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null;
  document.getElementById("install").hidden = true;
});
