document.addEventListener("DOMContentLoaded", () => {
    const targets = document.querySelectorAll("[data-reveal]");
    if (!targets.length || !("IntersectionObserver" in window)) return;

    // N'active l'état "caché avant apparition" (voir input.css) qu'une fois
    // sûr de pouvoir observer les éléments — sinon le contenu reste visible
    // par défaut (dégradation silencieuse si le script échoue à charger).
    document.documentElement.classList.add("js-reveal-ready");

    const observer = new IntersectionObserver(
        (entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    const delay = entry.target.dataset.revealDelay || 0;
                    setTimeout(() => entry.target.classList.add("is-visible"), delay);
                    observer.unobserve(entry.target);
                }
            });
        },
        { threshold: 0.15, rootMargin: "0px 0px -40px 0px" }
    );

    targets.forEach((el) => observer.observe(el));
});
