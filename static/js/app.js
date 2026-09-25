// Les menus (panneau mobile public, sidebar des espaces) vivent en dehors de
// #page-content : une navigation SPA ne les re-rend pas, ils resteraient donc
// ouverts par-dessus la nouvelle page. On les previent via un evenement unique
// plutot que de leur faire ecouter htmx directement.
//
// beforeRequest et non afterSwap : le menu se referme des le tap, sans attendre
// la reponse du serveur.
//
// IIFE + drapeau : lors d'une restauration d'historique, htmx reinjecte le
// snapshot du <body>, ce qui reexecute ce fichier. Sans cela, le `const`
// ci-dessous leve « already been declared » et les ecouteurs s'empilent.
(function () {
    if (window.dnMenusWired) return;
    window.dnMenusWired = true;

    const closeMenus = () => window.dispatchEvent(new CustomEvent("dn-navigate"));

    document.addEventListener("htmx:beforeRequest", closeMenus);
    // Retour/avance navigateur : htmx restaure le contenu sans repasser par une
    // requete, l'evenement ci-dessus ne suffit pas.
    window.addEventListener("popstate", closeMenus);
})();
