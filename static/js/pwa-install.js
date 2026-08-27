window.__pwaDeferredPrompt = null;

window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    window.__pwaDeferredPrompt = event;
    window.dispatchEvent(new CustomEvent("pwa:install-available"));
});

window.addEventListener("appinstalled", () => {
    window.__pwaDeferredPrompt = null;
    window.dispatchEvent(new CustomEvent("pwa:installed"));
});
