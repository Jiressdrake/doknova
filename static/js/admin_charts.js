function animateCounters() {
    const counters = document.querySelectorAll(".js-counter");
    const duration = 900;
    counters.forEach((el) => {
        const target = Number(el.dataset.target || 0);
        if (!Number.isFinite(target) || target === 0) {
            el.textContent = "0";
            return;
        }
        const start = performance.now();
        const step = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const current = Math.round(target * eased);
            el.textContent = current.toLocaleString("fr-FR");
            if (progress < 1) {
                requestAnimationFrame(step);
            } else {
                el.textContent = target.toLocaleString("fr-FR");
            }
        };
        requestAnimationFrame(step);
    });
}

function startLiveClock() {
    const dateEl = document.getElementById("live-date");
    const timeEl = document.getElementById("live-time");
    if (!dateEl && !timeEl) return;
    const update = () => {
        const now = new Date();
        if (dateEl) {
            dateEl.textContent = now.toLocaleDateString("fr-FR", {
                weekday: "long",
                year: "numeric",
                month: "long",
                day: "numeric",
            });
        }
        if (timeEl) {
            timeEl.textContent = now.toLocaleTimeString("fr-FR");
        }
    };
    update();
    setInterval(update, 1000);
}

function isAllZero(values) {
    return !values.length || values.every((v) => !Number(v));
}

function showChartEmptyState(canvas, message) {
    const wrapper = document.createElement("div");
    wrapper.className = "flex items-center justify-center text-sm text-slate-400";
    wrapper.style.height = canvas.getAttribute("height") ? `${canvas.getAttribute("height")}px` : "220px";
    wrapper.textContent = message || "Aucune donnée pour l'instant.";
    canvas.replaceWith(wrapper);
}

document.addEventListener("DOMContentLoaded", () => {
    animateCounters();
    startLiveClock();

    const statusCanvas = document.getElementById("appointmentsStatusChart");
    if (statusCanvas && window.Chart && isAllZero([
        Number(statusCanvas.dataset.confirmed || 0),
        Number(statusCanvas.dataset.pending || 0),
        Number(statusCanvas.dataset.completed || 0),
        Number(statusCanvas.dataset.cancelled || 0),
    ])) {
        showChartEmptyState(statusCanvas, "Aucun rendez-vous pour l'instant.");
    } else if (statusCanvas && window.Chart) {
        new Chart(statusCanvas, {
            type: "doughnut",
            data: {
                labels: ["Confirmés", "En attente", "Terminés", "Annulés"],
                datasets: [
                    {
                        data: [
                            Number(statusCanvas.dataset.confirmed || 0),
                            Number(statusCanvas.dataset.pending || 0),
                            Number(statusCanvas.dataset.completed || 0),
                            Number(statusCanvas.dataset.cancelled || 0),
                        ],
                        backgroundColor: ["#15803d", "#f59e0b", "#2563eb", "#dc2626"],
                        borderWidth: 0,
                    },
                ],
            },
            options: {
                plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
            },
        });
    }

    const revenueCanvas = document.getElementById("revenueChart");
    if (revenueCanvas && window.Chart && isAllZero(JSON.parse(revenueCanvas.dataset.values || "[]"))) {
        showChartEmptyState(revenueCanvas, "Aucun revenu enregistré sur cette période.");
    } else if (revenueCanvas && window.Chart) {
        new Chart(revenueCanvas, {
            type: "bar",
            data: {
                labels: JSON.parse(revenueCanvas.dataset.labels || "[]"),
                datasets: [
                    {
                        label: "Revenu (XAF)",
                        data: JSON.parse(revenueCanvas.dataset.values || "[]"),
                        backgroundColor: "#15803d",
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true } },
            },
        });
    }

    const registrationsCanvas = document.getElementById("registrationsChart");
    if (registrationsCanvas && window.Chart && isAllZero(JSON.parse(registrationsCanvas.dataset.values || "[]"))) {
        showChartEmptyState(registrationsCanvas, "Aucune inscription sur cette période.");
    } else if (registrationsCanvas && window.Chart) {
        new Chart(registrationsCanvas, {
            type: "line",
            data: {
                labels: JSON.parse(registrationsCanvas.dataset.labels || "[]"),
                datasets: [
                    {
                        label: "Nouvelles inscriptions",
                        data: JSON.parse(registrationsCanvas.dataset.values || "[]"),
                        borderColor: "#15803d",
                        backgroundColor: "rgba(21,128,61,0.1)",
                        fill: true,
                        tension: 0.35,
                        pointRadius: 0,
                    },
                ],
            },
            options: {
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { ticks: { maxTicksLimit: 8 } } },
            },
        });
    }

    const appointmentsTrendCanvas = document.getElementById("appointmentsTrendChart");
    if (appointmentsTrendCanvas && window.Chart && isAllZero(JSON.parse(appointmentsTrendCanvas.dataset.values || "[]"))) {
        showChartEmptyState(appointmentsTrendCanvas, "Aucun rendez-vous sur cette période.");
    } else if (appointmentsTrendCanvas && window.Chart) {
        new Chart(appointmentsTrendCanvas, {
            type: "line",
            data: {
                labels: JSON.parse(appointmentsTrendCanvas.dataset.labels || "[]"),
                datasets: [
                    {
                        label: "Rendez-vous",
                        data: JSON.parse(appointmentsTrendCanvas.dataset.values || "[]"),
                        borderColor: "#2563eb",
                        backgroundColor: "rgba(37,99,235,0.1)",
                        fill: true,
                        tension: 0.35,
                        pointRadius: 0,
                    },
                ],
            },
            options: {
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { ticks: { maxTicksLimit: 8 } } },
            },
        });
    }

    const rolesCanvas = document.getElementById("rolesChart");
    if (rolesCanvas && window.Chart && isAllZero([
        Number(rolesCanvas.dataset.patients || 0),
        Number(rolesCanvas.dataset.professionals || 0),
        Number(rolesCanvas.dataset.clinicAdmins || 0),
        Number(rolesCanvas.dataset.admins || 0),
    ])) {
        showChartEmptyState(rolesCanvas, "Aucun utilisateur pour l'instant.");
    } else if (rolesCanvas && window.Chart) {
        new Chart(rolesCanvas, {
            type: "doughnut",
            data: {
                labels: ["Patients", "Professionnels", "Établissements", "Administrateurs"],
                datasets: [
                    {
                        data: [
                            Number(rolesCanvas.dataset.patients || 0),
                            Number(rolesCanvas.dataset.professionals || 0),
                            Number(rolesCanvas.dataset.clinicAdmins || 0),
                            Number(rolesCanvas.dataset.admins || 0),
                        ],
                        backgroundColor: ["#15803d", "#2563eb", "#f59e0b", "#64748b"],
                        borderWidth: 0,
                    },
                ],
            },
            options: {
                plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
            },
        });
    }

    const paymentMethodsCanvas = document.getElementById("paymentMethodsChart");
    if (paymentMethodsCanvas && window.Chart && isAllZero(JSON.parse(paymentMethodsCanvas.dataset.values || "[]"))) {
        showChartEmptyState(paymentMethodsCanvas, "Aucun paiement enregistré pour l'instant.");
    } else if (paymentMethodsCanvas && window.Chart) {
        new Chart(paymentMethodsCanvas, {
            type: "bar",
            data: {
                labels: JSON.parse(paymentMethodsCanvas.dataset.labels || "[]"),
                datasets: [
                    {
                        label: "Paiements",
                        data: JSON.parse(paymentMethodsCanvas.dataset.values || "[]"),
                        backgroundColor: "#2563eb",
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                indexAxis: "y",
                plugins: { legend: { display: false } },
                scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    }
});
