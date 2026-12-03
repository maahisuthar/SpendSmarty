// SpendSmart Reports & Analytics Scripts

document.addEventListener("DOMContentLoaded", () => {
    // Quick date-range presets
    const startInput = document.getElementById("reportStartDate");
    const endInput = document.getElementById("reportEndDate");
    const filterForm = document.getElementById("reportFilterForm");

    function toIso(d) {
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, "0");
        const day = String(d.getDate()).padStart(2, "0");
        return `${y}-${m}-${day}`;
    }

    document.querySelectorAll("[data-range-preset]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const preset = btn.getAttribute("data-range-preset");
            const now = new Date();
            let start;
            let end = new Date(now.getFullYear(), now.getMonth() + 1, 0);

            if (preset === "this_month") {
                start = new Date(now.getFullYear(), now.getMonth(), 1);
            } else if (preset === "last_3_months") {
                start = new Date(now.getFullYear(), now.getMonth() - 2, 1);
            } else if (preset === "last_6_months") {
                start = new Date(now.getFullYear(), now.getMonth() - 5, 1);
            } else if (preset === "this_year") {
                start = new Date(now.getFullYear(), 0, 1);
                end = new Date(now.getFullYear(), 11, 31);
            }

            if (startInput && endInput && filterForm && start) {
                startInput.value = toIso(start);
                endInput.value = toIso(end);
                filterForm.submit();
            }
        });
    });

    const dataEl = document.getElementById("reportsChartsData");
    if (!dataEl || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    const currencySymbol = dataEl.getAttribute("data-currency") || "₹";
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const textColor = isDark ? "#94A3B8" : "#64748B";
    const gridColor = isDark ? "rgba(148, 163, 184, 0.12)" : "rgba(15, 23, 42, 0.06)";

    Chart.defaults.font.family = '"Plus Jakarta Sans", "Inter", sans-serif';
    Chart.defaults.color = textColor;

    // 1. Monthly Comparison Chart (Income, Expenses & Net Savings)
    const compCanvas = document.getElementById("monthlyComparisonChart");
    if (compCanvas && payload.monthly_labels.length > 0) {
        new Chart(compCanvas, {
            type: "bar",
            data: {
                labels: payload.monthly_labels,
                datasets: [
                    {
                        label: "Income",
                        data: payload.monthly_income,
                        backgroundColor: "#10B981",
                        borderRadius: 6,
                    },
                    {
                        label: "Expenses",
                        data: payload.monthly_expense,
                        backgroundColor: "#F43F5E",
                        borderRadius: 6,
                    },
                    {
                        label: "Net Savings",
                        data: payload.monthly_savings,
                        backgroundColor: "#3B82F6",
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "top",
                        align: "end",
                        labels: { usePointStyle: true, boxWidth: 8 },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatChartCurrency(ctx.raw, currencySymbol)}`,
                        },
                    },
                },
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        grid: { color: gridColor },
                        ticks: {
                            callback: (val) => `${currencySymbol}${Number(val).toLocaleString("en-IN")}`,
                        },
                    },
                },
            },
        });
    }

    // 2. Category Expense Analysis (Horizontal Bar)
    const catCanvas = document.getElementById("reportCategoryChart");
    if (catCanvas && payload.category_labels.length > 0) {
        new Chart(catCanvas, {
            type: "bar",
            data: {
                labels: payload.category_labels,
                datasets: [
                    {
                        label: "Expense",
                        data: payload.category_amounts,
                        backgroundColor: payload.category_colors,
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `Spent: ${formatChartCurrency(ctx.raw, currencySymbol)}`,
                        },
                    },
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        grid: { color: gridColor },
                        ticks: {
                            callback: (val) => `${currencySymbol}${Number(val).toLocaleString("en-IN")}`,
                        },
                    },
                    y: { grid: { display: false } },
                },
            },
        });
    }
});
